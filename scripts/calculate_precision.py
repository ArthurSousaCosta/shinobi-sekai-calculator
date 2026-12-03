"""Calcula a precisão de uma FA já ajustada pela interação elemental."""

import argparse
from contextlib import closing
from pathlib import Path

from shinobi_sekai.domain.precision import PrecisionRequest, apply_sector_precision
from shinobi_sekai.domain.sector import SECTOR_IDS
from shinobi_sekai.infrastructure.sqlite_database import connect_database, validate_database
from shinobi_sekai.infrastructure.sqlite_repository import load_sector_profiles

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=ROOT / "database" / "shinobi_sekai.db")
    parser.add_argument("--fa", type=int, required=True, help="FA após interação elemental.")
    parser.add_argument("--kind", choices=("single", "expansive", "area", "ranged_counter",
                                          "genjutsu"), required=True)
    parser.add_argument("--sector", choices=SECTOR_IDS)
    parser.add_argument(
        "--distance", type=int, help="Distância em grids, obrigatória no contra-ataque.",
    )
    args = parser.parse_args()
    if not args.db.is_file():
        parser.error("Execute init_database.py e load_mvp_data.py primeiro.")
    try:
        with closing(connect_database(args.db)) as connection:
            validate_database(connection)
            profiles = load_sector_profiles(connection)
        result = apply_sector_precision(
            args.fa, profiles, PrecisionRequest(args.kind, args.sector, args.distance),
        )
    except ValueError as error:
        parser.error(str(error))
    print(result.reason)
    print(f"FA original: {result.original_fa}")
    print(f"Multiplicador de precisão: {result.multiplier}")
    print(f"FA exata: {result.exact_fa}; FA ajustada: {result.fa}")
    print("Anterior ao confronto; sem cálculo de dano, DI ou crítico.")


if __name__ == "__main__":
    main()
