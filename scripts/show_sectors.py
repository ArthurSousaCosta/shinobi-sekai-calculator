"""Exibe PVs máximos e fatores setoriais de uma ficha, sem alterar o banco."""

import argparse
from contextlib import closing
from pathlib import Path

from shinobi_sekai.domain.sector import BodyState
from shinobi_sekai.infrastructure.sqlite_database import connect_database
from shinobi_sekai.infrastructure.sqlite_repository import load_character, load_sector_profiles

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=ROOT / "database" / "shinobi_sekai.db")
    parser.add_argument("--id", required=True)
    args = parser.parse_args()
    if not args.db.is_file():
        parser.error("Execute scripts/init_database.py e scripts/load_mvp_data.py primeiro.")
    with closing(connect_database(args.db)) as connection:
        character = load_character(connection, args.id)
        if character is None:
            parser.error("Personagem inexistente.")
        profiles = load_sector_profiles(connection)
    body = BodyState.from_character(character, profiles)
    print(f"{character.name} | PV geral máximo: {character.max_hp}")
    for state in body.sectors:
        profile = state.profile
        print(
            f"{profile.name}: {state.max_hp} PV | "
            f"FA x{profile.fa_multiplier:g} | dano x{profile.damage_multiplier:g}"
        )


if __name__ == "__main__":
    main()
