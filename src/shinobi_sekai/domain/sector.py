"""PVs setoriais e operações isoladas, sem assumir a ordem do combate completo."""

from collections.abc import Mapping
from dataclasses import dataclass, replace
from fractions import Fraction
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from shinobi_sekai.domain.character import Character, CharacterState
from shinobi_sekai.domain.equipment import (
    SLOT_BY_SECTOR,
    ArmorDamageResult,
    EquipmentState,
    Sector,
    resolve_armor_damage,
)
from shinobi_sekai.domain.rounding import Amount, as_amount, round_half_up

SECTOR_IDS: tuple[Sector, ...] = (
    "head", "torso", "left_arm", "right_arm", "left_leg", "right_leg",
)
ZeroConsequence = Literal["unconscious", "exhaustion", "unusable_limb"]


class SectorProfile(BaseModel):
    """Parâmetros do catálogo; não contém PV de uma ficha específica."""

    model_config = ConfigDict(frozen=True, strict=True, extra="forbid", allow_inf_nan=False)

    id: Sector
    name: str
    hp_ratio: Annotated[float, Field(gt=0, le=1)]
    fa_multiplier: Annotated[float, Field(ge=0, le=1)]
    damage_multiplier: Annotated[float, Field(ge=0)]

    @field_validator("name")
    @classmethod
    def not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Nome do setor vazio.")
        return value

    def maximum_hp(self, character: Character) -> int:
        return round_half_up(character.max_hp * as_amount(self.hp_ratio))

    def adjust_attack_force(self, fa: Amount) -> int:
        """Precisão de alvo único, antes de FA x FD; não usar em área."""
        return round_half_up(as_amount(fa) * as_amount(self.fa_multiplier))

    def adjust_damage(self, damage: Amount) -> int:
        """Modificador setorial, inclusive em área, antes de DI."""
        return round_half_up(as_amount(damage) * as_amount(self.damage_multiplier))


def validate_sector_profiles(profiles: tuple[SectorProfile, ...]) -> None:
    if len(profiles) != len(SECTOR_IDS) or {p.id for p in profiles} != set(SECTOR_IDS):
        raise ValueError("Catálogo deve conter exatamente os seis setores distintos.")


@dataclass(frozen=True, slots=True)
class SectorState:
    profile: SectorProfile
    max_hp: Fraction
    current_hp: Fraction

    def __post_init__(self) -> None:
        maximum = Fraction(round_half_up(self.max_hp))
        current = Fraction(round_half_up(self.current_hp))
        if maximum <= 0 or current > maximum:
            raise ValueError("PV setorial deve estar entre zero e o máximo positivo.")
        object.__setattr__(self, "max_hp", maximum)
        object.__setattr__(self, "current_hp", current)

    @property
    def depleted(self) -> bool:
        return self.current_hp == 0


@dataclass(frozen=True, slots=True)
class BodyState:
    """Snapshot de seis setores; PV geral continua em CharacterState."""

    character: Character
    sectors: tuple[SectorState, ...]

    def __post_init__(self) -> None:
        if not isinstance(self.sectors, tuple):
            raise ValueError("Setores devem ser uma tupla imutável.")
        validate_sector_profiles(tuple(s.profile for s in self.sectors))
        if any(s.max_hp != s.profile.maximum_hp(self.character) for s in self.sectors):
            raise ValueError("PV máximo setorial incompatível com a ficha.")

    @classmethod
    def from_character(
        cls,
        character: Character,
        profiles: tuple[SectorProfile, ...],
        *,
        current_hp: Mapping[Sector, Amount] | None = None,
    ) -> "BodyState":
        validate_sector_profiles(profiles)
        overrides = {} if current_hp is None else current_hp
        if set(overrides) - set(SECTOR_IDS):
            raise ValueError("Setor desconhecido.")
        by_id = {p.id: p for p in profiles}
        states = []
        for sector in SECTOR_IDS:
            profile = by_id[sector]
            maximum = profile.maximum_hp(character)
            states.append(SectorState(profile, maximum, overrides.get(sector, maximum)))
        return cls(character, tuple(states))

    def get(self, sector: Sector) -> SectorState:
        for state in self.sectors:
            if state.profile.id == sector:
                return state
        raise ValueError(f"Setor desconhecido: {sector}")


@dataclass(frozen=True, slots=True)
class SectorDamage:
    sector: Sector
    requested_damage: Fraction
    hp_lost: Fraction
    previous_hp: Fraction
    remaining_hp: Fraction
    max_hp: Fraction
    zero_consequence: ZeroConsequence | None

    @property
    def loss_ratio(self) -> Fraction:
        """Parcela perdida neste ataque / máximo setorial; não perda acumulada."""
        return self.hp_lost / self.max_hp


