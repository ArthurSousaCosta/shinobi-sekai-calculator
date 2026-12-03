"""Ficha permanente e estado inicial de recursos de um combatente."""

from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

NonNegativeInt = Annotated[int, Field(ge=0)]
PositiveInt = Annotated[int, Field(gt=0)]


class Character(BaseModel):
    """Dados base da ficha, sem alterações temporárias de combate."""

    model_config = ConfigDict(frozen=True, strict=True, extra="forbid")

    id: str
    name: str
    level: Annotated[int, Field(ge=1, le=60)]
    energy: NonNegativeInt
    strength: NonNegativeInt
    aura: NonNegativeInt
    agility: NonNegativeInt
    reflexes: NonNegativeInt
    max_hp: PositiveInt
    max_cp: NonNegativeInt
    max_sp: NonNegativeInt
    source_url: str | None = None

    @field_validator("id", "name")
    @classmethod
    def not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("O valor não pode estar vazio.")
        return value


class CharacterState(BaseModel):
    """Snapshot independente de recursos; não persiste alterações na ficha."""

    model_config = ConfigDict(frozen=True, strict=True, extra="forbid")

    character: Character
    current_hp: NonNegativeInt
    current_cp: NonNegativeInt
    current_sp: NonNegativeInt

    @model_validator(mode="after")
    def validate_resource_limits(self) -> Self:
        for label, current, maximum in (
            ("PV", self.current_hp, self.character.max_hp),
            ("PC", self.current_cp, self.character.max_cp),
            ("PS", self.current_sp, self.character.max_sp),
        ):
            if current > maximum:
                raise ValueError(f"{label} atual não pode superar o máximo da ficha.")
        return self

    @classmethod
    def from_character(
        cls,
        character: Character,
        *,
        current_hp: int | None = None,
        current_cp: int | None = None,
        current_sp: int | None = None,
    ) -> Self:
        """Inicia com recursos máximos, salvo valores fornecidos pelo cenário."""
        return cls(
            character=character,
            current_hp=character.max_hp if current_hp is None else current_hp,
            current_cp=character.max_cp if current_cp is None else current_cp,
            current_sp=character.max_sp if current_sp is None else current_sp,
        )

    def with_resources(
        self,
        *,
        current_hp: int | None = None,
        current_cp: int | None = None,
        current_sp: int | None = None,
    ) -> Self:
        """Cria outro estado validado; None mantém o valor anterior."""
        return type(self)(
            character=self.character,
            current_hp=self.current_hp if current_hp is None else current_hp,
            current_cp=self.current_cp if current_cp is None else current_cp,
            current_sp=self.current_sp if current_sp is None else current_sp,
        )
