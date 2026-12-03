"""Condições temporárias, efeitos periódicos e migração SQLite v4."""

import sqlite3
from contextlib import closing
from fractions import Fraction
from pathlib import Path

import pytest

from shinobi_sekai.domain.character import CharacterState
from shinobi_sekai.domain.sector import BodyState, apply_sector_damage, resolve_sector_impact
from shinobi_sekai.domain.status import (
    ConditionsState,
    StatusGrant,
    active_pa_penalty,
    apply_condition,
    apply_hit_debuffs,
    exhaustion_required,
    finish_turn,
    remove_condition,
    select_attack_statuses,
    select_debuff,
    status_modifiers,
)
from shinobi_sekai.infrastructure.sqlite_database import connect_database, initialize_database
from shinobi_sekai.infrastructure.sqlite_repository import (
    load_character,
    load_equipment_state,
    load_sector_profiles,
    load_status_catalog,
)

SQL_DIR = Path(__file__).resolve().parents[1] / "database"
DATA = ("characters.sql", "equipment_catalog.sql", "inventory.sql", "sectors.sql",
        "jutsus.sql", "effects.sql", "statuses.sql")


def load(db, files=DATA):
    db.executescript("\n".join((SQL_DIR / "data" / f).read_text(encoding="utf-8") for f in files))


@pytest.fixture
def db():
    with closing(connect_database(":memory:")) as conn:
        initialize_database(conn, SQL_DIR)
        load(conn)
        yield conn


@pytest.fixture
def catalog(db):
    return load_status_catalog(db)


@pytest.fixture
def resources(db):
    return CharacterState.from_character(load_character(db, "takeshi"))


@pytest.fixture
def state():
    return ConditionsState("takeshi")


def add(state, resources, catalog, profile_id, instance_id="one", **kwargs):
    kind = kwargs.pop("kind", "status")
    return apply_condition(state, resources, catalog, kind=kind, profile_id=profile_id,
                           instance_id=instance_id, **kwargs)


def test_catalog_and_load_are_idempotent(db, catalog):
    assert len(catalog.statuses) == 13
    assert len(catalog.debuffs) == 36
    before = db.total_changes
    load(db, ("statuses.sql",))
    assert db.total_changes == before
    assert db.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize("sector,damage,expected", [
    ("head", 114, None), ("head", 115, 50), ("head", 137, 50), ("head", 138, 60),
    ("head", 161, 70), ("head", 184, 80), ("head", 207, 90), ("head", 230, 100),
    ("torso", 184, 50), ("left_arm", 69, 50), ("right_leg", 138, 100),
])
def test_select_single_highest_threshold(db, catalog, resources, sector, damage, expected):
    body = BodyState.from_character(resources.character, load_sector_profiles(db))
    hit = apply_sector_damage(body, {sector: damage}).hits[0]
    selected = select_debuff(hit, catalog)
    assert (selected.threshold_percent if selected else None) == expected


def test_separate_small_hits_do_not_accumulate(db, catalog, resources):
    body = BodyState.from_character(resources.character, load_sector_profiles(db))
    first = apply_sector_damage(body, {"head": 90})
    second = apply_sector_damage(first.state, {"head": 90})
    assert select_debuff(first.hits[0], catalog) is None
    assert select_debuff(second.hits[0], catalog) is None


def test_hit_debuff_and_interruption(db, catalog, state, resources):
    body = BodyState.from_character(resources.character, load_sector_profiles(db))
    hit = apply_sector_damage(body, {"head": 161}).hits
    after_hit = resources.with_resources(current_hp=299)
    result = apply_hit_debuffs(state, after_hit, catalog, hit, attack_id="attack1")
    assert result.conditions.entries[0].profile_id == "head_nose"
    assert result.events == ("interrupted",)
    assert result.resources.current_hp == 294
    assert result.conditions.entries[0].expires_after_turn == 5


def test_zero_sector_event(db, catalog, state, resources):
    body = BodyState.from_character(resources.character, load_sector_profiles(db))
    hit = apply_sector_damage(body, {"torso": 368}).hits
    result = apply_hit_debuffs(state, resources, catalog, hit, attack_id="attack")
    assert "exhaustion:torso" in result.events
    assert result.conditions.pa_loss_this_turn == 1


