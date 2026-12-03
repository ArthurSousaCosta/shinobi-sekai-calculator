"""Catálogo de setores, PVs setoriais e integração com armaduras."""

from contextlib import closing
from dataclasses import FrozenInstanceError
from fractions import Fraction
from pathlib import Path

import pytest
from pydantic import ValidationError

from shinobi_sekai.domain.character import Character, CharacterState
from shinobi_sekai.domain.rounding import round_half_up
from shinobi_sekai.domain.sector import (
    SECTOR_IDS,
    BodyState,
    SectorProfile,
    apply_sector_damage,
    prepare_area_damage,
    resolve_sector_impact,
    split_area_damage,
)
from shinobi_sekai.infrastructure.sqlite_database import connect_database, initialize_database
from shinobi_sekai.infrastructure.sqlite_repository import (
    load_character,
    load_equipment_state,
    load_sector_profiles,
)

SQL_DIR = Path(__file__).resolve().parents[1] / "database"
DATA_FILES = ("characters.sql", "equipment_catalog.sql", "inventory.sql", "sectors.sql")


def load_data(connection):
    connection.executescript("BEGIN IMMEDIATE;\n" + "\n".join(
        (SQL_DIR / "data" / name).read_text(encoding="utf-8") for name in DATA_FILES
    ))
    connection.commit()


@pytest.fixture
def db():
    with closing(connect_database(":memory:")) as connection:
        initialize_database(connection, SQL_DIR)
        load_data(connection)
        yield connection


@pytest.fixture
def body(db):
    return BodyState.from_character(load_character(db, "takeshi"), load_sector_profiles(db))


@pytest.mark.parametrize("character_id,expected", [
    ("takeshi", (230, 368, 138, 138, 138, 138)),
    ("sasame", (150, 240, 90, 90, 90, 90)),
])
def test_actual_sector_maxima(db, character_id, expected):
    body = BodyState.from_character(load_character(db, character_id), load_sector_profiles(db))
    assert tuple(s.profile.id for s in body.sectors) == SECTOR_IDS
    assert tuple(s.max_hp for s in body.sectors) == expected
    assert tuple(s.current_hp for s in body.sectors) == expected


@pytest.mark.parametrize("sector,fa,damage", [
    ("head", 50, 110), ("torso", 100, 75),
    ("left_arm", 80, 100), ("right_arm", 80, 100),
    ("left_leg", 80, 100), ("right_leg", 80, 100),
])
def test_official_factors(body, sector, fa, damage):
    profile = body.get(sector).profile
    assert profile.adjust_attack_force(100) == fa
    assert profile.adjust_damage(100) == damage


def test_fractional_factors_round_half_up(body):
    assert body.get("head").profile.adjust_damage(5) == 6
    assert body.get("torso").profile.adjust_damage(2) == 2
    assert body.get("head").profile.adjust_attack_force(5) == 3


@pytest.mark.parametrize("total", [0, 1, 240, 246, 0.1])
def test_equal_area_shares(total):
    shares = split_area_damage(total)
    assert tuple(shares) == SECTOR_IDS
    assert len(set(shares.values())) == 1
    assert sum(shares.values()) == Fraction(str(total))


@pytest.mark.parametrize("value", [-1, True, float("inf"), float("nan"), "1"])
def test_invalid_damage(body, value):
    with pytest.raises(ValueError):
        split_area_damage(value)
    with pytest.raises(ValueError):
        apply_sector_damage(body, {"head": value})


def test_partial_state_and_isolation(db, body):
    partial = BodyState.from_character(
        body.character, load_sector_profiles(db), current_hp={"head": 10, "left_arm": 0}
    )
    result = apply_sector_damage(partial, {"head": 4})
    assert result.state.get("head").current_hp == 6
    assert partial.get("head").current_hp == 10
    assert body.get("head").current_hp == 230
    assert partial.get("left_arm").depleted
    with pytest.raises(FrozenInstanceError):
        partial.get("head").current_hp = 9


@pytest.mark.parametrize("overrides", [{"head": 231}, {"head": -1}, {"unknown": 1}])
def test_invalid_initial_sector_hp(db, body, overrides):
    with pytest.raises(ValueError):
        BodyState.from_character(body.character, load_sector_profiles(db), current_hp=overrides)


def test_unknown_damage_sector(body):
    with pytest.raises(ValueError):
        apply_sector_damage(body, {"unknown": 1})


def test_max_hp_is_independent_of_general_hp(db, body):
    assert body.character.max_hp == 460
    assert sum(s.max_hp for s in body.sectors) == 1150
    result = apply_sector_damage(body, {"head": 30})
    assert result.state.character.max_hp == 460
    assert load_character(db, "takeshi") == body.character


