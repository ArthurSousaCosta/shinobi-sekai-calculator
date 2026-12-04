"""Integração da geração de FA com o catálogo real do MVP."""

from contextlib import closing
from dataclasses import replace
from fractions import Fraction
from pathlib import Path

import pytest

from shinobi_sekai.domain.attack import AttackRequest, generate_attack_force
from shinobi_sekai.domain.character import CharacterState
from shinobi_sekai.domain.effect import EffectError
from shinobi_sekai.domain.status import ConditionsState, apply_condition
from shinobi_sekai.infrastructure.sqlite_database import connect_database, initialize_database
from shinobi_sekai.infrastructure.sqlite_repository import (
    load_character,
    load_character_abilities,
    load_effects,
    load_equipment_state,
    load_status_catalog,
)

SQL_DIR = Path(__file__).resolve().parents[1] / "database"


@pytest.fixture
def db():
    with closing(connect_database(":memory:")) as connection:
        initialize_database(connection, SQL_DIR)
        for name in ("characters", "equipment_catalog", "inventory", "sectors", "jutsus",
                     "effects", "statuses"):
            connection.executescript((SQL_DIR / "data" / f"{name}.sql").read_text(encoding="utf-8"))
        yield connection


def snapshots(db, id_):
    return (load_character(db, id_), load_equipment_state(db, id_),
            load_character_abilities(db, id_), ConditionsState(id_),
            load_status_catalog(db), load_effects(db))


def weapon_request(db, jutsu=None, mode="naginata_cut", **kwargs):
    eq = load_equipment_state(db, "takeshi")
    entry = next(i for i in eq.items if i.item.id == "naginata")
    return AttackRequest("jutsu" if jutsu else "weapon", jutsu_id=jutsu,
                         inventory_id=entry.id, weapon_mode_id=mode, **kwargs)


def attack(db, id_, request):
    return generate_attack_force(*snapshots(db, id_), request)


@pytest.mark.parametrize("jutsu,expected", [
    (None, 120), ("kasha", 130), ("tensaigiri", 140),
    ("hirazuki", 150), ("shiranui", 180),
])
def test_weapon_formulas(db, jutsu, expected):
    result = attack(db, "takeshi", weapon_request(db, jutsu))
    assert result.fa == result.damage_force == expected
    assert result.pending


def test_seiryuken_and_tensaigiri(db):
    req = weapon_request(db, "tensaigiri", active_jutsu_ids=frozenset({"seiryuken"}))
    result = attack(db, "takeshi", replace(req, imbued_inventory_id=req.inventory_id))
    assert result.fa == 149
    assert any(step.source == "seiryuken_weapon" for step in result.steps)


@pytest.mark.parametrize("moved,melee,expected", [(2, True, 149), (3, True, 156),
                                                 (5, True, 156), (5, False, 149)])
def test_three_effects(db, moved, melee, expected):
    req = weapon_request(db, "tensaigiri", active_jutsu_ids=frozenset({
        "seiryuken", "tsubasa_keshin"}), moved_grids=moved, melee=melee)
    assert attack(db, "takeshi", replace(req, imbued_inventory_id=req.inventory_id)).fa == expected


@pytest.mark.parametrize("character,jutsu,expected", [
    ("takeshi", "housenka", 54), ("sasame", "kamaitachi", 55),
    ("sasame", "goukakyuu", 115), ("sasame", "zukkoku", 125),
])
def test_ninjutsu(db, character, jutsu, expected):
    result = attack(db, character, AttackRequest("jutsu", jutsu_id=jutsu))
    assert result.fa == result.damage_force == expected


def test_kikousen_attack_bonus(db):
    result = attack(db, "sasame", AttackRequest("jutsu", jutsu_id="kikousen",
                    facts={"caster_in_ionic_area": False}))
    assert result.fa == result.damage_force == 150
    assert result.damage_bonus == 0


@pytest.mark.parametrize("active,expected", [(frozenset(), 71), (frozenset({"sharingan"}), 75)])
def test_kagami(db, active, expected):
    result = attack(db, "takeshi", AttackRequest("jutsu", jutsu_id="kagami",
                    distance_grids=2, active_jutsu_ids=active))
    assert result.fa == expected
    assert result.force_kind == "genjutsu"
    assert result.damage_force is None


def test_koku_angyou(db):
    result = attack(db, "sasame", AttackRequest("jutsu", jutsu_id="koku_angyou",
                    distance_grids=2))
    assert result.fa_exact == Fraction(259, 3)
    assert result.fa == 86
    assert result.damage_force is None


@pytest.mark.parametrize("count,expected", [(1, 84), (2, 69), (4, 39)])
def test_kanashibari(db, count, expected):
    result = attack(db, "sasame", AttackRequest("jutsu", jutsu_id="kanashibari",
                    distance_grids=1, facts={"affected_sector_count": count}))
    assert result.fa == expected
    assert result.damage_force is None


@pytest.mark.parametrize("mode,expected", [("vortex", 15), ("touch", 40)])
def test_kamui(db, mode, expected):
    result = attack(db, "takeshi", AttackRequest("jutsu", jutsu_id="kamui", facts={"mode": mode}))
    assert result.fa == expected
    assert result.force_kind == "hit_only"
    assert result.damage_force is None


def test_seiryudan(db):
    result = attack(db, "takeshi", AttackRequest("jutsu", jutsu_id="seiryudan",
                    main_attribute="agility"))
    assert result.fa == 50
    assert result.damage_force is None


def test_voluntary_attribute(db):
    assert attack(db, "takeshi", weapon_request(db, attribute_used=30)).fa == 50