def test_bleeding_ticks_immediately_and_not_twice_same_turn(catalog, state, resources):
    one = add(state, resources, catalog, "bleeding")
    two = add(one.conditions, one.resources, catalog, "bleeding", "two")
    assert two.resources.current_hp == 450
    next_turn = finish_turn(two.conditions, two.resources, catalog)
    assert next_turn.resources.current_hp == 450
    end_second = finish_turn(next_turn.conditions, next_turn.resources, catalog)
    assert end_second.resources.current_hp == 440
    assert resources.current_hp == 460


def test_timed_bleeding_expiration(catalog, state, resources):
    result = add(state, resources, catalog, "head_nose", kind="debuff")
    for _ in range(5):
        result = finish_turn(result.conditions, result.resources, catalog)
    assert result.conditions.entries == ()
    assert result.resources.current_hp == 435
    assert finish_turn(result.conditions, result.resources, catalog).resources.current_hp == 435


def test_fractures_stack_and_recovery_no_pa_refund(catalog, state, resources):
    one = add(state, resources, catalog, "fracture")
    two = add(one.conditions, one.resources, catalog, "fracture", "two")
    assert two.conditions.pa_loss_this_turn == 2
    healed = remove_condition(two.conditions, catalog, "one", reason="medical")
    assert active_pa_penalty(healed, catalog) == 1
    assert status_modifiers(healed, catalog).remaining_pa_budget() == 4
    next_turn = finish_turn(healed, two.resources, catalog)
    assert status_modifiers(next_turn.conditions, catalog).remaining_pa_budget() == 5


def test_recovery_and_reapplication_same_turn(catalog, state, resources):
    one = add(state, resources, catalog, "fracture")
    healed = remove_condition(one.conditions, catalog, "one", reason="medical")
    two = add(healed, one.resources, catalog, "fracture", "two")
    assert two.conditions.pa_loss_this_turn == 2


def test_burning_and_nonstacking(catalog, state, resources):
    one = add(state, resources, catalog, "burning")
    assert one.resources.current_hp == 446  # 9.2 + 5 -> 14
    two = add(one.conditions, one.resources, catalog, "burning", "two")
    assert two.resources.current_hp == 446
    assert active_pa_penalty(two.conditions, catalog) == 1


@pytest.mark.parametrize("stamina", [10, 15])
def test_suffocation_and_exhaustion(catalog, state, resources, stamina):
    first = add(state, resources.with_resources(current_sp=stamina), catalog, "suffocation")
    assert first.resources.current_hp == 460
    assert first.resources.current_sp == stamina
    assert "exhaustion_required" not in first.events
    end = finish_turn(first.conditions, first.resources, catalog)
    assert end.resources.current_hp == 437
    assert end.resources.current_sp == 0
    assert "exhaustion_required" in end.events
    # O resolvedor materializa Exausto depois do pulso que zerou PS.
    exhausted = add(end.conditions, end.resources, catalog, "exhausted", "exhausted")
    tick = finish_turn(exhausted.conditions, exhausted.resources, catalog)
    assert tick.resources.current_hp == 345  # 20% de 460
    assert tick.resources.current_sp == 0


def test_already_exhausted_suffocation(catalog, state, resources):
    first = add(state, resources, catalog, "exhausted")
    second = add(first.conditions, first.resources, catalog, "suffocation", "two")
    end = finish_turn(second.conditions, second.resources, catalog)
    assert end.resources.current_hp == 368
    assert end.resources.current_sp == 285


def test_suffocation_debuff_three_turns(catalog, state, resources):
    result = add(state, resources, catalog, "torso_respiratory", kind="debuff")
    for _ in range(3):
        result = finish_turn(result.conditions, result.resources, catalog)
    assert result.conditions.entries == ()
    assert result.resources.current_hp == 391
    assert result.resources.current_sp == 255


def test_combined_penalties_confirmed(catalog, state, resources):
    first = add(state, resources, catalog, "exhausted")
    second = add(first.conditions, first.resources, catalog, "knocked_down", "two")
    mods = status_modifiers(second.conditions, catalog, action_kind="weapon")
    assert mods.attribute_multiplier == Fraction(3, 8)
    assert "combined_attribute_penalties_order" not in mods.pending


