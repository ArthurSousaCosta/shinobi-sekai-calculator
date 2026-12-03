"""Confere o cadastro manual das fichas, sem escrever no banco."""

import argparse
from contextlib import closing
from pathlib import Path

from shinobi_sekai.infrastructure.sqlite_database import connect_database, validate_database
from shinobi_sekai.infrastructure.sqlite_repository import list_characters, load_character

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=ROOT / "database" / "shinobi_sekai.db")
    parser.add_argument("--id", help="ID da ficha; omitir para listar todas")
    args = parser.parse_args()
    if not args.db.is_file():
        parser.error("Banco inexistente. Execute scripts/init_database.py primeiro.")
    with closing(connect_database(args.db)) as connection:
        validate_database(connection)
        if args.id is None:
            characters = list_characters(connection)
        else:
            character = load_character(connection, args.id)
            if character is None:
                parser.error(f"Personagem não encontrado: {args.id}")
            characters = [character]
    if not characters:
        print("Nenhum personagem cadastrado.")
    for character in characters:
        print(f"{character.name} ({character.id}) — nível {character.level}")
        print(
            f"ENE {character.energy} | FOR {character.strength} | AUR {character.aura} | "
            f"AGI {character.agility} | REF {character.reflexes}"
        )
        print(f"PV {character.max_hp} | PC {character.max_cp} | PS {character.max_sp}")


if __name__ == "__main__":
    main()
