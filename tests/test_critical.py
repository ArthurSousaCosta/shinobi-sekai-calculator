"""Limiar exato, exclusões, dano separado e integração com as fichas reais."""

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
    evaluate_block_resistance,
    resolve_attack_defense,
)
from shinobi_sekai.domain.critical import resolve_critical_hit
from shinobi_sekai.domain.precision import PrecisionRequest, resolve_attack_precision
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


def residual(fa, fd, kind="single"):
    return compare_attack_defense(ContestAttack(fa, kind, fa), fd,
                                  defense_kind="block").residual


@pytest.mark.parametrize("fa,fd,expected", [
    (100, 31, False), (100, 30, True), (100, 29, True),
    (50, 16, False), (50, 15, True), (50, 14, True),
    (80, 25, False), (80, 24, True), (80, 23, True),
    (101, 31, False), (101, 30, True), (75, 23, False), (75, 22, True),
    (1, 0, True), (1, 1, False), (0, 0, False),
    (100, 100, False), (100, 101, False), (100, 0, True),
])
def test_exact_threshold(fa, fd, expected):
    r = residual(fa, fd)
    result = resolve_critical_hit(r)
    base = max(0, fa - fd)
    assert result.is_critical is expected
    assert result.threshold == Fraction(fa * 7, 10)
    assert result.base_damage == base
    assert result.critical_extra == (base if expected else 0)
    assert result.hp_damage_before_sector == base * (2 if expected else 1)
    assert result.equipment_damage_before_sector == base
    assert result.residual is r
    assert result.damage_ratio == (Fraction(base, fa) if fa else None)


@pytest.mark.parametrize("kind,allowed,expected", [
    ("single", True, True), ("expansive", True, True), ("area", True, False),
    ("single", False, False), ("expansive", False, False), ("area", False, False),
])
def test_eligibility(kind, allowed, expected):
    result = resolve_critical_hit(residual(100, 0, kind), critical_allowed=allowed)
    assert result.is_critical is expected
    assert result.equipment_damage_before_sector == 100
    assert result.hp_damage_before_sector == (200 if expected else 100)


def test_single_source_not_summed():
    hits = [resolve_critical_hit(residual(100, 60)) for _ in range(2)]
    assert sum(h.base_damage for h in hits) == 80
    assert not any(h.is_critical for h in hits)


def test_collision_residual():
    clash = compare_attacks(ContestAttack(150, "expansive", 150),
                            ContestAttack(45, "area", 45), distance_grids=2, encounters=True)
    a, b = map(resolve_critical_hit, (clash.left, clash.right))
    assert a.is_critical and a.threshold == 105 and a.hp_damage_before_sector == 210
    assert not b.is_critical and b.hp_damage_before_sector == 0


def test_counter_cannot_crit_character():
    clash = compare_attacks(ContestAttack(100, "ranged_counter", 100),
                            ContestAttack(20, "single", 20), distance_grids=2, encounters=True)
    result = resolve_critical_hit(clash.left)
    assert clash.left.fa == 80 and not result.is_critical
    assert result.hp_damage_before_sector == 0


def test_hit_only():
    attack = ContestAttack(100, "single", None)
    contest = compare_attack_defense(attack, 10, defense_kind="dodge")
    result = resolve_critical_hit(contest.residual)
    assert not result.is_critical and result.base_damage is None
    assert result.hp_damage_before_sector is None
    assert result.equipment_damage_before_sector is None


def test_special_damage_needs_explicit_resolution():
    attack = ContestAttack(100, "single", 70, Fraction(50))
    contest = compare_attack_defense(attack, 20, defense_kind="block")
    with pytest.raises(ValueError, match="resolvido"):
        resolve_critical_hit(contest.residual)
    result = resolve_critical_hit(contest.residual, resolved_damage=100)
    assert result.base_damage == 100 and not result.is_critical
    assert result.critical_basis == 50 and result.damage_ratio == Fraction(1, 2)
    assert result.equipment_damage_before_sector == 100


@pytest.mark.parametrize("fd,critical,base,extra,total", [
    (60, False, 90, 0, 90), (31, False, 119, 0, 119),
    (30, True, 120, 70, 190), (0, True, 150, 100, 250),
    (100, False, 0, 0, 0),
])
def test_damage_bonus_never_counts_for_critical(fd, critical, base, extra, total):
    attack = ContestAttack(100, "single", 100, Fraction(50))
    contest = compare_attack_defense(attack, fd, defense_kind="block")
    result = resolve_critical_hit(contest.residual)
    assert result.is_critical is critical
    assert result.critical_basis == 100 - fd
    assert result.base_damage == result.equipment_damage_before_sector == base
    assert result.critical_extra == extra and result.hp_damage_before_sector == total


def test_area_bonus_never_crits():
    attack = ContestAttack(100, "area", 100, Fraction(50))
    contest = compare_attack_defense(attack)
    result = resolve_critical_hit(contest.residual)
    assert not result.is_critical and result.hp_damage_before_sector == 150
    assert result.equipment_damage_before_sector == 150


