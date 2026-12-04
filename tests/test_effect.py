"""Efeitos declarativos: seleção, condições, rastreabilidade e migração."""

import sqlite3
from contextlib import closing
from fractions import Fraction
from pathlib import Path

import pytest
from pydantic import ValidationError

from shinobi_sekai.domain.effect import (
    Condition,
    Effect,
    EffectContext,
    EffectError,
    evaluate_component,
    pending_effects,
    unmet_requirements,
)
from shinobi_sekai.infrastructure.sqlite_database import (
    connect_database,
    initialize_database,
    validate_database,
)
from shinobi_sekai.infrastructure.sqlite_repository import load_effects

SQL_DIR = Path(__file__).resolve().parents[1] / "database"
DATA_FILES = ("characters.sql", "equipment_catalog.sql", "inventory.sql", "sectors.sql",
              "jutsus.sql", "effects.sql")


def load_data(db, filenames=DATA_FILES):
    db.executescript("\n".join(
        (SQL_DIR / "data" / name).read_text(encoding="utf-8") for name in filenames
    ))


@pytest.fixture
def db():
    with closing(connect_database(":memory:")) as connection:
        initialize_database(connection, SQL_DIR)
        load_data(connection)
        yield connection


@pytest.fixture
def rules(db):
    return load_effects(db)


def ctx(action=None, active=(), **facts):
    return EffectContext(
        action=("jutsu", action) if action else None,
        active_sources=frozenset(("jutsu", source) for source in active),
        facts=facts,
    )


def apply(rules, base, component, action=None, active=(), **facts):
    return evaluate_component(base, component, rules, ctx(action, active, **facts))


@pytest.mark.parametrize("jutsu,bonus,expected", [
    ("tensaigiri", 20, 40), ("shiranui", 20, 80), ("hirazuki", 20, 50),
    ("kasha", 20, 30), ("hirazuki", 5, Fraction(25, 2)),
])
def test_weapon_multiplier(rules, jutsu, bonus, expected):
    result = apply(rules, bonus, "weapon_base_ba", jutsu)
    assert result.value == expected
    assert len(result.trace) == 1
    assert result.trace[0].source == ("jutsu", jutsu)
    assert result.pending


def test_active_seiryuken_and_action_are_separate(rules):
    context = ctx("tensaigiri", ("seiryuken",), uses_imbued_weapon=True)
    assert evaluate_component(20, "weapon_base_ba", rules, context).value == 40
    assert evaluate_component(0, "attack_bonus", rules, context).value == 9
    assert apply(rules, 0, "attack_bonus", "tensaigiri").value == 0
    assert apply(rules, 0, "attack_bonus", "seiryuken").value == 0
    assert apply(rules, 0, "attack_bonus", active=("seiryuken",),
                 uses_imbued_weapon=False).value == 0


@pytest.mark.parametrize(
    "melee,grids,expected", [(True, 3, 7), (True, 2, 0), (False, 5, 0), (True, 4, 7), (True, 6, 7)]
)
def test_tsubasa_conditions(rules, melee, grids, expected):
    result = apply(rules, 0, "attack_bonus", active=("tsubasa_keshin",),
                   melee=melee, moved_grids=grids)
    assert result.value == expected
    assert result.trace[0].applied == bool(expected)


def test_stacked_bonuses(rules):
    result = apply(rules, 0, "attack_bonus", active=("seiryuken", "tsubasa_keshin"),
                   uses_imbued_weapon=True, melee=True, moved_grids=3)
    assert result.value == 16
    assert [step.before for step in result.trace] == [0, 9]
    assert [step.after for step in result.trace] == [9, 16]
    assert len(result.pending) == 2


def test_sharingan_requires_active_source(rules):
    assert apply(rules, 5, "genjutsu_distance_penalty").value == 5
    assert apply(rules, 5, "genjutsu_distance_penalty", active=("sharingan",)).value == 3
    assert apply(rules, 0, "simultaneity_po", active=("sharingan",)).value == 2


@pytest.mark.parametrize("mode,expected", [("vortex", 15), ("touch", 40), ("intangible", 0)])
def test_kamui_hit_only(rules, mode, expected):
    result = apply(rules, 0, "hit_bonus", "kamui", mode=mode)
    assert result.value == expected
    assert sum(step.applied for step in result.trace) == int(expected > 0)
    assert apply(rules, 0, "attack_bonus", "kamui", mode=mode).value == 0


