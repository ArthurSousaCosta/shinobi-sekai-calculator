"""Interações elementais, carga manual e migração preservando o esquema v5."""

import sqlite3
from contextlib import closing
from fractions import Fraction
from itertools import product
from pathlib import Path

import pytest

from shinobi_sekai.domain.attack import AttackRequest, generate_attack_force
from shinobi_sekai.domain.character import CharacterState
from shinobi_sekai.domain.elemental import (
    ElementalCatalog,
    ElementalForce,
    ElementalRule,
    resolve_elemental_interaction,
)
from shinobi_sekai.domain.status import ConditionsState, apply_condition, status_modifiers
from shinobi_sekai.infrastructure.sqlite_database import (
    connect_database,
    initialize_database,
    validate_database,
)
from shinobi_sekai.infrastructure.sqlite_repository import (
    load_character,
    load_character_abilities,
    load_effects,
    load_elemental_catalog,
    load_equipment_state,
    load_status_catalog,
)

SQL = Path(__file__).resolve().parents[1] / "database"
CYCLE = ("katon", "fuuton", "raiton", "doton", "suiton")
WINS = dict(zip(CYCLE, CYCLE[1:] + CYCLE[:1], strict=True))


@pytest.fixture
def db():
    with closing(connect_database(":memory:")) as connection:
        initialize_database(connection, SQL)
        connection.executescript((SQL / "data" / "elemental_interactions.sql").read_text(
            encoding="utf-8"
        ))
        yield connection


@pytest.fixture
def catalog(db):
    return load_elemental_catalog(db)


@pytest.mark.parametrize("a,b", tuple(product(CYCLE, repeat=2)))
def test_all_directional_pairs(catalog, a, b):
    left = ElementalForce("attack", 100, a, 4)
    right = ElementalForce("attack", 100, b, 2)
    result = resolve_elemental_interaction(left, right, catalog, confronts=True)
    expected = (12, 0) if WINS[a] == b else (0, 6) if WINS[b] == a else (0, 0)
    assert (result.left_bonus, result.right_bonus) == expected
    assert (result.left_force, result.right_force) == tuple(100 + n for n in expected)
    assert left.force == right.force == 100
    assert result.advantage == ("left" if expected[0] else "right" if expected[1] else None)
    assert (result.rule is None) == (expected == (0, 0))


@pytest.mark.parametrize("a,b", [(None, None), (None, "katon"), ("fuuton", None)])
def test_non_elemental(catalog, a, b):
    result = resolve_elemental_interaction(
        ElementalForce("attack", 100, a, 4), ElementalForce("defense", 70, b, 3),
        catalog, confronts=True,
    )
    assert (result.left_force, result.right_force) == (100, 70)
    assert result.rule is None


def test_no_collision(catalog):
    result = resolve_elemental_interaction(
        ElementalForce("attack", 115, "katon", 4), ElementalForce("attack", 55, "fuuton", 1),
        catalog, confronts=False,
    )
    assert (result.left_force, result.right_force) == (115, 55)


def test_defending_element_receives_own_pa_bonus(catalog):
    result = resolve_elemental_interaction(
        ElementalForce("attack", 115, "katon", 4), ElementalForce("defense", 90, "suiton", 2),
        catalog, confronts=True,
    )
    assert result.left_force == 115 and result.right_force == 96
    assert result.advantage == "right"
    assert result.rule.source_url.endswith("t=10")


def test_fractional_pa_rounds_half_up(catalog):
    result = resolve_elemental_interaction(
        ElementalForce("attack", 100, "katon", Fraction(1, 2)),
        ElementalForce("attack", 80, "fuuton", 4), catalog, confronts=True,
    )
    assert result.left_bonus == Fraction(3, 2)
    assert result.left_force == 102


def test_zero_pa(catalog):
    result = resolve_elemental_interaction(
        ElementalForce("attack", 100, "katon", 0), ElementalForce("attack", 80, "fuuton", 4),
        catalog, confronts=True,
    )
    assert result.left_force == 100 and result.left_bonus == 0
    assert result.advantage == "left"


@pytest.mark.parametrize("kind,force,element,pa", [
    ("bad", 100, "katon", 1), ("attack", -1, "katon", 1),
    ("attack", 100.5, "katon", 1), ("attack", True, "katon", 1),
    ("attack", 100, "unknown", 1), ("attack", 100, "katon", -1),
    ("attack", 100, "katon", float("nan")), ("attack", 100, "katon", True),
])
def test_invalid_input(kind, force, element, pa):
    with pytest.raises(ValueError):
        ElementalForce(kind, force, element, pa)


