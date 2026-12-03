"""Aplica SQL manual, preservando fichas e atualizando itens oficiais revisados."""

import argparse
from contextlib import closing
from pathlib import Path

from shinobi_sekai.infrastructure.sqlite_database import connect_database, validate_database
from shinobi_sekai.infrastructure.sqlite_repository import (
    load_character_abilities,
    load_effects,
    load_elemental_catalog,
    load_sector_profiles,
    load_status_catalog,
)

ROOT = Path(__file__).resolve().parents[1]
DATA_FILES = (
    "characters.sql", "equipment_catalog.sql", "inventory.sql", "sectors.sql", "jutsus.sql",
    "effects.sql", "statuses.sql", "block_profiles.sql", "elemental_interactions.sql",
)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=ROOT / "database" / "shinobi_sekai.db")
    args = parser.parse_args()
    if not args.db.is_file():
        parser.error("Execute scripts/init_database.py primeiro.")
    scripts = "\n".join(
        (ROOT / "database" / "data" / name).read_text(encoding="utf-8") for name in DATA_FILES
    )
    with closing(connect_database(args.db)) as connection:
        validate_database(connection)
        before = connection.total_changes
        try:
            connection.executescript("BEGIN IMMEDIATE;\n" + scripts)
            validate_database(connection)
            load_sector_profiles(connection)
            load_effects(connection)
            load_elemental_catalog(connection)
            load_status_catalog(connection)
            for character_id in ("takeshi", "sasame"):
                load_character_abilities(connection, character_id)
            connection.commit()
        except BaseException:
            connection.rollback()
            raise
        print(f"Cadastro aplicado: {connection.total_changes - before} registros.")
        print("Fichas e inventários existentes preservados; catálogo oficial revisado atualizado.")


if __name__ == "__main__":
    main()
