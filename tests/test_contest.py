"""Confronto físico e mental com forças ajustadas e integração dos módulos anteriores."""

from contextlib import closing
from dataclasses import replace
from fractions import Fraction
from itertools import product
from pathlib import Path

import pytest

from shinobi_sekai.domain.attack import AttackRequest, AttackResult, generate_attack_force
from shinobi_sekai.domain.contest import (
    ContestAttack,
    attacks_collide,
    compare_attack_defense,
    compare_attacks,
    compare_genjutsu,
    evaluate_block_resistance,
    resolve_attack_collision,
    resolve_attack_defense,
    resolve_genjutsu_contest,
)
from shinobi_sekai.domain.defense import DefenseRequest, DefenseResult, generate_defense_force
from shinobi_sekai.domain.elemental import ElementalForce, resolve_elemental_interaction
from shinobi_sekai.domain.precision import PrecisionRequest, resolve_attack_precision
from shinobi_sekai.domain.status import ConditionsState
from shinobi_sekai.infrastructure.sqlite_database import connect_database, initialize_database
from shinobi_sekai.infrastructure.sqlite_repository import (
    load_armor_categories,
    load_character,
    load_character_abilities,
    load_effects,
    load_elemental_catalog,
    load_equipment_state,
    load_sector_profiles,
    load_status_catalog,
)

SQL = Path(__file__).resolve().parents[1] / "database"
KINDS = ("single", "expansive", "area")


def physical(fa, kind="single"):
    return ContestAttack(fa, kind, fa)


@pytest.mark.parametrize("left_kind,right_kind", tuple(product(KINDS, repeat=2)))
@pytest.mark.parametrize("left_fa,right_fa", [(120, 80), (80, 120), (100, 100)])
def test_short_range_matrix(left_kind, right_kind, left_fa, right_fa):
    left, right = physical(left_fa, left_kind), physical(right_fa, right_kind)
    result = compare_attacks(left, right, distance_grids=0, encounters=True)
    left_loss = 0 if left_kind == "area" and right_kind == "single" else right_fa
    right_loss = 0 if right_kind == "area" and left_kind == "single" else left_fa
    assert result.collided
    assert result.left.fa == max(0, left_fa - left_loss)
    assert result.right.fa == max(0, right_fa - right_loss)
    assert result.left.damage_force == result.left.fa
    assert result.right.damage_force == result.right.fa
    assert result.left.attack is left and result.right.attack is right


@pytest.mark.parametrize("left_kind,right_kind", tuple(product(KINDS, repeat=2)))
def test_long_range_matrix(left_kind, right_kind):
    result = compare_attacks(physical(120, left_kind), physical(80, right_kind),
                             distance_grids=2, encounters=True)
    if left_kind == right_kind == "single":
        assert not result.collided and (result.left.fa, result.right.fa) == (120, 80)
    else:
        assert result.collided
        assert result.left.fa == (120 if left_kind == "area" and right_kind == "single" else 40)
        assert result.right.fa == (80 if right_kind == "area" and left_kind == "single" else 0)


@pytest.mark.parametrize("left,right", [(120, 80), (80, 120), (100, 100)])
def test_counter_only_targets_attack(left, right):
    result = compare_attacks(physical(left, "ranged_counter"), physical(right),
                             distance_grids=2, encounters=True)
    assert result.collided and result.left.fa == max(0, left - right)
    assert not result.left.reaches_character
    assert result.left.character_damage_force is None
    assert result.right.reaches_character == (right > left)


def test_counter_cannot_reduce_area():
    result = compare_attacks(physical(200, "ranged_counter"), physical(100, "area"),
                             distance_grids=2, encounters=True)
    assert result.left.fa == 100 and not result.left.reaches_character
    assert result.right.fa == 100 and result.right.reaches_character


@pytest.mark.parametrize("distance", [0, 2])
def test_no_encounter(distance):
    result = compare_attacks(physical(150, "expansive"), physical(90, "area"),
                             distance_grids=distance, encounters=False)
    assert not result.collided and (result.left.fa, result.right.fa) == (150, 90)


def test_reject_counter_same_grid():
    with pytest.raises(ValueError):
        compare_attacks(physical(100, "ranged_counter"), physical(90),
                        distance_grids=0, encounters=True)


@pytest.mark.parametrize("fa", [-1, True, 0.5])
def test_invalid_force(fa):
    with pytest.raises(ValueError):
        physical(fa)


@pytest.mark.parametrize("damage", [-1, 101, True])
def test_invalid_damage_force(damage):
    with pytest.raises(ValueError):
        ContestAttack(100, "single", damage)


@pytest.mark.parametrize("fa,fd,hit,residual", [(120, 80, True, 40), (120, 120, False, 0),
                                                  (120, 150, False, 0), (0, 0, False, 0)])