def test_special_hit_only_damage_excludes_critical():
    attack = ContestAttack(100, "single", None)
    contest = compare_attack_defense(attack)
    with pytest.raises(ValueError, match="regra própria"):
        resolve_critical_hit(contest.residual, resolved_damage=80)
    result = resolve_critical_hit(contest.residual, resolved_damage=80, critical_allowed=False)
    assert not result.is_critical and result.hp_damage_before_sector == 80


def test_miss_cannot_receive_bonus_damage():
    attack = ContestAttack(100, "area", 100, Fraction(50))
    contest = compare_attack_defense(attack, 100, defense_kind="block")
    assert resolve_critical_hit(contest.residual).hp_damage_before_sector == 0
    with pytest.raises(ValueError, match="Sem acerto|sem acerto"):
        resolve_critical_hit(contest.residual, resolved_damage=50)


@pytest.mark.parametrize("value", [-1, True, float("nan"), float("inf")])
def test_invalid_damage(value):
    with pytest.raises(ValueError):
        resolve_critical_hit(residual(100, 30), resolved_damage=value)


def test_fractional_bonus_does_not_change_threshold():
    r = residual(101, 31)
    result = resolve_critical_hit(r, resolved_damage=Fraction(707, 10))
    assert not result.is_critical and result.hp_damage_before_sector == Fraction(707, 10)
    assert result.critical_basis == 70


def test_special_damage_below_residual_requires_own_rule():
    r = residual(100, 30)
    with pytest.raises(ValueError, match="regra própria"):
        resolve_critical_hit(r, resolved_damage=50)
    assert resolve_critical_hit(r, resolved_damage=50, critical_allowed=False).base_damage == 50


def test_explicit_total_does_not_double_bonus():
    r = residual(100, 30)
    result = resolve_critical_hit(r, resolved_damage=120)
    assert result.is_critical and result.hp_damage_before_sector == 190


def test_invalid_flag_and_residual():
    r = residual(100, 30)
    with pytest.raises(ValueError):
        resolve_critical_hit(r, critical_allowed=1)
    for invalid in (replace(r, fa=101), replace(r, fa=71), replace(r, damage_force=71)):
        with pytest.raises(ValueError):
            resolve_critical_hit(invalid)


def test_block_resistance_unchanged_by_critical():
    contest = compare_attack_defense(ContestAttack(100, "single", 100), 30,
                                     defense_kind="block")
    result = resolve_critical_hit(contest.residual)
    assert result.hp_damage_before_sector == 140
    assert result.equipment_damage_before_sector == 70
    assert not evaluate_block_resistance(contest, 70).destroyed
    assert evaluate_block_resistance(contest, 69).destroyed


@pytest.fixture
def db():
    with closing(connect_database(":memory:")) as connection:
        initialize_database(connection, SQL)
        for name in ("characters", "equipment_catalog", "inventory", "sectors", "jutsus",
                     "effects", "statuses", "block_profiles", "elemental_interactions"):
            connection.executescript((SQL / "data" / f"{name}.sql").read_text(encoding="utf-8"))
        yield connection


def snapshots(db, char):
    return (load_character(db, char), load_equipment_state(db, char),
            load_character_abilities(db, char), ConditionsState(char),
            load_status_catalog(db), load_effects(db))


@pytest.mark.parametrize("sector,fa", [("head", 75), ("torso", 149), ("left_arm", 119)])
def test_real_tensaigiri(db, sector, fa):
    state = snapshots(db, "takeshi")
    naginata = next(i.id for i in state[1].items if i.item.id == "naginata")
    attack = generate_attack_force(*state, AttackRequest(
        "jutsu", jutsu_id="tensaigiri", inventory_id=naginata, weapon_mode_id="naginata_cut",
        active_jutsu_ids=frozenset({"seiryuken"}), imbued_inventory_id=naginata,
    ))
    precision = resolve_attack_precision(attack, load_sector_profiles(db),
                                         PrecisionRequest("expansive", sector))
    contest = resolve_attack_defense(precision)
    result = resolve_critical_hit(contest.residual)
    assert precision.fa == fa and result.threshold == Fraction(fa * 7, 10)
    assert result.is_critical and result.hp_damage_before_sector == fa * 2
    assert result.equipment_damage_before_sector == fa


@pytest.mark.parametrize("kind,sector,fa,critical", [
    ("single", "torso", 150, True), ("single", "head", 75, True),
])
def test_real_kikousen(db, kind, sector, fa, critical):
    attack = generate_attack_force(*snapshots(db, "sasame"), AttackRequest(
        "jutsu", jutsu_id="kikousen", facts={"caster_in_ionic_area": False},
    ))
    precision = resolve_attack_precision(attack, load_sector_profiles(db),
                                         PrecisionRequest(kind, sector))
    contest = resolve_attack_defense(precision)
    assert contest.residual.fa == fa and contest.residual.damage_bonus == 0
    result = resolve_critical_hit(contest.residual)
    assert result.is_critical is critical
    assert result.hp_damage_before_sector == fa * (2 if critical else 1)