def test_defense_vs_defense_invalid(catalog):
    with pytest.raises(ValueError, match="FD × FD"):
        resolve_elemental_interaction(
            ElementalForce("defense", 80, "katon", 1),
            ElementalForce("defense", 90, "fuuton", 2), catalog, confronts=True,
        )


def test_missing_collision_fact(catalog):
    with pytest.raises(ValueError):
        resolve_elemental_interaction(
            ElementalForce("attack", 80, "katon", 1),
            ElementalForce("attack", 90, "fuuton", 2), catalog, confronts=None,
        )


def test_catalog_cannot_be_incomplete(catalog):
    with pytest.raises(ValueError, match="incompleto"):
        ElementalCatalog(catalog.rules[:-1])


def test_catalog_cannot_duplicate(catalog):
    with pytest.raises(ValueError, match="duplicado"):
        ElementalCatalog(catalog.rules + (catalog.rules[0],))


def test_nonofficial_pair_rejected():
    with pytest.raises(ValueError, match="ciclo oficial"):
        ElementalRule("katon", "doton", 3, "source")


@pytest.mark.parametrize("a,b,m", [
    ("katon", "katon", 3), ("katon", "unknown", 3), ("katon", "fuuton", 0),
    ("katon", "fuuton", 3),
])
def test_database_constraints(db, a, b, m):
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("INSERT INTO elemental_interactions VALUES (?, ?, ?, 'source')", (a, b, m))


def test_seed_idempotent(db):
    before = db.total_changes
    db.executescript((SQL / "data" / "elemental_interactions.sql").read_text(encoding="utf-8"))
    assert db.total_changes == before
    assert db.execute("SELECT count(*) FROM elements").fetchone()[0] == 5
    assert len(load_elemental_catalog(db).rules) == 5


def test_multiplier_comes_from_database(db):
    db.execute(
        "UPDATE elemental_interactions SET pa_multiplier=4 WHERE stronger_element_id='katon'"
    )
    result = resolve_elemental_interaction(
        ElementalForce("attack", 100, "katon", 2), ElementalForce("attack", 80, "fuuton", 1),
        load_elemental_catalog(db), confronts=True,
    )
    assert result.left_force == 108


def test_missing_rule_fails_explicitly(db):
    db.execute("DELETE FROM elemental_interactions WHERE stronger_element_id='katon'")
    with pytest.raises(ValueError, match="incompleto"):
        load_elemental_catalog(db)


def test_migrate_v5_preserves_catalog_and_character_data(db):
    db.execute("DROP TABLE elemental_interactions")
    db.execute("PRAGMA user_version=5")
    db.executescript((SQL / "data" / "characters.sql").read_text(encoding="utf-8"))
    db.execute("UPDATE characters SET agility=123 WHERE id='takeshi'")
    db.commit()
    assert not initialize_database(db, SQL)
    assert db.execute("PRAGMA user_version").fetchone()[0] == 6
    assert db.execute("SELECT agility FROM characters WHERE id='takeshi'").fetchone()[0] == 123
    assert not initialize_database(db, SQL)
    validate_database(db)
    with pytest.raises(ValueError, match="incompleto"):
        load_elemental_catalog(db)
    db.executescript((SQL / "data" / "elemental_interactions.sql").read_text(encoding="utf-8"))
    assert len(load_elemental_catalog(db).rules) == 5


def test_migration_rollback(db, tmp_path):
    db.execute("DROP TABLE elemental_interactions")
    db.execute("PRAGMA user_version=5")
    db.commit()
    migrations = tmp_path / "migrations"
    migrations.mkdir()
    sql = (SQL / "migrations" / "006_elemental_interactions.sql").read_text(encoding="utf-8")
    (migrations / "006_elemental_interactions.sql").write_text(sql + "\nINVALID SQL;")
    with pytest.raises(sqlite3.OperationalError):
        initialize_database(db, tmp_path)
    assert db.execute("PRAGMA user_version").fetchone()[0] == 5
    assert not db.execute(
        "SELECT name FROM sqlite_master WHERE name='elemental_interactions'"
    ).fetchone()