@pytest.mark.parametrize("kwargs,torso,expected", [
    ({}, False, False), ({"current_cp": 0}, False, True),
    ({"current_sp": 0}, False, True), ({}, True, True),
])
def test_exhaustion_trigger(resources, kwargs, torso, expected):
    assert exhaustion_required(resources.with_resources(**kwargs), torso_depleted=torso) == expected


def test_stun_expires(catalog, state, resources):
    applied = add(state, resources, catalog, "stunned")
    assert status_modifiers(applied.conditions, catalog).remaining_pa_budget() == 3
    later = finish_turn(applied.conditions, applied.resources, catalog)
    assert status_modifiers(later.conditions, catalog).remaining_pa_budget() == 6


def test_exhausted_modifiers(catalog, state, resources):
    applied = add(state, resources, catalog, "exhausted")
    mods = status_modifiers(applied.conditions, catalog)
    assert mods.attribute_multiplier == Fraction(1, 2)
    assert mods.dodge_pa_floor == 2
    assert "walking_only" in mods.restrictions


def test_knocked_down_action_context(catalog, state, resources):
    applied = add(state, resources, catalog, "knocked_down")
    mods = status_modifiers(applied.conditions, catalog, action_kind="weapon")
    assert mods.attribute_multiplier == Fraction(3, 4)
    assert mods.action_pa_extra == 1
    assert mods.dodge_pa_floor == 2
    assert status_modifiers(applied.conditions, catalog).action_pa_extra == 0


def test_trauma_applies_only_to_used_limb(catalog, state, resources):
    applied = add(state, resources, catalog, "left_arm_trauma", kind="debuff")
    assert status_modifiers(applied.conditions, catalog,
                            used_sectors=frozenset({"right_arm"})).action_pa_extra == 0
    assert status_modifiers(applied.conditions, catalog,
                            used_sectors=frozenset({"left_arm"})).action_pa_extra == 2


def test_limb_dislocation(catalog, state, resources):
    applied = add(state, resources, catalog, "right_leg_dislocation", kind="debuff")
    assert "unusable:right_leg" in status_modifiers(
        applied.conditions, catalog, used_sectors=frozenset({"right_leg"})
    ).restrictions


@pytest.mark.parametrize("status,restriction", [
    ("paralyzed", "no_muscular_action"), ("immobilized", "no_grid_movement"),
    ("surprised", "no_active_dodge"), ("surprised", "no_active_block"),
])
def test_restrictions(catalog, state, resources, status, restriction):
    result = add(state, resources, catalog, status)
    assert restriction in status_modifiers(result.conditions, catalog).restrictions


@pytest.mark.parametrize("event", ["critical_hit", "interrupted"])
def test_events_not_persistent(catalog, state, resources, event):
    with pytest.raises(ValueError, match="evento"):
        add(state, resources, catalog, event)


def test_invalid_recovery(catalog, state, resources):
    applied = add(state, resources, catalog, "fracture")
    with pytest.raises(ValueError):
        remove_condition(applied.conditions, catalog, "one", reason="stand")


def test_cross_character_rejected(catalog, resources):
    with pytest.raises(ValueError, match="outro personagem"):
        add(ConditionsState("sasame"), resources, catalog, "fracture")


def test_critical_extra_excluded_from_armor(db, resources):
    body = BodyState.from_character(resources.character, load_sector_profiles(db))
    equipment = load_equipment_state(db, "takeshi")
    result = resolve_sector_impact(body, equipment, character_state=resources,
                                  damage_after_di_by_sector={"head": 80},
                                  armor_damage_after_di_by_sector={"head": 40})
    assert result.general_hp_lost == 80
    assert result.armor.state.armor_bd == 25


def test_critical_armor_input_validation(db, resources):
    body = BodyState.from_character(resources.character, load_sector_profiles(db))
    equipment = load_equipment_state(db, "takeshi")
    with pytest.raises(ValueError):
        resolve_sector_impact(body, equipment, character_state=resources,
                              damage_after_di_by_sector={"head": 40},
                              armor_damage_after_di_by_sector={"head": 80})


def create_v3(db):
    paths = [SQL_DIR / "schema.sql", SQL_DIR / "seed.sql"] + [
        SQL_DIR / "migrations" / f for f in ("002_jutsus.sql", "003_effects.sql")
    ]
    db.executescript("\n".join(p.read_text(encoding="utf-8") for p in paths)
                     + "\nPRAGMA user_version=3;")
    load(db, DATA[:-1])
    db.execute("UPDATE characters SET agility=120 WHERE id='takeshi'")
    db.commit()


