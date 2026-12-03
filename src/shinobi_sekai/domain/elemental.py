"""Interação elemental entre duas forças já geradas, sem resolver o confronto."""

from dataclasses import dataclass
from fractions import Fraction
from typing import Literal

from shinobi_sekai.domain.jutsu import Jutsu
from shinobi_sekai.domain.rounding import Amount, as_amount, round_half_up

ForceSide = Literal["attack", "defense"]
BASE_ELEMENTS = frozenset({"katon", "fuuton", "raiton", "doton", "suiton"})
OFFICIAL_PAIRS = frozenset({
    ("katon", "fuuton"), ("fuuton", "raiton"), ("raiton", "doton"),
    ("doton", "suiton"), ("suiton", "katon"),
})


@dataclass(frozen=True, slots=True)
class ElementalRule:
    stronger_element_id: str
    weaker_element_id: str
    pa_multiplier: int
    source_url: str

    def __post_init__(self) -> None:
        if (self.stronger_element_id, self.weaker_element_id) not in OFFICIAL_PAIRS:
            raise ValueError("Relação elemental fora do ciclo oficial do MVP.")
        if type(self.pa_multiplier) is not int or self.pa_multiplier <= 0:
            raise ValueError("Multiplicador elemental deve ser inteiro positivo.")
        if not isinstance(self.source_url, str) or not self.source_url.strip():
            raise ValueError("Fonte da regra elemental obrigatória.")


@dataclass(frozen=True, slots=True)
class ElementalCatalog:
    rules: tuple[ElementalRule, ...]

    def __post_init__(self) -> None:
        rules = tuple(self.rules)
        pairs = {(r.stronger_element_id, r.weaker_element_id) for r in rules}
        if len(rules) != len(OFFICIAL_PAIRS) or pairs != OFFICIAL_PAIRS:
            raise ValueError("Catálogo elemental incompleto ou duplicado; aplique a carga SQL.")
        object.__setattr__(self, "rules", rules)

    def find(self, stronger: str, weaker: str) -> ElementalRule | None:
        return next((r for r in self.rules if (
            r.stronger_element_id == stronger and r.weaker_element_id == weaker
        )), None)


@dataclass(frozen=True, slots=True)
class ElementalForce:
    """Força gerada (FA/FD), natureza da própria técnica e PA original.

    None significa explicitamente não elemental, não elemento desconhecido.
    Imbuição da arma não altera a natureza. Use o custo nominal, sem
    acréscimos ou reduções circunstanciais de PA.
    """

    kind: ForceSide
    force: int
    element_id: str | None
    pa_cost: Amount

    def __post_init__(self) -> None:
        if self.kind not in ("attack", "defense"):
            raise ValueError("Tipo de força inválido.")
        if type(self.force) is not int or self.force < 0:
            raise ValueError("Informe a FA/FD gerada, inteira e não negativa.")
        if self.element_id is not None and self.element_id not in BASE_ELEMENTS:
            raise ValueError("Elemento desconhecido ou ainda não suportado.")
        object.__setattr__(self, "pa_cost", as_amount(self.pa_cost))


    @classmethod
    def from_jutsu(
        cls, kind: ForceSide, force: int, jutsu: Jutsu, *,
        non_elemental_confirmed: bool = False,
    ) -> "ElementalForce":
        """Usa somente a natureza e o custo original do catálogo da técnica.

        Como element_id NULL também pode significar natureza desconhecida no
        catálogo, o chamador deve confirmar explicitamente o caso não elemental.
        """
        if jutsu.rules_status == "source_conflict":
            raise ValueError("Técnica com divergência de fonte.")
        if jutsu.element_id is None and non_elemental_confirmed is not True:
            raise ValueError("Confirme a natureza não elemental da técnica.")
        if jutsu.element_id is not None and non_elemental_confirmed:
            raise ValueError("Técnica elemental não pode ser declarada não elemental.")
        return cls(kind, force, jutsu.element_id, jutsu.pa_cost)


@dataclass(frozen=True, slots=True)
class ElementalResult:
    left: ElementalForce
    right: ElementalForce
    left_bonus: Fraction
    right_bonus: Fraction
    left_force: int
    right_force: int
    advantage: Literal["left", "right"] | None
    rule: ElementalRule | None
    reason: str


def resolve_elemental_interaction(
    left: ElementalForce,
    right: ElementalForce,
    catalog: ElementalCatalog,
    *,
    confronts: bool,
) -> ElementalResult:
    """Aplica somente a vantagem elemental, antes da precisão setorial.

    O chamador confirma que as técnicas se confrontam. Não decide geometria,
    simultaneidade, legalidade, dano, gastos ou resultados do confronto.
    """
    if type(confronts) is not bool:
        raise ValueError("Informe explicitamente se as técnicas se confrontam.")
    if left.kind == right.kind == "defense":
        raise ValueError("Não há confronto elemental FD × FD.")
    advantage = None
    rule = None
    left_bonus = right_bonus = Fraction(0)
    if not confronts:
        reason = "Técnicas sem confronto efetivo."
    elif left.element_id is None or right.element_id is None:
        reason = "Uma ou ambas as ações não são elementais."
    elif left.element_id == right.element_id:
        reason = "Mesmo elemento."
    elif (rule := catalog.find(left.element_id, right.element_id)) is not None:
        advantage = "left"
        left_bonus = as_amount(left.pa_cost) * rule.pa_multiplier
        reason = "Vantagem elemental da força à esquerda."
    elif (rule := catalog.find(right.element_id, left.element_id)) is not None:
        advantage = "right"
        right_bonus = as_amount(right.pa_cost) * rule.pa_multiplier
        reason = "Vantagem elemental da força à direita."
    else:
        reason = "Elementos sem vantagem direta."
    return ElementalResult(
        left, right, left_bonus, right_bonus,
        round_half_up(left.force + left_bonus), round_half_up(right.force + right_bonus),
        advantage, rule, reason,
    )