def test_high_attribute(db):
    char, *others = snapshots(db, "takeshi")
    char = type(char).model_validate({**char.model_dump(), "agility": 153})
    assert generate_attack_force(char, *others, weapon_request(db)).fa == 173


def test_simple(db):
    char, *others = snapshots(db, "takeshi")
    char = type(char).model_validate({**char.model_dump(), "strength": 42})
    assert generate_attack_force(char, *others, AttackRequest("simple")).fa == 42


def with_statuses(db, ids):
    char, eq, abilities, state, catalog, effects = snapshots(db, "takeshi")
    resources = CharacterState.from_character(char)
    for id_ in ids:
        update = apply_condition(state, resources, catalog, instance_id=id_,
                                 kind="status", profile_id=id_)
        state, resources = update.conditions, update.resources
    return char, eq, abilities, state, catalog, effects


def test_status_combination(db):
    result = generate_attack_force(*with_statuses(db, ("exhausted", "knocked_down")),
                                   weapon_request(db))
    assert result.fa_exact == Fraction(115, 2)
    assert result.fa == 58


def test_blindness_suppression(db):
    args = with_statuses(db, ("blindness",))
    with pytest.raises(EffectError, match="Cegueira"):
        generate_attack_force(*args, weapon_request(db))
    assert generate_attack_force(*args, weapon_request(db, blindness="suppress_base")).fa == 100


def test_paralyzed(db):
    with pytest.raises(EffectError, match="impede"):
        generate_attack_force(*with_statuses(db, ("paralyzed",)), weapon_request(db))


@pytest.mark.parametrize("request_,message", [
    (AttackRequest("jutsu", jutsu_id="kamaitachi"), "não aprendida"),
    (AttackRequest("jutsu", jutsu_id="henge"), "não suportada"),
    (AttackRequest("jutsu", jutsu_id="kagami"), "distância"),
    (AttackRequest("jutsu", jutsu_id="kamui"), "modalidade"),
    (AttackRequest("jutsu", jutsu_id="seiryudan"), "Atributo"),
    (AttackRequest("simple", active_jutsu_ids=frozenset({"kikousen"})), "não aprendida"),
    (AttackRequest("weapon", inventory_id=99999, weapon_mode_id="naginata_cut"), "Arma"),
])
def test_invalid_requests(db, request_, message):
    with pytest.raises(EffectError, match=message):
        attack(db, "takeshi", request_)


def test_tensaigiri_cut_requirement(db):
    with pytest.raises(EffectError, match="Requisitos"):
        attack(db, "takeshi", weapon_request(db, "tensaigiri", mode="naginata_thrust"))


def test_no_spoofing(db):
    with pytest.raises(EffectError, match="Fatos derivados"):
        attack(db, "takeshi", weapon_request(db, facts={"weapon_base_ba": 200}))


def test_kikousen_ionic_restriction(db):
    with pytest.raises(EffectError, match="Requisitos"):
        attack(db, "sasame", AttackRequest("jutsu", jutsu_id="kikousen",
               facts={"caster_in_ionic_area": True}))


def test_destroyed_weapon(db):
    char, equipment, *rest = snapshots(db, "takeshi")
    req = weapon_request(db)
    equipment = type(equipment)(character_id=char.id, items=tuple(
        i.destroyed() if i.id == req.inventory_id else i for i in equipment.items))
    with pytest.raises(EffectError, match="destruída"):
        generate_attack_force(char, equipment, *rest, req)


def test_mismatched_snapshots(db):
    char, _, *rest = snapshots(db, "takeshi")
    with pytest.raises(EffectError, match="diferentes"):
        generate_attack_force(char, load_equipment_state(db, "sasame"), *rest,
                              AttackRequest("simple"))


def test_inactive_buffs_do_not_apply(db):
    assert attack(db, "takeshi", weapon_request(db, "tensaigiri")).fa == 140


def test_seiryuken_other_weapon(db):
    kiragi = next(i for i in load_equipment_state(db, "takeshi").items if i.item.id == "kiragi")
    req = weapon_request(db, "tensaigiri", active_jutsu_ids=frozenset({"seiryuken"}),
                         imbued_inventory_id=kiragi.id)
    assert attack(db, "takeshi", req).fa == 140


def test_blindness_does_not_remove_attribute(db):
    req = AttackRequest("jutsu", jutsu_id="housenka", blindness="suppress_base")
    assert generate_attack_force(*with_statuses(db, ("blindness",)), req).fa == 50


def test_kagami_non_damage_even_with_ba(db):
    result = attack(db, "takeshi", AttackRequest("jutsu", jutsu_id="kagami", distance_grids=0))
    assert result.fa == 81 and result.damage_force is None


def test_negative_force_floor(db):
    result = attack(db, "takeshi", AttackRequest("jutsu", jutsu_id="kagami", distance_grids=100))
    assert result.fa == 0 and result.pending


def test_invalid_attribute(db):
    with pytest.raises(EffectError, match="limites"):
        attack(db, "takeshi", weapon_request(db, attribute_used=101))


def test_no_weapon_bonus_on_ninjutsu(db):
    req = replace(weapon_request(db), kind="jutsu", jutsu_id="housenka")
    with pytest.raises(EffectError, match="Arma não pode"):
        attack(db, "takeshi", req)


def test_missing_imbued_weapon(db):
    with pytest.raises(EffectError, match="imbuída"):
        attack(db, "takeshi", weapon_request(db, active_jutsu_ids=frozenset({"seiryuken"})))
