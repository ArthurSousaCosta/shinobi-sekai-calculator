-- Armaduras e escudos: catálogo Equipamentos Defensivos (t=57).
INSERT INTO items (id, name, category, base_resistance, source_url) VALUES
 ('leather_circlet', 'Tiara de Couro', 'armor', 15, 'https://www.shinobisekai.com.br/viewtopic.php?t=57'),
 ('mail_hood', 'Capuz de Malha', 'armor', 25, 'https://www.shinobisekai.com.br/viewtopic.php?t=57'),
 ('steel_helmet', 'Elmo', 'armor', 40, 'https://www.shinobisekai.com.br/viewtopic.php?t=57'),
 ('chunin_vest', 'Colete Chunin', 'armor', 15, 'https://www.shinobisekai.com.br/viewtopic.php?t=57'),
 ('leather_vest', 'Colete de Couro', 'armor', 15, 'https://www.shinobisekai.com.br/viewtopic.php?t=57'),
 ('mail_chest', 'Cota de Malha', 'armor', 25, 'https://www.shinobisekai.com.br/viewtopic.php?t=57'),
 ('plate_chest', 'Peitoral de Placas', 'armor', 40, 'https://www.shinobisekai.com.br/viewtopic.php?t=57'),
 ('leather_bracers', 'Braçadeiras de Couro', 'armor', 15, 'https://www.shinobisekai.com.br/viewtopic.php?t=57'),
 ('mail_bracers', 'Protetores de Malha', 'armor', 25, 'https://www.shinobisekai.com.br/viewtopic.php?t=57'),
 ('plate_gauntlets', 'Manoplas de Placas', 'armor', 40, 'https://www.shinobisekai.com.br/viewtopic.php?t=57'),
 ('leather_boots', 'Botas de Couro', 'armor', 15, 'https://www.shinobisekai.com.br/viewtopic.php?t=57'),
 ('mail_anklets', 'Tornozeleiras de Malha', 'armor', 25, 'https://www.shinobisekai.com.br/viewtopic.php?t=57'),
 ('plate_legguards', 'Protetores de Placas', 'armor', 40, 'https://www.shinobisekai.com.br/viewtopic.php?t=57')
ON CONFLICT(id) DO NOTHING;

INSERT INTO armor_profiles (item_id, defense_bonus, equipment_slot, armor_class) VALUES
 ('leather_circlet', 1, 'head', 'light'), ('mail_hood', 3, 'head', 'medium'),
 ('steel_helmet', 5, 'head', 'heavy'), ('chunin_vest', 2, 'torso', 'light'),
 ('leather_vest', 3, 'torso', 'light'), ('mail_chest', 5, 'torso', 'medium'),
 ('plate_chest', 10, 'torso', 'heavy'), ('leather_bracers', 1, 'arms', 'light'),
 ('mail_bracers', 3, 'arms', 'medium'), ('plate_gauntlets', 5, 'arms', 'heavy'),
 ('leather_boots', 1, 'legs', 'light'), ('mail_anklets', 3, 'legs', 'medium'),
 ('plate_legguards', 5, 'legs', 'heavy')
ON CONFLICT(item_id) DO NOTHING;

INSERT INTO items (id, name, category, base_resistance, description, source_url) VALUES
 ('buckler', 'Broquel', 'equipment', 40, 'BD ativo +3; uso com armas de duas mãos permitido.', 'https://www.shinobisekai.com.br/viewtopic.php?t=57'),
 ('small_shield', 'Escudo Pequeno', 'equipment', 40, 'BD ativo +20; permite bloquear ataques em área.', 'https://www.shinobisekai.com.br/viewtopic.php?t=57'),
 ('aegis', 'Égide', 'equipment', 80, 'BD ativo +35; permite bloquear ataques em área.', 'https://www.shinobisekai.com.br/viewtopic.php?t=57')
ON CONFLICT(id) DO NOTHING;

-- Equipamentos do MVP ainda sem catálogo correspondente nos anexos revisados.
-- Transcrição manual das fichas; dados provisórios até conferência oficial.
INSERT INTO items (id, name, category, base_resistance, description) VALUES
 ('naginata', 'Naginata', 'weapon', 20, 'Ataques de corte e perfuração; ficha de Takeshi.'),
 ('kiragi', 'Kiragi (Lâmina Brilhante)', 'weapon', 100, 'Ataque luminoso adicional após 3 PO; regra especial pendente.'),
 ('sling', 'Bandoleira', 'equipment', 10, 'Naginata com uma mão, somente corte; regra pendente.'),
 ('retractable_gear', 'Engrenagem Retrátil', 'equipment', 15, 'Recolhe o cabo; regra pendente.')
ON CONFLICT(id) DO NOTHING;

