"""Precisão setorial após vantagem elemental e antes do confronto."""

from dataclasses import dataclass
from fractions import Fraction
from typing import Literal

from shinobi_sekai.domain.attack import AttackResult
from shinobi_sekai.domain.elemental import ElementalResult
from shinobi_sekai.domain.equipment import Sector
from shinobi_sekai.domain.rounding import as_amount, round_half_up
from shinobi_sekai.domain.sector import SECTOR_IDS, SectorProfile, validate_sector_profiles

TargetKind = Literal["single", "expansive", "area", "ranged_counter", "genjutsu"]
Side = Literal["left", "right"]


@dataclass(frozen=True, slots=True)
class PrecisionRequest:
    """Alvo e modalidade reais, confirmados pelo chamador.

    ranged_counter representa exclusivamente contra-ataque de alvo único à
    distância, cujo alvo é o ataque opositor, não o personagem.
    """

    kind: TargetKind
    sector: Sector | None = None
    distance_grids: int | None = None

    def __post_init__(self) -> None:
        if self.kind not in ("single", "expansive", "area", "ranged_counter", "genjutsu"):
            raise ValueError("Modalidade de precisão desconhecida.")
        if self.distance_grids is not None and (
            type(self.distance_grids) is not int or self.distance_grids < 0
        ):
            raise ValueError("Distância em grids inválida.")
        if self.sector is not None and self.sector not in SECTOR_IDS:
            raise ValueError("Setor desconhecido.")
        if self.kind not in ("single", "expansive") and self.sector is not None:
            raise ValueError("Esta modalidade não admite alvo setorial único.")
        if self.kind == "ranged_counter" and (
            self.distance_grids is None or self.distance_grids == 0
        ):
            raise ValueError("Contra-ataque à distância exige pelo menos um grid.")


@dataclass(frozen=True, slots=True)
class PrecisionResult:
    request: PrecisionRequest
    original_fa: int
    sector: Sector | None
    multiplier: Fraction
    exact_fa: Fraction
    fa: int
    reason: str

    @property
    def targets_character(self) -> bool:
        return self.request.kind != "ranged_counter"


def apply_sector_precision(
    fa: int,
    profiles: tuple[SectorProfile, ...],
    request: PrecisionRequest,
) -> PrecisionResult:
    """Ajusta apenas FA inteira já gerada (e elemental, quando aplicável)."""
    if type(fa) is not int or fa < 0:
        raise ValueError("Informe FA inteira e não negativa.")
    validate_sector_profiles(profiles)
    sector = None
    multiplier = Fraction(1)
    adjusted = fa
    if request.kind in ("single", "expansive"):
        sector = request.sector if request.sector is not None else "torso"
        profile = next(p for p in profiles if p.id == sector)
        multiplier = as_amount(profile.fa_multiplier)
        adjusted = profile.adjust_attack_force(fa)
        reason = f"Precisão: {profile.name}"
        if request.sector is None:
            reason += " (alvo padrão)"
    else:
        reason = {
            "area": "Ataque em área: sem redutor de precisão.",
            "ranged_counter": "Alvo é o ataque opositor: sem redutor de precisão.",
            "genjutsu": "Genjutsu: usa suas regras próprias, sem precisão setorial.",
        }[request.kind]
    exact_fa = fa * multiplier
    return PrecisionResult(
        request, fa, sector, multiplier, exact_fa, adjusted, reason,
    )


@dataclass(frozen=True, slots=True)
class AttackPrecisionResult:
    attack: AttackResult
    precision: PrecisionResult
    elemental: ElementalResult | None
    side: Side | None
    elemental_bonus: Fraction
    damage_force: int | None
    damage_bonus: Fraction

    @property
    def fa(self) -> int:
        return self.precision.fa


def resolve_attack_precision(
    attack: AttackResult,
    profiles: tuple[SectorProfile, ...],
    request: PrecisionRequest,
    *,
    elemental: ElementalResult | None = None,
    side: Side | None = None,
) -> AttackPrecisionResult:
    """Integra FA do commit 010 e resultado elemental opcional do 012.

    O chamador informa a mesma ação e o lado correto do confronto. Não decide
    colisão, aplica dano, modifica FD, nem certifica a legalidade do alvo.
    """
    if (attack.force_kind == "genjutsu") != (request.kind == "genjutsu"):
        raise ValueError("Genjutsu exige sua própria modalidade de precisão.")
    if attack.area_tag and request.kind != "area":
        raise ValueError("Técnica com tag Área exige modalidade em área.")
    if (elemental is None) != (side is None) or side not in (None, "left", "right"):
        raise ValueError("Resultado elemental exige indicação explícita do lado.")
    fa = attack.fa
    bonus = Fraction(0)
    if elemental is not None:
        if request.kind == "genjutsu":
            raise ValueError("Genjutsu não participa do confronto elemental físico.")
        original = elemental.left if side == "left" else elemental.right
        if (original.kind != "attack" or original.force != attack.fa
                or original.element_id != attack.element_id):
            raise ValueError("Força elemental não corresponde à FA/natureza da ação.")
        fa = elemental.left_force if side == "left" else elemental.right_force
        bonus = elemental.left_bonus if side == "left" else elemental.right_bonus
    precision = apply_sector_precision(fa, profiles, request)
    # Mesmas fases de arredondamento para a parcela de FA apta a causar dano.
    # Não converter bônus de acerto em dano, nem multiplicar o bônus de dano.
    damage_force = None if attack.damage_force is None else round_half_up(
        round_half_up(attack.damage_force + bonus) * precision.multiplier
    )
    return AttackPrecisionResult(
        attack, precision, elemental, side, bonus, damage_force, attack.damage_bonus,
    )