def test_v3_migration_preserves_effects():
    with closing(connect_database(":memory:")) as db:
        create_v3(db)
        effects = [tuple(r) for r in db.execute("SELECT * FROM effects ORDER BY id")]
        assert not initialize_database(db, SQL_DIR)
        assert db.execute("PRAGMA user_version").fetchone()[0] == 6
        assert effects == [tuple(r) for r in db.execute("SELECT * FROM effects ORDER BY id")]
        assert load_character(db, "takeshi").agility == 120
        load(db)
        assert len(load_status_catalog(db).debuffs) == 36
        assert load_character(db, "takeshi").agility == 120


def test_migration_rolls_back(tmp_path):
    migrations = tmp_path / "migrations"
    migrations.mkdir()
    (migrations / "005_block_profiles.sql").write_bytes(
        (SQL_DIR / "migrations" / "005_block_profiles.sql").read_bytes()
    )
    (migrations / "006_elemental_interactions.sql").write_bytes(
        (SQL_DIR / "migrations" / "006_elemental_interactions.sql").read_bytes()
    )
    migration = (SQL_DIR / "migrations" / "004_statuses.sql").read_text(encoding="utf-8")
    (migrations / "004_statuses.sql").write_text(migration + "\nINVALID SQL;", encoding="utf-8")
    with closing(connect_database(":memory:")) as db:
        create_v3(db)
        with pytest.raises(sqlite3.OperationalError):
            initialize_database(db, tmp_path)
        assert db.execute("PRAGMA user_version").fetchone()[0] == 3
        assert not db.execute("SELECT name FROM sqlite_master WHERE name='statuses'").fetchone()


def test_sql_rejects_duplicate_debuff(db):
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("UPDATE sector_debuffs SET threshold_percent=60 WHERE id='head_deafness'")


def test_sql_rejects_bad_status_reference(db):
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("UPDATE sector_debuffs SET status_id='unknown' WHERE id='head_nose'")


@pytest.mark.parametrize("damage,expected", [(69, ()), (70, ("bleeding",)), (71, ("bleeding",))])
def test_conditional_status_threshold(catalog, damage, expected):
    result = select_attack_statuses(
        (StatusGrant("bleeding", "conditional"),), catalog,
        succeeded=True, attack_force=140, threshold_damage=damage,
    )
    assert result.status_ids == expected
    assert result.next_conditional_index == bool(expected)


def test_alternation_only_after_success(catalog):
    grants = (StatusGrant("fracture", "conditional"), StatusGrant("bleeding", "conditional"))
    index = 0
    for success, damage, expected in [
        (True, 50, ("fracture",)), (False, 60, ()), (True, 49, ()),
        (True, 50, ("bleeding",)), (True, 60, ("fracture",)),
    ]:
        result = select_attack_statuses(grants, catalog, succeeded=success,
                                        attack_force=100, threshold_damage=damage,
                                        conditional_index=index)
        assert result.status_ids == expected
        index = result.next_conditional_index
    assert index == 3


@pytest.mark.parametrize("success,expected", [(True, ("blindness",)), (False, ())])
def test_automatic_status_without_damage(catalog, success, expected):
    result = select_attack_statuses((StatusGrant("blindness", "automatic"),), catalog,
                                    succeeded=success, attack_force=50, threshold_damage=0)
    assert result.status_ids == expected
    assert result.next_conditional_index == 0


def test_no_declared_status(catalog):
    result = select_attack_statuses((), catalog, succeeded=True,
                                    attack_force=100, threshold_damage=100)
    assert result.status_ids == ()


def test_zero_fa_not_conditional(catalog):
    result = select_attack_statuses((StatusGrant("bleeding", "conditional"),), catalog,
                                    succeeded=True, attack_force=0, threshold_damage=0)
    assert result.status_ids == ()


@pytest.mark.parametrize("bad", [-1, True, 1.5])
def test_bad_rotation_index(catalog, bad):
    with pytest.raises(ValueError):
        select_attack_statuses((), catalog, succeeded=True, attack_force=1,
                               threshold_damage=1, conditional_index=bad)
