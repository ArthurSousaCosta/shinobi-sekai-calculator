"""Efeitos declarativos isolados; nenhuma execução de código armazenado no SQL."""

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from fractions import Fraction
from typing import Literal, Self, get_args

from pydantic import BaseModel, ConfigDict, field_validator, model_validator

Number = int | float | Fraction
Fact = Number | str | bool
Source = tuple[Literal["jutsu", "item", "trait"], str]
Component = Literal[
    "attribute", "weapon_base_ba", "attack_bonus", "hit_bonus", "total_fa",
    "damage_bonus", "dodge_bonus", "genjutsu_distance_penalty", "simultaneity_po",
    "execution_po", "travel_po", "cp_cost", "sp_cost", "pa_cost", "pa_per_damage_source",
    "effective_resistance", "validation", "manual",
]
Operation = Literal["add", "multiply", "set", "power", "add_scaled", "multiply_by_fact",
                    "require", "pending"]


class EffectError(ValueError):
    """Contexto insuficiente ou configuração de efeitos inválida."""


def exact(value: Number) -> Fraction:
    if isinstance(value, bool) or not isinstance(value, (int, float, Fraction)):
        raise EffectError("Esperado valor numérico, não booleano.")
    if isinstance(value, float) and not math.isfinite(value):
        raise EffectError("Valor numérico não finito.")
    return Fraction(str(value)) if isinstance(value, float) else Fraction(value)


class Condition(BaseModel):
    model_config = ConfigDict(frozen=True, strict=True, extra="forbid")

    fact_key: str
    operator: Literal["eq", "ne", "lt", "le", "gt", "ge"]
    expected: int | float | str | bool

    @model_validator(mode="after")
    def validate_condition(self) -> Self:
        if not self.fact_key.strip():
            raise ValueError("Fato vazio.")
        if type(self.expected) is float:
            exact(self.expected)
        if self.operator not in ("eq", "ne") and type(self.expected) not in (int, float):
            raise ValueError("Comparação ordenada exige número.")
        return self

    def matches(self, facts: Mapping[str, Fact]) -> bool:
        if self.fact_key not in facts:
            raise EffectError(f"Fato ausente: {self.fact_key}")
        actual = facts[self.fact_key]
        expected = self.expected
        if type(expected) in (int, float):
            actual, expected = exact(actual), exact(expected)
        elif type(actual) is not type(expected):
            raise EffectError(f"Tipo incompatível para {self.fact_key}.")
        if self.operator == "eq":
            return actual == expected
        if self.operator == "ne":
            return actual != expected
        if self.operator == "lt":
            return actual < expected
        if self.operator == "le":
            return actual <= expected
        if self.operator == "gt":
            return actual > expected
        return actual >= expected


class Effect(BaseModel):
    model_config = ConfigDict(frozen=True, strict=True, extra="forbid")

    id: str
    jutsu_id: str | None = None
    item_id: str | None = None
    trait_id: str | None = None
    scope: Literal["action", "active"]
    component: Component
    operation: Operation
    value: str | None = None  # decimal ou fração racional, não expressão executável
    parameter: str | None = None
    priority: int = 100
    note: str
    conditions: tuple[Condition, ...] = ()

    @field_validator("id", "note", "jutsu_id", "item_id", "trait_id", "parameter")
    @classmethod
    def nonempty(cls, value: str | None) -> str | None:
        if value is not None and not value.strip():
            raise ValueError("Campo vazio.")
        return value

    @model_validator(mode="after")
    def validate_rule(self) -> Self:
        if sum(v is not None for v in (self.jutsu_id, self.item_id, self.trait_id)) != 1:
            raise ValueError("Efeito exige exatamente uma origem.")
        if self.operation in ("require", "pending"):
            expected = "validation" if self.operation == "require" else "manual"
            if self.component != expected or self.value is not None or self.parameter is not None:
                raise ValueError("Formato de regra não numérica inválido.")
            if self.operation == "require" and not self.conditions:
                raise ValueError("Requisito exige condições.")
            if self.operation == "pending" and self.conditions:
                raise ValueError("Pendência deve ser explicitamente sinalizada.")
            return self
        if self.component in ("validation", "manual"):
            raise ValueError("Componente não numérico.")
        if (self.operation == "multiply_by_fact") != (self.value is None):
            raise ValueError("Operando inválido.")
        if (self.operation in ("power", "add_scaled", "multiply_by_fact")) != (
            self.parameter is not None
        ):
            raise ValueError("Parâmetro contextual inválido.")
        if self.value is not None:
            try:
                operand = Fraction(self.value)
            except (ValueError, ZeroDivisionError) as exc:
                raise ValueError("Operando deve ser um número racional.") from exc
            if self.operation in ("multiply", "power") and operand < 0:
                raise ValueError("Multiplicador negativo.")
        return self

    @property
    def source(self) -> Source:
        if self.jutsu_id is not None:
            return ("jutsu", self.jutsu_id)
        if self.item_id is not None:
            return ("item", self.item_id)
        assert self.trait_id is not None
        return ("trait", self.trait_id)


