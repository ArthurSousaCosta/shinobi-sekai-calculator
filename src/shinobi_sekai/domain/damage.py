"""Distribuição e fatores de dano setorial, depois do crítico e antes da DI."""

from dataclasses import dataclass
from fractions import Fraction

from shinobi_sekai.domain.contest import ContestAttack
from shinobi_sekai.domain.critical import CriticalResult
from shinobi_sekai.domain.equipment import Sector
from shinobi_sekai.domain.precision import AttackPrecisionResult
from shinobi_sekai.domain.rounding import as_amount
from shinobi_sekai.domain.sector import (
    SECTOR_IDS,
    SectorProfile,
    split_area_damage,
    validate_sector_profiles,
)


@dataclass(frozen=True, slots=True)
class SectorDamagePortion:
    sector: Sector
    hp_share: Fraction
    equipment_share: Fraction
    multiplier: Fraction
    hp_damage: int
    equipment_damage: int

    @property
    def exact_hp_damage(self) -> Fraction:
        return self.hp_share * self.multiplier

    @property
    def exact_equipment_damage(self) -> Fraction:
        return self.equipment_share * self.multiplier


@dataclass(frozen=True, slots=True)
class SectorDamagePlan:
    critical: CriticalResult
    portions: tuple[SectorDamagePortion, ...]

    @property
    def hp_damage_by_sector(self) -> dict[Sector, int]:
        """Mapa novo para DI; não é perda efetiva de PV."""
        return {p.sector: p.hp_damage for p in self.portions}

    @property
    def equipment_damage_by_sector(self) -> dict[Sector, int]:
        """Dano pré-DI sem adicional crítico; não é quebra de equipamento."""
        return {p.sector: p.equipment_damage for p in self.portions}

    @property
    def total_hp_damage(self) -> int:
        return sum(p.hp_damage for p in self.portions)

    @property
    def total_equipment_damage(self) -> int:
        return sum(p.equipment_damage for p in self.portions)


def prepare_sector_damage(
    critical: CriticalResult,
    profiles: tuple[SectorProfile, ...],
    *,
    sector: Sector | None = None,
) -> SectorDamagePlan:
    """Planeja dano de UMA fonte contra UM personagem, sem alterar snapshots.

    Área: divide as duas parcelas por seis antes dos fatores; não divide a
    FA nem arredonda a parcela antes do fator. Alvo único/expansivo: torso
    por padrão. Não atingir personagem produz mapa vazio. Acerto exclusivo
    sem dano resolvido exige regra própria, não deve virar dano zero tácito.
    """
    validate_sector_profiles(profiles)
    residual = critical.residual
    kind = residual.attack.kind
    if kind == "genjutsu":
        raise ValueError("Genjutsu não usa dano setorial comum.")
    if kind not in ("single", "expansive", "area", "ranged_counter"):
        raise ValueError("Modalidade de dano desconhecida.")
    if sector is not None and sector not in SECTOR_IDS:
        raise ValueError("Setor desconhecido.")
    if kind in ("area", "ranged_counter") and sector is not None:
        raise ValueError("Modalidade não admite alvo setorial único.")
    if kind == "area" and (critical.is_critical or critical.critical_extra != 0):
        raise ValueError("Ataque em área não admite Golpe Crítico.")
    hp = critical.hp_damage_before_sector
    equipment = critical.equipment_damage_before_sector
    if not residual.reaches_character:
        if hp != 0 or equipment != 0 or critical.is_critical:
            raise ValueError("Dano incompatível com ataque sem acerto no personagem.")
        return SectorDamagePlan(critical, ())
    if hp is None or equipment is None:
        raise ValueError("Dano especial ainda não resolvido; não aplicar dano setorial comum.")
    hp, equipment = as_amount(hp), as_amount(equipment)
    if equipment > hp:
        raise ValueError("Dano para resistência não pode exceder dano para PVs.")
    if kind == "area":
        hp_shares = split_area_damage(hp)
        equipment_shares = split_area_damage(equipment)
    else:
        target = sector if sector is not None else "torso"
        hp_shares = {target: hp}
        equipment_shares = {target: equipment}
    by_id = {profile.id: profile for profile in profiles}
    portions = tuple(
        SectorDamagePortion(
            target, share, equipment_shares[target],
            as_amount(by_id[target].damage_multiplier),
            by_id[target].adjust_damage(share),
            by_id[target].adjust_damage(equipment_shares[target]),
        )
        for target, share in hp_shares.items()
    )
    return SectorDamagePlan(critical, portions)


def resolve_sector_damage(
    critical: CriticalResult,
    precision: AttackPrecisionResult,
    profiles: tuple[SectorProfile, ...],
) -> SectorDamagePlan:
    """Integra a precisão original, evitando uma nova escolha de setor.

    O chamador fornece a precisão da mesma fonte; igualdade dos dados do
    confronto é validada, mas ainda não há identificadores únicos de ação.
    """
    if critical.residual.attack != ContestAttack.from_precision(precision):
        raise ValueError("Golpe Crítico e precisão pertencem a confrontos incompatíveis.")
    return prepare_sector_damage(critical, profiles, sector=precision.precision.sector)
