"""Condições de combate: catálogo, snapshots, consequências e custos periódicos.

As regras de ação dependentes de PO são expostas como restrições/pendências;
não constituem um validador completo de ações.
"""

from collections.abc import Sequence
from dataclasses import dataclass, replace
from fractions import Fraction
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, model_validator

from shinobi_sekai.domain.character import CharacterState, NonNegativeInt, PositiveInt
from shinobi_sekai.domain.effect import exact
from shinobi_sekai.domain.equipment import Sector
from shinobi_sekai.domain.rounding import Amount, as_amount, round_half_up
from shinobi_sekai.domain.sector import SECTOR_IDS, SectorDamage


class StatusProfile(BaseModel):
    model_config = ConfigDict(frozen=True, strict=True, extra="forbid", allow_inf_nan=False)

    id: str
    name: str
    kind: Literal["persistent", "event"]
    stacking: Literal["stack", "single"]
    duration_turns: PositiveInt | None
    recovery: Literal["medical", "narrator", "turns", "stand", "release", "resources", "event"]
    pa_penalty: NonNegativeInt
    attribute_multiplier: float
    dodge_pa_floor: NonNegativeInt
    hp_flat: NonNegativeInt
    hp_percent: NonNegativeInt
    exhausted_hp_percent: NonNegativeInt | None
    sp_loss: NonNegativeInt
    rules_text: str
    source_url: str

    @model_validator(mode="after")
    def validate_profile(self) -> Self:
        if (self.kind == "event") != (self.recovery == "event"):
            raise ValueError("Evento não pode ser uma condição persistente.")
        if (self.recovery == "turns") != (self.duration_turns is not None):
            raise ValueError("Duração e recuperação incompatíveis.")
        if not 0 < self.attribute_multiplier <= 1 or self.hp_percent > 100:
            raise ValueError("Multiplicador ou percentual inválido.")
        if self.exhausted_hp_percent is not None and self.exhausted_hp_percent > 100:
            raise ValueError("Percentual de exaustão inválido.")
        if not all(v.strip() for v in (self.id, self.name, self.rules_text, self.source_url)):
            raise ValueError("Campo obrigatório vazio.")
        return self


class DebuffProfile(BaseModel):
    model_config = ConfigDict(frozen=True, strict=True, extra="forbid")

    id: str
    sector_id: Sector
    threshold_percent: Literal[50, 60, 70, 80, 90, 100]
    name: str
    status_id: str | None
    duration_turns: PositiveInt | None
    recovery: Literal["turns", "medical", "reposition", "combat_end", "unspecified"]
    effect_kind: Literal[
        "status", "hearing", "speech", "pa_penalty", "interrupt_first", "limb_unusable",
        "action_pa_extra", "action_pa_limit",
    ]
    value: NonNegativeInt | None
    rules_text: str
    source_url: str

    @model_validator(mode="after")
    def validate_profile(self) -> Self:
        if (self.effect_kind == "status") != (self.status_id is not None):
            raise ValueError("Vínculo de status inválido.")
        if (self.recovery == "turns") != (self.duration_turns is not None):
            raise ValueError("Duração e recuperação incompatíveis.")
        if (self.effect_kind in ("pa_penalty", "action_pa_extra", "action_pa_limit")) != (
            self.value is not None
        ):
            raise ValueError("Valor de debuff inválido.")
        if not all(v.strip() for v in (self.id, self.name, self.rules_text, self.source_url)):
            raise ValueError("Campo obrigatório vazio.")
        return self


