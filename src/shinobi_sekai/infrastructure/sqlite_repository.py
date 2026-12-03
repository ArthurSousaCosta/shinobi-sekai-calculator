"""Consultas iniciais; nenhuma regra de combate ou alteração de fichas."""

import json
import sqlite3

from shinobi_sekai.domain.character import Character
from shinobi_sekai.domain.effect import Condition, Effect
from shinobi_sekai.domain.elemental import ElementalCatalog, ElementalRule
from shinobi_sekai.domain.equipment import (
    ArmorCategory,
    ArmorProfile,
    BlockProfile,
    EquipmentState,
    InventoryItem,
    Item,
    WeaponMode,
)
from shinobi_sekai.domain.jutsu import CharacterAbilities, Element, Jutsu, Trait
from shinobi_sekai.domain.sector import (
    SectorProfile,
    validate_sector_profiles,
    validate_slot_mapping,
)
from shinobi_sekai.domain.status import DebuffProfile, StatusCatalog, StatusProfile


def get_character(connection: sqlite3.Connection, character_id: str) -> sqlite3.Row | None:
    return connection.execute(
        "SELECT * FROM characters WHERE id = ?", (character_id,)
    ).fetchone()


def list_character_weapon_modes(
    connection: sqlite3.Connection, character_id: str
) -> list[sqlite3.Row]:
    """Retorna modos e propriedades de catálogo das armas possuídas (inclusive quebradas)."""
    return connection.execute(
        """
        SELECT ci.id AS inventory_id, ci.character_id, ci.quantity,
               ci.is_equipped, ci.is_destroyed, i.id AS item_id,
               i.name AS item_name, i.base_resistance, wm.id AS mode_id,
               wm.name AS mode_name, wm.base_attribute, wm.attack_bonus, wm.damage_type
        FROM character_items ci
        JOIN items i ON i.id = ci.item_id
        JOIN weapon_modes wm ON wm.item_id = i.id
        WHERE ci.character_id = ? AND i.category = 'weapon'
        ORDER BY ci.id, wm.id
        """,
        (character_id,),
    ).fetchall()


def load_character(connection: sqlite3.Connection, character_id: str) -> Character | None:
    """Carrega uma ficha validada, ou None se o ID não existir."""
    row = get_character(connection, character_id)
    return None if row is None else Character.model_validate(dict(row))


def list_characters(connection: sqlite3.Connection) -> list[Character]:
    """Lista fichas validadas, em ordem estável por ID."""
    rows = connection.execute("SELECT * FROM characters ORDER BY id").fetchall()
    return [Character.model_validate(dict(row)) for row in rows]


def load_equipment_state(
    connection: sqlite3.Connection, character_id: str
) -> EquipmentState | None:
    """Carrega inventário completo; None significa que a ficha não existe."""
    if get_character(connection, character_id) is None:
        return None
    entries = connection.execute(
        """
        SELECT ci.id AS inventory_id, ci.character_id, ci.quantity,
               ci.is_equipped, ci.is_destroyed, i.*, ap.defense_bonus,
               ap.equipment_slot, ap.armor_class, ap.description AS armor_description,
               bp.defense_bonus AS block_bd, bp.pa_cost AS block_pa,
               bp.area_allowed AS block_area, bp.source_url AS block_source
        FROM character_items ci JOIN items i ON i.id = ci.item_id
        LEFT JOIN armor_profiles ap ON ap.item_id = i.id
        LEFT JOIN block_profiles bp ON bp.item_id = i.id
        WHERE ci.character_id = ? ORDER BY ci.id
        """, (character_id,),
    ).fetchall()
    modes = connection.execute(
        """
        SELECT wm.* FROM weapon_modes wm
        WHERE EXISTS (SELECT 1 FROM character_items ci
                      WHERE ci.item_id = wm.item_id AND ci.character_id = ?)
        ORDER BY wm.id
        """, (character_id,),
    ).fetchall()
    modes_by_item: dict[str, list[WeaponMode]] = {}
    for row in modes:
        mode = WeaponMode.model_validate(dict(row))
        modes_by_item.setdefault(mode.item_id, []).append(mode)
    inventory = []
    for row in entries:
        item = Item.model_validate({key: row[key] for key in Item.model_fields})
        profile = None
        if row["equipment_slot"] is not None:
            profile = ArmorProfile(
                item_id=item.id, defense_bonus=row["defense_bonus"],
                equipment_slot=row["equipment_slot"], armor_class=row["armor_class"],
                description=row["armor_description"],
            )
        block = None if row["block_bd"] is None else BlockProfile(
            item_id=item.id, defense_bonus=row["block_bd"], pa_cost=row["block_pa"],
            area_allowed=bool(row["block_area"]), source_url=row["block_source"],
        )
        inventory.append(InventoryItem(
            id=row["inventory_id"], character_id=character_id, item=item,
            quantity=row["quantity"], is_equipped=bool(row["is_equipped"]),
            is_destroyed=bool(row["is_destroyed"]), armor=profile,
            weapon_modes=tuple(modes_by_item.get(item.id, [])), block_profile=block,
        ))
    return EquipmentState(character_id=character_id, items=tuple(inventory))


