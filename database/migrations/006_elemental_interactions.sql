-- Schema v5 -> v6. Dados oficiais carregados separadamente.
CREATE TABLE elemental_interactions (
    stronger_element_id TEXT NOT NULL REFERENCES elements(id),
    weaker_element_id TEXT NOT NULL REFERENCES elements(id),
    pa_multiplier INTEGER NOT NULL CHECK (pa_multiplier > 0),
    source_url TEXT NOT NULL CHECK (length(trim(source_url)) > 0),
    PRIMARY KEY (stronger_element_id, weaker_element_id),
    CHECK (stronger_element_id <> weaker_element_id)
) STRICT;