@dataclass(frozen=True, slots=True)
class StatusCatalog:
    statuses: tuple[StatusProfile, ...]
    debuffs: tuple[DebuffProfile, ...]

    def __post_init__(self) -> None:
        if not isinstance(self.statuses, tuple) or not isinstance(self.debuffs, tuple):
            raise ValueError("Catálogo exige tuplas imutáveis.")
        for entries in (self.statuses, self.debuffs):
            if len({entry.id for entry in entries}) != len(entries):
                raise ValueError("Identificador duplicado.")
        official = {"fracture", "blindness", "bleeding", "knocked_down", "burning", "suffocation",
                    "stunned", "paralyzed", "immobilized", "surprised", "exhausted", "critical_hit",
                    "interrupted"}
        if official - {p.id for p in self.statuses}:
            raise ValueError("Catálogo de status oficiais incompleto.")
        expected = {(sector, n) for sector in SECTOR_IDS for n in (50, 60, 70, 80, 90, 100)}
        if len(self.debuffs) != len(expected) or {
            (d.sector_id, d.threshold_percent) for d in self.debuffs
        } != expected:
            raise ValueError("Tabela de debuffs deve cobrir os 36 pares de setor/faixa.")
        for debuff in self.debuffs:
            if debuff.status_id is not None and self.status(debuff.status_id).kind != "persistent":
                raise ValueError("Debuff deve vincular status persistente.")

    def status(self, status_id: str) -> StatusProfile:
        for entry in self.statuses:
            if entry.id == status_id:
                return entry
        raise ValueError(f"Status desconhecido: {status_id}")

    def debuff(self, debuff_id: str) -> DebuffProfile:
        for entry in self.debuffs:
            if entry.id == debuff_id:
                return entry
        raise ValueError(f"Debuff desconhecido: {debuff_id}")


def select_debuff(hit: SectorDamage, catalog: StatusCatalog) -> DebuffProfile | None:
    """Maior limiar atingido por uma fonte; não soma dano de ataques anteriores."""
    if hit.max_hp <= 0 or not 0 <= hit.hp_lost <= hit.max_hp:
        raise ValueError("Perda setorial inválida.")
    eligible = [
        d for d in catalog.debuffs
        if d.sector_id == hit.sector and hit.loss_ratio * 100 >= d.threshold_percent
    ]
    return max(eligible, key=lambda d: d.threshold_percent, default=None)


@dataclass(frozen=True, slots=True)
class ConditionInstance:
    id: str
    kind: Literal["status", "debuff"]
    profile_id: str
    applied_turn: int
    expires_after_turn: int | None = None
    sector: Sector | None = None

    def __post_init__(self) -> None:
        if (not self.id.strip() or not self.profile_id.strip()
                or self.kind not in ("status", "debuff")):
            raise ValueError("Condição inválida.")
        if type(self.applied_turn) is not int or self.applied_turn < 1:
            raise ValueError("Turno inválido.")
        if self.expires_after_turn is not None and (
            type(self.expires_after_turn) is not int or self.expires_after_turn < self.applied_turn
        ):
            raise ValueError("Expiração inválida.")
        if self.sector is not None and self.sector not in SECTOR_IDS:
            raise ValueError("Setor inválido.")


@dataclass(frozen=True, slots=True)
class ConditionsState:
    character_id: str
    turn: int = 1
    entries: tuple[ConditionInstance, ...] = ()
    pa_loss_this_turn: int = 0

    def __post_init__(self) -> None:
        if not self.character_id.strip() or type(self.turn) is not int or self.turn < 1:
            raise ValueError("Estado de condições inválido.")
        if type(self.pa_loss_this_turn) is not int or self.pa_loss_this_turn < 0:
            raise ValueError("Penalidade de PA inválida.")
        if (not isinstance(self.entries, tuple)
                or len({e.id for e in self.entries}) != len(self.entries)):
            raise ValueError("Condições duplicadas ou mutáveis.")
        if any(e.applied_turn > self.turn or (
            e.expires_after_turn is not None and e.expires_after_turn < self.turn
        ) for e in self.entries):
            raise ValueError("Condição fora do turno atual.")


def _effective_statuses(
    entries: Sequence[ConditionInstance], catalog: StatusCatalog,
) -> tuple[tuple[ConditionInstance, StatusProfile], ...]:
    # Uma condição não cumulativa pode ter várias origens; a mais antiga
    # determina o pulso periódico. Cada origem mantém sua própria expiração.
    result = []
    seen: set[str] = set()
    for entry in sorted(entries, key=lambda e: (e.applied_turn, e.id)):
        if entry.kind == "status":
            profile = catalog.status(entry.profile_id)
        else:
            debuff = catalog.debuff(entry.profile_id)
            if entry.sector != debuff.sector_id:
                raise ValueError("Setor do debuff incompatível.")
            if debuff.status_id is None:
                continue
            profile = catalog.status(debuff.status_id)
        if profile.kind != "persistent":
            raise ValueError("Evento não pode permanecer ativo.")
        if profile.stacking == "single" and profile.id in seen:
            continue
        seen.add(profile.id)
        result.append((entry, profile))
    return tuple(result)


