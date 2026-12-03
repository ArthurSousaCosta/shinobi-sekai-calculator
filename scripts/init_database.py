"""Gera o banco local a partir do SQL versionado; não sobrescreve dados."""

import argparse
from contextlib import closing
from pathlib import Path

from shinobi_sekai.infrastructure.sqlite_database import (
    SCHEMA_VERSION,
    connect_database,
    initialize_database,
)

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=ROOT / "database" / "shinobi_sekai.db")
    args = parser.parse_args()
    path = args.db.resolve()
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(connect_database(path)) as connection:
        previous = connection.execute("PRAGMA user_version").fetchone()[0]
        created = initialize_database(connection, ROOT / "database")
    message = "Banco criado" if created else (
        f"Banco migrado para v{SCHEMA_VERSION}"
        if previous < SCHEMA_VERSION else "Banco existente validado"
    )
    print(f"{message}: {path}")


if __name__ == "__main__":
    main()
