-- Fichas fornecidas para o MVP 1; publicação autorizada pelo responsável da staff.
-- Snapshot: Takeshi nível 53 e Sasame nível 47. Valores finais de PV/PC/PS.
-- Não sobrescrever fichas já cadastradas; atualizações exigem UPDATE revisado.
INSERT INTO characters (id, name, level, energy, strength, aura, agility, reflexes,
                        max_hp, max_cp, max_sp)
VALUES ('takeshi', 'Uchiha Takeshi', 53, 66, 0, 0, 100, 0, 460, 760, 300),
       ('sasame', 'Shoganai Sasame', 47, 48, 0, 100, 0, 0, 300, 730, 110)
ON CONFLICT(id) DO NOTHING;
