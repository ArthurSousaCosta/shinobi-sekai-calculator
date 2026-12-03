"""Consultas iniciais; nenhuma regra de combate ou alteração de fichas."""

import sqlite3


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
