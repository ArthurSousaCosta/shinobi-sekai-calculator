-- Cadastro manual: Natureza de Chakra (t=10).
INSERT INTO elements (id, name) VALUES
    ('katon', 'Katon'), ('fuuton', 'Fuuton'), ('raiton', 'Raiton'),
    ('doton', 'Doton'), ('suiton', 'Suiton')
ON CONFLICT(id) DO NOTHING;

INSERT INTO elemental_interactions
    (stronger_element_id, weaker_element_id, pa_multiplier, source_url)
VALUES
    ('katon', 'fuuton', 3, 'https://www.shinobisekai.com.br/viewtopic.php?t=10'),
    ('fuuton', 'raiton', 3, 'https://www.shinobisekai.com.br/viewtopic.php?t=10'),
    ('raiton', 'doton', 3, 'https://www.shinobisekai.com.br/viewtopic.php?t=10'),
    ('doton', 'suiton', 3, 'https://www.shinobisekai.com.br/viewtopic.php?t=10'),
    ('suiton', 'katon', 3, 'https://www.shinobisekai.com.br/viewtopic.php?t=10')
ON CONFLICT(stronger_element_id, weaker_element_id) DO NOTHING;