def test_kamui_pa_per_source_not_activation(rules):
    assert apply(rules, 0, "pa_per_damage_source", "kamui", mode="intangible").value == 1
    assert apply(rules, 4, "pa_cost", "kamui", mode="intangible").value == 4


def test_kikousen_attack_bonus_not_damage(rules):
    assert apply(rules, 100, "total_fa", "kikousen").value == 100
    assert apply(rules, 0, "attack_bonus", "kikousen").value == 50
    assert apply(rules, 0, "damage_bonus", "kikousen").value == 0
    assert apply(rules, 6, "travel_po", "kikousen").value == 0


@pytest.mark.parametrize("nonorganic,inside,expected", [
    (True, True, 20), (True, False, 40), (False, True, 40),
])
def test_ionic_resistance(rules, nonorganic, inside, expected):
    assert apply(rules, 40, "effective_resistance", "kikousen",
                 target_nonorganic=nonorganic, target_in_ionic_area=inside).value == expected


@pytest.mark.parametrize("jutsu,bonus", [("housenka", 4), ("kamaitachi", 5)])
def test_half_attribute_and_escalating_cost(rules, jutsu, bonus):
    attr = apply(rules, 101, "attribute", jutsu).value
    assert attr == Fraction(101, 2)
    assert apply(rules, 0, "attack_bonus", jutsu).value == bonus
    assert [apply(rules, 10, "cp_cost", jutsu, prior_consecutive_shots=i).value
            for i in range(3)] == [10, 30, 90]


def test_timing_and_dodge_components(rules):
    assert apply(rules, 4, "execution_po", "tensaigiri").value == 3
    assert apply(rules, 4, "pa_cost", "tensaigiri").value == 4
    assert apply(rules, 0, "dodge_bonus", "hiraishin", mode="dodge").value == 60
    assert apply(rules, 0, "dodge_bonus", "hiraishin", mode="seal").value == 0


@pytest.mark.parametrize("mode,pa,cp", [("summon", 1, 10), ("seal", 3, 25)])
def test_raikou_modes(rules, mode, pa, cp):
    assert apply(rules, 1, "pa_cost", "raikou_kenka", mode=mode).value == pa
    assert apply(rules, 10, "cp_cost", "raikou_kenka", mode=mode).value == cp


def test_variable_target_cost(rules):
    assert apply(rules, 10, "cp_cost", "oto_shuusei", target_count=3).value == 30
    assert apply(rules, 20, "cp_cost", "kanashibari", affected_sector_count=3).value == 60
    assert apply(rules, 108, "total_fa", "kanashibari", extra_sector_count=2).value == 78
    with pytest.raises(EffectError, match="inconsistentes"):
        apply(rules, 20, "cp_cost", "kanashibari",
              affected_sector_count=3, extra_sector_count=1)


@pytest.mark.parametrize("damage_type,ba,valid", [
    ("cut", 20, True), ("cut", 21, False), ("piercing", 10, False),
])
def test_requirements_separate_from_modifiers(rules, damage_type, ba, valid):
    failures = unmet_requirements(rules, ctx("tensaigiri", weapon_damage_type=damage_type,
                                            weapon_base_ba=ba))
    assert bool(failures) != valid


def test_missing_fact_and_type_fail_closed(rules):
    with pytest.raises(EffectError, match="Fato ausente"):
        apply(rules, 0, "hit_bonus", "kamui")
    with pytest.raises(EffectError, match="Tipo incompatível"):
        apply(rules, 0, "attack_bonus", active=("seiryuken",), uses_imbued_weapon=1)
    with pytest.raises(EffectError, match="Fato ausente"):
        apply(rules, 0, "attack_bonus", active=("tsubasa_keshin",), melee=False)


@pytest.mark.parametrize("count", [-1, 1.5, True, float("inf"), 1001])
def test_invalid_scaling(rules, count):
    with pytest.raises(EffectError):
        apply(rules, 10, "cp_cost", "housenka", prior_consecutive_shots=count)


def test_pending_and_unmodeled_sources(rules):
    assert pending_effects(rules, ctx("kagami"))
    assert pending_effects(rules, ctx("sharingan"))  # activation before active
    result = apply(rules, 100, "total_fa", "unknown")
    assert result.unmodeled_sources == (("jutsu", "unknown"),)


