"""Exibe inventário, modos de armas e categoria defensiva, sem alterar o banco."""

import argparse
from contextlib import closing
from pathlib import Path

from shinobi_sekai.domain.equipment import classify_armor
from shinobi_sekai.infrastructure.sqlite_database import connect_database, validate_database
from shinobi_sekai.infrastructure.sqlite_repository import (
    load_armor_categories,
    load_equipment_state,
)

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=ROOT / "database" / "shinobi_sekai.db")
    parser.add_argument("--id", required=True)
    args = parser.parse_args()
    if not args.db.is_file():
        parser.error("Banco inexistente. Execute scripts/init_database.py primeiro.")
    with closing(connect_database(args.db)) as connection:
        validate_database(connection)
        state = load_equipment_state(connection, args.id)
        if state is None:
            parser.error(f"Personagem não encontrado: {args.id}")
        category = classify_armor(state.armor_bd, load_armor_categories(connection))
    print(f"{args.id}: BD {state.armor_bd} | {category.id} | "
          f"FD de esquiva x{category.dodge_fd_multiplier:g} | {category.dodge_pa_cost} PA")
    for entry in state.items:
        status = "destruído" if entry.is_destroyed else "intacto"
        equipped = "equipado" if entry.is_equipped else "não equipado"
        print(f"{entry.quantity}x {entry.item.name} ({status}; {equipped})")
        for mode in entry.weapon_modes:
            print(f"  {mode.name}: {mode.base_attribute}, BA {mode.attack_bonus:+d}")
        if entry.block_profile is not None:
            profile = entry.block_profile
            print(f"  Bloqueio: BD +{profile.defense_bonus}, {profile.pa_cost:g} PA")
        elif entry.item.category == "weapon":
            print("  Bloqueio: indisponível (sem BD cadastrado).")
        if entry.item.category == "weapon" and not entry.weapon_modes:
            print("  Fórmula especial ainda não modelada.")


if __name__ == "__main__":
    main()
