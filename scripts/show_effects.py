"""Consulta regras declarativas e pendências cadastradas (sem simular combate)."""

import argparse
from contextlib import closing
from pathlib import Path

from shinobi_sekai.infrastructure.sqlite_database import connect_database, validate_database
from shinobi_sekai.infrastructure.sqlite_repository import load_effects

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=ROOT / "database" / "shinobi_sekai.db")
    parser.add_argument("--jutsu", help="ID da técnica, por exemplo tensaigiri")
    args = parser.parse_args()
    if not args.db.is_file():
        parser.error("Execute scripts/init_database.py e scripts/load_mvp_data.py primeiro.")
    with closing(connect_database(args.db)) as connection:
        validate_database(connection)
        rules = load_effects(connection)
    if args.jutsu is not None:
        rules = tuple(rule for rule in rules if rule.jutsu_id == args.jutsu)
    if not rules:
        print("Nenhuma regra cadastrada para a seleção; confira a carga do MVP.")
        return
    for rule in sorted(rules, key=lambda e: (e.source, e.priority, e.id)):
        print(f"[{rule.scope}] {rule.source[0]}:{rule.source[1]} / {rule.id}")
        print(f"  {rule.component}: {rule.operation} {rule.value or ''}")
        if rule.parameter:
            print(f"  Parâmetro: {rule.parameter}")
        for condition in rule.conditions:
            print(f"  Se {condition.fact_key} {condition.operator} {condition.expected!r}")
        print(f"  {rule.note}")
    print(f"Total: {len(rules)} regras (incluindo requisitos e pendências).")


if __name__ == "__main__":
    main()
