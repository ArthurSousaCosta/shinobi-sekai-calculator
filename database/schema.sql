-- SQLite >= 3.37 (STRICT tables). Run with foreign_keys enabled.
-- Transaction and schema version are managed by init_database.py.
CREATE TABLE characters (
    id TEXT PRIMARY KEY NOT NULL CHECK (length(trim(id)) > 0),
    name TEXT NOT NULL CHECK (length(trim(name)) > 0),
    level INTEGER NOT NULL CHECK (level BETWEEN 1 AND 60),
    energy INTEGER NOT NULL CHECK (energy >= 0),
    strength INTEGER NOT NULL CHECK (strength >= 0),
    aura INTEGER NOT NULL CHECK (aura >= 0),
    agility INTEGER NOT NULL CHECK (agility >= 0),
    reflexes INTEGER NOT NULL CHECK (reflexes >= 0),
    max_hp INTEGER NOT NULL CHECK (max_hp > 0),
    max_cp INTEGER NOT NULL CHECK (max_cp >= 0),
    max_sp INTEGER NOT NULL CHECK (max_sp >= 0),
    source_url TEXT
) STRICT;

CREATE TABLE items (
    id TEXT PRIMARY KEY NOT NULL CHECK (length(trim(id)) > 0),
    name TEXT NOT NULL CHECK (length(trim(name)) > 0),
    category TEXT NOT NULL CHECK (category IN ('weapon', 'armor', 'equipment')),
    base_resistance INTEGER CHECK (base_resistance >= 0),
    description TEXT,
    source_url TEXT,
    CHECK (category <> 'armor' OR base_resistance IS NOT NULL)
) STRICT;

CREATE TABLE weapon_modes (
    id TEXT PRIMARY KEY NOT NULL CHECK (length(trim(id)) > 0),
    item_id TEXT NOT NULL REFERENCES items(id),
    name TEXT NOT NULL CHECK (length(trim(name)) > 0),
    base_attribute TEXT NOT NULL CHECK (base_attribute IN ('strength', 'aura', 'agility')),
    attack_bonus INTEGER NOT NULL,
    damage_type TEXT NOT NULL CHECK (length(trim(damage_type)) > 0),
    description TEXT
) STRICT;

CREATE TABLE sectors (
    id TEXT PRIMARY KEY NOT NULL CHECK (
        id IN ('head', 'torso', 'left_arm', 'right_arm', 'left_leg', 'right_leg')
    ),
    name TEXT NOT NULL CHECK (length(trim(name)) > 0),
    hp_ratio REAL NOT NULL CHECK (hp_ratio > 0 AND hp_ratio <= 1),
    fa_multiplier REAL NOT NULL CHECK (fa_multiplier >= 0 AND fa_multiplier <= 1),
    damage_multiplier REAL NOT NULL CHECK (damage_multiplier >= 0)
) STRICT;

CREATE TABLE armor_profiles (
    item_id TEXT PRIMARY KEY NOT NULL REFERENCES items(id),
    defense_bonus INTEGER NOT NULL CHECK (defense_bonus >= 0),
    equipment_slot TEXT NOT NULL CHECK (equipment_slot IN ('head', 'torso', 'arms', 'legs')),
    armor_class TEXT NOT NULL CHECK (armor_class IN ('light', 'medium', 'heavy')),
    description TEXT
) STRICT;

CREATE TABLE armor_slot_sectors (
    equipment_slot TEXT NOT NULL CHECK (equipment_slot IN ('head', 'torso', 'arms', 'legs')),
    sector_id TEXT PRIMARY KEY NOT NULL REFERENCES sectors(id),
    CHECK (
        (equipment_slot = 'head' AND sector_id = 'head') OR
        (equipment_slot = 'torso' AND sector_id = 'torso') OR
        (equipment_slot = 'arms' AND sector_id IN ('left_arm', 'right_arm')) OR
        (equipment_slot = 'legs' AND sector_id IN ('left_leg', 'right_leg'))
    )
) STRICT;

CREATE TABLE character_items (
    id INTEGER PRIMARY KEY,
    character_id TEXT NOT NULL REFERENCES characters(id),
    item_id TEXT NOT NULL REFERENCES items(id),
    quantity INTEGER NOT NULL DEFAULT 1 CHECK (quantity > 0),
    is_destroyed INTEGER NOT NULL DEFAULT 0 CHECK (is_destroyed IN (0, 1)),
    is_equipped INTEGER NOT NULL DEFAULT 0 CHECK (is_equipped IN (0, 1))
) STRICT;

CREATE TABLE armor_categories (
    id TEXT PRIMARY KEY NOT NULL CHECK (id IN ('light', 'medium', 'heavy')),
    min_bd INTEGER NOT NULL CHECK (min_bd >= 0),
    max_bd INTEGER CHECK (max_bd >= min_bd),
    dodge_fd_multiplier REAL NOT NULL CHECK (dodge_fd_multiplier > 0 AND dodge_fd_multiplier <= 1),
    dodge_pa_cost INTEGER NOT NULL CHECK (dodge_pa_cost > 0)
) STRICT;

CREATE INDEX idx_weapon_modes_item ON weapon_modes(item_id);
CREATE INDEX idx_character_items_character ON character_items(character_id);
CREATE INDEX idx_character_items_item ON character_items(item_id);

-- An item cannot change category after creation; use a new catalog entry if needed.
CREATE TRIGGER items_category_immutable
BEFORE UPDATE OF category ON items
WHEN NEW.category <> OLD.category
BEGIN
    SELECT RAISE(ABORT, 'item category cannot be changed');
