-- Only approved universal rules; characters and catalog entries are manual.
-- Source: Equipamentos Defensivos, docs/DATABASE.md (commit 002).
INSERT INTO armor_categories (id, min_bd, max_bd, dodge_fd_multiplier, dodge_pa_cost)
VALUES ('light', 0, 9, 1.0, 1),
       ('medium', 10, 18, 0.8, 1),
       ('heavy', 19, NULL, 0.8, 2);