-- Catálogo oficial conferido: Corte (60), Perfuração (58), Equipamento Tático (56).
-- Atualiza APENAS os campos oficiais destes itens quando houver divergência;
-- mantém IDs, categoria, vínculos de inventário e dados de ficha.
-- Efeitos, custos e alcance ainda são metadados textuais, não regras executáveis.
INSERT INTO items (id, name, category, base_resistance, description, source_url) VALUES
 ('kunai', 'Kunai', 'weapon', 25, '2 PA; alcance de arremesso 5 grids; AGI, corte, leve, 1 mão; BA +2 arremessada ou +4 empunhada.', 'https://www.shinobisekai.com.br/viewtopic.php?t=60'),
 ('shuriken', 'Shuriken', 'weapon', 10, '0,5 PA; alcance 7 grids; atributo principal, corte, leve, 1 mão. FA de acerto = 1 + metade do atributo principal; dano por projétil = nível/4 diretamente no PV do setor, sem redução por armadura ou DI. Regras especiais pendentes.', 'https://www.shinobisekai.com.br/viewtopic.php?t=60'),
 ('bow', 'Arco', 'weapon', 25, '4 PA; alcance 7 grids; AGI, perfuração, médio, 2 mãos; BA +18; termina 1 PO antes; pode causar Hemorragia. Munição pendente.', 'https://www.shinobisekai.com.br/viewtopic.php?t=58'),
 ('metal_wire', 'Fio de Metal', 'equipment', 40, '0 PA; alcance 0 grids; rolo de até 10 grids; 1 mão. Captura exige técnica compatível; força necessária para romper quando envolto: 20 por fio.', 'https://www.shinobisekai.com.br/viewtopic.php?t=56'),
 ('explosive_tag', 'Selo Explosivo', 'equipment', NULL, 'Também chamado Tarja Explosiva. 0 PA; alcance 0 grids; 1 mão; BA +10 não somado a outros bônus; raio = quantidade/2 grids; pode causar Derrubado e Em Chamas. Regras de anexação pendentes.', 'https://www.shinobisekai.com.br/viewtopic.php?t=56'),
 ('flash_grenade', 'Granada de Luz', 'equipment', NULL, '1 PA; alcance 6 grids; 1 mão; FA de acerto = metade do atributo principal; -20% FA ou FD em raio de 1 grid no mesmo turno.', 'https://www.shinobisekai.com.br/viewtopic.php?t=56'),
 ('smoke_grenade', 'Granada de Fumaça', 'equipment', NULL, '1 PA; alcance 4 grids; 1 mão; domo de raio 3 grids; Cegueira na área; duração 3 turnos.', 'https://www.shinobisekai.com.br/viewtopic.php?t=56'),
 ('radio', 'Rádio Comunicador', 'equipment', NULL, '0 PA; 1 mão; comunicação até 1 km; paredes espessas ou clima desfavorável podem interromper.', 'https://www.shinobisekai.com.br/viewtopic.php?t=56'),
 ('makibishi', 'Makibishi', 'equipment', NULL, '3 PA; alcance 1 grid; 1 mão; cobre 1 grid; vítima perde 2 PA ao pisar; remoção custa 3 PA.', 'https://www.shinobisekai.com.br/viewtopic.php?t=56'),
 ('underwater_respirator', 'Respirador Subaquático', 'equipment', NULL, '0 PA; alcance 0 grids; 1 mão; evita Sufocamento; oxigênio por 5 turnos.', 'https://www.shinobisekai.com.br/viewtopic.php?t=56')
ON CONFLICT(id) DO UPDATE SET
 name=excluded.name, base_resistance=excluded.base_resistance,
 description=excluded.description, source_url=excluded.source_url
WHERE items.category=excluded.category AND (
 items.name IS NOT excluded.name OR items.base_resistance IS NOT excluded.base_resistance
 OR items.description IS NOT excluded.description OR items.source_url IS NOT excluded.source_url
);

INSERT INTO weapon_modes (id, item_id, name, base_attribute, attack_bonus, damage_type, description) VALUES
 ('naginata_cut', 'naginata', 'Corte', 'agility', 20, 'cut', '3 PA; pode causar Hemorragia.'),
 ('naginata_thrust', 'naginata', 'Perfuração', 'agility', 10, 'piercing', '2 PA; pode causar Fratura.'),
 ('kiragi_cut', 'kiragi', 'Corte', 'agility', 20, 'cut', '3 PA; efeito luminoso adicional não implementado.'),
 ('kiragi_thrust', 'kiragi', 'Perfuração', 'agility', 10, 'piercing', '2 PA; efeito luminoso adicional não implementado.')
ON CONFLICT(id) DO NOTHING;

INSERT INTO weapon_modes (id, item_id, name, base_attribute, attack_bonus, damage_type, description) VALUES
 ('bow_shot', 'bow', 'Disparo', 'agility', 18, 'piercing', '4 PA; alcance 7 grids; termina 1 PO antes; pode causar Hemorragia.'),
 ('kunai_thrown', 'kunai', 'Arremessada', 'agility', 2, 'cut', '2 PA; alcance 5 grids.'),
 ('kunai_wielded', 'kunai', 'Empunhada', 'agility', 4, 'cut', '2 PA; uso como faca.')
ON CONFLICT(id) DO UPDATE SET
 name=excluded.name, base_attribute=excluded.base_attribute,
 attack_bonus=excluded.attack_bonus, damage_type=excluded.damage_type,
 description=excluded.description
WHERE weapon_modes.item_id=excluded.item_id AND (
 weapon_modes.name IS NOT excluded.name OR weapon_modes.base_attribute IS NOT excluded.base_attribute
 OR weapon_modes.attack_bonus IS NOT excluded.attack_bonus
 OR weapon_modes.damage_type IS NOT excluded.damage_type
 OR weapon_modes.description IS NOT excluded.description
);
