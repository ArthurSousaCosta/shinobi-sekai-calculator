-- BD ativo independente do BA. Ausência de perfil: bloqueio com item não autorizado.
CREATE TABLE block_profiles (
    item_id TEXT PRIMARY KEY NOT NULL REFERENCES items(id),
    defense_bonus INTEGER NOT NULL CHECK (defense_bonus > 0),
    pa_cost REAL NOT NULL CHECK (pa_cost >= 0 AND pa_cost < 1e100),
    area_allowed INTEGER NOT NULL CHECK (area_allowed IN (0, 1)),
    source_url TEXT
) STRICT;

CREATE TRIGGER block_profiles_category_insert
BEFORE INSERT ON block_profiles
WHEN NOT EXISTS (SELECT 1 FROM items WHERE id = NEW.item_id
                 AND category IN ('weapon', 'equipment'))
BEGIN
    SELECT RAISE(ABORT, 'block_profiles requires weapon or defensive equipment');
END;

CREATE TRIGGER block_profiles_category_update
BEFORE UPDATE ON block_profiles
WHEN NOT EXISTS (SELECT 1 FROM items WHERE id = NEW.item_id
                 AND category IN ('weapon', 'equipment'))
BEGIN
    SELECT RAISE(ABORT, 'block_profiles requires weapon or defensive equipment');
END;
