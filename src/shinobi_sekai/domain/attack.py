"""Geração de FA antes de interações elementais, precisão e confronto."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from fractions import Fraction
from typing import Literal

from shinobi_sekai.domain.character import Character
from shinobi_sekai.domain.effect import (
    Component,
    Effect,
    EffectContext,
    EffectError,
    Fact,
    Source,
    evaluate_component,
    pending_effects,
    unmet_requirements,
)
from shinobi_sekai.domain.equipment import EquipmentState, Sector
from shinobi_sekai.domain.jutsu import CharacterAbilities
from shinobi_sekai.domain.rounding import round_half_up
from shinobi_sekai.domain.status import ConditionsState, StatusCatalog, status_modifiers

AttackKind = Literal["simple", "weapon", "jutsu"]
ForceKind = Literal["damage", "hit_only", "genjutsu"]
# Classificação explícita do MVP; não inferir que todo ninjutsu seja ofensivo.
PHYSICAL_JUTSUS = frozenset({
    "tensaigiri", "hirazuki", "shiranui", "kasha", "housenka", "kikousen",
    "zukkoku", "goukakyuu", "kamaitachi", "kamui", "seiryudan",
})
GENJUTSUS = frozenset({"kagami", "koku_angyou", "gensei", "kanashibari"})
ATTRIBUTES = frozenset({"strength", "agility", "aura"})


@dataclass(frozen=True, slots=True)
class AttackRequest:
    kind: AttackKind
    jutsu_id: str | None = None
    inventory_id: int | None = None
    weapon_mode_id: str | None = None
    active_jutsu_ids: frozenset[str] = frozenset()
    imbued_inventory_id: int | None = None
    distance_grids: int | None = None
    melee: bool | None = None
    moved_grids: int = 0
    main_attribute: str | None = None
    attribute_used: int | None = None
    used_sectors: frozenset[Sector] = frozenset()
    # Resolução explícita pelo narrador, quando Cegueira está ativa.
    blindness: Literal["suppress_base", "unaffected"] | None = None
    facts: Mapping[str, Fact] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class AttackStep:
    component: str
    source: str
    before: Fraction
    after: Fraction
    note: str


@dataclass(frozen=True, slots=True)
class AttackResult:
    force_kind: ForceKind
    fa: int
    fa_exact: Fraction
    damage_force: int | None  # None para técnica exclusivamente de acerto/Genjutsu.
    damage_bonus: Fraction    # Não incluir em FA; fase de dano posterior.
    element_id: str | None
    area_tag: bool
    steps: tuple[AttackStep, ...]
    pending: tuple[str, ...]


def generate_attack_force(
    character: Character,
    equipment: EquipmentState,
    abilities: CharacterAbilities,
    conditions: ConditionsState,
    catalog: StatusCatalog,
    effects: Sequence[Effect],
    request: AttackRequest,
) -> AttackResult:
    """Calcula FA parcial, sem gastar recursos nem modificar os snapshots.

    Rejeita requisitos conhecidos, mas não certifica a legalidade da ação.
    O contexto descreve uma ação já selecionada, não a simulação de um turno.
    """
    if any(s.character_id != character.id for s in (equipment, abilities, conditions)):
        raise EffectError("Snapshots pertencem a personagens diferentes.")
    if request.kind not in ("simple", "weapon", "jutsu"):
        raise EffectError("Tipo de ataque desconhecido.")
    if (request.kind == "jutsu") != (request.jutsu_id is not None):
        raise EffectError("Selecione uma técnica somente para ataque por jutsu.")
    learned = {j.id: j for j in abilities.jutsus}
    if request.jutsu_id is not None and request.jutsu_id not in learned:
        raise EffectError("Técnica não aprendida.")
    jutsu = learned.get(request.jutsu_id)
    if jutsu is not None and jutsu.rules_status == "source_conflict":
        raise EffectError("Técnica com divergência de fonte.")
    if jutsu is not None and jutsu.id not in PHYSICAL_JUTSUS | GENJUTSUS:
        raise EffectError("Geração de FA desta técnica ainda não suportada.")
    if request.active_jutsu_ids - learned.keys():
        raise EffectError("Técnica ativa não aprendida.")
    if any(learned[j].rules_status == "source_conflict" for j in request.active_jutsu_ids):
        raise EffectError("Técnica ativa com divergência de fonte.")
    if request.jutsu_id in request.active_jutsu_ids:
        raise EffectError("A técnica selecionada não deve ser duplicada como ativa.")
    if type(request.moved_grids) is not int or request.moved_grids < 0:
        raise EffectError("Distância percorrida inválida.")
    if request.distance_grids is not None and (
        type(request.distance_grids) is not int or request.distance_grids < 0
    ):
        raise EffectError("Distância do alvo inválida.")
    if request.melee is not None and type(request.melee) is not bool:
        raise EffectError("Contato corpo a corpo deve ser booleano.")
    if request.blindness not in (None, "suppress_base", "unaffected"):
        raise EffectError("Resolução de cegueira inválida.")

    weapon_required = request.kind == "weapon" or (
        jutsu is not None and jutsu.category == "bukijutsu"
    )
    weapon = None
    mode = None
    if weapon_required:
        weapon = next((i for i in equipment.items if i.id == request.inventory_id), None)
        if weapon is None or weapon.item.category != "weapon" or weapon.is_destroyed:
            raise EffectError("Arma não possuída, inválida ou destruída.")
        mode = next((m for m in weapon.weapon_modes if m.id == request.weapon_mode_id), None)
        if mode is None:
            raise EffectError("Modo de arma inexistente ou fórmula especial não suportada.")
    elif request.inventory_id is not None or request.weapon_mode_id is not None:
        raise EffectError("Arma não pode fornecer BA a esta ação.")
    if request.imbued_inventory_id is not None:
        if "seiryuken" not in request.active_jutsu_ids:
            raise EffectError("Arma imbuída exige Seiryuken ativo.")
        if not any(i.id == request.imbued_inventory_id and i.item.category == "weapon"
                   and not i.is_destroyed for i in equipment.items):
            raise EffectError("Arma imbuída inválida.")
    if "seiryuken" in request.active_jutsu_ids and weapon and request.imbued_inventory_id is None:
        raise EffectError("Informe a instância de arma imbuída por Seiryuken.")

    genjutsu = jutsu is not None and jutsu.category == "genjutsu"
    force_kind: ForceKind = "genjutsu" if genjutsu else (
        "hit_only" if request.jutsu_id in ("kamui", "seiryudan") else "damage"
    )
    if genjutsu and request.distance_grids is None:
        raise EffectError("Genjutsu exige distância ao alvo.")
    if "tsubasa_keshin" in request.active_jutsu_ids and request.melee is None and not genjutsu:
        raise EffectError("Informe se o golpe é corpo a corpo para avaliar Tsubasa Keshin.")
    facts = dict(request.facts)
    derived: dict[str, Fact] = {
        "melee": False if genjutsu else bool(request.melee),
        "moved_grids": request.moved_grids,
        "uses_imbued_weapon": weapon is not None and weapon.id == request.imbued_inventory_id,
    }
    if mode is not None:
        derived.update(weapon_base_ba=mode.attack_bonus, weapon_damage_type=mode.damage_type)
    if derived.keys() & facts.keys():
        raise EffectError("Fatos derivados devem ser fornecidos pelos campos próprios da ação.")
    facts.update(derived)
    if request.jutsu_id == "kamui" and facts.get("mode") not in ("vortex", "touch"):
        raise EffectError("Kamui ofensivo exige modalidade vortex ou touch.")
    if request.jutsu_id == "kanashibari":
        count = facts.get("affected_sector_count")
        if type(count) is not int or not 1 <= count <= 4:
            raise EffectError("Kanashibari exige 1 a 4 setores afetados.")
        if "extra_sector_count" in facts and facts["extra_sector_count"] != count - 1:
            raise EffectError("Contagem de setores extras inconsistente.")
        facts["extra_sector_count"] = count - 1
    active: set[Source] = {("jutsu", j) for j in request.active_jutsu_ids}
    if weapon is not None and weapon.item.id == "kiragi":
        active.add(("item", "kiragi"))
    action: Source | None = None
    if jutsu is not None:
        action = ("jutsu", jutsu.id)
    elif weapon is not None:
        action = ("item", weapon.item.id)
    # Traits com efeitos declarados são selecionados; demais são apenas metadados.
    active.update(("trait", t.id) for t in abilities.traits
                  if any(e.trait_id == t.id and e.scope == "active" for e in effects))
    context = EffectContext(action, frozenset(active), facts)
    unmet = unmet_requirements(effects, context)
    if unmet:
        raise EffectError("Requisitos não atendidos: " + "; ".join(e.note for e in unmet))
    mods = status_modifiers(conditions, catalog, action_kind={
        "simple": "other", "weapon": "weapon", "jutsu": "jutsu",
    }[request.kind], used_sectors=request.used_sectors)
    if "no_muscular_action" in mods.restrictions or any(
        r.startswith("unusable:") for r in mods.restrictions
    ):
        raise EffectError("Status/debuff impede a ação informada.")
    blind = "blindness" in mods.active_status_ids
    if blind and request.blindness is None:
        raise EffectError("Cegueira exige resolução contextual pelo narrador.")
    if not blind and request.blindness == "suppress_base":
        raise EffectError("Supressão de Cegueira sem status ativo.")
    if blind and genjutsu and request.blindness == "suppress_base":
        raise EffectError("Interação Cegueira/Genjutsu requer avaliação de sentidos.")

    steps: list[AttackStep] = []
    pending = set(mods.pending) | set(mods.restrictions)
    pending.update(e.note for e in pending_effects(effects, context))
    pending.update((
        "Legalidade completa, recursos, alcance, mãos, PO e percepção não resolvidos.",
        "Interações elementais, precisão, FD, dano e status de acerto não resolvidos.",
    ))
    if jutsu is not None and jutsu.rules_status != "official":
        pending.add("Regra da técnica proveniente da ficha, não do catálogo oficial conferido.")
    if weapon is not None and not weapon.is_equipped:
        pending.add("Arma selecionada para a ação; empunhadura/selamento ainda não validados.")

    def step(component: str, source: str, before: Fraction, after: Fraction, note: str) -> None:
        steps.append(AttackStep(component, source, before, after, note))

    def evaluate(base: int | Fraction, component: Component) -> Fraction:
        result = evaluate_component(base, component, effects, context)
        for t in result.trace:
            step(component, t.effect_id, t.before, t.after, t.reason)
        pending.update(f"Fonte sem efeitos para o escopo: {kind}:{id_}"
                       for kind, id_ in result.unmodeled_sources)
        return result.value

    if genjutsu:
        if request.attribute_used is not None:
            raise EffectError("Redução voluntária de atributo em Genjutsu não modelada.")
        base = Fraction(character.energy) + Fraction(character.aura, 3)
        step("attribute", "genjutsu", Fraction(0), base, "ENE + AUR/3")
    else:
        attribute = "strength" if request.kind == "simple" else (
            mode.base_attribute if jutsu is None else jutsu.base_attribute
        )
        if attribute == "weapon" and mode is not None:
            attribute = mode.base_attribute
        if attribute == "main":
            attribute = request.main_attribute
        if attribute not in ATTRIBUTES:
            raise EffectError(
                "Atributo de ataque não definido; informe o principal se aplicável."
            )
        maximum = getattr(character, attribute)
        amount = maximum if request.attribute_used is None else request.attribute_used
        if type(amount) is not int or not 0 <= amount <= maximum:
            raise EffectError("Atributo voluntário fora dos limites da ficha.")
        base = Fraction(amount)
        step("attribute", attribute, Fraction(0), base, "Atributo escolhido da ficha")
    effective = base * mods.attribute_multiplier
    step("attribute", "statuses", base, effective, "Multiplicador de atributo dos status")
    attr = evaluate(effective, "attribute")
    original_ba = mode.attack_bonus if mode is not None else 0
    step("weapon_base_ba", mode.id if mode else "none", Fraction(0),
         Fraction(original_ba), "BA original")
    weapon_ba = evaluate(original_ba, "weapon_base_ba")
    extra_ba = evaluate(0, "attack_bonus")
    hit_bonus = evaluate(0, "hit_bonus")
    if blind and request.blindness == "suppress_base":
        for name, value in (("weapon_base_ba", weapon_ba), ("attack_bonus", extra_ba),
                            ("hit_bonus", hit_bonus)):
            step(name, "blindness", value, Fraction(0), "Suprimir bônus base")
        weapon_ba = extra_ba = hit_bonus = Fraction(0)
    penalty = Fraction(0)
    if genjutsu:
        penalty = evaluate(5, "genjutsu_distance_penalty") * request.distance_grids
        step("distance", "genjutsu", Fraction(0), -penalty, "Penalidade por grid")
    base_force = attr + weapon_ba + extra_ba - penalty
    total = evaluate(base_force + hit_bonus, "total_fa")
    if total < 0:
        step("total_fa", "minimum", total, Fraction(0), "Piso numérico provisório de FA")
        total = Fraction(0)
    damage_force = None
    if force_kind == "damage":
        if hit_bonus:
            # Não duplicar as etapas de FA de acerto no log principal.
            damage_base = evaluate_component(base_force, "total_fa", effects, context).value
            damage_force = round_half_up(max(Fraction(0), damage_base))
            step("damage_force", "without_hit_bonus", base_force, Fraction(damage_force),
                 "FA de dano sem bônus exclusivo de acerto")
        else:
            damage_force = round_half_up(total)
    damage_bonus = evaluate(0, "damage_bonus")
    if genjutsu and mods.attribute_multiplier != 1:
        pending.add("Confirmar redutores de atributo sobre ENE e AUR no Genjutsu.")
    if request.jutsu_id == "seiryudan":
        pending.add("Atributo principal informado pelo contexto, não inferido da ficha.")
    rounded = round_half_up(total)
    step("total_fa", "round_half_up", total, Fraction(rounded), "Arredondamento oficial")
    return AttackResult(force_kind, rounded, total, damage_force, damage_bonus,
                        jutsu.element_id if jutsu else None, bool(jutsu and jutsu.area_tag),
                        tuple(steps), tuple(sorted(pending)))
