-- v3 -> v4: catálogo de condições, sem persistir estados de combate.
CREATE TABLE statuses (
    id TEXT PRIMARY KEY NOT NULL CHECK(length(trim(id)) > 0),
    name TEXT NOT NULL CHECK(length(trim(name)) > 0),
    kind TEXT NOT NULL CHECK(kind IN ('persistent','event')),
    stacking TEXT NOT NULL CHECK(stacking IN ('stack','single')),
    duration_turns INTEGER CHECK(duration_turns > 0),
    recovery TEXT NOT NULL CHECK(recovery IN ('medical','narrator','turns','stand','release','resources','event')),
    pa_penalty INTEGER NOT NULL DEFAULT 0 CHECK(pa_penalty >= 0),
    attribute_multiplier REAL NOT NULL DEFAULT 1 CHECK(attribute_multiplier > 0 AND attribute_multiplier <= 1),
    dodge_pa_floor INTEGER NOT NULL DEFAULT 0 CHECK(dodge_pa_floor >= 0),
    hp_flat INTEGER NOT NULL DEFAULT 0 CHECK(hp_flat >= 0),
    hp_percent INTEGER NOT NULL DEFAULT 0 CHECK(hp_percent BETWEEN 0 AND 100),
    exhausted_hp_percent INTEGER CHECK(exhausted_hp_percent BETWEEN 0 AND 100),
    sp_loss INTEGER NOT NULL DEFAULT 0 CHECK(sp_loss >= 0),
    rules_text TEXT NOT NULL CHECK(length(trim(rules_text)) > 0),
    source_url TEXT NOT NULL,
    CHECK((kind='event') = (recovery='event')),
    CHECK((recovery='turns') = (duration_turns IS NOT NULL))
) STRICT;
CREATE TABLE sector_debuffs (
    id TEXT PRIMARY KEY NOT NULL CHECK(length(trim(id)) > 0),
    sector_id TEXT NOT NULL REFERENCES sectors(id),
    threshold_percent INTEGER NOT NULL CHECK(threshold_percent IN (50,60,70,80,90,100)),
    name TEXT NOT NULL CHECK(length(trim(name)) > 0),
    status_id TEXT REFERENCES statuses(id),
    duration_turns INTEGER CHECK(duration_turns > 0),
    recovery TEXT NOT NULL CHECK(recovery IN ('turns','medical','reposition','combat_end','unspecified')),
    effect_kind TEXT NOT NULL CHECK(effect_kind IN ('status','hearing','speech','pa_penalty','interrupt_first','limb_unusable','action_pa_extra','action_pa_limit')),
    value INTEGER CHECK(value >= 0),
    rules_text TEXT NOT NULL CHECK(length(trim(rules_text)) > 0),
    source_url TEXT NOT NULL,
    UNIQUE(sector_id, threshold_percent),
    CHECK((effect_kind='status') = (status_id IS NOT NULL)),
    CHECK((effect_kind IN ('pa_penalty','action_pa_extra','action_pa_limit')) = (value IS NOT NULL)),
    CHECK((recovery='turns') = (duration_turns IS NOT NULL))
) STRICT;
CREATE INDEX idx_debuff_status ON sector_debuffs(status_id);
