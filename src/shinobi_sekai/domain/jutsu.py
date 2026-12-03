"""Catálogo e técnicas aprendidas; não resolve ações ou custos variáveis."""

from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, field_validator, model_validator

from shinobi_sekai.domain.character import NonNegativeInt


class CatalogModel(BaseModel):
    model_config = ConfigDict(frozen=True, strict=True, extra="forbid")

    @field_validator("id", "name", check_fields=False)
    @classmethod
    def not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Identificador ou nome vazio.")
        return value


class Element(CatalogModel):
    id: str
    name: str


class Trait(CatalogModel):
    id: str
    name: str
    category: Literal["clan", "proficiency", "passive"]
    description: str
    source_url: str | None = None


class Jutsu(CatalogModel):
    id: str
    family_id: str
    name: str
    rank: Literal["E", "D", "C", "B", "A", "S"] | None = None
    category: Literal["ninjutsu", "genjutsu", "taijutsu", "bukijutsu", "ability"]
    element_id: str | None = None
    base_attribute: Literal[
        "strength", "aura", "agility", "energy", "reflexes", "main", "weapon"
    ] | None = None
    pa_cost: NonNegativeInt
    cp_cost: NonNegativeInt
    sp_cost: NonNegativeInt
    hp_cost: NonNegativeInt
    maintenance_pa: NonNegativeInt | None = None
    maintenance_cp: NonNegativeInt | None = None
    maintenance_sp: NonNegativeInt | None = None
    maintenance_hp: NonNegativeInt | None = None
    variable_cost: bool
    range_grids: NonNegativeInt | None = None
    range_kind: Literal["fixed", "unlimited", "unspecified"]
    area_description: str | None = None
    area_tag: bool
    concentration: bool
    hands_required: Literal[1, 2] | None = None
    rules_text: str
    rules_status: Literal["sheet_snapshot", "source_conflict", "official"]
    source_url: str

    @field_validator("family_id", "rules_text", "source_url")
    @classmethod
    def required_text(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Campo obrigatório vazio.")
        return value

    @model_validator(mode="after")
    def validate_metadata(self) -> Self:
        if (self.range_kind == "fixed") != (self.range_grids is not None):
            raise ValueError("Alcance fixo exige grids; demais tipos não admitem grids.")
        if self.category != "ability" and self.rank is None:
            raise ValueError("Jutsu exige rank.")
        return self


class CharacterAbilities(CatalogModel):
    character_id: str
    jutsus: tuple[Jutsu, ...] = ()
    traits: tuple[Trait, ...] = ()
    elements: tuple[Element, ...] = ()

    @model_validator(mode="after")
    def unique_entries(self) -> Self:
        if not self.character_id.strip():
            raise ValueError("Personagem vazio.")
        for entries in (self.jutsus, self.traits, self.elements):
            if len({entry.id for entry in entries}) != len(entries):
                raise ValueError("Registro duplicado.")
        if len({jutsu.family_id for jutsu in self.jutsus}) != len(self.jutsus):
            raise ValueError("Mais de uma versão da mesma técnica na ficha.")
        return self
