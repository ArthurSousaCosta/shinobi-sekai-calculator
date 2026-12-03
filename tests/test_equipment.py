"""Regras isoladas de armaduras e integração com catálogo SQL do MVP."""

from contextlib import closing
from pathlib import Path

import pytest
from pydantic import ValidationError

from shinobi_sekai.domain.equipment import (
    ArmorCategory,
    ArmorProfile,
    EquipmentState,
    InventoryItem,
    Item,
    classify_armor,
    resolve_armor_damage,
)
from shinobi_sekai.infrastructure.sqlite_database import (
    connect_database,
    initialize_database,
)
from shinobi_sekai.infrastructure.sqlite_repository import (
    load_armor_categories,
    load_character,
    load_equipment_state,
)

SQL_DIR = Path(__file__).resolve().parents[1] / "database"
DATA_FILES = ("characters.sql", "equipment_catalog.sql", "inventory.sql")


def apply_data(db):
    db.executescript("BEGIN IMMEDIATE;\n" + "\n".join(
        (SQL_DIR / "data" / name).read_text(encoding="utf-8") for name in DATA_FILES
    ))
    db.commit()


@pytest.fixture
def db():
    with closing(connect_database(":memory:")) as connection:
        initialize_database(connection, SQL_DIR)
        apply_data(connection)
        yield connection


@pytest.fixture
def takeshi(db):
    return load_equipment_state(db, "takeshi")


def by_item(state, item_id):
    return next(entry for entry in state.items if entry.item.id == item_id)


def test_catalog_and_characters(db):
    assert db.execute("SELECT count(*) FROM armor_profiles").fetchone()[0] == 13
    assert db.execute("SELECT count(*) FROM items WHERE category='armor'").fetchone()[0] == 13
    assert load_character(db, "takeshi").agility == 100
    assert load_character(db, "sasame").max_cp == 730
    assert load_equipment_state(db, "unknown") is None
    assert db.execute("PRAGMA foreign_key_check").fetchall() == []


def test_load_is_repeatable_and_preserves_existing_data(db):
    db.execute("UPDATE characters SET agility=121 WHERE id='takeshi'")
    db.execute("UPDATE character_items SET is_destroyed=1 WHERE character_id='takeshi'")
    db.commit()
    before = db.total_changes
    apply_data(db)
    assert db.total_changes == before
    assert load_character(db, "takeshi").agility == 121
    assert load_equipment_state(db, "takeshi").armor_bd == 0


def test_empty_inventory(db):
    db.execute("""INSERT INTO characters VALUES
        ('empty', 'Teste', 1, 1, 0, 0, 0, 0, 5, 0, 0, NULL)""")
    assert load_equipment_state(db, "empty").items == ()


def test_global_armor_and_shield_exclusion(db, takeshi):
    assert takeshi.armor_bd == 25
    db.execute("""INSERT INTO character_items (character_id,item_id,is_equipped)
        VALUES ('takeshi','aegis',1)""")
    assert load_equipment_state(db, "takeshi").armor_bd == 25
    assert load_equipment_state(db, "sasame").armor_bd == 0


def test_catalog_resistance_shared_but_states_independent(db, takeshi):
    helmet = by_item(takeshi, "steel_helmet")
    other = by_item(load_equipment_state(db, "sasame"), "steel_helmet")
    assert helmet.item == other.item
    assert helmet.item.base_resistance == 40
    assert not helmet.is_destroyed and other.is_destroyed


def test_weapon_modes(takeshi):
    weapon = by_item(takeshi, "naginata")
    assert [(mode.id, mode.attack_bonus) for mode in weapon.weapon_modes] == [
        ("naginata_cut", 20), ("naginata_thrust", 10)
    ]
    assert not weapon.is_equipped
    assert by_item(takeshi, "shuriken").weapon_modes == ()
    assert by_item(takeshi, "bow").quantity == 1


@pytest.mark.parametrize("bd,expected,factor,cost", [
    (0, "light", 1, 1), (9, "light", 1, 1), (10, "medium", 0.8, 1),
    (18, "medium", 0.8, 1), (19, "heavy", 0.8, 2), (25, "heavy", 0.8, 2),
    (100, "heavy", 0.8, 2),
])
def test_category_boundaries(db, bd, expected, factor, cost):
    category = classify_armor(bd, load_armor_categories(db))
    assert (category.id, category.dodge_fd_multiplier, category.dodge_pa_cost) == (
        expected, factor, cost
    )


def test_invalid_category_gap(db):
    categories = load_armor_categories(db)
    bad = ArmorCategory.model_validate({**categories[0].model_dump(), "max_bd": 8})
    with pytest.raises(ValueError, match="lacuna"):
        classify_armor(9, (bad, *categories[1:]))


@pytest.mark.parametrize("damage", [0, 15, 39, 40])
def test_damage_equal_or_below_threshold(takeshi, damage):
    result = resolve_armor_damage(takeshi, {"head": damage})
    assert result.state == takeshi
    assert result.destroyed_ids == ()


def test_non_cumulative_damage(takeshi):
    first = resolve_armor_damage(takeshi, {"head": 30})
    second = resolve_armor_damage(first.state, {"head": 30})
    assert second.state == takeshi
    assert by_item(second.state, "steel_helmet").item.base_resistance == 40


def test_destroy_chest_changes_category_and_preserves_db(db, takeshi):
    result = resolve_armor_damage(takeshi, {"torso": 41})
    assert result.destroyed_ids == (by_item(takeshi, "plate_chest").id,)
    assert result.state.armor_bd == 15
    assert classify_armor(result.state.armor_bd, load_armor_categories(db)).id == "medium"
    assert takeshi.armor_bd == 25
    assert load_equipment_state(db, "takeshi") == takeshi