def active_pa_penalty(state: ConditionsState, catalog: StatusCatalog) -> int:
    penalty = sum(p.pa_penalty for _, p in _effective_statuses(state.entries, catalog))
    for entry in state.entries:
        if entry.kind == "debuff":
            profile = catalog.debuff(entry.profile_id)
            if profile.effect_kind == "pa_penalty":
                penalty += profile.value or 0
    return penalty


@dataclass(frozen=True, slots=True)
class StatusModifiers:
    active_status_ids: frozenset[str]
    pa_loss_this_turn: int
    attribute_multiplier: Fraction
    dodge_pa_floor: int
    action_pa_extra: int
    restrictions: tuple[str, ...]
    pending: tuple[str, ...]

    def remaining_pa_budget(self, base_pa: int = 6) -> int:
        """Teto de PA do turno, não saldo após ações já gastas."""
        if type(base_pa) is not int or base_pa < 0:
            raise ValueError("PA base inválido.")
        return max(0, base_pa - self.pa_loss_this_turn)


def status_modifiers(
    state: ConditionsState, catalog: StatusCatalog, *,
    action_kind: Literal["weapon", "equipment", "jutsu", "other"] = "other",
    used_sectors: frozenset[Sector] = frozenset(),
) -> StatusModifiers:
    """Projeta modificadores para os componentes do motor; sem resolver PO/ação."""
    if action_kind not in ("weapon", "equipment", "jutsu", "other"):
        raise ValueError("Tipo de ação inválido.")
    if used_sectors - set(SECTOR_IDS):
        raise ValueError("Setor desconhecido.")
    statuses = _effective_statuses(state.entries, catalog)
    ids = frozenset(p.id for _, p in statuses)
    factor = Fraction(1)
    extra = 0
    restrictions: set[str] = set()
    pending: set[str] = set()
    for _, profile in statuses:
        if profile.id == "knocked_down":
            if action_kind != "other":
                factor *= exact(profile.attribute_multiplier)
                extra += 1
            restrictions.add("no_grid_movement")
        else:
            factor *= exact(profile.attribute_multiplier)
        if profile.id == "blindness":
            pending.add("blindness_timing_range_and_senses")
        elif profile.id == "paralyzed":
            restrictions.add("no_muscular_action")
        elif profile.id == "immobilized":
            restrictions.add("no_grid_movement")
            pending.add("restrained_members")
        elif profile.id == "surprised":
            restrictions.update(("no_active_dodge", "no_active_block"))
            pending.add("surprise_action_window")
        elif profile.id == "exhausted":
            restrictions.add("walking_only")
        elif profile.id == "suffocation":
            pending.add("intentional_suffocation_delay")
    for entry in state.entries:
        if entry.kind != "debuff":
            continue
        d = catalog.debuff(entry.profile_id)
        if d.effect_kind == "hearing":
            restrictions.add("no_hearing")
        elif d.effect_kind == "speech":
            restrictions.add("no_speech")
        elif d.effect_kind == "limb_unusable" and d.sector_id in used_sectors:
            restrictions.add(f"unusable:{d.sector_id}")
        elif d.effect_kind == "action_pa_extra" and (
            d.sector_id == "torso" or d.sector_id in used_sectors
        ):
            extra += d.value or 0
        elif d.effect_kind == "interrupt_first":
            pending.add("interrupt_first_action_current_turn")
        elif d.effect_kind == "action_pa_limit":
            pending.add("limb_action_pa_limit_scope_and_duration")
    return StatusModifiers(
        ids, max(state.pa_loss_this_turn, active_pa_penalty(state, catalog)), factor,
        max((p.dodge_pa_floor for _, p in statuses), default=0), extra,
        tuple(sorted(restrictions)), tuple(sorted(pending)),
    )


@dataclass(frozen=True, slots=True)
class PeriodicLoss:
    condition_id: str
    status_id: str
    hp: int
    sp: int


@dataclass(frozen=True, slots=True)
class ConditionUpdate:
    conditions: ConditionsState
    resources: CharacterState
    losses: tuple[PeriodicLoss, ...] = ()
    events: tuple[str, ...] = ()


def _verify_character(state: ConditionsState, resources: CharacterState) -> None:
    if state.character_id != resources.character.id:
        raise ValueError("Estado pertence a outro personagem.")