def test_item_source(rules):
    context = EffectContext(("item", "bow"), frozenset(), {})
    result = evaluate_component(4, "execution_po", rules, context)
    assert result.value == 3 and result.trace[0].source == ("item", "bow")
    assert result.pending


def test_priority_and_conflicting_set():
    a = Effect(id="a", trait_id="x", scope="active", component="total_fa",
               operation="add", value="10", priority=10, note="test")
    b = Effect(id="b", trait_id="x", scope="active", component="total_fa",
               operation="multiply", value="2", priority=20, note="test")
    context = EffectContext(None, frozenset({("trait", "x")}), {})
    assert evaluate_component(100, "total_fa", (b, a), context).value == 220
    first = Effect.model_validate({**a.model_dump(), "operation": "set"})
    second = Effect.model_validate({**first.model_dump(), "id": "c"})
    with pytest.raises(EffectError, match="SET concorrentes"):
        evaluate_component(100, "total_fa", (first, second), context)
    with pytest.raises(EffectError, match="duplicados"):
        evaluate_component(100, "total_fa", (a, a), context)


@pytest.mark.parametrize("changes", [
    {"jutsu_id": None}, {"item_id": "bow"}, {"operation": "exec"},
    {"value": "1+2"}, {"value": "1/0"}, {"parameter": "x"},
    {"component": "manual"},
])
def test_invalid_effect(changes):
    data = dict(id="a", jutsu_id="x", scope="action", component="attack_bonus",
                operation="add", value="1", note="teste")
    with pytest.raises(ValidationError):
        Effect.model_validate({**data, **changes})


def test_condition_types():
    with pytest.raises(ValidationError):
        Condition(fact_key="x", operator="gt", expected="foo")
    condition = Condition(fact_key="x", operator="eq", expected=1)
    with pytest.raises(EffectError):
        condition.matches({"x": True})


@pytest.mark.parametrize("sql", [
    "UPDATE effects SET jutsu_id='missing' WHERE id='tensaigiri_weapon'",
    "UPDATE effects SET item_id='bow' WHERE id='tensaigiri_weapon'",
    "UPDATE effects SET operation='exec' WHERE id='tensaigiri_weapon'",
    "INSERT INTO conditions VALUES ('missing',1,'x','eq','1')",
])
def test_sql_constraints(db, sql):
    with pytest.raises(sqlite3.IntegrityError):
        db.execute(sql)


def test_catalog_coverage_and_idempotency(db, rules):
    ids = {r[0] for r in db.execute("SELECT id FROM jutsus")}
    assert {e.jutsu_id for e in rules if e.operation == "pending" and e.jutsu_id} == ids
    assert len(ids) == 26
    before = db.total_changes
    load_data(db)
    assert db.total_changes == before
    validate_database(db)


def create_v2(db):
    db.executescript("\n".join((SQL_DIR / path).read_text(encoding="utf-8") for path in (
        "schema.sql", "seed.sql", "migrations/002_jutsus.sql",
    )) + "\nPRAGMA user_version=2;")
    load_data(db, DATA_FILES[:-1])
    db.execute("UPDATE characters SET agility=121 WHERE id='takeshi'")
    db.commit()


def test_migrate_v2_preserves_records():
    with closing(connect_database(":memory:")) as db:
        create_v2(db)
        before = [tuple(row) for row in db.execute("SELECT * FROM character_items ORDER BY id")]
        assert not initialize_database(db, SQL_DIR)
        assert db.execute("PRAGMA user_version").fetchone()[0] == 6
        load_data(db)
        assert db.execute("SELECT agility FROM characters WHERE id='takeshi'").fetchone()[0] == 121
        assert before == [tuple(row) for row in db.execute(
            "SELECT * FROM character_items ORDER BY id"
        )]
        assert db.execute("SELECT count(*) FROM character_jutsus").fetchone()[0] == 28
        assert not initialize_database(db, SQL_DIR)


