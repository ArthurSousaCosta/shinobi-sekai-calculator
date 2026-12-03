"""Calcula uma interação entre duas FA/FD já geradas, sem resolver dano."""

import argparse
from contextlib import closing
from fractions import Fraction
from pathlib import Path

from shinobi_sekai.domain.elemental import (
    BASE_ELEMENTS,
    ElementalForce,
    resolve_elemental_interaction,
)
from shinobi_sekai.infrastructure.sqlite_database import connect_database, validate_database
from shinobi_sekai.infrastructure.sqlite_repository import load_elemental_catalog

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=ROOT / "database" / "shinobi_sekai.db")
    for side in ("left", "right"):
        parser.add_argument(f"--{side}-kind", choices=("attack", "defense"), default="attack")
        parser.add_argument(f"--{side}-force", type=int, required=True)
        parser.add_argument(
            f"--{side}-element",
            choices=sorted(BASE_ELEMENTS | {"none"}),
            required=True,
            help="Natureza da própria ação, sem herança de imbuição.",
        )
        parser.add_argument(
            f"--{side}-pa", type=Fraction, required=True,
            help="PA original da técnica, sem modificadores de custo.",
        )
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--confronts", dest="confronts", action="store_true")
    group.add_argument("--no-confront", dest="confronts", action="store_false")
    args = parser.parse_args()
    if not args.db.is_file():
        parser.error("Execute init_database.py e load_mvp_data.py primeiro.")

    def force(side):
        element = getattr(args, f"{side}_element")
        return ElementalForce(
            getattr(args, f"{side}_kind"), getattr(args, f"{side}_force"),
            None if element == "none" else element, getattr(args, f"{side}_pa"),
        )

    try:
        with closing(connect_database(args.db)) as connection:
            validate_database(connection)
            catalog = load_elemental_catalog(connection)
        result = resolve_elemental_interaction(
            force("left"), force("right"), catalog, confronts=args.confronts,
        )
    except ValueError as error:
        parser.error(str(error))
    for label, before, bonus, after in (
        ("Esquerda", result.left, result.left_bonus, result.left_force),
        ("Direita", result.right, result.right_bonus, result.right_force),
    ):
        kind = "FA" if before.kind == "attack" else "FD"
        print(f"{label}: {kind} {before.force} + {bonus} = {after}")
    print(result.reason)
    if result.rule:
        print(f"Multiplicador: {result.rule.pa_multiplier}; fonte: {result.rule.source_url}")
    print("Resultado anterior à precisão setorial e ao confronto.")


if __name__ == "__main__":
    main()
