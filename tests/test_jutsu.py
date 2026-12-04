"""Metadados de técnicas, carga manual e migração v1 -> v2."""

import sqlite3
from contextlib import closing
from pathlib import Path

import pytest
from pydantic import ValidationError

from shinobi_sekai.domain.jutsu import CharacterAbilities, Jutsu
from shinobi_sekai.infrastructure.sqlite_database import (
    connect_database,
    initialize_database,
    validate_database,
)
from shinobi_sekai.infrastructure.sqlite_repository import load_character_abilities

SQL_DIR = Path(__file__).resolve().parents[1] / "database"
DATA_FILES = ("characters.sql", "equipment_catalog.sql", "inventory.sql", "sectors.sql",
              "jutsus.sql")


def load_data(db, names=DATA_FILES):
    sql = "\n".join((SQL_DIR / "data" / name).read_text(encoding="utf-8") for name in names)
    db.executescript(sql)


@pytest.fixture
def db():
    with closing(connect_database(":memory:")) as connection:
        initialize_database(connection, SQL_DIR)
        load_data(connection)
        yield connection


def create_v1(db):
    db.executescript(
        (SQL_DIR / "schema.sql").read_text(encoding="utf-8")
        + "\n" + (SQL_DIR / "seed.sql").read_text(encoding="utf-8")
        + "\nPRAGMA user_version = 1;"
    )
    load_data(db, DATA_FILES[:-1])
    db.commit()


def test_migration_preserves_v1_records(tmp_path):
    path = tmp_path / "existing.db"
    with closing(connect_database(path)) as connection:
        create_v1(connection)
        connection.execute("UPDATE characters SET agility=120 WHERE id='takeshi'")
        connection.execute(
            "UPDATE character_items SET is_destroyed=1 WHERE character_id='takeshi'"
        )
        connection.commit()
        rows = connection.execute("SELECT * FROM character_items ORDER BY id")
        old = [tuple(row) for row in rows]
        assert not initialize_database(connection, SQL_DIR)
        assert connection.execute("PRAGMA user_version").fetchone()[0] == 6
        assert connection.execute(
            "SELECT agility FROM characters WHERE id='takeshi'"
        ).fetchone()[0] == 120
        current = connection.execute("SELECT * FROM character_items ORDER BY id")
        assert old == [tuple(row) for row in current]
        assert not initialize_database(connection, SQL_DIR)
        load_data(connection)
        current = connection.execute("SELECT * FROM character_items ORDER BY id")
        assert old == [tuple(row) for row in current]
        validate_database(connection)


def test_migration_failure_rolls_back(tmp_path):
    (tmp_path / "migrations").mkdir()
    (tmp_path / "migrations" / "005_block_profiles.sql").write_bytes(
        (SQL_DIR / "migrations" / "005_block_profiles.sql").read_bytes()
    )
    (tmp_path / "migrations" / "006_elemental_interactions.sql").write_bytes(
        (SQL_DIR / "migrations" / "006_elemental_interactions.sql").read_bytes()
    )
    (tmp_path / "migrations" / "004_statuses.sql").write_bytes(
        (SQL_DIR / "migrations" / "004_statuses.sql").read_bytes()
    )
    (tmp_path / "migrations" / "003_effects.sql").write_bytes(
        (SQL_DIR / "migrations" / "003_effects.sql").read_bytes()
    )
    migration = (SQL_DIR / "migrations" / "002_jutsus.sql").read_text(encoding="utf-8")
    (tmp_path / "migrations" / "002_jutsus.sql").write_text(
        migration + "\nINSERT INTO nonexistent VALUES(1);", encoding="utf-8"
    )
    with closing(connect_database(":memory:")) as connection:
        create_v1(connection)
        with pytest.raises(sqlite3.OperationalError):
            initialize_database(connection, tmp_path)
        assert connection.execute("PRAGMA user_version").fetchone()[0] == 1
        assert connection.execute("SELECT count(*) FROM characters").fetchone()[0] == 2
        assert connection.execute(
            "SELECT name FROM sqlite_master WHERE name='jutsus'"
        ).fetchone() is None


def test_catalog_counts(db):
    assert db.execute("SELECT count(*) FROM jutsus").fetchone()[0] == 26
    assert db.execute("SELECT count(*) FROM character_jutsus").fetchone()[0] == 28
    assert db.execute("SELECT count(*) FROM elements").fetchone()[0] == 2
    assert db.execute("SELECT count(*) FROM traits").fetchone()[0] == 2


def test_reload_is_idempotent(db):
    before = db.total_changes
    load_data(db)
    assert db.total_changes == before


@pytest.mark.parametrize("character_id, count, trait", [
    ("takeshi", 13, "uchiha"), ("sasame", 15, "generalist"),
])
def test_load_abilities(db, character_id, count, trait):
    abilities = load_character_abilities(db, character_id)
    assert abilities is not None
    assert len(abilities.jutsus) == count
    assert {t.id for t in abilities.traits} == {trait}
    assert {e.id for e in abilities.elements} == {"katon", "fuuton"}
    assert all(isinstance(j, Jutsu) for j in abilities.jutsus)


def test_missing_character(db):
    assert load_character_abilities(db, "nonexistent") is None


def test_shared_henge(db):
    takeshi = load_character_abilities(db, "takeshi")
    sasame = load_character_abilities(db, "sasame")
    assert next(j for j in takeshi.jutsus if j.id == "henge") == next(
        j for j in sasame.jutsus if j.id == "henge"
    )


