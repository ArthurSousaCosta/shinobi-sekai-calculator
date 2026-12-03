-- Snapshot inicial das fichas; só acrescenta pares personagem/item ausentes.
-- Arco = uma arma, não 20 armas; flechas serão modeladas futuramente.
-- Armas não equipadas por padrão; Naginata de Takeshi consta selada no braço.
-- Kunai: 5 por personagem; injeção coagulante (0) não inserida.
WITH initial_inventory(character_id, item_id, quantity, is_equipped, is_destroyed) AS (
 VALUES
 ('takeshi', 'steel_helmet', 1, 1, 0), ('takeshi', 'plate_chest', 1, 1, 0),
 ('takeshi', 'plate_gauntlets', 1, 1, 0), ('takeshi', 'plate_legguards', 1, 1, 0),
 ('sasame', 'steel_helmet', 1, 1, 1), ('sasame', 'plate_chest', 1, 1, 1),
 ('sasame', 'plate_gauntlets', 1, 1, 1), ('sasame', 'plate_legguards', 1, 1, 1),
 ('takeshi', 'naginata', 1, 0, 0), ('takeshi', 'kiragi', 1, 0, 0),
 ('takeshi', 'bow', 1, 0, 0), ('takeshi', 'shuriken', 15, 0, 0),
 ('takeshi', 'metal_wire', 2, 0, 0), ('takeshi', 'explosive_tag', 3, 0, 0),
 ('takeshi', 'flash_grenade', 2, 0, 0), ('takeshi', 'smoke_grenade', 1, 0, 0),
 ('takeshi', 'radio', 2, 0, 0), ('takeshi', 'makibishi', 1, 0, 0),
 ('takeshi', 'underwater_respirator', 1, 0, 0), ('takeshi', 'sling', 1, 0, 0),
 ('takeshi', 'retractable_gear', 1, 0, 0),
 ('sasame', 'bow', 1, 0, 0), ('sasame', 'shuriken', 15, 0, 0),
 ('takeshi', 'kunai', 5, 0, 0), ('sasame', 'kunai', 5, 0, 0)
)
INSERT INTO character_items (character_id, item_id, quantity, is_equipped, is_destroyed)
SELECT v.character_id, v.item_id, v.quantity, v.is_equipped, v.is_destroyed
FROM initial_inventory v
WHERE NOT EXISTS (SELECT 1 FROM character_items ci
                  WHERE ci.character_id=v.character_id AND ci.item_id=v.item_id);
