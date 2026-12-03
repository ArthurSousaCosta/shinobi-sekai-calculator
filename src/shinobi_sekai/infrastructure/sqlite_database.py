"""Conexão, inicialização e verificação do SQLite."""

import sqlite3
from pathlib import Path

SCHEMA_VERSION = 6
V1_TABLES = frozenset({
    "characters", "items", "weapon_modes", "character_items", "sectors",
    "armor_profiles", "armor_slot_sectors", "armor_categories",
})

V2_TABLES = V1_TABLES | {
    "elements", "traits", "jutsus", "character_jutsus", "character_traits",
    "character_elements",
}


V3_TABLES = V2_TABLES | {"effects", "conditions"}
V4_TABLES = V3_TABLES | {"statuses", "sector_debuffs"}
V5_TABLES = V4_TABLES | {"block_profiles"}
REQUIRED_TABLES = V5_TABLES | {"elemental_interactions"}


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


def _validate_tables(connection: sqlite3.Connection, required: frozenset[str]) -> None:
    """Valida integridade física, referencial e faixas defensivas."""
    missing = required - _tables(connection)
    if missing:
        raise ValueError(f"Tabelas ausentes: {', '.join(sorted(missing))}")
    if connection.execute("PRAGMA foreign_keys").fetchone()[0] != 1:
        raise ValueError("Chaves estrangeiras desabilitadas.")
    if connection.execute("PRAGMA foreign_key_check").fetchone() is not None:
        raise ValueError("Banco possui referências inválidas.")
    if [row[0] for row in connection.execute("PRAGMA integrity_check")] != ["ok"]:
        raise ValueError("Falha na integridade do SQLite.")
    validate_armor_categories(connection)


def validate_database(connection: sqlite3.Connection) -> None:
    """Valida esquema atual e integridade referencial."""
    if connection.execute("PRAGMA user_version").fetchone()[0] != SCHEMA_VERSION:
        raise ValueError("Versão do banco incompatível; execute init_database.py.")
    _validate_tables(connection, REQUIRED_TABLES)


def initialize_database(connection: sqlite3.Connection, sql_directory: Path) -> bool:
    """Cria banco v6 ou migra v1/v2/v3/v4/v5 sem apagar dados; True apenas na criação."""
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
    if version not in (0, 1, 2, 3, 4, 5) or (version == 0 and _tables(connection)):
        raise ValueError("Banco existente com esquema desconhecido; nenhuma alteração realizada.")
    if version in (1, 2, 3, 4, 5):
        versions = {1: V1_TABLES, 2: V2_TABLES, 3: V3_TABLES, 4: V4_TABLES, 5: V5_TABLES}
        _validate_tables(connection, versions[version])
    scripts = []
    if version == 0:
        scripts.extend([
            (sql_directory / "schema.sql").read_text(encoding="utf-8"),
            (sql_directory / "seed.sql").read_text(encoding="utf-8"),
        ])
    if version < 2:
        scripts.append(
            (sql_directory / "migrations" / "002_jutsus.sql").read_text(encoding="utf-8")
        )
    if version < 3:
        scripts.append(
            (sql_directory / "migrations" / "003_effects.sql").read_text(encoding="utf-8")
        )
    if version < 4:
        scripts.append(
            (sql_directory / "migrations" / "004_statuses.sql").read_text(encoding="utf-8")
        )
    if version < 5:
        scripts.append(
            (sql_directory / "migrations" / "005_block_profiles.sql").read_text(encoding="utf-8")
        )
    scripts.append(
        (sql_directory / "migrations" / "006_elemental_interactions.sql").read_text(
            encoding="utf-8"
        )
    )
    try:
        connection.executescript("BEGIN IMMEDIATE;\n" + "\n".join(scripts))
        connection.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
        validate_database(connection)
        connection.commit()
    except BaseException:
        connection.rollback()
        raise
    return version == 0
