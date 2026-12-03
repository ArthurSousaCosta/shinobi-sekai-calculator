"""Testes da infraestrutura SQLite; todos os personagens e itens são fictícios."""

import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from shinobi_sekai.infrastructure.sqlite_database import (
    connect_database,
    initialize_database,
    validate_database,
)
from shinobi_sekai.infrastructure.sqlite_repository import (
    get_character,
    list_character_weapon_modes,
)

SQL_DIR = Path(__file__).resolve().parents[1] / "database"


def add_character(db, character_id="test_a", **overrides):
    values = dict(level=20, energy=30, strength=5, aura=7, agility=120, reflexes=4,
                  max_hp=100, max_cp=200, max_sp=500)
    values.update(overrides)
    db.execute(
        """INSERT INTO characters
        (id, name, level, energy, strength, aura, agility, reflexes, max_hp, max_cp, max_sp)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (character_id, "Personagem de teste", *values.values()),
    )


def add_armor(db, item_id, slot="arms", bd=5):
    db.execute(
        "INSERT INTO items (id, name, category, base_resistance) VALUES (?, ?, 'armor', 40)",
        (item_id, item_id),
    )
    db.execute(
        "INSERT INTO armor_profiles VALUES (?, ?, ?, 'heavy', NULL)", (item_id, bd, slot)
    )


def add_inventory(db, item_id, character_id="test_a", quantity=1, equipped=0, destroyed=0):
    return db.execute(
        """INSERT INTO character_items
        (character_id, item_id, quantity, is_equipped, is_destroyed) VALUES (?, ?, ?, ?, ?)""",
        (character_id, item_id, quantity, equipped, destroyed),
    ).lastrowid


@pytest.fixture
def db():
    with closing(connect_database(":memory:")) as connection:
        assert initialize_database(connection, SQL_DIR)
        add_character(connection)
        yield connection


def test_initialization_is_non_destructive(tmp_path):
    path = tmp_path / "with spaces" / "database.db"
    path.parent.mkdir()
    with closing(connect_database(path)) as connection:
        assert initialize_database(connection, SQL_DIR)
        add_character(connection)
        connection.commit()
    with closing(connect_database(path)) as connection:
        assert connection.execute("PRAGMA foreign_keys").fetchone()[0] == 1
        assert connection.execute("PRAGMA user_version").fetchone()[0] == 6
        assert not initialize_database(connection, SQL_DIR)
        assert get_character(connection, "test_a")["agility"] == 120
        assert connection.execute("SELECT count(*) FROM armor_categories").fetchone()[0] == 3
        validate_database(connection)


def test_unknown_database_is_preserved():
    with closing(connect_database(":memory:")) as connection:
        connection.execute("CREATE TABLE unrelated (id INTEGER)")
        with pytest.raises(ValueError, match="esquema desconhecido"):
            initialize_database(connection, SQL_DIR)
        assert connection.execute("SELECT count(*) FROM unrelated").fetchone()[0] == 0


def test_failed_initialization_rolls_back(tmp_path):
    (tmp_path / "schema.sql").write_text(
        (SQL_DIR / "schema.sql").read_text(encoding="utf-8"), encoding="utf-8"
    )
    (tmp_path / "migrations").mkdir()
    (tmp_path / "migrations" / "005_block_profiles.sql").write_bytes(
        (SQL_DIR / "migrations" / "005_block_profiles.sql").read_bytes()
    )
    (tmp_path / "migrations" / "006_elemental_interactions.sql").write_bytes(
        (SQL_DIR / "migrations" / "006_elemental_interactions.sql").read_bytes()
    )
    (tmp_path / "migrations" / "004_statuses.sql").write_bytes(
        (SQL_DIR / "migrations" / "004_statuses.sql").read_bytes()
    )
    (tmp_path / "migrations" / "003_effects.sql").write_bytes(
        (SQL_DIR / "migrations" / "003_effects.sql").read_bytes()
    )
    (tmp_path / "migrations" / "002_jutsus.sql").write_bytes(
        (SQL_DIR / "migrations" / "002_jutsus.sql").read_bytes()
    )
    (tmp_path / "seed.sql").write_text("INSERT INTO missing_table VALUES (1);", encoding="utf-8")
    with closing(connect_database(":memory:")) as connection:
        with pytest.raises(sqlite3.OperationalError):
            initialize_database(connection, tmp_path)
        assert connection.execute("PRAGMA user_version").fetchone()[0] == 0
        tables = connection.execute("SELECT name FROM sqlite_master WHERE type='table'")
        assert not tables.fetchall()


@pytest.mark.parametrize("overrides", [
    {"level": 0}, {"level": 61}, {"energy": -1}, {"strength": -1}, {"aura": -1},
    {"agility": -1}, {"reflexes": -1}, {"max_hp": 0}, {"max_cp": -1}, {"max_sp": -1},
    {"agility": 1.5},
])
def test_invalid_character(db, overrides):
    with pytest.raises(sqlite3.IntegrityError):
        add_character(db, "invalid", **overrides)


def test_no_artificial_attribute_cap(db):
    add_character(db, "high", strength=101, aura=120, agility=200)
    assert get_character(db, "high")["agility"] == 200


def test_relational_weapon_query(db):
    db.execute(
        "INSERT INTO items VALUES ('test_weapon', 'Arma de teste', 'weapon', 20, NULL, NULL)"
    )
    db.executemany(
        "INSERT INTO weapon_modes VALUES (?, 'test_weapon', ?, 'agility', ?, ?, NULL)",
        [("cut", "Corte", 20, "cut"), ("thrust", "Perfuração", 10, "piercing")],
    )
    add_inventory(db, "test_weapon")
    rows = list_character_weapon_modes(db, "test_a")
    assert [(r["mode_id"], r["attack_bonus"]) for r in rows] == [("cut", 20), ("thrust", 10)]
    assert all(r["base_resistance"] == 20 for r in rows)
    assert list_character_weapon_modes(db, "absent") == []
    assert get_character(db, "absent") is None


def test_foreign_keys(db):
    with pytest.raises(sqlite3.IntegrityError):
        add_inventory(db, "missing")
    add_armor(db, "test_armor")
    with pytest.raises(sqlite3.IntegrityError):
        add_inventory(db, "test_armor", character_id="missing")


@pytest.mark.parametrize("quantity", [0, -1, 2])
def test_invalid_armor_quantity(db, quantity):
    add_armor(db, "test_armor")
    with pytest.raises(sqlite3.IntegrityError):
        add_inventory(db, "test_armor", quantity=quantity)


def test_same_catalog_resistance_different_states(db):
    add_character(db, "test_b")
    add_armor(db, "test_armor")
    add_inventory(db, "test_armor", equipped=1)
    add_inventory(db, "test_armor", character_id="test_b", destroyed=1, equipped=1)
    rows = db.execute("""
        SELECT i.base_resistance, ci.is_destroyed FROM character_items ci
        JOIN items i ON ci.item_id = i.id ORDER BY ci.id
    """).fetchall()
    assert [tuple(r) for r in rows] == [(40, 0), (40, 1)]


def test_profile_category_guards(db):
    add_armor(db, "test_armor")
    with pytest.raises(sqlite3.IntegrityError):
        db.execute(
            "INSERT INTO weapon_modes VALUES ('m', 'test_armor', 'M', 'aura', 1, 'cut', NULL)"
        )
    db.execute("INSERT INTO items VALUES ('w', 'Arma', 'weapon', 10, NULL, NULL)")
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("INSERT INTO armor_profiles VALUES ('w', 1, 'head', 'light', NULL)")
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("UPDATE items SET category='weapon' WHERE id='test_armor'")


def test_missing_armor_profile(db):
    db.execute("INSERT INTO items VALUES ('a', 'Armadura', 'armor', 40, NULL, NULL)")
    with pytest.raises(sqlite3.IntegrityError, match="requires a profile"):
        add_inventory(db, "a")


@pytest.mark.parametrize("destroyed", [0, 1])
def test_slot_exclusivity_including_destroyed(db, destroyed):
    add_armor(db, "a")
    add_armor(db, "b")
    add_inventory(db, "a", equipped=1, destroyed=destroyed)
    with pytest.raises(sqlite3.IntegrityError, match="slot already equipped"):
        add_inventory(db, "b", equipped=1)
    spare_id = add_inventory(db, "b", equipped=0)
    with pytest.raises(sqlite3.IntegrityError, match="slot already equipped"):
        db.execute("UPDATE character_items SET is_equipped=1 WHERE id=?", (spare_id,))
    db.execute("UPDATE character_items SET is_equipped=0 WHERE item_id='a'")
    db.execute("UPDATE character_items SET is_equipped=1 WHERE id=?", (spare_id,))


def test_armor_profile_change_cannot_invalidate_inventory(db):
    add_armor(db, "a")
    add_inventory(db, "a")
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("UPDATE armor_profiles SET equipment_slot='head' WHERE item_id='a'")
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("DELETE FROM armor_profiles WHERE item_id='a'")


def test_sector_mapping(db):
    mapping = [("head", "head"), ("torso", "torso"), ("arms", "left_arm"),
               ("arms", "right_arm"), ("legs", "left_leg"), ("legs", "right_leg")]
    # Synthetic factors only; official sector rules are not seeded yet.
    for slot, sector in mapping:
        db.execute("INSERT INTO sectors VALUES (?, ?, 0.5, 1.0, 1.0)", (sector, sector))
        db.execute("INSERT INTO armor_slot_sectors VALUES (?, ?)", (slot, sector))
    count = db.execute("SELECT count(*) FROM armor_slot_sectors WHERE equipment_slot='arms'")
    assert count.fetchone()[0] == 2
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("UPDATE armor_slot_sectors SET equipment_slot='legs' WHERE sector_id='left_arm'")
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("INSERT INTO sectors VALUES ('invalid', 'Invalido', 0.5, 1, 1)")


@pytest.mark.parametrize("bd, category, factor, cost", [
    (0, "light", 1.0, 1), (9, "light", 1.0, 1), (10, "medium", 0.8, 1),
    (18, "medium", 0.8, 1), (19, "heavy", 0.8, 2), (25, "heavy", 0.8, 2),
])
def test_category_boundaries(db, bd, category, factor, cost):
    row = db.execute("""
        SELECT id, dodge_fd_multiplier, dodge_pa_cost FROM armor_categories
        WHERE min_bd <= ? AND (max_bd IS NULL OR max_bd >= ?)
    """, (bd, bd)).fetchone()
    assert tuple(row) == (category, factor, cost)


def test_overlapping_categories_rejected(db):
    with pytest.raises(sqlite3.IntegrityError, match="overlapping"):
        db.execute("UPDATE armor_categories SET max_bd=10 WHERE id='light'")


def test_gap_detected_by_validator(db):
    db.execute("UPDATE armor_categories SET max_bd=8 WHERE id='light'")
    with pytest.raises(ValueError, match="lacuna"):
        validate_database(db)
