"""Conexão, inicialização e verificação do SQLite."""

import sqlite3
from pathlib import Path

SCHEMA_VERSION = 1
REQUIRED_TABLES = frozenset({
    "characters", "items", "weapon_modes", "character_items", "sectors",
    "armor_profiles", "armor_slot_sectors", "armor_categories",
})


def connect_database(path: str | Path) -> sqlite3.Connection:
    """Abre conexão com integridade referencial ativa; fechar após o uso."""
    connection = sqlite3.connect(path)
    try:
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        if connection.execute("PRAGMA foreign_keys").fetchone()[0] != 1:
            raise RuntimeError("Não foi possível habilitar as chaves estrangeiras.")
    except BaseException:
        connection.close()
        raise
    return connection


def validate_armor_categories(connection: sqlite3.Connection) -> None:
    """Exige três faixas inclusivas, contínuas, cobrindo todos os BDs >= 0."""
    rows = connection.execute(
        "SELECT id, min_bd, max_bd FROM armor_categories ORDER BY min_bd"
    ).fetchall()
    if len(rows) != 3:
        raise ValueError("Devem existir três categorias de armadura.")
    expected_min = 0
    for index, (row, category) in enumerate(zip(rows, ("light", "medium", "heavy"), strict=True)):
        if row[0] != category or row[1] != expected_min:
            raise ValueError("Faixas de armadura inválidas: ordem, lacuna ou sobreposição.")
        if index == 2:
            if row[2] is not None:
                raise ValueError("A última categoria deve ser ilimitada.")
        else:
            if row[2] is None or row[2] < row[1]:
                raise ValueError("Faixa de armadura inválida.")
            expected_min = row[2] + 1


def _tables(connection: sqlite3.Connection) -> set[str]:
    return {row[0] for row in connection.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
    )}


def validate_database(connection: sqlite3.Connection) -> None:
    """Valida integridade física, referencial e faixas defensivas."""
    missing = REQUIRED_TABLES - _tables(connection)
    if missing:
        raise ValueError(f"Tabelas ausentes: {', '.join(sorted(missing))}")
    if connection.execute("PRAGMA foreign_keys").fetchone()[0] != 1:
        raise ValueError("Chaves estrangeiras desabilitadas.")
    if connection.execute("PRAGMA foreign_key_check").fetchone() is not None:
        raise ValueError("Banco possui referências inválidas.")
    if [row[0] for row in connection.execute("PRAGMA integrity_check")] != ["ok"]:
        raise ValueError("Falha na integridade do SQLite.")
    validate_armor_categories(connection)


def initialize_database(connection: sqlite3.Connection, sql_directory: Path) -> bool:
    """Cria schema v1 em banco vazio; valida e preserva um banco já inicializado.

    Retorna True se criado; False se já existia. Nunca recria tabelas ou seed.
    O chamador deve fornecer uma conexão sem transação aberta.
    """
    if connection.in_transaction:
        raise ValueError("Inicialização exige conexão sem transação aberta.")
    if connection.execute("PRAGMA foreign_keys").fetchone()[0] != 1:
        raise ValueError("Chaves estrangeiras desabilitadas.")
    if sqlite3.sqlite_version_info < (3, 37, 0):
        raise RuntimeError("SQLite 3.37 ou superior é necessário para tabelas STRICT.")
    version = connection.execute("PRAGMA user_version").fetchone()[0]
    if version == SCHEMA_VERSION:
        validate_database(connection)
        return False
    if version != 0 or _tables(connection):
        raise ValueError("Banco existente com esquema desconhecido; nenhuma alteração realizada.")
    schema = (sql_directory / "schema.sql").read_text(encoding="utf-8")
    seed = (sql_directory / "seed.sql").read_text(encoding="utf-8")
    try:
        connection.executescript(f"BEGIN IMMEDIATE;\n{schema}\n{seed}\n")
        validate_database(connection)
        connection.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
        connection.commit()
    except BaseException:
        connection.rollback()
        raise
    return True
