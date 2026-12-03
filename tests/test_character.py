"""Validação do domínio e integração de leitura com SQLite (dados fictícios)."""

from contextlib import closing
from pathlib import Path

import pytest
from pydantic import ValidationError

from shinobi_sekai.domain.character import Character, CharacterState
from shinobi_sekai.infrastructure.sqlite_database import connect_database, initialize_database
from shinobi_sekai.infrastructure.sqlite_repository import (
    get_character,
    list_characters,
    load_character,
)

SQL_DIR = Path(__file__).resolve().parents[1] / "database"


def make_character(**overrides):
    values = dict(
        id="test", name="Ficha de teste", level=20, energy=25,
        strength=10, aura=110, agility=120, reflexes=0,
        max_hp=100, max_cp=200, max_sp=50,
    )
    values.update(overrides)
    return Character.model_validate(values)


@pytest.mark.parametrize("overrides", [
    {"id": " "}, {"name": ""}, {"level": 0}, {"level": 61},
    {"energy": -1}, {"strength": -1}, {"aura": -1}, {"agility": -1},
    {"reflexes": -1}, {"max_hp": 0}, {"max_cp": -1}, {"max_sp": -1},
    {"agility": 1.5}, {"level": "20"}, {"energy": True}, {"typo": 1},
])
def test_character_invalid_fields(overrides):
    with pytest.raises(ValidationError):
        make_character(**overrides)


def test_no_attribute_cap_and_zero_resources():
    character = make_character(strength=150, aura=180, agility=200, max_cp=0, max_sp=0)
    state = CharacterState.from_character(character)
    assert (character.strength, character.aura, character.agility) == (150, 180, 200)
    assert (state.current_cp, state.current_sp) == (0, 0)


def test_character_and_state_are_frozen():
    character = make_character()
    state = CharacterState.from_character(character)
    with pytest.raises(ValidationError):
        character.agility = 0
    with pytest.raises(ValidationError):
        state.current_hp = 0


def test_full_and_partial_start():
    character = make_character()
    full = CharacterState.from_character(character)
    partial = CharacterState.from_character(character, current_hp=0, current_cp=20)
    assert (full.current_hp, full.current_cp, full.current_sp) == (100, 200, 50)
    assert (partial.current_hp, partial.current_cp, partial.current_sp) == (0, 20, 50)


@pytest.mark.parametrize("overrides", [
    {"current_hp": -1}, {"current_cp": -1}, {"current_sp": -1},
    {"current_hp": 101}, {"current_cp": 201}, {"current_sp": 51},
    {"current_cp": 2.5}, {"current_sp": True}, {"current_hp": "100"},
])
def test_state_validates_on_creation_and_update(overrides):
    character = make_character()
    state = CharacterState.from_character(character)
    with pytest.raises(ValidationError):
        CharacterState.from_character(character, **overrides)
    with pytest.raises(ValidationError):
        state.with_resources(**overrides)
    assert (state.current_hp, state.current_cp, state.current_sp) == (100, 200, 50)


def test_states_are_independent():
    character = make_character()
    initial = CharacterState.from_character(character)
    first = initial.with_resources(current_hp=60, current_cp=0)
    second = initial.with_resources(current_sp=15)
    assert (initial.current_hp, initial.current_cp, initial.current_sp) == (100, 200, 50)
    assert (first.current_hp, first.current_cp, first.current_sp) == (60, 0, 50)
    assert (second.current_hp, second.current_cp, second.current_sp) == (100, 200, 15)
    assert first.character == second.character == character


def test_repository_loads_validated_character_without_writing():
    with closing(connect_database(":memory:")) as connection:
        initialize_database(connection, SQL_DIR)
        assert list_characters(connection) == []
        assert load_character(connection, "missing") is None
        assert load_character(connection, "' OR 1=1 --") is None
        for character in (
            make_character(id="z"),
            make_character(id="a", source_url="https://example.com"),
        ):
            connection.execute(
                """INSERT INTO characters
                   (id, name, level, energy, strength, aura, agility, reflexes,
                    max_hp, max_cp, max_sp, source_url)
                   VALUES (:id, :name, :level, :energy, :strength, :aura, :agility, :reflexes,
                           :max_hp, :max_cp, :max_sp, :source_url)""",
                character.model_dump(),
            )
        connection.commit()
        changes_before = connection.total_changes
        loaded = load_character(connection, "a")
        assert isinstance(loaded, Character)
        assert loaded.source_url == "https://example.com"
        assert [c.id for c in list_characters(connection)] == ["a", "z"]
        updated = CharacterState.from_character(loaded).with_resources(current_hp=15)
        assert updated.current_hp == 15
        assert get_character(connection, "a")["max_hp"] == 100
        assert connection.total_changes == changes_before
