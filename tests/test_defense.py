"""Geração de FD com o catálogo real e snapshots imutáveis."""

import sqlite3
from contextlib import closing
from dataclasses import replace
from fractions import Fraction
from pathlib import Path

import pytest

from shinobi_sekai.domain.defense import (
    ActiveDefenseBonus,
    DefenseRequest,
    generate_defense_force,
)
from shinobi_sekai.domain.effect import EffectError
from shinobi_sekai.domain.equipment import BlockProfile, EquipmentState, InventoryItem, Item
from shinobi_sekai.domain.status import ConditionInstance, ConditionsState
from shinobi_sekai.infrastructure.sqlite_database import connect_database, initialize_database
from shinobi_sekai.infrastructure.sqlite_repository import (
    load_armor_categories,
    load_character,
    load_character_abilities,
    load_effects,
    load_equipment_state,
    load_status_catalog,
)

SQL = Path(__file__).resolve().parents[1] / "database"


@pytest.fixture
def db():
    with closing(connect_database(":memory:")) as connection:
        initialize_database(connection, SQL)
        for name in ("characters", "equipment_catalog", "inventory", "sectors", "jutsus",
                     "effects", "statuses", "block_profiles"):
            connection.executescript((SQL / "data" / f"{name}.sql").read_text(encoding="utf-8"))
        yield connection


def snapshots(db, char="takeshi", ref=None, statuses=()):
    character = load_character(db, char)
    if ref is not None:
        character = character.model_copy(update={"reflexes": ref})
    state = ConditionsState(char, entries=tuple(
        ConditionInstance(f"s{i}", "status", s, 1) for i, s in enumerate(statuses)
    ))
    return (character, load_equipment_state(db, char), load_character_abilities(db, char),
            state, load_status_catalog(db), load_effects(db), load_armor_categories(db))


def defense(db, kind, char="takeshi", ref=None, statuses=(), **kwargs):
    return generate_defense_force(*snapshots(db, char, ref, statuses),
                                  DefenseRequest(kind, plausible=True, **kwargs))


@pytest.mark.parametrize("char,ref,kind,expected,pa", [
    ("takeshi", 0, "dodge", 20, 2), ("takeshi", 0, "block", 25, 0),
    ("takeshi", 0, "unconscious", 25, 0), ("takeshi", 0, "genjutsu", 66, 0),
    ("sasame", 0, "dodge", 0, 1), ("sasame", 0, "block", 0, 0),
    ("sasame", 0, "unconscious", 0, 0), ("sasame", 0, "genjutsu", 48, 0),
    ("takeshi", 60, "dodge", 68, 2), ("takeshi", 60, "block", 55, 0),
    ("takeshi", 60, "unconscious", 45, 0), ("takeshi", 60, "genjutsu", 86, 0),
    ("sasame", 121, "block", 61, 0), ("sasame", 150, "dodge", 150, 1),
])
def test_basic(db, char, ref, kind, expected, pa):
    result = defense(db, kind, char, ref)
    assert result.fd == expected and result.pa_cost == pa
    assert result.pending


@pytest.mark.parametrize("kind", ["dodge", "block"])
def test_no_double_armor(db, kind):
    args = snapshots(db, ref=60)
    active = generate_defense_force(*args, DefenseRequest(kind, plausible=True))
    di = generate_defense_force(*args, DefenseRequest("unconscious"), prior_active=active)
    assert len(active.counted_armor_ids) == 4
    assert di.fd == 20 and not di.counted_armor_ids
    assert generate_defense_force(*args, DefenseRequest("unconscious")).fd == 45


def test_prior_invalid(db):
    prior = defense(db, "block", char="sasame")
    with pytest.raises(EffectError):
        generate_defense_force(*snapshots(db), DefenseRequest("unconscious"), prior_active=prior)


def test_prior_genjutsu_invalid(db):
    prior = defense(db, "genjutsu")
    with pytest.raises(EffectError):
        generate_defense_force(*snapshots(db), DefenseRequest("unconscious"), prior_active=prior)


@pytest.mark.parametrize("item,mode", [
    ("naginata", "naginata_cut"), ("naginata", "naginata_thrust"),
    ("kiragi", "kiragi_cut"), ("kunai", "kunai_wielded"),
    ("bow", "bow_shot"), ("shuriken", None),
])
def test_weapon_without_bd_cannot_block(db, item, mode):
    entry = next(i for i in load_equipment_state(db, "takeshi").items if i.item.id == item)
    with pytest.raises(EffectError, match="sem BD"):
        defense(db, "block", ref=60, inventory_id=entry.id, weapon_mode_id=mode)


def add_synthetic_weapon_profile(db):
    # Perfil exclusivamente sintético: não altera o catálogo oficial versionado.
    db.execute("INSERT INTO block_profiles VALUES ('naginata', 7, 1.5, 0, NULL)")
    return next(i for i in load_equipment_state(db, "takeshi").items if i.item.id == "naginata")