def test_real_attack_results_feed_elemental_resolution(db):
    for name in ("characters", "equipment_catalog", "inventory", "sectors", "jutsus",
                 "effects", "statuses", "block_profiles"):
        db.executescript((SQL / "data" / f"{name}.sql").read_text(encoding="utf-8"))
    def attack(character_id, jutsu_id):
        return generate_attack_force(
            load_character(db, character_id), load_equipment_state(db, character_id),
            load_character_abilities(db, character_id), ConditionsState(character_id),
            load_status_catalog(db), load_effects(db), AttackRequest("jutsu", jutsu_id=jutsu_id),
        )

    left = attack("takeshi", "housenka")
    right = attack("sasame", "kamaitachi")
    left_jutsu = next(j for j in load_character_abilities(db, "takeshi").jutsus
                     if j.id == "housenka")
    right_jutsu = next(j for j in load_character_abilities(db, "sasame").jutsus
                      if j.id == "kamaitachi")
    result = resolve_elemental_interaction(
        ElementalForce("attack", left.fa, left.element_id, left_jutsu.pa_cost),
        ElementalForce("attack", right.fa, right.element_id, right_jutsu.pa_cost),
        load_elemental_catalog(db), confronts=True,
    )
    assert (left.fa, right.fa) == (54, 55)
    assert (result.left_force, result.right_force) == (57, 55)


@pytest.fixture
def mvp(db):
    for name in ("characters", "equipment_catalog", "inventory", "sectors", "jutsus",
                 "effects", "statuses", "block_profiles"):
        db.executescript((SQL / "data" / f"{name}.sql").read_text(encoding="utf-8"))
    return db


def test_imbued_tensaigiri_remains_non_elemental(mvp):
    abilities = load_character_abilities(mvp, "takeshi")
    equipment = load_equipment_state(mvp, "takeshi")
    weapon = next(i for i in equipment.items if i.item.id == "naginata")
    jutsu = next(j for j in abilities.jutsus if j.id == "tensaigiri")
    attack = generate_attack_force(
        load_character(mvp, "takeshi"), equipment, abilities, ConditionsState("takeshi"),
        load_status_catalog(mvp), load_effects(mvp),
        AttackRequest("jutsu", jutsu_id=jutsu.id, inventory_id=weapon.id,
                      weapon_mode_id="naginata_cut", imbued_inventory_id=weapon.id,
                      active_jutsu_ids=frozenset({"seiryuken"})),
    )
    assert attack.fa == 149 and attack.element_id is None
    result = resolve_elemental_interaction(
        ElementalForce.from_jutsu("attack", attack.fa, jutsu, non_elemental_confirmed=True),
        ElementalForce("attack", 55, "fuuton", 1),
        load_elemental_catalog(mvp), confronts=True,
    )
    assert (result.left_force, result.right_force) == (149, 55)
    assert result.advantage is None


def test_elemental_bonus_ignores_rib_debuff_pa_extra(mvp):
    character = load_character(mvp, "sasame")
    abilities = load_character_abilities(mvp, "sasame")
    jutsu = next(j for j in abilities.jutsus if j.id == "goukakyuu")
    statuses = load_status_catalog(mvp)
    update = apply_condition(
        ConditionsState(character.id), CharacterState.from_character(character), statuses,
        instance_id="rib", kind="debuff", profile_id="torso_rib",
    )
    mods = status_modifiers(update.conditions, statuses, action_kind="jutsu")
    assert jutsu.pa_cost == 4 and jutsu.pa_cost + mods.action_pa_extra == 5
    attack = generate_attack_force(
        character, load_equipment_state(mvp, character.id), abilities, update.conditions,
        statuses, load_effects(mvp), AttackRequest("jutsu", jutsu_id=jutsu.id),
    )
    result = resolve_elemental_interaction(
        ElementalForce.from_jutsu("attack", attack.fa, jutsu),
        ElementalForce("attack", 55, "fuuton", 1),
        load_elemental_catalog(mvp), confronts=True,
    )
    assert result.left_bonus == 12 and result.left_force == attack.fa + 12


def test_from_jutsu_requires_confirmation_for_null_element(mvp):
    jutsu = next(j for j in load_character_abilities(mvp, "takeshi").jutsus
                 if j.id == "tensaigiri")
    with pytest.raises(ValueError, match="Confirme"):
        ElementalForce.from_jutsu("attack", 140, jutsu)


def test_from_jutsu_rejects_contradictory_element(mvp):
    jutsu = next(j for j in load_character_abilities(mvp, "sasame").jutsus
                 if j.id == "goukakyuu")
    with pytest.raises(ValueError, match="não pode"):
        ElementalForce.from_jutsu("attack", 115, jutsu, non_elemental_confirmed=True)


def test_from_jutsu_rejects_conflicting_catalog(mvp):
    jutsu = next(j for j in load_character_abilities(mvp, "sasame").jutsus
                 if j.id == "goukakyuu")
    with pytest.raises(ValueError, match="divergência"):
        ElementalForce.from_jutsu(
            "attack", 115, jutsu.model_copy(update={"rules_status": "source_conflict"}),
        )
