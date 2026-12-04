"""Precisão: catálogo oficial, exceções e integração FA/elemental."""

from contextlib import closing
from dataclasses import replace
from fractions import Fraction
from pathlib import Path

import pytest

from shinobi_sekai.domain.attack import AttackRequest, AttackResult, generate_attack_force
from shinobi_sekai.domain.elemental import ElementalForce, resolve_elemental_interaction
from shinobi_sekai.domain.precision import (
    PrecisionRequest,
    apply_sector_precision,
    resolve_attack_precision,
)
from shinobi_sekai.domain.status import ConditionsState
from shinobi_sekai.infrastructure.sqlite_database import connect_database, initialize_database
from shinobi_sekai.infrastructure.sqlite_repository import (
    load_character,
    load_character_abilities,
    load_effects,
    load_elemental_catalog,
    load_equipment_state,
    load_sector_profiles,
    load_status_catalog,
)

SQL = Path(__file__).resolve().parents[1] / "database"


@pytest.fixture
def db():
    with closing(connect_database(":memory:")) as connection:
        initialize_database(connection, SQL)
        for name in ("characters", "equipment_catalog", "inventory", "sectors", "jutsus",
                     "effects", "statuses", "block_profiles", "elemental_interactions"):
            connection.executescript((SQL / "data" / f"{name}.sql").read_text(encoding="utf-8"))
        yield connection


@pytest.fixture
def profiles(db):
    return load_sector_profiles(db)


def make_attack(fa=149, damage_force=149, **kwargs):
    return replace(AttackResult("damage", fa, Fraction(fa), damage_force, Fraction(0),
                                None, False, (), ()), **kwargs)


@pytest.mark.parametrize("kind", ["single", "expansive"])
@pytest.mark.parametrize("sector,factor,expected", [
    ("head", Fraction(1, 2), 75), ("torso", Fraction(1), 149),
    ("left_arm", Fraction(4, 5), 119), ("right_arm", Fraction(4, 5), 119),
    ("left_leg", Fraction(4, 5), 119), ("right_leg", Fraction(4, 5), 119),
])
def test_all_sectors(profiles, kind, sector, factor, expected):
    result = apply_sector_precision(149, profiles, PrecisionRequest(kind, sector))
    assert result.fa == expected
    assert result.exact_fa == 149 * factor
    assert result.multiplier == factor
    assert result.original_fa == 149 and result.sector == sector
    assert result.targets_character


@pytest.mark.parametrize("kind", ["single", "expansive"])
def test_default_torso(profiles, kind):
    result = apply_sector_precision(149, profiles, PrecisionRequest(kind))
    assert result.sector == "torso" and result.fa == 149
    assert "padrão" in result.reason


@pytest.mark.parametrize("kind,distance", [("area", None), ("genjutsu", None),
                                           ("ranged_counter", 1)])
def test_exceptions(profiles, kind, distance):
    result = apply_sector_precision(149, profiles, PrecisionRequest(kind, distance_grids=distance))
    assert result.fa == 149 and result.multiplier == 1 and result.sector is None
    assert result.targets_character == (kind != "ranged_counter")


@pytest.mark.parametrize("kind,sector,distance", [
    ("wrong", None, None), ("single", "wrong", None), ("area", "head", None),
    ("genjutsu", "head", None), ("ranged_counter", "head", 2),
    ("ranged_counter", None, 0), ("ranged_counter", None, None),
    ("single", None, -1), ("single", None, True), ("single", None, 1.5),
])
def test_invalid_request(kind, sector, distance):
    with pytest.raises(ValueError):
        PrecisionRequest(kind, sector, distance)


@pytest.mark.parametrize("fa", [-1, True, 1.5])
def test_invalid_force(profiles, fa):
    with pytest.raises(ValueError):
        apply_sector_precision(fa, profiles, PrecisionRequest("single"))


def test_catalog_incomplete(profiles):
    with pytest.raises(ValueError):
        apply_sector_precision(149, profiles[:-1], PrecisionRequest("single"))


def test_catalog_not_hardcoded(profiles):
    changed = tuple(p.model_copy(update={"fa_multiplier": 0.6}) if p.id == "head"
                    else p for p in profiles)
    assert apply_sector_precision(100, changed, PrecisionRequest("single", "head")).fa == 60


def test_zero_and_high_force(profiles):
    request = PrecisionRequest("single", "head")
    assert apply_sector_precision(0, profiles, request).fa == 0
    assert apply_sector_precision(1001, profiles, request).fa == 501


def attack_from_db(db, character, request):
    return generate_attack_force(
        load_character(db, character), load_equipment_state(db, character),
        load_character_abilities(db, character), ConditionsState(character),
        load_status_catalog(db), load_effects(db), request,
    )