@dataclass(frozen=True, slots=True)
class BodyDamageResult:
    state: BodyState
    hits: tuple[SectorDamage, ...]

    @property
    def total_sector_hp_lost(self) -> Fraction:
        return sum((hit.hp_lost for hit in self.hits), Fraction(0))


def split_area_damage(damage: Amount) -> dict[Sector, Fraction]:
    """Parcelas exatas intermediárias; não arredondar antes do fator setorial."""
    share = as_amount(damage) / len(SECTOR_IDS)
    return dict.fromkeys(SECTOR_IDS, share)


def prepare_area_damage(body: BodyState, damage: Amount) -> dict[Sector, int]:
    """Distribui o dano e aplica cada fator local, antes da DI.

    A divisão é uma etapa intermediária exata. Arredonda cada resultado
    setorial após o fator de dano; não redistribui diferenças de arredondamento.
    """
    shares = split_area_damage(damage)
    return {
        sector: body.get(sector).profile.adjust_damage(share)
        for sector, share in shares.items()
    }


def apply_sector_damage(
    body: BodyState, damage_by_sector: Mapping[Sector, Amount],
) -> BodyDamageResult:
    """Aplica dano final em PV setorial de UMA fonte, sem executar status/DI.

    O excesso sobre PV restante não é registrado como perda setorial.
    O dano final é arredondado antes da saturação no PV restante.
    Use resolve_sector_impact para atualizar também o PV geral e a armadura.
    """
    if set(damage_by_sector) - set(SECTOR_IDS):
        raise ValueError("Setor desconhecido.")
    requested = {
        sector: Fraction(round_half_up(value)) for sector, value in damage_by_sector.items()
    }
    hits = []
    updated = []
    for state in body.sectors:
        sector = state.profile.id
        if sector not in requested:
            updated.append(state)
            continue
        damage = requested[sector]
        lost = min(damage, state.current_hp)
        remaining = state.current_hp - lost
        consequence: ZeroConsequence | None = None
        if state.current_hp > 0 and remaining == 0:
            if sector == "head":
                consequence = "unconscious"
            elif sector == "torso":
                consequence = "exhaustion"
            else:
                consequence = "unusable_limb"
        hits.append(SectorDamage(
            sector, damage, lost, state.current_hp, remaining, state.max_hp, consequence,
        ))
        updated.append(replace(state, current_hp=remaining))
    return BodyDamageResult(BodyState(body.character, tuple(updated)), tuple(hits))


@dataclass(frozen=True, slots=True)
class SectorImpactResult:
    body: BodyDamageResult
    armor: ArmorDamageResult
    character_state: CharacterState
    general_hp_lost: int


def resolve_sector_impact(
    body: BodyState,
    equipment: EquipmentState,
    *,
    character_state: CharacterState,
    damage_after_di_by_sector: Mapping[Sector, Amount],
    armor_damage_after_di_by_sector: Mapping[Sector, Amount] | None = None,
    effective_resistance: Mapping[int, float] | None = None,
) -> SectorImpactResult:
    """Resolve uma fonte com dano por setor já ajustado e após DI.

    Usa o dano final arredondado, antes da saturação por PV setorial, para
    comparar a resistência. Só a perda setorial efetiva reduz o PV geral.
    Para crítico, forneça também dano de armadura pós-DI sem o adicional crítico.
    Não calcula FA/FD, DI, críticos, status ou legalidade dos alvos.
    """
    if body.character.id != equipment.character_id or body.character != character_state.character:
        raise ValueError("Corpo, ficha e equipamentos pertencem a estados distintos.")
    damage = {
        sector: round_half_up(value) for sector, value in damage_after_di_by_sector.items()
    }
    armor_damage = damage if armor_damage_after_di_by_sector is None else {
        sector: round_half_up(value) for sector, value in armor_damage_after_di_by_sector.items()
    }
    if set(armor_damage) != set(damage) or any(
        value > damage[sector] for sector, value in armor_damage.items()
    ):
        raise ValueError(
            "Dano de armadura deve corresponder aos setores e não superar o dano em PV."
        )
    body_result = apply_sector_damage(body, damage)
    armor_result = resolve_armor_damage(
        equipment, armor_damage, effective_resistance=effective_resistance,
    )
    lost = min(character_state.current_hp, int(body_result.total_sector_hp_lost))
    return SectorImpactResult(
        body=body_result,
        armor=armor_result,
        character_state=character_state.with_resources(
            current_hp=character_state.current_hp - lost,
        ),
        general_hp_lost=lost,
    )


def validate_slot_mapping(mapping: Mapping[Sector, str]) -> None:
    """Mantém o mapa persistido consistente com o contrato fixo do esquema v1."""
    if dict(mapping) != dict(SLOT_BY_SECTOR):
        raise ValueError("Mapeamento de slots incompleto ou incompatível com os seis setores.")
