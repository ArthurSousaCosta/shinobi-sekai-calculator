"""Lista técnicas, perícias, clãs e naturezas cadastrados para uma ficha."""

import argparse
from contextlib import closing
from pathlib import Path

from shinobi_sekai.infrastructure.sqlite_database import connect_database, validate_database
from shinobi_sekai.infrastructure.sqlite_repository import load_character_abilities

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--id", required=True, help="ID do personagem")
    parser.add_argument("--db", type=Path, default=ROOT / "database" / "shinobi_sekai.db")
    args = parser.parse_args()
    if not args.db.is_file():
        parser.error("Execute scripts/init_database.py primeiro.")
    with closing(connect_database(args.db)) as connection:
        validate_database(connection)
        abilities = load_character_abilities(connection, args.id)
    if abilities is None:
        parser.error(f"Personagem não encontrado: {args.id}")
    print(f"{abilities.character_id}: {len(abilities.jutsus)} técnicas/habilidades")
    print("Características: " + ", ".join(t.name for t in abilities.traits))
    print("Naturezas: " + ", ".join(e.name for e in abilities.elements))
    for jutsu in sorted(abilities.jutsus, key=lambda j: (j.rank or "Z", j.name), reverse=True):
        rank = jutsu.rank or "Habilidade"
        warning = " [DIVERGÊNCIA DE FONTE]" if jutsu.rules_status == "source_conflict" else ""
        variable = " + custo variável" if jutsu.variable_cost else ""
        print(
            f"{rank} | {jutsu.name} | {jutsu.pa_cost} PA / {jutsu.cp_cost} PC / "
            f"{jutsu.sp_cost} PS{variable}{warning}"
        )
    print("Metadados de catálogo; não representam uma ação validada ou resolvida.")


if __name__ == "__main__":
    main()