def test_raikou_kenka_official(db):
    rows = db.execute("SELECT * FROM jutsus WHERE family_id='raikou_kenka'").fetchall()
    assert len(rows) == 1
    row = rows[0]
    assert row["id"] == "raikou_kenka"
    assert row["rules_status"] == "official"
    assert row["pa_cost"] == 1 and row["cp_cost"] == 10
    assert "3 PA e 25 PC" in row["rules_text"]
    assert "1/10" not in row["rules_text"]
    assert "3 kg por setor" in row["rules_text"] and "5 kg" in row["rules_text"]
    assert row["source_url"].endswith("t=43")
    for character_id in ("takeshi", "sasame"):
        abilities = load_character_abilities(db, character_id)
        assert any(j.id == "raikou_kenka" for j in abilities.jutsus)


def test_verified_catalog(db):
    rows = db.execute("SELECT id, source_url FROM jutsus WHERE rules_status='official'")
    assert {row["id"] for row in rows} == {
        "raikou_kenka", "henge", "kinobori", "shoushagan", "hiraishin",
    }
    conflicts = db.execute("SELECT count(*) FROM jutsus WHERE rules_status='source_conflict'")
    assert conflicts.fetchone()[0] == 0


def test_upgrade_provisional_catalog(db):
    # Simula banco v2 que recebeu a carga provisória antes da correção.
    row = dict(db.execute("SELECT * FROM jutsus WHERE id='raikou_kenka'").fetchone())
    db.execute("DELETE FROM character_jutsus WHERE jutsu_id='raikou_kenka'")
    db.execute("DELETE FROM jutsus WHERE id='raikou_kenka'")
    for character in ("takeshi", "sasame"):
        row.update(id=f"raikou_kenka_{character}", rules_status="source_conflict",
                   rules_text="Descrição provisória")
        db.execute(
            f"INSERT INTO jutsus ({','.join(row)}) VALUES ({','.join('?' for _ in row)})",
            tuple(row.values()),
        )
        db.execute("INSERT INTO character_jutsus VALUES (?,?)", (character, row["id"]))
    db.execute("UPDATE jutsus SET rules_status='sheet_snapshot' WHERE id='henge'")
    db.execute("UPDATE jutsus SET rules_text='Edição manual' WHERE id='kamui'")
    db.execute("UPDATE characters SET agility=120 WHERE id='takeshi'")
    db.commit()
    load_data(db)
    test_raikou_kenka_official(db)
    test_catalog_counts(db)
    test_verified_catalog(db)
    assert db.execute(
        "SELECT rules_text FROM jutsus WHERE id='kamui'"
    ).fetchone()[0] == "Edição manual"
    assert db.execute("SELECT agility FROM characters WHERE id='takeshi'").fetchone()[0] == 120
    validate_database(db)
    before = db.total_changes
    load_data(db)
    assert db.total_changes == before


def test_metadata_distinguishes_costs_and_concentration(db):
    techniques = {j.id: j for j in load_character_abilities(db, "takeshi").jutsus}
    assert techniques["sharingan"].rank is None
    assert techniques["sharingan"].maintenance_cp == 5
    assert not techniques["sharingan"].concentration
    assert techniques["seiryuken"].concentration
    assert techniques["seiryuken"].maintenance_cp == 15
    assert techniques["housenka"].variable_cost
    assert techniques["tensaigiri"].pa_cost == 4
    assert techniques["tensaigiri"].sp_cost == 40
    assert techniques["tensaigiri"].cp_cost == 40


def test_unlimited_range_and_attack_bonus(db):
    techniques = {j.id: j for j in load_character_abilities(db, "sasame").jutsus}
    assert techniques["hiraishin"].range_kind == "unlimited"
    assert techniques["hiraishin"].range_grids is None
    assert "Bônus de Ataque +50" in techniques["kikousen"].rules_text
    assert techniques["chakra_loan"].maintenance_pa == 2


@pytest.mark.parametrize("sql", [
    "UPDATE jutsus SET cp_cost=-1 WHERE id='henge'",
    "UPDATE jutsus SET rank='X' WHERE id='henge'",
    "UPDATE jutsus SET range_grids=NULL WHERE id='henge'",
    "UPDATE jutsus SET concentration=2 WHERE id='henge'",
    "UPDATE jutsus SET element_id='invalid' WHERE id='henge'",
    "INSERT INTO character_jutsus VALUES ('missing','henge')",
    "INSERT INTO character_jutsus VALUES ('takeshi','missing')",
    "INSERT INTO character_jutsus VALUES ('takeshi','henge')",
])
def test_sql_constraints(db, sql):
    with pytest.raises(sqlite3.IntegrityError):
        db.execute(sql)


@pytest.mark.parametrize("changes", [
    {"pa_cost": -1}, {"variable_cost": 1}, {"rank": None},
    {"range_kind": "unlimited"}, {"rules_text": " "},
])
def test_domain_constraints(db, changes):
    abilities = load_character_abilities(db, "takeshi")
    jutsu = next(j for j in abilities.jutsus if j.id == "henge")
    with pytest.raises(ValidationError):
        Jutsu.model_validate({**jutsu.model_dump(), **changes})


def test_family_uniqueness(db):
    takeshi = load_character_abilities(db, "takeshi")
    sasame = load_character_abilities(db, "sasame")
    original = next(j for j in sasame.jutsus if j.family_id == "raikou_kenka")
    other = Jutsu.model_validate({**original.model_dump(), "id": "raikou_variant"})
    with pytest.raises(ValidationError, match="mesma técnica"):
        CharacterAbilities(character_id="takeshi", jutsus=takeshi.jutsus + (other,))
