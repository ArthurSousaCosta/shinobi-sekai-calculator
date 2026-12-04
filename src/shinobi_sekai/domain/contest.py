"""Confronto numérico após elemento e precisão; não aplica dano aos PVs."""

from dataclasses import dataclass
from fractions import Fraction
from typing import Literal

from shinobi_sekai.domain.defense import DefenseResult
from shinobi_sekai.domain.precision import AttackPrecisionResult, TargetKind
from shinobi_sekai.domain.rounding import Amount, as_amount


def _force(value: int) -> None:
    if type(value) is not int or value < 0:
        raise ValueError("Força deve ser inteira e não negativa.")


@dataclass(frozen=True, slots=True)
class ContestAttack:
    """FA já ajustada e parcela de dano, sem inferir geometria pela técnica."""

    fa: int
    kind: TargetKind
    damage_force: int | None
    damage_bonus: Fraction = Fraction(0)

    def __post_init__(self) -> None:
        _force(self.fa)
        if self.kind not in ("single", "expansive", "area", "ranged_counter", "genjutsu"):
            raise ValueError("Modalidade de ataque inválida.")
        if self.damage_force is not None:
            _force(self.damage_force)
            if self.kind == "genjutsu" or self.damage_force > self.fa:
                raise ValueError("Parcela de dano incompatível com a FA.")
        bonus = as_amount(self.damage_bonus)
        if self.damage_force is None and bonus:
            raise ValueError("Ataque sem parcela de dano não admite bônus de dano.")
        object.__setattr__(self, "damage_bonus", bonus)

    @classmethod
    def from_precision(cls, result: AttackPrecisionResult) -> "ContestAttack":
        return cls(result.fa, result.precision.request.kind, result.damage_force,
                   result.damage_bonus)

    @property
    def targets_character(self) -> bool:
        return self.kind != "ranged_counter"

    @property
    def single(self) -> bool:
        return self.kind in ("single", "ranged_counter")


@dataclass(frozen=True, slots=True)
class AttackResidual:
    attack: ContestAttack
    opposing_force: int
    fa: int
    damage_force: int | None

    @property
    def reaches_character(self) -> bool:
        """Candidato a atingir o personagem, não comprova dano ou alcance."""
        return self.attack.targets_character and self.fa > 0

    @property
    def character_damage_force(self) -> int | None:
        """Parcela residual para etapa de dano; None se não pode atingir o alvo."""
        return self.damage_force if self.reaches_character else None

    @property
    def damage_bonus(self) -> Fraction:
        # Preservar separado; não executar o bônus nem definir dano final aqui.
        return self.attack.damage_bonus if self.reaches_character else Fraction(0)


def _residual(attack: ContestAttack, opposition: int) -> AttackResidual:
    return AttackResidual(
        attack, opposition, max(0, attack.fa - opposition),
        None if attack.damage_force is None else max(0, attack.damage_force - opposition),
    )


@dataclass(frozen=True, slots=True)
class CollisionResult:
    left: AttackResidual
    right: AttackResidual
    collided: bool
    reason: str


def attacks_collide(
    left_kind: TargetKind,
    right_kind: TargetKind,
    *,
    distance_grids: int,
    encounters: bool,
) -> bool:
    """Consulta reutilizável antes do cálculo elemental, sem precisar de FA."""
    _force(distance_grids)
    if type(encounters) is not bool:
        raise ValueError("Confirme explicitamente a oportunidade de confronto.")
    kinds = ("single", "expansive", "area", "ranged_counter")
    if left_kind not in kinds or right_kind not in kinds:
        raise ValueError("Colisão exige modalidades físicas válidas, não Genjutsu.")
    if distance_grids == 0 and "ranged_counter" in (left_kind, right_kind):
        raise ValueError("Contra-ataque à distância exige pelo menos um grid.")
    return encounters and not (distance_grids > 0 and left_kind == right_kind == "single")


def compare_attacks(
    left: ContestAttack,
    right: ContestAttack,
    *,
    distance_grids: int,
    encounters: bool,
) -> CollisionResult:
    """Resolve uma dupla de ataques físicos, não uma fila de ações.

    encounters confirma oportunidade temporal e geométrica de confronto.
    Em curto alcance, ataques simultâneos precisam receber encounters=True.
    Para longo alcance, alvo único x alvo único exige contra-ataque explícito.
    """
    collided = attacks_collide(left.kind, right.kind, distance_grids=distance_grids,
                               encounters=encounters)
    if not encounters:
        reason = "Sem encontro temporal/geométrico confirmado."
    elif not collided:
        reason = "Alvo único à distância sem contra-ataque: ações independentes."
    else:
        # Acerto exclusivo pode ter regra especial de interceptação (Shuriken,
        # por exemplo). Não assumir que qualquer uma dessas técnicas reduz FA.
        if left.damage_force is None or right.damage_force is None:
            raise ValueError("Colisão de acerto exclusivo exige regra específica.")
        left_reduction = 0 if left.kind == "area" and right.single else right.fa
        right_reduction = 0 if right.kind == "area" and left.single else left.fa
        return CollisionResult(
            _residual(left, left_reduction), _residual(right, right_reduction), True,
            "Colisão assimétrica alvo único x área." if (
                (left.kind == "area" and right.single) or (right.kind == "area" and left.single)
            ) else "Colisão: redução recíproca pelas FAs originais ajustadas.",
        )
    return CollisionResult(_residual(left, 0), _residual(right, 0), False, reason)