def test_v2_rollback(tmp_path):
    migrations = tmp_path / "migrations"
    migrations.mkdir()
    (migrations / "005_block_profiles.sql").write_bytes(
        (SQL_DIR / "migrations" / "005_block_profiles.sql").read_bytes()
    )
    (migrations / "006_elemental_interactions.sql").write_bytes(
        (SQL_DIR / "migrations" / "006_elemental_interactions.sql").read_bytes()
    )
    (migrations / "004_statuses.sql").write_bytes(
        (SQL_DIR / "migrations" / "004_statuses.sql").read_bytes()
    )
    sql = (SQL_DIR / "migrations" / "003_effects.sql").read_text(encoding="utf-8")
    (migrations / "003_effects.sql").write_text(sql + "\nINVALID SQL;", encoding="utf-8")
    with closing(connect_database(":memory:")) as db:
        create_v2(db)
        with pytest.raises(sqlite3.OperationalError):
            initialize_database(db, tmp_path)
        assert db.execute("PRAGMA user_version").fetchone()[0] == 2
        assert not db.execute("SELECT name FROM sqlite_master WHERE name='effects'").fetchone()
        assert db.execute("SELECT count(*) FROM character_jutsus").fetchone()[0] == 28


@pytest.mark.parametrize("uses,expected", [(0, 65), (1, 130), (2, 260), (3, 520), (4, 1040)])
def test_shiranui_mission_costs(rules, uses, expected):
    for component in ("cp_cost", "sp_cost"):
        assert apply(rules, 65, component, "shiranui", prior_mission_uses=uses).value == expected
    assert apply(rules, 4, "pa_cost", "shiranui", prior_mission_uses=uses).value == 4


def test_shiranui_requires_mission_count(rules):
    with pytest.raises(EffectError, match="prior_mission_uses"):
        apply(rules, 65, "cp_cost", "shiranui", prior_consecutive_shots=1)


@pytest.mark.parametrize("count", [-1, 1.5, True])
def test_shiranui_invalid_mission_count(rules, count):
    with pytest.raises(EffectError):
        apply(rules, 65, "sp_cost", "shiranui", prior_mission_uses=count)


def test_tensaigiri_uses_original_weapon_bonus_with_seiryuken(rules):
    context = ctx("tensaigiri", ("seiryuken",), uses_imbued_weapon=True,
                  weapon_damage_type="cut", weapon_base_ba=20)
    assert not unmet_requirements(rules, context)
    weapon = evaluate_component(20, "weapon_base_ba", rules, context).value
    bonus = evaluate_component(0, "attack_bonus", rules, context).value
    assert 100 + weapon + bonus == 149


def test_revision_updates_old_notes_and_preserves_manual_edits(db):
    db.execute("DELETE FROM effects WHERE id IN ('shiranui_cp','shiranui_sp')")
    db.execute("UPDATE effects SET note=? WHERE id='shiranui_pending'", (
        "Dobrar custos por utilização na missão: confirmar indexação da primeira; "
        "avanço e Em Chamas.",
    ))
    db.execute("UPDATE effects SET note='Nota manual' WHERE id='bow_pending'")
    db.commit()
    load_data(db)
    assert apply(load_effects(db), 65, "cp_cost", "shiranui", prior_mission_uses=2).value == 260
    assert "confirmar indexação" not in db.execute(
        "SELECT note FROM effects WHERE id='shiranui_pending'"
    ).fetchone()[0]
    assert db.execute(
        "SELECT note FROM effects WHERE id='bow_pending'"
    ).fetchone()[0] == "Nota manual"
    before = db.total_changes
    load_data(db)
    assert db.total_changes == before


def test_kikousen_catalog_correction_on_existing_database(db):
    db.execute("UPDATE effects SET component='damage_bonus', note='Bônus de dano, não BA.' "
               "WHERE id='kikousen_damage'")
    db.execute("UPDATE jutsus SET rules_text='Bônus de DANO +50, não BA' WHERE id='kikousen'")
    db.execute("UPDATE effects SET note='Nota manual' WHERE id='bow_pending'")
    db.commit()
    load_data(db)
    rules = load_effects(db)
    assert apply(rules, 0, "attack_bonus", "kikousen").value == 50
    assert apply(rules, 0, "damage_bonus", "kikousen").value == 0
    assert db.execute("SELECT count(*) FROM effects WHERE id='kikousen_damage'").fetchone()[0] == 1
    assert "Bônus de Ataque +50" in db.execute(
        "SELECT rules_text FROM jutsus WHERE id='kikousen'"
    ).fetchone()[0]
    assert db.execute(
        "SELECT note FROM effects WHERE id='bow_pending'"
    ).fetchone()[0] == "Nota manual"
    before = db.total_changes
    load_data(db)
    assert db.total_changes == before