END;

-- Guard profile ownership both on INSERT and UPDATE (SQLite CHECK cannot use subqueries).
CREATE TRIGGER weapon_modes_category_insert
BEFORE INSERT ON weapon_modes
WHEN NOT EXISTS (SELECT 1 FROM items WHERE id = NEW.item_id AND category = 'weapon')
BEGIN
    SELECT RAISE(ABORT, 'weapon_modes requires weapon item');
END;

CREATE TRIGGER weapon_modes_category_update
BEFORE UPDATE ON weapon_modes
WHEN NOT EXISTS (SELECT 1 FROM items WHERE id = NEW.item_id AND category = 'weapon')
BEGIN
    SELECT RAISE(ABORT, 'weapon_modes requires weapon item');
END;

CREATE TRIGGER armor_profiles_category_insert
BEFORE INSERT ON armor_profiles
WHEN NOT EXISTS (SELECT 1 FROM items WHERE id = NEW.item_id AND category = 'armor')
BEGIN
    SELECT RAISE(ABORT, 'armor_profiles requires armor item');
END;

CREATE TRIGGER armor_profiles_category_update
BEFORE UPDATE ON armor_profiles
WHEN NOT EXISTS (SELECT 1 FROM items WHERE id = NEW.item_id AND category = 'armor')
BEGIN
    SELECT RAISE(ABORT, 'armor_profiles requires armor item');
END;

CREATE TRIGGER character_items_armor_insert
BEFORE INSERT ON character_items
WHEN EXISTS (SELECT 1 FROM items WHERE id = NEW.item_id AND category = 'armor')
BEGIN
    SELECT RAISE(ABORT, 'armor quantity must equal one') WHERE NEW.quantity <> 1;
    SELECT RAISE(ABORT, 'armor requires a profile') WHERE NOT EXISTS (
        SELECT 1 FROM armor_profiles WHERE item_id = NEW.item_id
    );
    SELECT RAISE(ABORT, 'armor slot already equipped') WHERE NEW.is_equipped = 1 AND EXISTS (
        SELECT 1 FROM character_items ci
        JOIN armor_profiles ap ON ap.item_id = ci.item_id
        JOIN armor_profiles incoming ON incoming.item_id = NEW.item_id
        WHERE ci.character_id = NEW.character_id AND ci.is_equipped = 1
          AND ap.equipment_slot = incoming.equipment_slot
    );
END;

CREATE TRIGGER character_items_armor_update
BEFORE UPDATE ON character_items
WHEN EXISTS (SELECT 1 FROM items WHERE id = NEW.item_id AND category = 'armor')
BEGIN
    SELECT RAISE(ABORT, 'armor quantity must equal one') WHERE NEW.quantity <> 1;
    SELECT RAISE(ABORT, 'armor requires a profile') WHERE NOT EXISTS (
        SELECT 1 FROM armor_profiles WHERE item_id = NEW.item_id
    );
    SELECT RAISE(ABORT, 'armor slot already equipped') WHERE NEW.is_equipped = 1 AND EXISTS (
        SELECT 1 FROM character_items ci
        JOIN armor_profiles ap ON ap.item_id = ci.item_id
        JOIN armor_profiles incoming ON incoming.item_id = NEW.item_id
        WHERE ci.character_id = NEW.character_id AND ci.is_equipped = 1
          AND ap.equipment_slot = incoming.equipment_slot AND ci.id <> OLD.id
    );
END;

-- Do not invalidate inventories by moving or deleting a referenced armor profile.
CREATE TRIGGER armor_profiles_guard_update
BEFORE UPDATE OF item_id, equipment_slot ON armor_profiles
WHEN (NEW.item_id <> OLD.item_id OR NEW.equipment_slot <> OLD.equipment_slot)
     AND EXISTS (SELECT 1 FROM character_items WHERE item_id = OLD.item_id)
BEGIN
    SELECT RAISE(ABORT, 'armor profile identity and slot are fixed while owned');
END;

CREATE TRIGGER armor_profiles_guard_delete
BEFORE DELETE ON armor_profiles
WHEN EXISTS (SELECT 1 FROM character_items WHERE item_id = OLD.item_id)
BEGIN
    SELECT RAISE(ABORT, 'armor profile is referenced by inventory');
END;

-- Range overlap is forbidden on both writes. Completeness and continuity are
-- validated in Python after seed/update, because edits may span multiple rows.
CREATE TRIGGER armor_categories_no_overlap_insert
BEFORE INSERT ON armor_categories
WHEN EXISTS (
    SELECT 1 FROM armor_categories ac
    WHERE (NEW.max_bd IS NULL OR ac.min_bd <= NEW.max_bd)
      AND (ac.max_bd IS NULL OR NEW.min_bd <= ac.max_bd)
)
BEGIN
    SELECT RAISE(ABORT, 'overlapping armor categories');
END;

CREATE TRIGGER armor_categories_no_overlap_update
BEFORE UPDATE ON armor_categories
WHEN EXISTS (
    SELECT 1 FROM armor_categories ac
    WHERE (NEW.max_bd IS NULL OR ac.min_bd <= NEW.max_bd)
      AND (ac.max_bd IS NULL OR NEW.min_bd <= ac.max_bd) AND ac.id <> OLD.id
)
BEGIN
    SELECT RAISE(ABORT, 'overlapping armor categories');
END;