def test_single_source_loss_ratio_not_cumulative(body):
    first = apply_sector_damage(body, {"head": 70})
    second = apply_sector_damage(first.state, {"head": 70})
    assert first.hits[0].loss_ratio == second.hits[0].loss_ratio == Fraction(7, 23)
    assert second.state.get("head").current_hp == 90


@pytest.mark.parametrize("sector,consequence", [
    ("head", "unconscious"), ("torso", "exhaustion"),
    ("left_arm", "unusable_limb"), ("right_arm", "unusable_limb"),
    ("left_leg", "unusable_limb"), ("right_leg", "unusable_limb"),
])
def test_zero_sector_and_no_repeated_damage(body, sector, consequence):
    maximum = body.get(sector).max_hp
    result = apply_sector_damage(body, {sector: maximum + 20})
    hit = result.hits[0]
    assert hit.requested_damage == maximum + 20
    assert hit.hp_lost == maximum and hit.remaining_hp == 0
    assert hit.zero_consequence == consequence
    again = apply_sector_damage(result.state, {sector: 50})
    assert again.hits[0].hp_lost == 0
    assert again.hits[0].zero_consequence is None


def test_area_does_not_redistribute_to_intact_sectors(body):
    initial = apply_sector_damage(body, {"left_arm": 138}).state
    area = apply_sector_damage(initial, split_area_damage(240))
    assert area.state.get("left_arm").current_hp == 0
    assert area.state.get("right_arm").current_hp == 98
    assert area.total_sector_hp_lost == 200


@pytest.mark.parametrize("damage,expected_bd", [(240, 25), (246, 0)])
def test_area_armor_integration(db, body, damage, expected_bd):
    equipment = load_equipment_state(db, "takeshi")
    shares = split_area_damage(damage)
    result = resolve_sector_impact(
        body, equipment, character_state=CharacterState.from_character(body.character),
        damage_after_di_by_sector=shares,
    )
    assert result.body.total_sector_hp_lost == damage
    assert result.armor.state.armor_bd == expected_bd
    assert len(result.armor.destroyed_ids) == (0 if expected_bd else 4)
    assert load_equipment_state(db, "takeshi").armor_bd == 25
    assert body.get("head").current_hp == 230


def test_post_di_damage_used_for_both(db, body):
    equipment = load_equipment_state(db, "takeshi")
    result = resolve_sector_impact(
        body, equipment, character_state=CharacterState.from_character(body.character),
        damage_after_di_by_sector={"torso": 20},
    )
    assert result.body.state.get("torso").current_hp == 348
    assert result.armor.state.armor_bd == 25
    assert result.general_hp_lost == 20


def test_both_arms_use_one_armor(db, body):
    equipment = load_equipment_state(db, "takeshi")
    shares = {"left_arm": 41, "right_arm": 41}
    result = resolve_sector_impact(
        body, equipment, character_state=CharacterState.from_character(body.character),
        damage_after_di_by_sector=shares,
    )
    assert len(result.armor.destroyed_ids) == 1
    assert result.armor.state.armor_bd == 20
    assert result.body.state.get("left_arm").current_hp == 97
    assert result.body.state.get("right_arm").current_hp == 97


def test_mismatched_character(db, body):
    with pytest.raises(ValueError, match="distintos"):
        resolve_sector_impact(
            body, load_equipment_state(db, "sasame"),
            character_state=CharacterState.from_character(body.character),
            damage_after_di_by_sector={},
        )


def test_invalid_impact_target(db, body):
    with pytest.raises(ValueError, match="Setor desconhecido"):
        resolve_sector_impact(
            body, load_equipment_state(db, "takeshi"),
            character_state=CharacterState.from_character(body.character),
            damage_after_di_by_sector={"unknown": 1},
        )


def test_missing_sector_catalog():
    with closing(connect_database(":memory:")) as connection:
        initialize_database(connection, SQL_DIR)
        with pytest.raises(ValueError, match="seis setores"):
            load_sector_profiles(connection)


def test_missing_slot_mapping(db):
    db.execute("DELETE FROM armor_slot_sectors WHERE sector_id='right_arm'")
    with pytest.raises(ValueError, match="Mapeamento"):
        load_sector_profiles(db)


def test_incomplete_and_duplicate_profiles(db, body):
    profiles = load_sector_profiles(db)
    for invalid in (profiles[:-1], (*profiles[:-1], profiles[0])):
        with pytest.raises(ValueError, match="seis setores"):
            BodyState.from_character(body.character, invalid)