@dataclass(frozen=True)
class EffectContext:
    """Seleção explícita para UM participante/ação; fatos calculados pelo chamador."""

    action: Source | None
    active_sources: frozenset[Source]
    facts: Mapping[str, Fact]

    def selects(self, effect: Effect) -> bool:
        if effect.scope == "action":
            return effect.source == self.action
        return effect.source in self.active_sources


@dataclass(frozen=True)
class EffectTrace:
    effect_id: str
    source: Source
    applied: bool
    before: Fraction
    after: Fraction
    reason: str


@dataclass(frozen=True)
class EffectResult:
    value: Fraction
    trace: tuple[EffectTrace, ...]
    pending: tuple[Effect, ...]
    unmodeled_sources: tuple[Source, ...]


def _selected(effects: Sequence[Effect], context: EffectContext) -> tuple[Effect, ...]:
    if len({effect.id for effect in effects}) != len(effects):
        raise EffectError("IDs de efeito duplicados.")
    return tuple(sorted((e for e in effects if context.selects(e)),
                        key=lambda e: (e.priority, e.id)))


def _matches(effect: Effect, context: EffectContext) -> bool:
    # Avalia todos os fatos requeridos, mesmo se outra condição for falsa.
    return all([c.matches(context.facts) for c in effect.conditions])


def unmet_requirements(effects: Sequence[Effect], context: EffectContext) -> tuple[Effect, ...]:
    """Requisitos modelados apenas; ausência de falha não prova ação legal."""
    return tuple(e for e in _selected(effects, context)
                 if e.operation == "require" and not _matches(e, context))


def pending_effects(effects: Sequence[Effect], context: EffectContext) -> tuple[Effect, ...]:
    return tuple(e for e in _selected(effects, context) if e.operation == "pending")


def evaluate_component(
    base: Number, component: Component, effects: Sequence[Effect], context: EffectContext,
) -> EffectResult:
    """Aplica modificadores de um único componente; sem arredondar ou resolver combate.

    Não valida legalidade global, disponibilidade de recursos ou propriedade das fontes.
    Pendências são sempre retornadas para as fontes selecionadas.
    """
    if component not in get_args(Component) or component in ("validation", "manual"):
        raise EffectError("Componente não numérico.")
    value = exact(base)
    if context.action == ("jutsu", "kanashibari"):
        counts = context.facts
        if "affected_sector_count" in counts and "extra_sector_count" in counts:
            if exact(counts["affected_sector_count"]) - 1 != exact(counts["extra_sector_count"]):
                raise EffectError("Contagens de setores inconsistentes.")
    trace: list[EffectTrace] = []
    selected = _selected(effects, context)
    # SET concorrentes na mesma prioridade não têm precedência sem regra explícita.
    set_priorities: set[int] = set()
    for effect in selected:
        if effect.component != component:
            continue
        before = value
        if not _matches(effect, context):
            trace.append(EffectTrace(effect.id, effect.source, False, before, before,
                                     "Condição não atendida"))
            continue
        operand = Fraction(effect.value) if effect.value is not None else Fraction(0)
        param = Fraction(0)
        if effect.parameter is not None:
            if effect.parameter not in context.facts:
                raise EffectError(f"Fato ausente: {effect.parameter}")
            param = exact(context.facts[effect.parameter])
            if param < 0 or param.denominator != 1:
                raise EffectError("Contagem deve ser um inteiro não negativo.")
        if effect.operation == "add":
            value += operand
        elif effect.operation == "multiply":
            value *= operand
        elif effect.operation == "set":
            if effect.priority in set_priorities:
                raise EffectError("SET concorrentes na mesma prioridade.")
            set_priorities.add(effect.priority)
            value = operand
        elif effect.operation == "power":
            if param > 1000:
                raise EffectError("Expoente fora do limite técnico (1000).")
            value *= operand ** int(param)
        elif effect.operation == "add_scaled":
            value += operand * param
        elif effect.operation == "multiply_by_fact":
            value *= param
        else:
            raise EffectError(f"Operação não suportada: {effect.operation}")
        trace.append(EffectTrace(effect.id, effect.source, True, before, value, effect.note))
    requested = {(source, "active") for source in context.active_sources}
    if context.action is not None:
        requested.add((context.action, "action"))
    missing = requested - {(e.source, e.scope) for e in selected}
    return EffectResult(
        value, tuple(trace), tuple(e for e in selected if e.operation == "pending"),
        tuple(sorted({source for source, _scope in missing})),
    )
