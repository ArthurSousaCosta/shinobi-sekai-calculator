"""Calcula dano por setor antes da Defesa Inconsciente, sem alterar o banco."""

import argparse
from contextlib import closing
from fractions import Fraction
from pathlib import Path

from shinobi_sekai.domain.contest import ContestAttack, compare_attack_defense
from shinobi_sekai.domain.critical import resolve_critical_hit
from shinobi_sekai.domain.damage import prepare_sector_damage
from shinobi_sekai.domain.sector import SECTOR_IDS
from shinobi_sekai.infrastructure.sqlite_database import connect_database, validate_database
from shinobi_sekai.infrastructure.sqlite_repository import load_sector_profiles

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=ROOT / "database" / "shinobi_sekai.db")
    parser.add_argument("--fa", type=int, required=True, help="FA após elemento e precisão.")
    parser.add_argument("--fd", type=int, default=0, help="Oposição já validada.")
    parser.add_argument("--kind", choices=("single", "expansive", "area"), default="single")
    parser.add_argument("--sector", choices=SECTOR_IDS)
    parser.add_argument("--damage-bonus", type=Fraction, default=Fraction(0))
    parser.add_argument("--no-critical", action="store_true")
    args = parser.parse_args()
    if not args.db.is_file():
        parser.error("Inicialize e carregue o banco antes de calcular o dano.")
    try:
        with closing(connect_database(args.db)) as db:
            validate_database(db)
            profiles = load_sector_profiles(db)
        contest = compare_attack_defense(
            ContestAttack(args.fa, args.kind, args.fa, args.damage_bonus), args.fd,
            defense_kind="block" if args.fd else "none",
        )
        critical = resolve_critical_hit(contest.residual, critical_allowed=not args.no_critical)
        result = prepare_sector_damage(critical, profiles, sector=args.sector)
    except ValueError as error:
        parser.error(str(error))
    print(f"Dano pré-setorial: PV {critical.hp_damage_before_sector}; "
          f"resistência {critical.equipment_damage_before_sector}")
    print(f"Golpe Crítico: {'sim' if critical.is_critical else 'não'}")
    for portion in result.portions:
        print(f"{portion.sector}: PV {portion.hp_damage}; resistência {portion.equipment_damage} "
              f"(fator {portion.multiplier})")
    print(f"Total pré-DI: PV {result.total_hp_damage}; "
          f"resistência {result.total_equipment_damage}")
    print("Nenhum PV ou equipamento alterado.")


if __name__ == "__main__":
    main()
