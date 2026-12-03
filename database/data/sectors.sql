-- Fonte: tópico Combate (t=14), tabela oficial de setores.
-- Cadastro manual; não sobrescreve ajustes locais existentes.
INSERT INTO sectors (id, name, hp_ratio, fa_multiplier, damage_multiplier)
VALUES ('head', 'Cabeça', 0.50, 0.50, 1.10),
       ('torso', 'Torso', 0.80, 1.00, 0.75),
       ('left_arm', 'Braço esquerdo', 0.30, 0.80, 1.00),
       ('right_arm', 'Braço direito', 0.30, 0.80, 1.00),
       ('left_leg', 'Perna esquerda', 0.30, 0.80, 1.00),
       ('right_leg', 'Perna direita', 0.30, 0.80, 1.00)
ON CONFLICT(id) DO NOTHING;

-- Braços compartilham armadura; pernas seguem a hipótese simétrica do commit 002.
INSERT INTO armor_slot_sectors (equipment_slot, sector_id)
VALUES ('head', 'head'), ('torso', 'torso'),
       ('arms', 'left_arm'), ('arms', 'right_arm'),
       ('legs', 'left_leg'), ('legs', 'right_leg')
ON CONFLICT(sector_id) DO NOTHING;
