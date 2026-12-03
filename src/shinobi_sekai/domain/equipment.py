"""Catálogo, inventário e regras isoladas de armaduras."""

import math
from collections.abc import Mapping
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from shinobi_sekai.domain.character import NonNegativeInt, PositiveInt

ItemCategory = Literal["weapon", "armor", "equipment"]
ArmorClass = Literal["light", "medium", "heavy"]
ArmorSlot = Literal["head", "torso", "arms", "legs"]
Sector = Literal["head", "torso", "left_arm", "right_arm", "left_leg", "right_leg"]
AttackAttribute = Literal["strength", "aura", "agility"]
# Mapeamento fixo do esquema v1; pernas seguem a hipótese documentada no commit 002.
SLOT_BY_SECTOR: Mapping[Sector, ArmorSlot] = {
    "head": "head", "torso": "torso", "left_arm": "arms", "right_arm": "arms",
    "left_leg": "legs", "right_leg": "legs",
}


class EquipmentModel(BaseModel):
    model_config = ConfigDict(frozen=True, strict=True, extra="forbid")


class Item(EquipmentModel):
    id: str
    name: str
    category: ItemCategory
    base_resistance: NonNegativeInt | None = None
    description: str | None = None
    source_url: str | None = None

    @field_validator("id", "name")
    @classmethod
    def not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Identificador ou nome vazio.")
        return value

    @model_validator(mode="after")
    def check_armor_resistance(self) -> Self:
        if self.category == "armor" and self.base_resistance is None:
            raise ValueError("Armadura exige resistência de catálogo.")
        return self


class WeaponMode(EquipmentModel):
    id: str
    item_id: str
    name: str
    base_attribute: AttackAttribute
    attack_bonus: int
    damage_type: str
    description: str | None = None

    @field_validator("id", "item_id", "name", "damage_type")
    @classmethod
    def not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Campo obrigatório vazio.")
        return value


class BlockProfile(EquipmentModel):
    """BD e custo do bloqueio, independentes dos modos de ataque."""

    item_id: str
    defense_bonus: PositiveInt
    pa_cost: Annotated[float, Field(ge=0, allow_inf_nan=False, lt=1e100)]
    area_allowed: bool
    source_url: str | None = None


class ArmorProfile(EquipmentModel):
    item_id: str
    defense_bonus: NonNegativeInt
    equipment_slot: ArmorSlot
    armor_class: ArmorClass
    description: str | None = None


class ArmorCategory(EquipmentModel):
    id: ArmorClass
    min_bd: NonNegativeInt
    max_bd: NonNegativeInt | None = None
    dodge_fd_multiplier: Annotated[float, Field(gt=0, le=1)]
    dodge_pa_cost: PositiveInt

    @model_validator(mode="after")
    def valid_range(self) -> Self:
        if self.max_bd is not None and self.max_bd < self.min_bd:
            raise ValueError("Faixa defensiva inválida.")
        return self


class InventoryItem(EquipmentModel):
    id: int
    character_id: str
    item: Item
    quantity: PositiveInt = 1
    is_equipped: bool = False
    is_destroyed: bool = False
    armor: ArmorProfile | None = None
    weapon_modes: tuple[WeaponMode, ...] = ()
    block_profile: BlockProfile | None = None

    @model_validator(mode="after")
    def validate_profiles(self) -> Self:
        if self.item.category == "armor":
            if self.armor is None or self.armor.item_id != self.item.id or self.quantity != 1:
                raise ValueError("Armadura exige perfil correspondente e quantidade 1.")
        elif self.armor is not None:
            raise ValueError("Perfil de armadura em item de outra categoria.")
        if self.block_profile is not None and (
            self.item.category == "armor" or self.block_profile.item_id != self.item.id
        ):
            raise ValueError("Perfil de bloqueio incompatível com o item.")
        if self.weapon_modes and self.item.category != "weapon":
            raise ValueError("Modos de ataque exigem uma arma.")
        if any(mode.item_id != self.item.id for mode in self.weapon_modes):
            raise ValueError("Modo de ataque pertence a outro item.")
        if len({mode.id for mode in self.weapon_modes}) != len(self.weapon_modes):
            raise ValueError("Modos de ataque duplicados.")
        return self

    def destroyed(self) -> Self:
        """Retorna uma nova instância; não modifica o catálogo nem o SQLite."""
        return type(self).model_validate({**self.model_dump(), "is_destroyed": True})