@pytest.mark.parametrize("mode", [None, "naginata_cut", "naginata_thrust"])
def test_explicit_weapon_bd(db, mode):
    entry = add_synthetic_weapon_profile(db)
    result = defense(db, "block", ref=60, inventory_id=entry.id, weapon_mode_id=mode)
    assert result.fd == 62 and result.pa_cost == Fraction(3, 2)
    assert ("item", "naginata") in result.counted_specific_sources


@pytest.mark.parametrize("shield,bd,area", [("buckler", 3, False),
                                          ("small_shield", 20, True), ("aegis", 35, True)])
def test_shield(db, shield, bd, area):
    args = list(snapshots(db, ref=60))
    entry = InventoryItem(id=999, character_id="takeshi",
                          item=Item(id=shield, name=shield, category="equipment"),
                          block_profile=BlockProfile(
                              item_id=shield, defense_bonus=bd, pa_cost=1, area_allowed=area))
    args[1] = EquipmentState(character_id="takeshi", items=args[1].items + (entry,))
    result = generate_defense_force(*args, DefenseRequest(
        "block", inventory_id=999, plausible=True, area_attack=area))
    assert result.fd == 55 + bd and result.pa_cost == 1
    assert result.armor_category == "heavy"


@pytest.mark.parametrize("status", ["surprised", "paralyzed"])
@pytest.mark.parametrize("kind", ["block", "dodge"])
def test_forbidden_active(db, status, kind):
    with pytest.raises(EffectError):
        defense(db, kind, statuses=(status,))
    assert defense(db, "unconscious", statuses=(status,)).fd == 25


def test_dodge_exhausted(db):
    result = defense(db, "dodge", char="sasame", ref=100, statuses=("exhausted",))
    assert result.fd == 50 and result.pa_cost == 2


def test_dodge_multiple_grids(db):
    result = defense(db, "dodge", ref=60, dodge_grids=3)
    assert result.fd == 68 and result.pa_cost == 6


def test_knocked_down_no_grid(db):
    with pytest.raises(EffectError):
        defense(db, "dodge", statuses=("knocked_down",), dodge_grids=1)
    assert defense(db, "dodge", char="sasame", statuses=("knocked_down",)).pa_cost == 2


@pytest.mark.parametrize("kind", ["dodge", "block"])
def test_plausibility_required(db, kind):
    with pytest.raises(EffectError):
        generate_defense_force(*snapshots(db), DefenseRequest(kind))


def test_area_dodge(db):
    with pytest.raises(EffectError):
        defense(db, "dodge", area_attack=True)
    assert defense(db, "dodge", area_attack=True, area_avoidable=True).fd == 20


def test_hiraishin(db):
    result = defense(db, "dodge", char="sasame", ref=60, jutsu_id="hiraishin",
                     hiraishin_valid_seal=True, hiraishin_standard_dodge=True)
    assert result.fd == 120 and result.pa_cost == 2
    assert ("jutsu", "hiraishin") in result.counted_specific_sources


@pytest.mark.parametrize("seal,standard", [(False, True), (True, False), (None, True)])
def test_hiraishin_requires_context(db, seal, standard):
    with pytest.raises(EffectError):
        defense(db, "dodge", char="sasame", jutsu_id="hiraishin",
                hiraishin_valid_seal=seal, hiraishin_standard_dodge=standard)


def test_hiraishin_not_learned(db):
    with pytest.raises(EffectError):
        defense(db, "dodge", jutsu_id="hiraishin", hiraishin_valid_seal=True,
                hiraishin_standard_dodge=True)


def test_blindness(db):
    with pytest.raises(EffectError):
        defense(db, "dodge", statuses=("blindness",))
    result = defense(db, "dodge", char="sasame", ref=60, jutsu_id="hiraishin",
                     statuses=("blindness",), blindness="suppress_base",
                     hiraishin_valid_seal=True, hiraishin_standard_dodge=True)
    assert result.fd == 60 and not result.counted_specific_sources


def test_active_specific_not_doubled(db):
    args = snapshots(db, ref=60)
    req = DefenseRequest("block", plausible=True, active_jutsu_ids=frozenset({"sharingan"}),
                         resolved_active_bonuses=(ActiveDefenseBonus(("jutsu", "sharingan"), 8),))
    # Valor sintético fornecido pelo resolvedor; não atribui BD oficial ao Sharingan.
    result = generate_defense_force(*args, req)
    di = generate_defense_force(*args, replace(req, kind="unconscious"), prior_active=result)
    assert result.fd == 63 and di.fd == 20


def test_unowned_bonus(db):
    with pytest.raises(EffectError):
        defense(db, "block", resolved_active_bonuses=(
            ActiveDefenseBonus(("jutsu", "sharingan"), 8),))


def test_invalid_snapshot(db):
    args = list(snapshots(db))
    args[3] = ConditionsState("sasame")
    with pytest.raises(EffectError):
        generate_defense_force(*args, DefenseRequest("unconscious"))