@pytest.mark.parametrize("kind", ["dodge", "block"])
def test_physical_defense(fa, fd, hit, residual, kind):
    result = compare_attack_defense(physical(fa), fd, defense_kind=kind)
    assert result.hit == hit and result.residual.fa == residual
    assert result.residual.damage_force == residual


def test_hit_bonus_does_not_turn_into_damage():
    attack = ContestAttack(100, "single", 70, Fraction(50))
    result = compare_attack_defense(attack, 60, defense_kind="block")
    assert result.hit and result.residual.fa == 40 and result.residual.damage_force == 10
    assert result.residual.damage_bonus == 50
    result = compare_attack_defense(attack, 80, defense_kind="dodge")
    assert result.hit and result.residual.fa == 20 and result.residual.damage_force == 0
    result = compare_attack_defense(attack, 100, defense_kind="block")
    assert not result.hit and result.residual.damage_bonus == 0


def test_hit_only_can_succeed_without_damage():
    result = compare_attack_defense(ContestAttack(80, "single", None), 50, defense_kind="dodge")
    assert result.hit and result.residual.fa == 30 and result.residual.damage_force is None


def test_hit_only_collision_requires_special_rule():
    with pytest.raises(ValueError, match="específica"):
        compare_attacks(ContestAttack(80, "single", None), physical(50),
                        distance_grids=0, encounters=True)


def test_no_defense():
    result = compare_attack_defense(physical(120))
    assert result.hit and result.residual.fa == 120 and result.prior_active is None
    with pytest.raises(ValueError):
        compare_attack_defense(physical(120), 30)


@pytest.mark.parametrize("fa,fd,active,effective", [
    (100, 99, False, True), (100, 100, False, False), (100, 101, False, False),
    (100, 99, True, True), (100, 100, True, False), (100, 101, True, False),
])
def test_genjutsu(fa, fd, active, effective):
    assert compare_genjutsu(fa, fd, already_active=active).effective == effective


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


def defense(db, char, kind, **kwargs):
    return generate_defense_force(*snapshots(db, char), load_armor_categories(db),
                                  DefenseRequest(kind, plausible=True, **kwargs))


def test_real_elemental_counter(db):
    left = generate_attack_force(*snapshots(db, "takeshi"),
                                 AttackRequest("jutsu", jutsu_id="housenka"))
    right = generate_attack_force(*snapshots(db, "sasame"),
                                  AttackRequest("jutsu", jutsu_id="kamaitachi"))
    clash = resolve_elemental_interaction(
        ElementalForce("attack", left.fa, "katon", 1),
        ElementalForce("attack", right.fa, "fuuton", 1),
        load_elemental_catalog(db), confronts=True,
    )
    profiles = load_sector_profiles(db)
    a = resolve_attack_precision(left, profiles,
                                 PrecisionRequest("ranged_counter", distance_grids=2),
                                 elemental=clash, side="left")
    b = resolve_attack_precision(right, profiles, PrecisionRequest("single", "torso", 2),
                                 elemental=clash, side="right")
    result = resolve_attack_collision(a, b, distance_grids=2, encounters=True)
    assert (result.left.fa, result.right.fa) == (2, 0)
    assert not result.left.reaches_character and not result.right.reaches_character
    with pytest.raises(ValueError):
        resolve_attack_collision(a, b, distance_grids=3, encounters=True)
    with pytest.raises(ValueError):
        resolve_attack_collision(a, b, distance_grids=2, encounters=False)
    with pytest.raises(ValueError):
        resolve_attack_collision(a, replace(b, elemental=None, side=None),
                                 distance_grids=2, encounters=True)


def test_real_block_and_di_reference(db):
    attack = generate_attack_force(*snapshots(db, "sasame"),
                                   AttackRequest("jutsu", jutsu_id="kamaitachi"))
    precision = resolve_attack_precision(attack, load_sector_profiles(db),
                                         PrecisionRequest("single", "head"))
    block = defense(db, "takeshi", "block")
    result = resolve_attack_defense(precision, block)
    assert precision.fa == 28 and result.fd == 25 and result.residual.fa == 3
    assert result.prior_active is block
    ignored = resolve_attack_defense(precision, block, defense_counts=False)
    assert ignored.fd == 0 and ignored.residual.fa == 28 and ignored.prior_active is None
    with pytest.raises(ValueError):
        resolve_attack_defense(precision, defense(db, "takeshi", "unconscious"))


