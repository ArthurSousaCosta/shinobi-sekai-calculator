"""Testes de fumaça da fundação do projeto; não validam regras de combate."""

import sqlite3
from contextlib import closing
from importlib.metadata import version

import shinobi_sekai


def test_package_is_importable():
    assert shinobi_sekai.__name__ == "shinobi_sekai"
    assert version("shinobi-sekai-calculator")


def test_sqlite_is_available():
    with closing(sqlite3.connect(":memory:")) as connection:
        connection.execute("PRAGMA foreign_keys = ON")
        assert connection.execute("PRAGMA foreign_keys").fetchone() == (1,)
        assert connection.execute("SELECT 1").fetchone() == (1,)
