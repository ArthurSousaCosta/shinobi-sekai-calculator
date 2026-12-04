"""Integração de crítico, precisão e distribuição setorial sem aplicar DI."""

from contextlib import closing
from dataclasses import replace
from fractions import Fraction
from pathlib import Path

import pytest

from shinobi_sekai.domain.attack import AttackRequest, generate_attack_force
from shinobi_sekai.domain.contest import (
    ContestAttack,
    compare_attack_defense,
    compare_attacks,
    resolve_attack_defense,
)
from shinobi_sekai.domain.critical import resolve_critical_hit
from shinobi_sekai.domain.damage import prepare_sector_damage, resolve_sector_damage
from shinobi_sekai.domain.precision import PrecisionRequest, resolve_attack_precision
from shinobi_sekai.domain.sector import SECTOR_IDS, BodyState, prepare_area_damage
from shinobi_sekai.domain.status import ConditionsState
from shinobi_sekai.infrastructure.sqlite_database import connect_database, initialize_database
from shinobi_sekai.infrastructure.sqlite_repository import (
    load_character,
    load_character_abilities,
    load_effects,
    load_equipment_state,
    load_sector_profiles,
    load_status_catalog,
)

SQL = Path(__file__).resolve().parents[1] / "database"


@pytest.fixture(scope="module")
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


def critical(fa=100, fd=0, kind="single", *, allowed=True, bonus=0):
    contest = compare_attack_defense(ContestAttack(fa, kind, fa, Fraction(bonus)), fd,
                                     defense_kind="block" if fd else "none")
    return resolve_critical_hit(contest.residual, critical_allowed=allowed)


@pytest.mark.parametrize("sector,hp,equipment", [
    ("head", 220, 110), ("torso", 150, 75),
    ("left_arm", 200, 100), ("right_arm", 200, 100),
    ("left_leg", 200, 100), ("right_leg", 200, 100),
])
@pytest.mark.parametrize("kind", ["single", "expansive"])
def test_localized_critical(profiles, sector, hp, equipment, kind):
    result = prepare_sector_damage(critical(kind=kind), profiles, sector=sector)
    assert result.hp_damage_by_sector == {sector: hp}
    assert result.equipment_damage_by_sector == {sector: equipment}
    assert result.total_hp_damage == hp
    assert result.total_equipment_damage == equipment


@pytest.mark.parametrize("sector,expected", [
    ("head", 39), ("torso", 26), ("left_arm", 35), ("right_arm", 35),
    ("left_leg", 35), ("right_leg", 35),
])
def test_without_critical_round_half_up(profiles, sector, expected):
    result = prepare_sector_damage(critical(100, 65), profiles, sector=sector)
    assert result.hp_damage_by_sector == {sector: expected}
    assert result.equipment_damage_by_sector == {sector: expected}


def test_default_torso(profiles):
    result = prepare_sector_damage(critical(100, 60), profiles)
    assert result.hp_damage_by_sector == {"torso": 30}


def test_official_critical_head_example(profiles):
    result = prepare_sector_damage(critical(50, 15), profiles, sector="head")
    assert result.hp_damage_by_sector == {"head": 77}
    assert result.equipment_damage_by_sector == {"head": 39}
    portion = result.portions[0]
    assert portion.exact_hp_damage == 77
    assert portion.exact_equipment_damage == Fraction(77, 2)


@pytest.mark.parametrize("damage,head,torso,limb,total", [
    (100, 18, 13, 17, 99), (120, 22, 15, 20, 117),
    (6, 1, 1, 1, 6), (1, 0, 0, 0, 0), (3, 1, 0, 1, 5),
    (60, 11, 8, 10, 59),
])
def test_area_exact_split(profiles, db, damage, head, torso, limb, total):
    result = prepare_sector_damage(critical(damage, kind="area"), profiles)
    expected = dict.fromkeys(SECTOR_IDS, limb) | {"head": head, "torso": torso}
    assert result.hp_damage_by_sector == result.equipment_damage_by_sector == expected
    assert all(p.hp_share == Fraction(damage, 6) for p in result.portions)
    assert result.total_hp_damage == total
    body = BodyState.from_character(load_character(db, "takeshi"), profiles)
    assert result.hp_damage_by_sector == prepare_area_damage(body, damage)


def test_area_residual_and_bonus_distributed_once(profiles):
    result = prepare_sector_damage(critical(100, 40, "area", bonus=30), profiles)
    assert all(p.hp_share == 15 for p in result.portions)
    assert result.hp_damage_by_sector == dict.fromkeys(SECTOR_IDS, 15) | {
        "head": 17, "torso": 11,
    }


def test_bonus_is_not_doubled(profiles):
    result = prepare_sector_damage(critical(100, 30, bonus=50), profiles, sector="torso")
    assert result.hp_damage_by_sector == {"torso": 143}
    assert result.equipment_damage_by_sector == {"torso": 90}


