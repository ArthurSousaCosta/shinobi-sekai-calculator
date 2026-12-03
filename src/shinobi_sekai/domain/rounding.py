"""Aritmética exata e arredondamento oficial de valores não negativos."""

import math
from fractions import Fraction

Amount = int | float | Fraction


def as_amount(value: Amount) -> Fraction:
    """Converte um valor não negativo sem perda adicional de precisão."""
    if isinstance(value, bool) or not isinstance(value, (int, float, Fraction)):
        raise ValueError("Valor deve ser numérico, finito e não negativo.")
    if isinstance(value, float) and not math.isfinite(value):
        raise ValueError("Valor deve ser finito.")
    result = Fraction(str(value)) if isinstance(value, float) else Fraction(value)
    if result < 0:
        raise ValueError("Valor não pode ser negativo.")
    return result


def round_half_up(value: Amount) -> int:
    """Arredonda ao inteiro mais próximo; empates em 0,5 sobem."""
    return math.floor(as_amount(value) + Fraction(1, 2))
