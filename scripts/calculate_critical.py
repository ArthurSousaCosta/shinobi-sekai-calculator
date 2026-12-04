"""Calcula Golpe Crítico isolado, sem fator setorial, DI ou aplicação de dano."""

import argparse
from fractions import Fraction

from shinobi_sekai.domain.contest import ContestAttack, compare_attack_defense
from shinobi_sekai.domain.critical import resolve_critical_hit


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fa", type=int, required=True, help="FA após elemento e precisão.")
    parser.add_argument("--fd", type=int, default=0, help="Oposição já validada.")
    parser.add_argument("--kind", choices=("single", "expansive", "area"), default="single")
    parser.add_argument("--damage-bonus", type=Fraction, default=Fraction(0))
    parser.add_argument("--no-critical", action="store_true", help="Exclusão específica.")
    parser.add_argument(
        "--resolved-damage", type=Fraction,
        help="Dano pré-setorial já resolvido por regra especial, quando aplicável.",
    )
    args = parser.parse_args()
    try:
        contest = compare_attack_defense(
            ContestAttack(args.fa, args.kind, args.fa, args.damage_bonus), args.fd,
            defense_kind="block" if args.fd else "none",
        )
        result = resolve_critical_hit(
            contest.residual, critical_allowed=not args.no_critical,
            resolved_damage=args.resolved_damage,
        )
    except ValueError as error:
        parser.error(str(error))
    print(f"FA inicial: {args.fa}; oposição: {args.fd}; limiar: {result.threshold}")
    print(f"Base do crítico (sem bônus de dano): {result.critical_basis}")
    print(f"Dano base: {result.base_damage}; crítico: {'sim' if result.is_critical else 'não'}")
    print(result.reason)
    print(f"Adicional crítico: {result.critical_extra}")
    print(f"Dano para PV: {result.hp_damage_before_sector}")
    print(f"Dano para resistência: {result.equipment_damage_before_sector}")
    print("Valores anteriores ao fator setorial e à DI; nenhum PV ou equipamento alterado.")


if __name__ == "__main__":
    main()