@pytest.mark.parametrize("kind", ["single", "expansive", "area"])
def test_miss_empty_maps(profiles, kind):
    result = prepare_sector_damage(critical(100, 100, kind), profiles)
    assert result.portions == ()
    assert result.hp_damage_by_sector == result.equipment_damage_by_sector == {}


def test_counter_not_character_damage(profiles):
    clash = compare_attacks(ContestAttack(100, "ranged_counter", 100),
                            ContestAttack(20, "single", 20), distance_grids=2, encounters=True)
    assert prepare_sector_damage(resolve_critical_hit(clash.left), profiles).portions == ()


def test_unresolved_hit_only_rejected(profiles):
    contest = compare_attack_defense(ContestAttack(100, "single", None))
    with pytest.raises(ValueError, match="especial"):
        prepare_sector_damage(resolve_critical_hit(contest.residual), profiles)


def test_explicit_special_common_damage(profiles):
    contest = compare_attack_defense(ContestAttack(100, "single", None))
    result = resolve_critical_hit(contest.residual, critical_allowed=False, resolved_damage=10)
    assert prepare_sector_damage(result, profiles, sector="head").total_hp_damage == 11


@pytest.mark.parametrize("kind,sector", [("area", "head"), ("single", "unknown")])
def test_invalid_target(profiles, kind, sector):
    with pytest.raises(ValueError):
        prepare_sector_damage(critical(kind=kind), profiles, sector=sector)


def test_invalid_catalog(profiles):
    with pytest.raises(ValueError):
        prepare_sector_damage(critical(), profiles[:-1])


def test_area_cannot_contain_critical(profiles):
    result = replace(critical(kind="area"), is_critical=True, critical_extra=Fraction(100))
    with pytest.raises(ValueError, match="Crítico"):
        prepare_sector_damage(result, profiles)


def test_maps_are_independent(profiles):
    result = prepare_sector_damage(critical(), profiles, sector="head")
    result.hp_damage_by_sector["head"] = 0
    assert result.hp_damage_by_sector == {"head": 220}


def attack_for(db, char, request):
    return generate_attack_force(
        load_character(db, char), load_equipment_state(db, char),
        load_character_abilities(db, char), ConditionsState(char),
        load_status_catalog(db), load_effects(db), request,
    )


def test_tensaigiri_real(db, profiles):
    equipment = load_equipment_state(db, "takeshi")
    naginata = next(i.id for i in equipment.items if i.item.id == "naginata")
    attack = attack_for(db, "takeshi", AttackRequest(
        "jutsu", jutsu_id="tensaigiri", inventory_id=naginata, weapon_mode_id="naginata_cut",
        active_jutsu_ids=frozenset({"seiryuken"}), imbued_inventory_id=naginata,
    ))
    precision = resolve_attack_precision(attack, profiles, PrecisionRequest("expansive", "head"))
    crit = resolve_critical_hit(resolve_attack_defense(precision).residual)
    result = resolve_sector_damage(crit, precision, profiles)
    assert precision.fa == 75
    assert result.hp_damage_by_sector == {"head": 165}
    assert result.equipment_damage_by_sector == {"head": 83}
    assert result.critical is crit


def test_goukakyuu_real(db, profiles):
    attack = attack_for(db, "sasame", AttackRequest("jutsu", jutsu_id="goukakyuu"))
    precision = resolve_attack_precision(attack, profiles, PrecisionRequest("area"))
    crit = resolve_critical_hit(resolve_attack_defense(precision).residual)
    result = resolve_sector_damage(crit, precision, profiles)
    assert precision.fa == 115
    assert result.hp_damage_by_sector == dict.fromkeys(SECTOR_IDS, 19) | {
        "head": 21, "torso": 14,
    }
    assert result.total_hp_damage == 111


def test_precision_mismatch(db, profiles):
    attack = attack_for(db, "sasame", AttackRequest("jutsu", jutsu_id="goukakyuu"))
    precision = resolve_attack_precision(attack, profiles, PrecisionRequest("area"))
    with pytest.raises(ValueError, match="incompatíveis"):
        resolve_sector_damage(critical(100, kind="area"), precision, profiles)


def test_kikousen_real(db, profiles):
    attack = attack_for(db, "sasame", AttackRequest(
        "jutsu", jutsu_id="kikousen", facts={"caster_in_ionic_area": False},
    ))
    precision = resolve_attack_precision(attack, profiles, PrecisionRequest("single", "torso"))
    crit = resolve_critical_hit(resolve_attack_defense(precision).residual)
    result = resolve_sector_damage(crit, precision, profiles)
    assert precision.fa == 150
    assert result.hp_damage_by_sector == {"torso": 225}
    assert result.equipment_damage_by_sector == {"torso": 113}


def test_partial_damage_not_limited_by_body_hp(db, profiles):
    body = BodyState.from_character(load_character(db, "sasame"), profiles,
                                    current_hp={"left_arm": 10})
    result = prepare_sector_damage(critical(100, 0), profiles, sector="left_arm")
    assert result.hp_damage_by_sector == {"left_arm": 200}
    assert body.get("left_arm").current_hp == 10
