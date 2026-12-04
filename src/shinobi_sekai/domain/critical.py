"""Golpe Crítico de uma única fonte, antes do fator setorial e da DI."""

from dataclasses import dataclass
from fractions import Fraction

from shinobi_sekai.domain.contest import AttackResidual
from shinobi_sekai.domain.rounding import Amount, as_amount

CRITICAL_THRESHOLD = Fraction(7, 10)


@dataclass(frozen=True, slots=True)
class CriticalResult:
    residual: AttackResidual
    threshold: Fraction
    base_damage: Fraction | None
    critical_extra: Fraction
    is_critical: bool
    reason: str

    @property
    def hp_damage_before_sector(self) -> Fraction | None:
        if self.base_damage is None:
            return None
        return self.base_damage + self.critical_extra

    @property
    def equipment_damage_before_sector(self) -> Fraction | None:
        """Não inclui o adicional crítico; ainda falta fator setorial e DI."""
        return self.base_damage

    @property
    def critical_basis(self) -> Fraction | None:
        """Somente a parcela residual da FA apta a causar dano, sem bônus de dano."""
        if not self.residual.reaches_character:
            return Fraction(0)
        if self.residual.damage_force is None:
            return None
        return Fraction(self.residual.damage_force)

    @property
    def damage_ratio(self) -> Fraction | None:
        if self.critical_basis is None or self.residual.attack.fa == 0:
            return None
        return self.critical_basis / self.residual.attack.fa


def resolve_critical_hit(
    residual: AttackResidual,
    *,
    critical_allowed: bool = True,
    resolved_damage: Amount | None = None,
) -> CriticalResult:
    """Avalia o crítico sobre uma única fonte física que alcança o personagem.

    FA inicial = FA após elemento/precisão, antes de qualquer oposição.
    Bônus exclusivo de dano é somado uma vez ao dano comum, sem participar
    do limiar ou do adicional crítico. Para regras especiais (dano distinto
    da FA, Hirazuki etc.), o chamador fornece o total pré-setorial resolvido,
    incluindo eventuais bônus. Esse total nunca substitui a base do crítico.
    critical_allowed=False representa uma exclusão específica (ex. Shuriken).
    Nenhum status persistente, dano em PV, DI ou quebra é aplicado aqui.
    """
    if type(critical_allowed) is not bool:
        raise ValueError("Permissão de crítico deve ser booleana.")
    attack = residual.attack
    if attack.kind == "genjutsu":
        raise ValueError("Genjutsu não participa do cálculo de Golpe Crítico físico.")
    if (type(residual.fa) is not int or not 0 <= residual.fa <= attack.fa
            or type(residual.opposing_force) is not int or residual.opposing_force < 0):
        raise ValueError("Força residual inválida.")
    if residual.fa != max(0, attack.fa - residual.opposing_force):
        raise ValueError("Força residual incompatível com a oposição.")
    expected_damage = (None if attack.damage_force is None else
                       max(0, attack.damage_force - residual.opposing_force))
    if residual.damage_force != expected_damage:
        raise ValueError("Parcela residual de dano incompatível com o confronto.")
    threshold = attack.fa * CRITICAL_THRESHOLD
    explicit = None if resolved_damage is None else as_amount(resolved_damage)

    basis = Fraction(residual.damage_force or 0)

    def result(base: Fraction | None, critical: bool, reason: str) -> CriticalResult:
        return CriticalResult(residual, threshold, base,
                              basis if critical else Fraction(0), critical, reason)

    if not residual.reaches_character:
        if explicit is not None and explicit != 0:
            raise ValueError("Ataque sem acerto no personagem não pode causar dano comum.")
        return result(Fraction(0), False, "Sem acerto no personagem.")
    if explicit is not None:
        if attack.damage_force is None and explicit > 0 and critical_allowed:
            raise ValueError("Dano especial de acerto exclusivo exige regra própria de crítico.")
        base = explicit
    elif residual.damage_force is None:
        return result(None, False, "Acerto exclusivo: sem dano comum resolvido.")
    elif attack.damage_force != attack.fa:
        raise ValueError("Dano distinto da FA exige dano pré-setorial resolvido.")
    else:
        base = basis + residual.damage_bonus
    if attack.kind == "area":
        return result(base, False, "Ataque em área não causa Golpe Crítico.")
    if not critical_allowed:
        return result(base, False, "Regra específica exclui Golpe Crítico.")
    if base < basis:
        raise ValueError(
            "Dano especial inferior à parcela residual exige regra própria de crítico."
        )
    if basis == 0 or attack.fa == 0:
        return result(base, False, "Sem parcela residual de FA apta a causar dano.")
    if basis >= threshold:
        return result(base, True, "Dano residual alcança 70% da FA inicial após precisão.")
    return result(base, False, "Dano residual inferior a 70% da FA inicial após precisão.")