def resolve_attack_collision(
    left: AttackPrecisionResult,
    right: AttackPrecisionResult,
    *,
    distance_grids: int,
    encounters: bool,
) -> CollisionResult:
    """Integra dois resultados de precisão e valida a proveniência elemental."""
    for attack in (left, right):
        recorded = attack.precision.request.distance_grids
        if recorded is not None and recorded != distance_grids:
            raise ValueError("Distância diverge do contexto de precisão.")
    result = compare_attacks(ContestAttack.from_precision(left),
                             ContestAttack.from_precision(right),
                             distance_grids=distance_grids, encounters=encounters)
    if left.elemental is not None or right.elemental is not None:
        if not result.collided:
            raise ValueError("Ações independentes não devem receber confronto elemental.")
        if (left.elemental is None or left.elemental != right.elemental
                or left.side == right.side):
            raise ValueError("Use o mesmo resultado elemental nos dois lados opostos.")
    return result


@dataclass(frozen=True, slots=True)
class DefenseContestResult:
    residual: AttackResidual
    fd: int
    defense_kind: Literal["dodge", "block", "none"]
    hit: bool
    prior_active: DefenseResult | None = None


def compare_attack_defense(
    attack: ContestAttack,
    fd: int = 0,
    *,
    defense_kind: Literal["dodge", "block", "none"] = "none",
) -> DefenseContestResult:
    """Compara FA física com FD ativa já validada; não subtrai DI."""
    _force(fd)
    if defense_kind not in ("dodge", "block", "none"):
        raise ValueError("Modalidade de defesa inválida para ataque físico.")
    if attack.kind in ("genjutsu", "ranged_counter"):
        raise ValueError("Esta ação não é ataque físico direcionado ao personagem.")
    if defense_kind == "none" and fd:
        raise ValueError("Sem defesa ativa, FD deve ser zero.")
    residual = _residual(attack, fd)
    return DefenseContestResult(residual, fd, defense_kind, attack.fa > fd)


def resolve_attack_defense(
    attack: AttackPrecisionResult,
    defense: DefenseResult | None = None,
    *,
    defense_counts: bool = True,
) -> DefenseContestResult:
    """Integra FA ajustada e FD ativa; preserva fonte usada para futura DI.

    defense_counts=False desconsidera uma FD inviável pelo contexto. Não use
    defesa inconsciente aqui. Se houver vantagem elemental, a defesa deve
    corresponder ao lado oposto no resultado elemental.
    """
    if type(defense_counts) is not bool:
        raise ValueError("Validade da defesa deve ser booleana.")
    if defense is not None and defense.kind not in ("dodge", "block"):
        raise ValueError("DI e defesa de Genjutsu não são FD ativa física.")
    counted = defense if defense_counts else None
    fd = counted.fd if counted is not None else 0
    if attack.elemental is not None:
        if counted is None:
            raise ValueError("Recalcule elemento sem defesa efetiva.")
        opposing = attack.elemental.right if attack.side == "left" else attack.elemental.left
        adjusted = (attack.elemental.right_force if attack.side == "left"
                    else attack.elemental.left_force)
        if opposing.kind != "defense" or opposing.force != counted.fd:
            raise ValueError("FD não corresponde ao confronto elemental.")
        fd = adjusted
    result = compare_attack_defense(
        ContestAttack.from_precision(attack), fd,
        defense_kind=counted.kind if counted else "none",
    )
    return DefenseContestResult(result.residual, result.fd, result.defense_kind,
                                result.hit, counted)


@dataclass(frozen=True, slots=True)
class BlockResistanceResult:
    """Verificação de quebra, sem alterar a força residual nem o equipamento."""

    contest: DefenseContestResult
    resistance: Fraction
    destroyed: bool


def evaluate_block_resistance(
    contest: DefenseContestResult, resistance: Amount,
) -> BlockResistanceResult:
    """Compara FA residual com a resistência efetiva do bloqueador selecionado.

    O chamador fornece a resistência da única arma/escudo efetivamente usado.
    Não subtrai resistência do dano, não aplica DI e não altera o inventário.
    Ataques com regras de acerto/dano distintas exigem resolução específica.
    """
    if contest.defense_kind != "block":
        raise ValueError("Resistência de bloqueio exige FD de bloqueio válida.")
    attack = contest.residual.attack
    if attack.damage_force != attack.fa:
        raise ValueError("Ataque com regra de acerto/dano distinta exige resolução específica.")
    threshold = as_amount(resistance)
    return BlockResistanceResult(contest, threshold, contest.residual.fa > threshold)


@dataclass(frozen=True, slots=True)
class GenjutsuContestResult:
    fa: int
    fd: int
    already_active: bool
    effective: bool


def compare_genjutsu(fa: int, fd: int, *, already_active: bool = False) -> GenjutsuContestResult:
    """Comparação própria; pressupõe sentidos e demais requisitos validados."""
    _force(fa)
    _force(fd)
    if type(already_active) is not bool:
        raise ValueError("Estado prévio do Genjutsu deve ser booleano.")
    return GenjutsuContestResult(fa, fd, already_active, fa > fd)


def resolve_genjutsu_contest(
    attack: AttackPrecisionResult, defense: DefenseResult, *, already_active: bool = False,
) -> GenjutsuContestResult:
    if attack.precision.request.kind != "genjutsu" or defense.kind != "genjutsu":
        raise ValueError("Genjutsu exige FA e defesa de Genjutsu.")
    return compare_genjutsu(attack.fa, defense.fd, already_active=already_active)
