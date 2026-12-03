"""Consulta status e debuffs cadastrados, sem simular ações."""

import argparse
from contextlib import closing
from pathlib import Path

from shinobi_sekai.domain.sector import SECTOR_IDS
from shinobi_sekai.infrastructure.sqlite_database import connect_database, validate_database
from shinobi_sekai.infrastructure.sqlite_repository import load_status_catalog

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=ROOT / "database" / "shinobi_sekai.db")
    parser.add_argument("--sector", choices=SECTOR_IDS)
    args = parser.parse_args()
    if not args.db.is_file():
        parser.error("Execute scripts/init_database.py e scripts/load_mvp_data.py primeiro.")
    with closing(connect_database(args.db)) as connection:
        validate_database(connection)
        catalog = load_status_catalog(connection)
    if args.sector is None:
        for status in catalog.statuses:
            print(f"{status.name} [{status.id}] ({status.kind}): {status.rules_text}")
        print(f"{len(catalog.statuses)} status; {len(catalog.debuffs)} debuffs setoriais.")
    else:
        for debuff in catalog.debuffs:
            if debuff.sector_id == args.sector:
                print(f"{debuff.threshold_percent}% - {debuff.name}: {debuff.rules_text}")


if __name__ == "__main__":
    main()
