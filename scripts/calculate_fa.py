"""Calcula a FA parcial de uma ação; não resolve confronto ou consome recursos."""

import argparse
from contextlib import closing
from pathlib import Path

from shinobi_sekai.domain.attack import AttackRequest, generate_attack_force
from shinobi_sekai.domain.character import CharacterState
from shinobi_sekai.domain.status import ConditionsState, apply_condition
from shinobi_sekai.infrastructure.sqlite_database import connect_database, validate_database
from shinobi_sekai.infrastructure.sqlite_repository import (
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
    parser.add_argument("--id", required=True, help="ID do personagem")
    parser.add_argument("--jutsu")
    parser.add_argument("--weapon-mode", help="ID do modo de ataque da arma")
    parser.add_argument("--inventory-id", type=int)
    parser.add_argument("--active", action="append", default=[], help="Jutsu ativo (repetível)")
    parser.add_argument("--imbue-selected", action="store_true", help="Seiryuken na arma usada")
    parser.add_argument("--distance", type=int, help="Distância ao alvo, em grids")
    parser.add_argument("--melee", action=argparse.BooleanOptionalAction, default=None)
    parser.add_argument("--moved-grids", type=int, default=0)
    parser.add_argument("--main-attribute", choices=("strength", "agility", "aura"))
    parser.add_argument("--attribute-used", type=int)
    parser.add_argument("--status", action="append", default=[])
    parser.add_argument("--used-sector", action="append", default=[])
    parser.add_argument("--blindness", choices=("suppress_base", "unaffected"))
    parser.add_argument("--mode", choices=("vortex", "touch"))
    parser.add_argument("--affected-sectors", type=int)
    parser.add_argument("--ionic-area", action=argparse.BooleanOptionalAction, default=None)
    parser.add_argument("--turn-start", action=argparse.BooleanOptionalAction, default=None)
    parser.add_argument("--hidden-turn", action=argparse.BooleanOptionalAction, default=None)
    args = parser.parse_args()
    if not args.db.is_file():
        parser.error("Execute scripts/init_database.py e scripts/load_mvp_data.py primeiro.")
    try:
        with closing(connect_database(args.db)) as db:
            validate_database(db)
            char = load_character(db, args.id)
            equipment = load_equipment_state(db, args.id)
            abilities = load_character_abilities(db, args.id)
            catalog = load_status_catalog(db)
            effects = load_effects(db)
        if char is None or equipment is None or abilities is None:
            raise ValueError("Personagem não encontrado.")
        inventory_id = args.inventory_id
        if args.weapon_mode and inventory_id is None:
            entries = [i for i in equipment.items if not i.is_destroyed and any(
                m.id == args.weapon_mode for m in i.weapon_modes
            )]
            if len(entries) != 1:
                raise ValueError("Modo ausente ou ambíguo; informe --inventory-id.")
            inventory_id = entries[0].id
        if args.imbue_selected and inventory_id is None:
            raise ValueError("Imbuição exige uma arma selecionada.")
        facts = {key: value for key, value in (
            ("mode", args.mode), ("affected_sector_count", args.affected_sectors),
            ("caster_in_ionic_area", args.ionic_area), ("turn_start", args.turn_start),
            ("hidden_turn", args.hidden_turn),
        ) if value is not None}
        state = ConditionsState(char.id)
        resources = CharacterState.from_character(char)
        for i, status in enumerate(args.status):
            update = apply_condition(state, resources, catalog, instance_id=f"cli_{i}",
                                     kind="status", profile_id=status)
            state, resources = update.conditions, update.resources
        request = AttackRequest(
            kind="jutsu" if args.jutsu else "weapon" if args.weapon_mode else "simple",
            jutsu_id=args.jutsu, inventory_id=inventory_id, weapon_mode_id=args.weapon_mode,
            active_jutsu_ids=frozenset(args.active),
            imbued_inventory_id=inventory_id if args.imbue_selected else None,
            distance_grids=args.distance, melee=args.melee, moved_grids=args.moved_grids,
            main_attribute=args.main_attribute, attribute_used=args.attribute_used,
            used_sectors=frozenset(args.used_sector), blindness=args.blindness, facts=facts,
        )
        result = generate_attack_force(char, equipment, abilities, state, catalog, effects, request)
    except ValueError as exc:
        parser.error(str(exc))
    print(f"{char.name} | FA gerada: {result.fa} ({result.force_kind})")
    print(f"FA de dano: {result.damage_force if result.damage_force is not None else 'N/A'}")
    print(f"Bônus de dano separado: {result.damage_bonus}")
    for step in result.steps:
        print(f"  {step.component} / {step.source}: {step.before} -> {step.after}: {step.note}")
    print("PENDÊNCIAS (cálculo parcial, não comprova ação válida):")
    for note in result.pending:
        print(f"  - {note}")


if __name__ == "__main__":
    main()
