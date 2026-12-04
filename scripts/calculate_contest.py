"""Compara forças já ajustadas; não resolve dano final."""

import argparse
from fractions import Fraction

from shinobi_sekai.domain.contest import (
    ContestAttack,
    compare_attack_defense,
    compare_attacks,
    compare_genjutsu,
    evaluate_block_resistance,
)

KINDS = ("single", "expansive", "area", "ranged_counter")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="mode", required=True)
    pair = subs.add_parser("collision")
    for side in ("left", "right"):
        pair.add_argument(f"--{side}-fa", type=int, required=True)
        pair.add_argument(f"--{side}-kind", choices=KINDS, required=True)
    pair.add_argument("--distance", type=int, required=True)
    pair.add_argument("--encounters", action="store_true")
    active = subs.add_parser("defense")
    active.add_argument("--fa", type=int, required=True)
    active.add_argument("--fd", type=int, default=0)
    active.add_argument("--kind", choices=KINDS[:-1], default="single")
    active.add_argument("--defense-kind", choices=("dodge", "block", "none"), default="none")
    active.add_argument("--resistance", type=Fraction, help="Resistência efetiva do bloqueador.")
    illusion = subs.add_parser("genjutsu")
    illusion.add_argument("--fa", type=int, required=True)
    illusion.add_argument("--fd", type=int, required=True)
    illusion.add_argument("--already-active", action="store_true")
    args = parser.parse_args()
    try:
        if args.mode == "collision":
            result = compare_attacks(
                ContestAttack(args.left_fa, args.left_kind, args.left_fa),
                ContestAttack(args.right_fa, args.right_kind, args.right_fa),
                distance_grids=args.distance, encounters=args.encounters,
            )
            print(result.reason)
            for label, residual in (("Esquerda", result.left), ("Direita", result.right)):
                print(f"{label}: {residual.attack.fa} - {residual.opposing_force} = "
                      f"{residual.fa} FA residual; alvo personagem: "
                      f"{'sim' if residual.reaches_character else 'não'}")
        elif args.mode == "defense":
            result = compare_attack_defense(
                ContestAttack(args.fa, args.kind, args.fa), args.fd,
                defense_kind=args.defense_kind,
            )
            print(f"FA {args.fa} x FD {result.fd}: "
                  f"{'acerto' if result.hit else 'sem acerto'}; residual {result.residual.fa}")
            if args.resistance is not None:
                check = evaluate_block_resistance(result, args.resistance)
                print(f"Equipamento: {'destruído' if check.destroyed else 'intacto'}. "
                      "Resistência não reduz o dano residual.")
        else:
            result = compare_genjutsu(args.fa, args.fd, already_active=args.already_active)
            print(f"Genjutsu: {'efetivo' if result.effective else 'não efetivo'}.")
    except ValueError as error:
        parser.error(str(error))
    print("Sem cálculo de dano final, DI, crítico ou aplicação de status.")


if __name__ == "__main__":
    main()