def load_armor_categories(connection: sqlite3.Connection) -> tuple[ArmorCategory, ...]:
    rows = connection.execute("SELECT * FROM armor_categories ORDER BY min_bd")
    return tuple(ArmorCategory.model_validate(dict(row)) for row in rows)


def load_sector_profiles(connection: sqlite3.Connection) -> tuple[SectorProfile, ...]:
    """Carrega catálogo completo; falha explicitamente se a carga 006 não foi aplicada."""
    rows = connection.execute("SELECT * FROM sectors ORDER BY id").fetchall()
    profiles = tuple(SectorProfile.model_validate(dict(row)) for row in rows)
    validate_sector_profiles(profiles)
    mapping = connection.execute(
        "SELECT sector_id, equipment_slot FROM armor_slot_sectors"
    ).fetchall()
    validate_slot_mapping({row["sector_id"]: row["equipment_slot"] for row in mapping})
    return profiles


def load_character_abilities(
    connection: sqlite3.Connection, character_id: str
) -> CharacterAbilities | None:
    """Carrega técnicas, características e naturezas sem executar regras."""
    if get_character(connection, character_id) is None:
        return None
    rows = connection.execute(
        """SELECT j.* FROM jutsus j JOIN character_jutsus cj ON cj.jutsu_id=j.id
           WHERE cj.character_id=? ORDER BY j.id""", (character_id,),
    ).fetchall()
    jutsus = []
    for row in rows:
        data = dict(row)
        for key in ("variable_cost", "area_tag", "concentration"):
            data[key] = bool(data[key])
        jutsus.append(Jutsu.model_validate(data))
    traits = connection.execute(
        """SELECT t.* FROM traits t JOIN character_traits ct ON ct.trait_id=t.id
           WHERE ct.character_id=? ORDER BY t.id""", (character_id,),
    ).fetchall()
    elements = connection.execute(
        """SELECT e.* FROM elements e JOIN character_elements ce ON ce.element_id=e.id
           WHERE ce.character_id=? ORDER BY e.id""", (character_id,),
    ).fetchall()
    return CharacterAbilities(
        character_id=character_id, jutsus=tuple(jutsus),
        traits=tuple(Trait.model_validate(dict(row)) for row in traits),
        elements=tuple(Element.model_validate(dict(row)) for row in elements),
    )


def load_effects(connection: sqlite3.Connection) -> tuple[Effect, ...]:
    """Carrega regras declarativas e valida condições; não executa descrições."""
    conditions: dict[str, list[Condition]] = {}
    for row in connection.execute("SELECT * FROM conditions ORDER BY effect_id, ordinal"):
        condition = Condition(
            fact_key=row["fact_key"], operator=row["operator"],
            expected=json.loads(row["expected_json"]),
        )
        conditions.setdefault(row["effect_id"], []).append(condition)
    rows = connection.execute("SELECT * FROM effects ORDER BY priority, id")
    return tuple(Effect.model_validate({
        **dict(row), "conditions": tuple(conditions.get(row["id"], [])),
    }) for row in rows)


def load_status_catalog(connection: sqlite3.Connection) -> StatusCatalog:
    """Carrega as condições cadastradas, não os estados de combate."""
    statuses = tuple(StatusProfile.model_validate(dict(row)) for row in connection.execute(
        "SELECT * FROM statuses ORDER BY id"
    ))
    debuffs = tuple(DebuffProfile.model_validate(dict(row)) for row in connection.execute(
        "SELECT * FROM sector_debuffs ORDER BY sector_id, threshold_percent"
    ))
    return StatusCatalog(statuses, debuffs)


def load_elemental_catalog(connection: sqlite3.Connection) -> ElementalCatalog:
    """Carrega e valida as cinco relações direcionais do MVP."""
    rows = connection.execute(
        "SELECT * FROM elemental_interactions ORDER BY stronger_element_id, weaker_element_id"
    )
    return ElementalCatalog(tuple(ElementalRule(**dict(row)) for row in rows))
