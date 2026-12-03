"""Geração isolada de defesa ativa, inconsciente e de Genjutsu."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from fractions import Fraction
from typing import Literal

from shinobi_sekai.domain.character import Character
from shinobi_sekai.domain.effect import (
    Effect,
    EffectContext,
    EffectError,
    Fact,
    Source,
    evaluate_component,
    exact,
    pending_effects,
    unmet_requirements,
)
from shinobi_sekai.domain.equipment import (
    ArmorCategory,
    EquipmentState,
    Sector,
    classify_armor,
)
from shinobi_sekai.domain.jutsu import CharacterAbilities
from shinobi_sekai.domain.rounding import round_half_up
from shinobi_sekai.domain.status import ConditionsState, StatusCatalog, status_modifiers

DefenseKind = Literal["dodge", "block", "unconscious", "genjutsu"]


@dataclass(frozen=True, slots=True)
class ActiveDefenseBonus:
    """Parcela defensiva já validada pelo resolvedor, para esta modalidade.

    Não substitui cadastro de efeitos específicos nem resolve imunidade.
    """

    source: Source
    amount: int | Fraction


@dataclass(frozen=True, slots=True)
class DefenseRequest:
    kind: DefenseKind
    jutsu_id: str | None = None
    inventory_id: int | None = None
    weapon_mode_id: str | None = None
    active_jutsu_ids: frozenset[str] = frozenset()
    used_sectors: frozenset[Sector] = frozenset()
    dodge_grids: int = 0
    # Plausibilidade e cobertura são decididas pelo contexto/narrador.
    plausible: bool | None = None
    area_attack: bool = False
    area_avoidable: bool | None = None
    blindness: Literal["suppress_base", "unaffected"] | None = None
    hiraishin_valid_seal: bool | None = None
    hiraishin_standard_dodge: bool | None = None
    resolved_active_bonuses: tuple[ActiveDefenseBonus, ...] = ()
    facts: Mapping[str, Fact] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class DefenseStep:
    component: str
    source: str
    before: Fraction
    after: Fraction
    note: str


@dataclass(frozen=True, slots=True)
class DefenseResult:
    character_id: str
    kind: DefenseKind
    fd: int
    fd_exact: Fraction
    pa_cost: Fraction
    armor_category: str
    # IDs de instâncias, não IDs do catálogo: cada peça é contabilizada uma vez.
    counted_armor_ids: frozenset[int]
    counted_specific_sources: frozenset[Source]
    steps: tuple[DefenseStep, ...]
    pending: tuple[str, ...]


def generate_defense_force(
    character: Character,
    equipment: EquipmentState,
    abilities: CharacterAbilities,
    conditions: ConditionsState,
    catalog: StatusCatalog,
    effects: Sequence[Effect],
    categories: tuple[ArmorCategory, ...],
    request: DefenseRequest,
    *, prior_active: DefenseResult | None = None,
) -> DefenseResult:
    """Gera uma FD, não resolve dano, deslocamento, cronologia ou gasto de PA.

    prior_active representa exclusivamente a defesa já contabilizada contra
    a MESMA fonte de ataque. O chamador deve omiti-la se a FD foi desconsiderada.
    """
    if any(s.character_id != character.id for s in (equipment, abilities, conditions)):
        raise EffectError("Snapshots pertencem a personagens diferentes.")
    kind = request.kind
    if kind not in ("dodge", "block", "unconscious", "genjutsu"):
        raise EffectError("Tipo de defesa desconhecido.")
    active_defense = kind in ("dodge", "block")
    if prior_active is not None and (
        kind != "unconscious" or prior_active.kind not in ("dodge", "block")
        or prior_active.character_id != character.id
    ):
        raise EffectError("Defesa anterior incompatível com a DI.")
    if request.jutsu_id is not None and (kind != "dodge" or request.jutsu_id != "hiraishin"):
        raise EffectError("Técnica de defesa não suportada nesta etapa.")
    learned = {j.id: j for j in abilities.jutsus}
    selected = request.active_jutsu_ids | ({request.jutsu_id} if request.jutsu_id else set())
    if selected - learned.keys():
        raise EffectError("Técnica não aprendida.")
    if any(learned[j].rules_status == "source_conflict" for j in selected):
        raise EffectError("Técnica com divergência de fonte.")
    if request.jutsu_id in request.active_jutsu_ids:
        raise EffectError("Técnica selecionada duplicada como ativa.")
    for flag in (request.plausible, request.area_avoidable, request.hiraishin_valid_seal,
                 request.hiraishin_standard_dodge):
        if flag is not None and type(flag) is not bool:
            raise EffectError("Fato contextual deve ser booleano.")
    if type(request.area_attack) is not bool:
        raise EffectError("Ataque em área deve ser booleano.")
    if type(request.dodge_grids) is not int or request.dodge_grids < 0:
        raise EffectError("Deslocamento de esquiva inválido.")
    if kind != "dodge" and request.dodge_grids:
        raise EffectError("Somente esquiva possui deslocamento.")
    if request.blindness not in (None, "suppress_base", "unaffected"):
        raise EffectError("Resolução de cegueira inválida.")
    if request.weapon_mode_id is not None and request.inventory_id is None:
        raise EffectError("Modo de arma exige instância.")
    if request.inventory_id is not None and kind != "block":
        raise EffectError("Arma ou escudo selecionado somente para bloqueio.")
    if active_defense and request.plausible is not True:
        raise EffectError("Defesa ativa exige plausibilidade confirmada pelo contexto.")
    if kind == "dodge" and request.area_attack and request.area_avoidable is not True:
        raise EffectError("Esquiva em área não validada; FD deve ser desconsiderada.")

    action: Source | None = None
    active_sources: set[Source] = {("jutsu", j) for j in request.active_jutsu_ids}
    active_sources.update(("trait", t.id) for t in abilities.traits)
    facts = dict(request.facts)
    item_bonus, item_pa = Fraction(0), Fraction(0)
    shield = False
    action_kind = "other"
    notes = set()
    if request.inventory_id is not None:
        entry = next((i for i in equipment.items if i.id == request.inventory_id), None)
        if entry is None or entry.is_destroyed:
            raise EffectError("Equipamento não possuído ou destruído.")
        action = ("item", entry.item.id)
        profile = entry.block_profile
        if profile is None:
            raise EffectError("Equipamento sem BD de bloqueio cadastrado.")
        if request.area_attack and not profile.area_allowed:
            raise EffectError("Equipamento sem autorização de bloqueio de área.")
        if entry.item.category == "weapon":
            if request.weapon_mode_id is not None:
                mode = next((m for m in entry.weapon_modes if m.id == request.weapon_mode_id), None)
                if mode is None or mode.id in ("bow_shot", "kunai_thrown"):
                    raise EffectError("Modo incompatível com bloqueio empunhado.")
            action_kind = "weapon"
        elif entry.item.category == "equipment":
            if request.weapon_mode_id is not None:
                raise EffectError("Escudo não usa modo de ataque.")
            shield = True
            action_kind = "equipment"
        else:
            raise EffectError("Equipamento sem regra de bloqueio disponível.")
        item_bonus, item_pa = Fraction(profile.defense_bonus), exact(profile.pa_cost)
    elif kind == "block" and request.area_attack:
        # O fórum admite bloqueios de área, mas não fornece aqui um perfil
        # universal para bloqueio simples. Não inventar autorização.
        raise EffectError("Bloqueio simples de área não validado nesta etapa.")
    if request.jutsu_id == "hiraishin":
        if request.hiraishin_valid_seal is not True:
            raise EffectError("Hiraishin exige selo válido confirmado.")
        if request.hiraishin_standard_dodge is not True:
            raise EffectError("Teleporte sem esquiva comum requer resolução especial.")
        if request.dodge_grids:
            raise EffectError("Distância do teleporte não é deslocamento por PA.")
        if "mode" in facts:
            raise EffectError("Modalidade de Hiraishin é derivada da ação.")
        facts["mode"] = "dodge"
        action = ("jutsu", "hiraishin")
        action_kind = "jutsu"

    context = EffectContext(action, frozenset(active_sources), facts)
    unmet = unmet_requirements(effects, context)
    if unmet:
        raise EffectError("Requisitos não atendidos: " + "; ".join(e.note for e in unmet))
    mods = status_modifiers(conditions, catalog, action_kind=action_kind,
                            used_sectors=request.used_sectors)
    if active_defense and (
        "no_muscular_action" in mods.restrictions
        or f"no_active_{kind}" in mods.restrictions
        or any(r.startswith("unusable:") for r in mods.restrictions)
    ):
        raise EffectError("Status/debuff impede a defesa ativa.")
    if kind == "dodge" and request.dodge_grids and "no_grid_movement" in mods.restrictions:
        raise EffectError("Status impede deslocamento entre grids.")
    blind = "blindness" in mods.active_status_ids
    if active_defense and blind and request.blindness is None:
        raise EffectError("Cegueira exige avaliação de alcance, PO e sentidos.")
    if not blind and request.blindness == "suppress_base":
        raise EffectError("Supressão de Cegueira sem status ativo.")
    suppress = blind and request.blindness == "suppress_base"
    category = classify_armor(equipment.armor_bd, categories)
    steps: list[DefenseStep] = []

    def record(component, source, before, after, note):
        steps.append(DefenseStep(component, source, Fraction(before), Fraction(after), note))

    divisor = {"dodge": 1, "block": 2, "unconscious": 3, "genjutsu": 3}[kind]
    base = Fraction(character.reflexes, divisor)
    if kind == "genjutsu":
        base += character.energy
        notes.add("Redutor de atributo em Genjutsu aplicado à soma ENE + REF/3, provisório.")
    record("attribute", "character", 0, base, "Atributo base da defesa")
    attribute = base * mods.attribute_multiplier
    record("attribute", "status", base, attribute, "Fatores de atributo dos status")
    attribute_result = evaluate_component(attribute, "attribute", effects, context)
    for trace in attribute_result.trace:
        record("attribute", trace.effect_id, trace.before, trace.after, trace.reason)
    value = attribute_result.value
    counted = set()
    specific = set()
    if kind != "genjutsu":
        excluded = prior_active.counted_armor_ids if prior_active else frozenset()
        for entry in equipment.items:
            if entry.armor is None or not entry.is_equipped or entry.is_destroyed:
                continue
            if entry.id in excluded:
                record("armor_bd", str(entry.id), value, value, "Já contabilizada na FD ativa")
                continue
            before = value
            value += entry.armor.defense_bonus
            record("armor_bd", str(entry.id), before, value, entry.item.name)
            if entry.armor.defense_bonus:
                counted.add(entry.id)
    if kind == "block" and item_bonus:
        if suppress and not shield:
            record("block_bonus", action[1], value, value, "BD suprimido por Cegueira")
        else:
            record("block_bonus", action[1], value, value + item_bonus, "BD ativo do item")
            value += item_bonus
            specific.add(action)
    pa = Fraction(0)
    if request.resolved_active_bonuses and kind == "genjutsu":
        raise EffectError("Bônus físicos não se aplicam à defesa de Genjutsu.")
    allowed = active_sources | {
        ("item", i.item.id) for i in equipment.items
        if i.is_equipped and not i.is_destroyed and i.armor is None
        and i.block_profile is None and i.item.category != "weapon"
    }
    manual_sources = set()
    excluded_specific = prior_active.counted_specific_sources if prior_active else frozenset()
    for bonus in request.resolved_active_bonuses:
        amount = exact(bonus.amount)
        if bonus.source not in allowed or bonus.source in manual_sources or amount < 0:
            raise EffectError("Bônus ativo inválido, duplicado ou fonte não ativa.")
        if bonus.source == action or any(
            e.source == bonus.source and e.component == "dodge_bonus" and context.selects(e)
            for e in effects
        ) and kind == "dodge":
            raise EffectError("Fonte de bônus já avaliada pelo motor.")
        manual_sources.add(bonus.source)
        if bonus.source in excluded_specific or (active_defense and suppress):
            record("specific_bonus", bonus.source[1], value, value, "Bônus excluído")
            continue
        record("specific_bonus", bonus.source[1], value, value + amount,
               "Parcela contextual já validada")
        value += amount
        if amount:
            specific.add(bonus.source)
    if kind == "dodge":
        result = evaluate_component(0, "dodge_bonus", effects, context)
        for trace in result.trace:
            record("dodge_bonus", trace.effect_id, trace.before, trace.after, trace.reason)
        if suppress:
            record("dodge_bonus", "blindness", result.value, 0, "Bônus base suprimidos")
        else:
            value += result.value
            specific.update(t.source for t in result.trace if t.applied and t.after != t.before)
        before = value
        value *= Fraction(str(category.dodge_fd_multiplier))
        record("total_fd", category.id, before, value, "Redutor de esquiva por armaduras")
        floor = max(category.dodge_pa_cost, mods.dodge_pa_floor)
        pa = Fraction(floor * max(1, request.dodge_grids))
        if request.jutsu_id == "hiraishin":
            pa = Fraction(learned[request.jutsu_id].pa_cost)
    elif kind == "block":
        pa = item_pa
    if active_defense:
        record("pa_cost", "base", 0, pa, "Custo base da modalidade")
        record("pa_cost", "status", pa, pa + mods.action_pa_extra, "Acréscimos de PA")
        pa += mods.action_pa_extra
        pa_result = evaluate_component(pa, "pa_cost", effects, context)
        pa = pa_result.value
        for trace in pa_result.trace:
            record("pa_cost", trace.effect_id, trace.before, trace.after, trace.reason)
        if pa < 0:
            raise EffectError("Custo de PA negativo.")
    value = max(Fraction(0), value)
    fd = round_half_up(value)
    record("total_fd", "round_half_up", value, fd, "Arredondamento final")
    notes.update(mods.pending)
    notes.update(mods.restrictions)
    notes.update(e.note for e in pending_effects(effects, context))
    notes.add("Legalidade completa, saldo de PA/PC/PS, PO, mãos e cronologia não resolvidos.")
    notes.add("FD isolada: não aplica DI ao dano nem resolve FA × FD.")
    return DefenseResult(
        character.id, kind, fd, value, pa, category.id,
        frozenset(counted), frozenset(specific), tuple(steps), tuple(sorted(notes)),
    )
