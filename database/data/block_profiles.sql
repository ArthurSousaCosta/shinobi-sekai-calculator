-- Catálogo de equipamentos defensivos, t=57. Nenhuma arma MVP tem BD declarado.
INSERT INTO block_profiles (item_id, defense_bonus, pa_cost, area_allowed, source_url)
VALUES
    ('buckler', 3, 1, 0, 'https://www.shinobisekai.com.br/viewtopic.php?t=57'),
    ('small_shield', 20, 1, 1, 'https://www.shinobisekai.com.br/viewtopic.php?t=57'),
    ('aegis', 35, 1, 1, 'https://www.shinobisekai.com.br/viewtopic.php?t=57')
ON CONFLICT(item_id) DO NOTHING;