@pytest.mark.parametrize("sector", ["left_arm", "right_arm"])
def test_shared_arm_slot(takeshi, sector):
    result = resolve_armor_damage(takeshi, {sector: 41})
    assert result.destroyed_ids == (by_item(takeshi, "plate_gauntlets").id,)
    assert result.state.armor_bd == 20
    second = resolve_armor_damage(result.state, {"left_arm": 100, "right_arm": 100})
    assert second.destroyed_ids == ()


def test_area_damage_is_already_split_not_summed(takeshi):
    result = resolve_armor_damage(takeshi, {"left_arm": 30, "right_arm": 30})
    assert result.state.armor_bd == 25
    result = resolve_armor_damage(takeshi, {"left_arm": 41, "right_arm": 41})
    assert len(result.destroyed_ids) == 1
    assert result.state.armor_bd == 20


@pytest.mark.parametrize("damage,remaining", [(40, 25), (41, 0)])
def test_full_area_damage(takeshi, damage, remaining):
    result = resolve_armor_damage(takeshi, dict.fromkeys(
        ("head", "torso", "left_arm", "right_arm", "left_leg", "right_leg"), damage
    ))
    assert result.state.armor_bd == remaining
    assert len(result.destroyed_ids) == (0 if remaining else 4)


def test_effective_resistance_override(takeshi):
    helmet = by_item(takeshi, "steel_helmet")
    result = resolve_armor_damage(takeshi, {"head": 21}, effective_resistance={helmet.id: 20})
    assert result.state.armor_bd == 20
    assert by_item(result.state, "steel_helmet").item.base_resistance == 40


@pytest.mark.parametrize("damage", [-1, float("nan"), float("inf"), True])
def test_invalid_damage(takeshi, damage):
    with pytest.raises(ValueError):
        resolve_armor_damage(takeshi, {"head": damage})


def test_invalid_sector(takeshi):
    with pytest.raises(ValueError, match="Setor desconhecido"):
        resolve_armor_damage(takeshi, {"invalid": 20})


def test_invalid_override(takeshi):
    with pytest.raises(ValueError, match="inexistente"):
        resolve_armor_damage(takeshi, {"head": 20}, effective_resistance={-999: 20})


def test_domain_slot_exclusivity_even_destroyed(takeshi):
    helmet = by_item(takeshi, "steel_helmet")
    duplicate = InventoryItem.model_validate({**helmet.model_dump(), "id": -100})
    with pytest.raises(ValidationError, match="mesmo slot"):
        EquipmentState(character_id="takeshi", items=(helmet.destroyed(), duplicate))


def test_profile_requires_matching_item():
    item = Item(id="armor", name="Teste", category="armor", base_resistance=40)
    profile = ArmorProfile(item_id="other", defense_bonus=5,
                           equipment_slot="head", armor_class="heavy")
    with pytest.raises(ValidationError):
        InventoryItem(id=1, character_id="test", item=item, armor=profile)


def test_armor_quantity_one(takeshi):
    helmet = by_item(takeshi, "steel_helmet")
    with pytest.raises(ValidationError):
        InventoryItem.model_validate({**helmet.model_dump(), "quantity": 2})


def test_unequipped_armor_not_destroyed(takeshi):
    helmet = by_item(takeshi, "steel_helmet")
    reserve = InventoryItem.model_validate({**helmet.model_dump(), "is_equipped": False})
    state = EquipmentState(character_id="takeshi", items=(reserve,))
    assert state.armor_bd == 0
    assert resolve_armor_damage(state, {"head": 500}).destroyed_ids == ()


def test_official_kunai_shared_catalog(db):
    for character_id in ("takeshi", "sasame"):
        state = load_equipment_state(db, character_id)
        kunai = by_item(state, "kunai")
        assert kunai.quantity == 5
        assert kunai.item.base_resistance == 25
        assert kunai.item.source_url.endswith("t=60")
        assert [(m.id, m.base_attribute, m.attack_bonus, m.damage_type)
                for m in kunai.weapon_modes] == [
            ("kunai_thrown", "agility", 2, "cut"),
            ("kunai_wielded", "agility", 4, "cut"),
        ]
    assert db.execute("SELECT count(*) FROM items WHERE id='kunai'").fetchone()[0] == 1


def test_official_catalog_updates_existing_database(db):
    db.execute("UPDATE items SET base_resistance=10, source_url=NULL WHERE id='metal_wire'")
    db.execute("UPDATE items SET base_resistance=15 WHERE id='kunai'")
    db.execute("UPDATE weapon_modes SET attack_bonus=99 WHERE id='kunai_thrown'")
    db.execute(
        "UPDATE character_items SET quantity=3 WHERE character_id='takeshi' AND item_id='kunai'"
    )
    db.commit()
    apply_data(db)
    state = load_equipment_state(db, "takeshi")
    assert by_item(state, "metal_wire").item.base_resistance == 40
    assert by_item(state, "kunai").item.base_resistance == 25
    assert by_item(state, "kunai").weapon_modes[0].attack_bonus == 2
    assert by_item(state, "kunai").quantity == 3
    before = db.total_changes
    apply_data(db)
    assert db.total_changes == before


def test_revised_catalog_counts_and_sources(db):
    for table, count in (("items", 30), ("weapon_modes", 7), ("character_items", 25)):
        assert db.execute(f"SELECT count(*) FROM {table}").fetchone()[0] == count
    state = load_equipment_state(db, "takeshi")
    assert by_item(state, "metal_wire").item.source_url.endswith("t=56")
    assert "alcance 1 grid" in by_item(state, "makibishi").item.description
    assert by_item(state, "bow").item.source_url.endswith("t=58")
    assert by_item(state, "shuriken").weapon_modes == ()
