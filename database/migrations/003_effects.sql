-- v2 -> v3; a transação e a versão são administradas pelo inicializador.
CREATE TABLE effects (
    id TEXT PRIMARY KEY NOT NULL CHECK (length(trim(id)) > 0),
    jutsu_id TEXT REFERENCES jutsus(id),
    item_id TEXT REFERENCES items(id),
    trait_id TEXT REFERENCES traits(id),
    scope TEXT NOT NULL CHECK (scope IN ('action','active')),
    component TEXT NOT NULL CHECK (component IN (
        'attribute','weapon_base_ba','attack_bonus','hit_bonus','total_fa',
        'damage_bonus','dodge_bonus','genjutsu_distance_penalty','simultaneity_po',
        'execution_po','travel_po','cp_cost','sp_cost','pa_cost','pa_per_damage_source',
        'effective_resistance',
        'validation','manual'
    )),
    operation TEXT NOT NULL CHECK (operation IN (
        'add','multiply','set','power','add_scaled','multiply_by_fact','require','pending'
    )),
    value TEXT,
    parameter TEXT,
    priority INTEGER NOT NULL DEFAULT 100,
    note TEXT NOT NULL CHECK (length(trim(note)) > 0),
    CHECK ((jutsu_id IS NOT NULL)+(item_id IS NOT NULL)+(trait_id IS NOT NULL)=1),
    CHECK ((operation='require' AND component='validation') OR
           (operation='pending' AND component='manual') OR
           (operation NOT IN ('require','pending') AND component NOT IN ('validation','manual'))),
    CHECK ((operation IN ('require','pending','multiply_by_fact') AND value IS NULL) OR
           (operation NOT IN ('require','pending','multiply_by_fact') AND value IS NOT NULL)),
    CHECK ((operation IN ('power','add_scaled','multiply_by_fact')) = (parameter IS NOT NULL))
) STRICT;
CREATE TABLE conditions (
    effect_id TEXT NOT NULL REFERENCES effects(id) ON DELETE CASCADE,
    ordinal INTEGER NOT NULL CHECK (ordinal >= 1),
    fact_key TEXT NOT NULL CHECK (length(trim(fact_key)) > 0),
    operator TEXT NOT NULL CHECK (operator IN ('eq','ne','lt','le','gt','ge')),
    expected_json TEXT NOT NULL CHECK (length(trim(expected_json)) > 0),
    PRIMARY KEY(effect_id, ordinal)
) STRICT;
CREATE INDEX idx_effects_jutsu ON effects(jutsu_id);
CREATE INDEX idx_effects_item ON effects(item_id);
CREATE INDEX idx_effects_trait ON effects(trait_id);