def test_destroyed_weapon_rejected(db):
    args = list(snapshots(db))
    entry = next(i for i in args[1].items if i.item.id == "naginata")
    args[1] = EquipmentState(character_id="takeshi", items=tuple(
        i.destroyed() if i.id == entry.id else i for i in args[1].items
    ))
    with pytest.raises(EffectError):
        generate_defense_force(*args, DefenseRequest(
            "block", inventory_id=entry.id, weapon_mode_id="naginata_cut", plausible=True,
        ))


def test_blind_weapon_suppression(db):
    entry = add_synthetic_weapon_profile(db)
    result = defense(db, "block", ref=60, inventory_id=entry.id, weapon_mode_id="naginata_cut",
                     statuses=("blindness",), blindness="suppress_base")
    assert result.fd == 55 and result.pa_cost == Fraction(3, 2)


def test_buckler_not_area(db):
    args = list(snapshots(db))
    entry = InventoryItem(id=999, character_id="takeshi",
                          item=Item(id="buckler", name="Broquel", category="equipment"),
                          block_profile=BlockProfile(
                              item_id="buckler", defense_bonus=3, pa_cost=1, area_allowed=False))
    args[1] = EquipmentState(character_id="takeshi", items=args[1].items + (entry,))
    with pytest.raises(EffectError):
        generate_defense_force(*args, DefenseRequest(
            "block", inventory_id=999, plausible=True, area_attack=True,
        ))


def test_blind_shield_retained(db):
    args = list(snapshots(db, ref=60, statuses=("blindness",)))
    entry = InventoryItem(id=999, character_id="takeshi",
                          item=Item(id="small_shield", name="Escudo", category="equipment"),
                          block_profile=BlockProfile(
                              item_id="small_shield", defense_bonus=20, pa_cost=1,
                              area_allowed=True))
    args[1] = EquipmentState(character_id="takeshi", items=args[1].items + (entry,))
    result = generate_defense_force(*args, DefenseRequest(
        "block", inventory_id=999, plausible=True, blindness="suppress_base",
    ))
    assert result.fd == 75


def test_no_second_block_equipment(db):
    entry = add_synthetic_weapon_profile(db)
    args = list(snapshots(db, ref=60))
    shield = InventoryItem(
        id=999, character_id="takeshi", is_equipped=True,
        item=Item(id="buckler", name="Broquel", category="equipment"),
        block_profile=BlockProfile(
            item_id="buckler", defense_bonus=3, pa_cost=1, area_allowed=False),
    )
    args[1] = EquipmentState(character_id="takeshi", items=args[1].items + (shield,))
    with pytest.raises(EffectError):
        generate_defense_force(*args, DefenseRequest(
            "block", inventory_id=entry.id, plausible=True,
            resolved_active_bonuses=(ActiveDefenseBonus(("item", "buckler"), 3),),
        ))


def test_real_catalog_only_shields(db):
    rows = db.execute("SELECT item_id, defense_bonus FROM block_profiles ORDER BY item_id")
    assert [tuple(r) for r in rows] == [("aegis", 35), ("buckler", 3), ("small_shield", 20)]


def test_block_profile_loads_from_db(db):
    db.execute("INSERT INTO character_items (character_id,item_id) VALUES ('takeshi','buckler')")
    entry = next(i for i in load_equipment_state(db, "takeshi").items if i.item.id == "buckler")
    result = defense(db, "block", inventory_id=entry.id, ref=60)
    assert result.fd == 58 and result.pa_cost == 1


def test_hiraishin_heavy_includes_dodge(db):
    db.execute("UPDATE character_items SET is_destroyed=0 WHERE character_id='sasame'")
    result = defense(db, "dodge", char="sasame", jutsu_id="hiraishin",
                     hiraishin_valid_seal=True, hiraishin_standard_dodge=True)
    assert result.armor_category == "heavy" and result.pa_cost == 2


def test_migrate_v4_to_current(db):
    db.execute("DROP TABLE elemental_interactions")
    db.execute("DROP TABLE block_profiles")
    db.execute("PRAGMA user_version=4")
    db.commit()
    previous = [tuple(r) for r in db.execute("SELECT * FROM character_items ORDER BY id")]
    assert not initialize_database(db, SQL)
    assert db.execute("PRAGMA user_version").fetchone()[0] == 6
    assert previous == [tuple(r) for r in db.execute("SELECT * FROM character_items ORDER BY id")]
    assert not initialize_database(db, SQL)


@pytest.mark.parametrize("item,bd,pa,area", [
    ("steel_helmet", 5, 1, 0), ("unknown", 5, 1, 0),
    ("naginata", 0, 1, 0), ("naginata", -1, 1, 0),
    ("naginata", 5, -1, 0), ("naginata", 5, 1, 2),
])
def test_block_profile_invalid(db, item, bd, pa, area):
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("INSERT INTO block_profiles VALUES (?, ?, ?, ?, NULL)", (item, bd, pa, area))