@pytest.mark.parametrize("overrides", [
    {"hp_ratio": 0}, {"hp_ratio": 1.1}, {"fa_multiplier": -1},
    {"damage_multiplier": float("inf")}, {"name": " "},
])
def test_invalid_profiles(body, overrides):
    profile = body.get("head").profile
    with pytest.raises(ValidationError):
        SectorProfile.model_validate({**profile.model_dump(), **overrides})


def test_repeatable_load_preserves_local_data(db):
    db.execute("UPDATE sectors SET name='Cabeça revisada' WHERE id='head'")
    db.commit()
    before = db.total_changes
    load_data(db)
    assert db.total_changes == before
    assert db.execute("SELECT count(*) FROM sectors").fetchone()[0] == 6
    assert db.execute("SELECT count(*) FROM armor_slot_sectors").fetchone()[0] == 6
    assert db.execute("SELECT name FROM sectors WHERE id='head'").fetchone()[0] == (
        "Cabeça revisada"
    )
    assert not db.execute("PRAGMA foreign_key_check").fetchall()


@pytest.mark.parametrize("value,expected", [
    (0, 0), (0.49, 0), (0.5, 1), (10.4, 10), (10.5, 11),
    (11.5, 12), (12.5, 13), (Fraction(5, 2), 3), (Fraction(50, 3), 17),
])
def test_official_rounding(value, expected):
    assert round_half_up(value) == expected


@pytest.mark.parametrize("value", [-1, True, float("inf"), float("nan"), "1"])
def test_invalid_rounding_input(value):
    with pytest.raises(ValueError):
        round_half_up(value)


def test_round_maximum_sector_hp(body):
    character = Character.model_validate({**body.character.model_dump(), "max_hp": 105})
    assert body.get("head").profile.maximum_hp(character) == 53
    assert body.get("left_arm").profile.maximum_hp(character) == 32


def test_area_all_multipliers_before_di(body):
    assert prepare_area_damage(body, 240) == {
        "head": 44, "torso": 30, "left_arm": 40, "right_arm": 40,
        "left_leg": 40, "right_leg": 40,
    }
    assert prepare_area_damage(body, 100) == {
        "head": 18, "torso": 13, "left_arm": 17, "right_arm": 17,
        "left_leg": 17, "right_leg": 17,
    }


def test_overkill_general_hp_limited_by_sector(db, body):
    partial = BodyState.from_character(
        body.character, load_sector_profiles(db), current_hp={"left_arm": 10},
    )
    initial = CharacterState.from_character(body.character, current_hp=200)
    equipment = load_equipment_state(db, "takeshi")
    result = resolve_sector_impact(
        partial, equipment, character_state=initial, damage_after_di_by_sector={"left_arm": 50},
    )
    assert result.general_hp_lost == 10
    assert result.character_state.current_hp == 190
    assert result.body.state.get("left_arm").current_hp == 0
    assert result.armor.state.armor_bd == 20
    assert initial.current_hp == 200 and partial.get("left_arm").current_hp == 10
    assert equipment.armor_bd == 25


def test_general_hp_never_negative(db, body):
    initial = CharacterState.from_character(body.character, current_hp=5)
    result = resolve_sector_impact(
        body, load_equipment_state(db, "takeshi"), character_state=initial,
        damage_after_di_by_sector={"torso": 20},
    )
    assert result.general_hp_lost == 5
    assert result.character_state.current_hp == 0
    assert result.body.total_sector_hp_lost == 20


@pytest.mark.parametrize("damage,bd", [(40, 25), (40.49, 25), (40.5, 15), (41, 15)])
def test_round_final_damage_before_armor_comparison(db, body, damage, bd):
    result = resolve_sector_impact(
        body, load_equipment_state(db, "takeshi"),
        character_state=CharacterState.from_character(body.character),
        damage_after_di_by_sector={"torso": damage},
    )
    assert result.armor.state.armor_bd == bd
    assert result.general_hp_lost == round_half_up(damage)


def test_area_integrated_after_di(db, body):
    prepared = prepare_area_damage(body, 240)
    # DI já apurada pelo chamador; 44 na cabeça passa a 40, não quebra o Elmo.
    prepared["head"] -= 4
    result = resolve_sector_impact(
        body, load_equipment_state(db, "takeshi"),
        character_state=CharacterState.from_character(body.character),
        damage_after_di_by_sector=prepared,
    )
    assert result.armor.state.armor_bd == 25
    assert result.general_hp_lost == 230
    assert result.character_state.current_hp == 230