def test_tensaigiri_seiryuken_integration(db, profiles):
    equipment = load_equipment_state(db, "takeshi")
    entry = next(i for i in equipment.items if i.item.id == "naginata")
    attack = attack_from_db(db, "takeshi", AttackRequest(
        "jutsu", jutsu_id="tensaigiri", inventory_id=entry.id,
        weapon_mode_id="naginata_cut", active_jutsu_ids=frozenset({"seiryuken"}),
        imbued_inventory_id=entry.id,
    ))
    result = resolve_attack_precision(attack, profiles, PrecisionRequest("expansive", "head"))
    assert attack.fa == 149 and result.fa == result.damage_force == 75
    assert result.attack is attack and result.elemental_bonus == 0


def test_elemental_then_precision(db, profiles):
    attack = attack_from_db(db, "takeshi", AttackRequest("jutsu", jutsu_id="housenka"))
    other = attack_from_db(db, "sasame", AttackRequest("jutsu", jutsu_id="kamaitachi"))
    clash = resolve_elemental_interaction(
        ElementalForce("attack", attack.fa, "katon", 1),
        ElementalForce("attack", other.fa, "fuuton", 1),
        load_elemental_catalog(db), confronts=True,
    )
    left = resolve_attack_precision(attack, profiles, PrecisionRequest("single", "head"),
                                    elemental=clash, side="left")
    right = resolve_attack_precision(other, profiles, PrecisionRequest("single", "right_arm"),
                                     elemental=clash, side="right")
    assert left.precision.original_fa == 57 and left.fa == left.damage_force == 29
    assert right.fa == right.damage_force == 44
    assert left.elemental_bonus == 3 and right.elemental_bonus == 0
    assert attack.fa == 54 and other.fa == 55


def test_counter_keeps_full_adjusted_fa(db, profiles):
    attack = make_attack(54, 54, element_id="katon")
    clash = resolve_elemental_interaction(
        ElementalForce("attack", 54, "katon", 1), ElementalForce("attack", 55, "fuuton", 1),
        load_elemental_catalog(db), confronts=True,
    )
    result = resolve_attack_precision(attack, profiles,
                                      PrecisionRequest("ranged_counter", distance_grids=2),
                                      elemental=clash, side="left")
    assert result.fa == 57 and not result.precision.targets_character


def test_damage_bonus_not_multiplied(profiles):
    attack = make_attack(100, 100, damage_bonus=Fraction(50))
    result = resolve_attack_precision(attack, profiles, PrecisionRequest("single", "head"))
    assert result.damage_bonus == 50
    assert result.fa == result.damage_force == 50


def test_kikousen_attack_bonus_receives_precision(db, profiles):
    attack = attack_from_db(db, "sasame", AttackRequest(
        "jutsu", jutsu_id="kikousen", facts={"caster_in_ionic_area": False},
    ))
    result = resolve_attack_precision(attack, profiles, PrecisionRequest("single", "head"))
    assert result.damage_bonus == 0
    assert result.fa == result.damage_force == 75


def test_hit_only_does_not_create_damage(profiles):
    attack = make_attack(75, None, force_kind="hit_only")
    result = resolve_attack_precision(attack, profiles, PrecisionRequest("single", "head"))
    assert result.fa == 38 and result.damage_force is None


def test_hit_bonus_separate(profiles):
    attack = make_attack(90, 60)
    result = resolve_attack_precision(attack, profiles, PrecisionRequest("single", "head"))
    assert result.fa == 45 and result.damage_force == 30


def test_genjutsu_not_reduced(db, profiles):
    attack = attack_from_db(db, "takeshi", AttackRequest(
        "jutsu", jutsu_id="kagami", distance_grids=2,
    ))
    result = resolve_attack_precision(attack, profiles, PrecisionRequest("genjutsu"))
    assert result.fa == attack.fa and result.damage_force is None
    with pytest.raises(ValueError):
        resolve_attack_precision(attack, profiles, PrecisionRequest("single", "head"))


def test_area_requires_area_mode(db, profiles):
    attack = attack_from_db(db, "sasame", AttackRequest("jutsu", jutsu_id="goukakyuu"))
    assert attack.area_tag
    assert resolve_attack_precision(attack, profiles, PrecisionRequest("area")).fa == attack.fa
    with pytest.raises(ValueError):
        resolve_attack_precision(attack, profiles, PrecisionRequest("single", "head"))


def test_reject_wrong_elemental_side(db, profiles):
    clash = resolve_elemental_interaction(
        ElementalForce("attack", 100, "katon", 4), ElementalForce("defense", 100, "suiton", 1),
        load_elemental_catalog(db), confronts=True,
    )
    attack = make_attack(100, 100, element_id="katon")
    request = PrecisionRequest("single", "head")
    for args in ({"elemental": clash}, {"side": "left"}, {"elemental": clash, "side": "right"}):
        with pytest.raises(ValueError):
            resolve_attack_precision(attack, profiles, request, **args)
    with pytest.raises(ValueError):
        resolve_attack_precision(replace(attack, fa=99), profiles, request,
                                 elemental=clash, side="left")
    with pytest.raises(ValueError):
        resolve_attack_precision(replace(attack, element_id="fuuton"), profiles, request,
                                 elemental=clash, side="left")