def _tick(
    state: ConditionsState, resources: CharacterState, catalog: StatusCatalog,
    entries: Sequence[tuple[ConditionInstance, StatusProfile]],
) -> tuple[CharacterState, tuple[PeriodicLoss, ...]]:
    # PV periódico é tratado como PV geral nesta etapa, não como golpe localizado.
    exhausted = any(
        p.id == "exhausted" for _, p in _effective_statuses(state.entries, catalog)
    )
    losses = []
    for entry, profile in entries:
        percent = profile.hp_percent
        if exhausted and profile.exhausted_hp_percent is not None:
            percent = profile.exhausted_hp_percent
        hp = round_half_up(profile.hp_flat + Fraction(resources.character.max_hp * percent, 100))
        if hp or profile.sp_loss:
            losses.append(PeriodicLoss(entry.id, profile.id, hp, profile.sp_loss))
    return resources.with_resources(
        current_hp=max(0, resources.current_hp - sum(x.hp for x in losses)),
        current_sp=max(0, resources.current_sp - sum(x.sp for x in losses)),
    ), tuple(losses)


def exhaustion_required(resources: CharacterState, *, torso_depleted: bool = False) -> bool:
    return torso_depleted or resources.current_cp == 0 or resources.current_sp == 0


def apply_condition(
    state: ConditionsState, resources: CharacterState, catalog: StatusCatalog, *,
    instance_id: str, kind: Literal["status", "debuff"], profile_id: str,
    duration_turns: int | None = None, sector: Sector | None = None,
) -> ConditionUpdate:
    """Aplica ocorrência confirmada; Sufocamento pulsa apenas no fim do turno.

    Durações em turnos incluem o turno de contração. Não decide se um ataque
    causa status, nem executa ações ou cancela jutsus.
    """
    _verify_character(state, resources)
    if any(e.id == instance_id for e in state.entries):
        raise ValueError("Instância de condição duplicada.")
    if kind == "status":
        profile = catalog.status(profile_id)
        if profile.kind == "event":
            raise ValueError("Use evento imediato, não condição persistente.")
    elif kind == "debuff":
        profile = catalog.debuff(profile_id)
        if sector is not None and sector != profile.sector_id:
            raise ValueError("Setor incompatível.")
        sector = profile.sector_id
        if duration_turns is not None and duration_turns != profile.duration_turns:
            raise ValueError("Duração do debuff deve vir do catálogo.")
    else:
        raise ValueError("Tipo de condição inválido.")
    duration = profile.duration_turns if duration_turns is None else duration_turns
    if duration is not None and (type(duration) is not int or duration < 1):
        raise ValueError("Duração inválida.")
    entry = ConditionInstance(instance_id, kind, profile_id, state.turn,
                              None if duration is None else state.turn + duration - 1, sector)
    updated = replace(state, entries=state.entries + (entry,))
    old_penalty = active_pa_penalty(state, catalog)
    new_penalty = active_pa_penalty(updated, catalog)
    updated = replace(updated, pa_loss_this_turn=max(state.pa_loss_this_turn, old_penalty)
                      + max(0, new_penalty - old_penalty))
    before = {e.id for e, _ in _effective_statuses(state.entries, catalog)}
    # Em status não cumulativo, a nova origem não cobra outro pulso inicial.
    old_single = {p.id for _, p in _effective_statuses(state.entries, catalog)
                  if p.stacking == "single"}
    new = [(e, p) for e, p in _effective_statuses(updated.entries, catalog)
           if e.id not in before and p.id not in old_single]
    immediate = [(e, p) for e, p in new if p.id != "suffocation"]
    resources, losses = _tick(updated, resources, catalog, immediate)
    events = ("interrupted",) if kind == "debuff" else ()
    return ConditionUpdate(updated, resources, losses, events)


def remove_condition(
    state: ConditionsState, catalog: StatusCatalog, instance_id: str, *, reason: str,
) -> ConditionsState:
    """Remoção autorizada pelo contexto; não restitui PA no mesmo turno."""
    entry = next((e for e in state.entries if e.id == instance_id), None)
    if entry is None:
        raise ValueError("Condição inexistente.")
    profile = catalog.status(entry.profile_id) if entry.kind == "status" else catalog.debuff(
        entry.profile_id
    )
    if reason != profile.recovery and reason != "source_ended":
        raise ValueError("Remoção incompatível com a recuperação cadastrada.")
    if reason in ("turns", "event"):
        raise ValueError("Condição temporal expira na transição de turno.")
    return replace(
        state, entries=tuple(e for e in state.entries if e.id != instance_id),
        pa_loss_this_turn=max(state.pa_loss_this_turn, active_pa_penalty(state, catalog)),
    )