def test_elemental_fd_applied_once(db):
    attack = AttackResult("damage", 100, Fraction(100), 100, Fraction(0),
                          "katon", False, (), ())
    fd = DefenseResult("sasame", "block", 80, Fraction(80), Fraction(1), "light",
                       frozenset(), frozenset(), (), ())
    elemental = resolve_elemental_interaction(
        ElementalForce("attack", 100, "katon", 4),
        ElementalForce("defense", 80, "suiton", 3),
        load_elemental_catalog(db), confronts=True,
    )
    precision = resolve_attack_precision(attack, load_sector_profiles(db),
                                         PrecisionRequest("single"),
                                         elemental=elemental, side="left")
    result = resolve_attack_defense(precision, fd)
    assert result.fd == 89 and result.residual.fa == 11 and result.prior_active is fd
    with pytest.raises(ValueError):
        resolve_attack_defense(precision, replace(fd, fd=81))
    with pytest.raises(ValueError):
        resolve_attack_defense(precision, fd, defense_counts=False)


def test_real_genjutsu(db):
    attack = generate_attack_force(*snapshots(db, "takeshi"), AttackRequest(
        "jutsu", jutsu_id="kagami", distance_grids=2,
    ))
    precision = resolve_attack_precision(attack, load_sector_profiles(db),
                                         PrecisionRequest("genjutsu"))
    fd = defense(db, "sasame", "genjutsu")
    assert resolve_genjutsu_contest(precision, fd).effective
    with pytest.raises(ValueError):
        resolve_genjutsu_contest(precision, defense(db, "sasame", "block"))


@pytest.mark.parametrize("a,b,distance,encounters,expected", [
    ("single", "single", 0, True, True), ("single", "single", 2, True, False),
    ("ranged_counter", "single", 2, True, True), ("single", "area", 2, True, True),
    ("area", "expansive", 2, False, False),
])
def test_pre_elemental_collision(a, b, distance, encounters, expected):
    assert attacks_collide(a, b, distance_grids=distance, encounters=encounters) is expected


def test_no_genjutsu_collision():
    with pytest.raises(ValueError, match="Genjutsu"):
        attacks_collide("genjutsu", "single", distance_grids=0, encounters=True)


def test_invalid_context():
    for distance, encounters in [(-1, True), (True, True), (2, 1)]:
        with pytest.raises(ValueError):
            attacks_collide("single", "single", distance_grids=distance, encounters=encounters)


@pytest.mark.parametrize("fa,residual,destroyed", [
    (79, 0, False), (80, 0, False), (110, 30, False), (120, 40, False),
    (121, 41, True), (130, 50, True),
])
def test_block_resistance_does_not_absorb_damage(fa, residual, destroyed):
    contest = compare_attack_defense(physical(fa), 80, defense_kind="block")
    result = evaluate_block_resistance(contest, 40)
    assert result.destroyed is destroyed
    assert result.contest is contest
    assert result.contest.residual.fa == residual
    assert result.contest.residual.damage_force == residual
    assert result.contest.hit == (fa > 80)


@pytest.mark.parametrize("resistance,destroyed", [(0, True), (Fraction(81, 2), False)])
def test_effective_block_resistance(resistance, destroyed):
    contest = compare_attack_defense(physical(120), 80, defense_kind="block")
    assert evaluate_block_resistance(contest, resistance).destroyed is destroyed


@pytest.mark.parametrize("resistance", [-1, True, float("inf"), float("nan")])
def test_invalid_block_resistance(resistance):
    contest = compare_attack_defense(physical(120), 80, defense_kind="block")
    with pytest.raises(ValueError):
        evaluate_block_resistance(contest, resistance)


@pytest.mark.parametrize("kind", ["dodge", "none"])
def test_resistance_requires_block(kind):
    contest = compare_attack_defense(physical(120), defense_kind=kind)
    with pytest.raises(ValueError, match="bloqueio"):
        evaluate_block_resistance(contest, 40)


@pytest.mark.parametrize("damage", [None, 70])
def test_special_attack_requires_specific_block_rule(damage):
    contest = compare_attack_defense(ContestAttack(100, "single", damage), 50,
                                     defense_kind="block")
    with pytest.raises(ValueError, match="específica"):
        evaluate_block_resistance(contest, 40)


@pytest.mark.parametrize("active", [False, True])
def test_zero_genjutsu_tie(active):
    assert not compare_genjutsu(0, 0, already_active=active).effective


def test_real_genjutsu_tie(db):
    attack = generate_attack_force(*snapshots(db, "takeshi"), AttackRequest(
        "jutsu", jutsu_id="kagami", distance_grids=2,
    ))
    precision = resolve_attack_precision(attack, load_sector_profiles(db),
                                         PrecisionRequest("genjutsu"))
    fd = defense(db, "sasame", "genjutsu")
    tied = replace(fd, fd=precision.fa, fd_exact=Fraction(precision.fa))
    assert not resolve_genjutsu_contest(precision, tied, already_active=True).effective