class EquipmentState(EquipmentModel):
    character_id: str
    items: tuple[InventoryItem, ...] = ()

    @model_validator(mode="after")
    def validate_inventory(self) -> Self:
        seen_ids: set[int] = set()
        occupied: set[ArmorSlot] = set()
        for entry in self.items:
            if entry.character_id != self.character_id or entry.id in seen_ids:
                raise ValueError("Inventário duplicado ou pertence a outro personagem.")
            seen_ids.add(entry.id)
            if entry.is_equipped and entry.armor is not None:
                slot = entry.armor.equipment_slot
                if slot in occupied:
                    raise ValueError("Duas armaduras equipadas no mesmo slot.")
                occupied.add(slot)
        return self

    @property
    def armor_bd(self) -> int:
        """BD global, sem incluir escudos ou outros bônus ativos."""
        return sum(
            entry.armor.defense_bonus
            for entry in self.items
            if entry.armor is not None and entry.is_equipped and not entry.is_destroyed
        )


def classify_armor(bd: int, categories: tuple[ArmorCategory, ...]) -> ArmorCategory:
    """Classifica BD usando as faixas de catálogo; rejeita configuração inválida."""
    if type(bd) is not int or bd < 0:
        raise ValueError("BD deve ser inteiro não negativo.")
    ordered = sorted(categories, key=lambda category: category.min_bd)
    if tuple(category.id for category in ordered) != ("light", "medium", "heavy"):
        raise ValueError("Categorias defensivas inválidas.")
    expected = 0
    for index, category in enumerate(ordered):
        if category.min_bd != expected or (category.max_bd is None) != (index == 2):
            raise ValueError("Faixas defensivas com lacuna ou sobreposição.")
        if category.max_bd is not None:
            expected = category.max_bd + 1
    return next(
        category for category in ordered
        if category.min_bd <= bd and (category.max_bd is None or bd <= category.max_bd)
    )


class ArmorDamageResult(EquipmentModel):
    state: EquipmentState
    destroyed_ids: tuple[int, ...]


def resolve_armor_damage(
    state: EquipmentState, damage_by_sector: Mapping[Sector, float],
    *, effective_resistance: Mapping[int, float] | None = None,
) -> ArmorDamageResult:
    """Recebe dano setorial já apurado, de um único ataque; não calcula dano em PV.

    Cada parcela é comparada separadamente, inclusive para braços/pernas.
    Overrides temporários são por instância de armadura, não alteram o catálogo.
    """
    for sector, damage in damage_by_sector.items():
        if sector not in SLOT_BY_SECTOR:
            raise ValueError(f"Setor desconhecido: {sector}")
        if isinstance(damage, bool) or not math.isfinite(damage) or damage < 0:
            raise ValueError("Dano deve ser finito e não negativo.")
    overrides = {} if effective_resistance is None else effective_resistance
    armor_ids = {entry.id for entry in state.items if entry.armor is not None}
    for entry_id, resistance in overrides.items():
        if entry_id not in armor_ids:
            raise ValueError("Resistência efetiva de armadura inexistente.")
        if isinstance(resistance, bool) or not math.isfinite(resistance) or resistance < 0:
            raise ValueError("Resistência deve ser finita e não negativa.")
    destroyed_ids: list[int] = []
    entries: list[InventoryItem] = []
    for entry in state.items:
        if entry.armor is not None and entry.is_equipped and not entry.is_destroyed:
            resistance = overrides.get(entry.id, entry.item.base_resistance)
            assert resistance is not None  # Item valida resistência obrigatória de armadura.
            if any(
                SLOT_BY_SECTOR[sector] == entry.armor.equipment_slot and damage > resistance
                for sector, damage in damage_by_sector.items()
            ):
                destroyed_ids.append(entry.id)
                entry = entry.destroyed()
        entries.append(entry)
    return ArmorDamageResult(
        state=EquipmentState(character_id=state.character_id, items=tuple(entries)),
        destroyed_ids=tuple(destroyed_ids),
    )