def finish_turn(
    state: ConditionsState, resources: CharacterState, catalog: StatusCatalog,
) -> ConditionUpdate:
    """Pulsa condições antigas e Sufocamento ativo, expira e inicia próximo turno."""
    _verify_character(state, resources)
    old = [(e, p) for e, p in _effective_statuses(state.entries, catalog)
           if e.applied_turn < state.turn or p.id == "suffocation"]
    resources, losses = _tick(state, resources, catalog, old)
    entries = tuple(e for e in state.entries if e.expires_after_turn is None
                    or e.expires_after_turn > state.turn)
    updated = ConditionsState(state.character_id, state.turn + 1, entries)
    updated = replace(updated, pa_loss_this_turn=active_pa_penalty(updated, catalog))
    events = ("exhaustion_required",) if exhaustion_required(resources) else ()
    return ConditionUpdate(updated, resources, losses, events)


def apply_hit_debuffs(
    state: ConditionsState, resources: CharacterState, catalog: StatusCatalog,
    hits: Sequence[SectorDamage], *, attack_id: str,
) -> ConditionUpdate:
    """Recebe hits de UMA fonte já resolvida; não aplica novamente o dano do golpe."""
    _verify_character(state, resources)
    if not attack_id.strip() or len({h.sector for h in hits}) != len(hits):
        raise ValueError("Fonte inválida ou setor duplicado.")
    losses = []
    events: list[str] = []
    for hit in hits:
        profile = select_debuff(hit, catalog)
        if profile is not None:
            result = apply_condition(
                state, resources, catalog, instance_id=f"{attack_id}:{hit.sector}",
                kind="debuff", profile_id=profile.id,
            )
            state, resources = result.conditions, result.resources
            losses.extend(result.losses)
            events.extend(result.events)
        if hit.zero_consequence is not None:
            events.append(f"{hit.zero_consequence}:{hit.sector}")
    return ConditionUpdate(state, resources, tuple(losses), tuple(dict.fromkeys(events)))


@dataclass(frozen=True, slots=True)
class StatusGrant:
    """Regra manual de uma fonte; condições específicas resolvidas pelo chamador."""

    status_id: str
    mode: Literal["automatic", "conditional"]

    def __post_init__(self) -> None:
        if not self.status_id.strip() or self.mode not in ("automatic", "conditional"):
            raise ValueError("Regra de aplicação de status inválida.")


@dataclass(frozen=True, slots=True)
class StatusSelection:
    status_ids: tuple[str, ...]
    next_conditional_index: int


def select_attack_statuses(
    grants: Sequence[StatusGrant], catalog: StatusCatalog, *,
    succeeded: bool, attack_force: Amount, threshold_damage: Amount,
    conditional_index: int = 0,
) -> StatusSelection:
    """Seleciona status próprios de UMA fonte, na ordem do catálogo.

    O resolvedor fornece sucesso e dano/FA da fase apropriada. O índice é
    mantido por fonte e alvo; só avança após aplicação condicional confirmada.
    Não aplica dano/status nem seleciona debuffs ou Golpe Crítico.
    """
    if type(succeeded) is not bool:
        raise ValueError("Sucesso deve ser booleano.")
    if type(conditional_index) is not int or conditional_index < 0:
        raise ValueError("Índice de alternância inválido.")
    fa, damage = as_amount(attack_force), as_amount(threshold_damage)
    for grant in grants:
        catalog.status(grant.status_id)
        if grant.status_id in ("critical_hit", "interrupted"):
            raise ValueError("Eventos de combate exigem resolução própria.")
    if not succeeded:
        return StatusSelection((), conditional_index)
    conditional = [i for i, grant in enumerate(grants) if grant.mode == "conditional"]
    chosen = None
    next_index = conditional_index
    if conditional and fa > 0 and damage * 2 >= fa:
        chosen = conditional[conditional_index % len(conditional)]
        next_index += 1
    return StatusSelection(tuple(
        grant.status_id for i, grant in enumerate(grants)
        if grant.mode == "automatic" or i == chosen
    ), next_index)
