-- Schema v1 -> v2; transaction and version managed in Python.
CREATE TABLE elements (
    id TEXT PRIMARY KEY NOT NULL CHECK (length(trim(id)) > 0),
    name TEXT NOT NULL CHECK (length(trim(name)) > 0)
) STRICT;

CREATE TABLE traits (
    id TEXT PRIMARY KEY NOT NULL CHECK (length(trim(id)) > 0),
    name TEXT NOT NULL CHECK (length(trim(name)) > 0),
    category TEXT NOT NULL CHECK (category IN ('clan', 'proficiency', 'passive')),
    description TEXT NOT NULL,
    source_url TEXT
) STRICT;

CREATE TABLE jutsus (
    id TEXT PRIMARY KEY NOT NULL CHECK (length(trim(id)) > 0),
    family_id TEXT NOT NULL CHECK (length(trim(family_id)) > 0),
    name TEXT NOT NULL CHECK (length(trim(name)) > 0),
    rank TEXT CHECK (rank IN ('E','D','C','B','A','S')),
    category TEXT NOT NULL CHECK (category IN ('ninjutsu','genjutsu','taijutsu','bukijutsu','ability')),
    element_id TEXT REFERENCES elements(id),
    base_attribute TEXT CHECK (base_attribute IN ('strength','aura','agility','energy','reflexes','main','weapon')),
    pa_cost INTEGER NOT NULL CHECK (pa_cost >= 0),
    cp_cost INTEGER NOT NULL CHECK (cp_cost >= 0),
    sp_cost INTEGER NOT NULL CHECK (sp_cost >= 0),
    hp_cost INTEGER NOT NULL CHECK (hp_cost >= 0),
    maintenance_pa INTEGER CHECK (maintenance_pa >= 0),
    maintenance_cp INTEGER CHECK (maintenance_cp >= 0),
    maintenance_sp INTEGER CHECK (maintenance_sp >= 0),
    maintenance_hp INTEGER CHECK (maintenance_hp >= 0),
    variable_cost INTEGER NOT NULL CHECK (variable_cost IN (0,1)),
    range_grids INTEGER CHECK (range_grids >= 0),
    range_kind TEXT NOT NULL CHECK (range_kind IN ('fixed','unlimited','unspecified')),
    area_description TEXT,
    area_tag INTEGER NOT NULL CHECK (area_tag IN (0,1)),
    concentration INTEGER NOT NULL CHECK (concentration IN (0,1)),
    hands_required INTEGER CHECK (hands_required IN (1,2)),
    rules_text TEXT NOT NULL CHECK (length(trim(rules_text)) > 0),
    rules_status TEXT NOT NULL CHECK (rules_status IN ('sheet_snapshot','source_conflict','official')),
    source_url TEXT NOT NULL CHECK (length(trim(source_url)) > 0),
    CHECK ((range_kind='fixed' AND range_grids IS NOT NULL) OR
           (range_kind<>'fixed' AND range_grids IS NULL)),
    CHECK (category='ability' OR rank IS NOT NULL)
) STRICT;

CREATE TABLE character_jutsus (
    character_id TEXT NOT NULL REFERENCES characters(id),
    jutsu_id TEXT NOT NULL REFERENCES jutsus(id),
    PRIMARY KEY (character_id,jutsu_id)
) STRICT;
CREATE TABLE character_traits (
    character_id TEXT NOT NULL REFERENCES characters(id),
    trait_id TEXT NOT NULL REFERENCES traits(id),
    PRIMARY KEY (character_id,trait_id)
) STRICT;
CREATE TABLE character_elements (
    character_id TEXT NOT NULL REFERENCES characters(id),
    element_id TEXT NOT NULL REFERENCES elements(id),
    PRIMARY KEY (character_id,element_id)
) STRICT;
CREATE INDEX idx_jutsus_family ON jutsus(family_id);
CREATE INDEX idx_character_jutsus_jutsu ON character_jutsus(jutsu_id);
CREATE INDEX idx_character_traits_trait ON character_traits(trait_id);
CREATE INDEX idx_character_elements_element ON character_elements(element_id);
