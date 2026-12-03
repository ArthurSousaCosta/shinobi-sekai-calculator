"""Gera FD parcial; não consome recursos nem aplica dano."""

import argparse
from contextlib import closing
from pathlib import Path

from shinobi_sekai.domain.character import CharacterState
from shinobi_sekai.domain.defense import DefenseRequest, generate_defense_force
from shinobi_sekai.domain.status import ConditionsState, apply_condition
from shinobi_sekai.infrastructure.sqlite_database import connect_database, validate_database
from shinobi_sekai.infrastructure.sqlite_repository import (
    load_armor_categories,
    load_character,
    load_character_abilities,
    load_effects,
    load_equipment_state,
    load_status_catalog,
)

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=ROOT / "database" / "shinobi_sekai.db")
    parser.add_argument("--id", required=True)
    parser.add_argument("--kind", required=True,
                        choices=("dodge", "block", "unconscious", "genjutsu"))
    parser.add_argument("--jutsu", choices=("hiraishin",))
    parser.add_argument("--weapon-mode")
    parser.add_argument("--inventory-id", type=int)
    parser.add_argument("--shield", choices=("buckler", "small_shield", "aegis"))
    parser.add_argument("--active", action="append", default=[])
    parser.add_argument("--status", action="append", default=[])
    parser.add_argument("--used-sector", action="append", default=[])
    parser.add_argument("--dodge-grids", type=int, default=0)
    parser.add_argument("--plausible", action="store_true")
    parser.add_argument("--area-attack", action="store_true")
    parser.add_argument("--area-avoidable", action="store_true")
    parser.add_argument("--valid-seal", action="store_true")
    parser.add_argument("--standard-dodge", action="store_true")
    parser.add_argument("--blindness", choices=("suppress_base", "unaffected"))
    parser.add_argument("--show-di-after", action="store_true",
                        help="Também gera DI supondo que a FD ativa foi contabilizada.")
    args = parser.parse_args()
    if not args.db.is_file():
        parser.error("Inicialize e carregue o banco do MVP primeiro.")
    try:
        with closing(connect_database(args.db)) as db:
            validate_database(db)
            char = load_character(db, args.id)
            equipment = load_equipment_state(db, args.id)
            abilities = load_character_abilities(db, args.id)
            catalog = load_status_catalog(db)
            effects = load_effects(db)
            categories = load_armor_categories(db)
        if char is None or equipment is None or abilities is None:
            raise ValueError("Personagem não encontrado.")
        inventory_id = args.inventory_id
        if args.shield and args.weapon_mode:
            raise ValueError("Escolha arma ou escudo, não ambos.")
        if args.shield or args.weapon_mode:
            entries = [i for i in equipment.items if not i.is_destroyed and (
                i.item.id == args.shield if args.shield else
                any(m.id == args.weapon_mode for m in i.weapon_modes)
            ) and (inventory_id is None or inventory_id == i.id)]
            if len(entries) != 1:
                raise ValueError("Item ausente ou ambíguo; informe --inventory-id.")
            inventory_id = entries[0].id
        state = ConditionsState(char.id)
        resources = CharacterState.from_character(char)
        for i, status in enumerate(args.status):
            update = apply_condition(state, resources, catalog, instance_id=f"cli_{i}",
                                     kind="status", profile_id=status)
            state, resources = update.conditions, update.resources
        request = DefenseRequest(
            kind=args.kind, jutsu_id=args.jutsu, inventory_id=inventory_id,
            weapon_mode_id=args.weapon_mode, active_jutsu_ids=frozenset(args.active),
            used_sectors=frozenset(args.used_sector), dodge_grids=args.dodge_grids,
            plausible=args.plausible, area_attack=args.area_attack,
            area_avoidable=args.area_avoidable, blindness=args.blindness,
            hiraishin_valid_seal=args.valid_seal, hiraishin_standard_dodge=args.standard_dodge,
        )
        snapshots = (char, equipment, abilities, state, catalog, effects, categories)
        result = generate_defense_force(*snapshots, request)
        if args.show_di_after:
            if args.kind not in ("dodge", "block"):
                raise ValueError("--show-di-after exige defesa ativa.")
            di = generate_defense_force(*snapshots, DefenseRequest(
                "unconscious", active_jutsu_ids=request.active_jutsu_ids,
            ), prior_active=result)
        else:
            di = None
    except ValueError as exc:
        parser.error(str(exc))
    print(f"{char.name} | FD gerada: {result.fd} ({result.kind})")
    print(f"Categoria: {result.armor_category} | Custo previsto: {result.pa_cost} PA")
    for step in result.steps:
        print(f"  {step.component} / {step.source}: {step.before} -> {step.after}: {step.note}")
    if di is not None:
        print(f"DI após FD contabilizada: {di.fd} (não aplicada ao dano)")
    print("PENDÊNCIAS:")
    for note in result.pending:
        print(f"  - {note}")


if __name__ == "__main__":
    main()
