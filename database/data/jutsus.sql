-- Transcrição manual: fichas e catálogo oficial de Ninjutsu não elemental (t=43).
-- Técnicas verificadas no catálogo oficial têm prioridade sobre as fichas.
INSERT INTO elements (id, name)
VALUES
    ('katon', 'Katon'),
    ('fuuton', 'Fuuton')
ON CONFLICT(id) DO NOTHING;

INSERT INTO traits (id, name, category, description, source_url)
VALUES
    ('uchiha', 'Uchiha', 'clan', 'Clã registrado na ficha; efeitos a modelar.', 'https://www.shinobisekai.com.br/viewtopic.php?t=52'),
    ('generalist', 'Generalista', 'proficiency', 'Perícia registrada na ficha; regras a modelar.', 'https://www.shinobisekai.com.br/viewtopic.php?t=487')
ON CONFLICT(id) DO NOTHING;

INSERT INTO jutsus (id, family_id, name, rank, category, element_id, base_attribute, pa_cost, cp_cost, sp_cost, hp_cost, maintenance_pa, maintenance_cp, maintenance_sp, maintenance_hp, variable_cost, range_grids, range_kind, area_description, area_tag, concentration, hands_required, rules_text, rules_status, source_url)
VALUES
    ('sharingan', 'sharingan', 'Sharingan', NULL, 'ability', NULL, NULL, 1, 5, 0, 0, NULL, 5, NULL, NULL, 0, 0, 'fixed', NULL, 0, 0, NULL, 'Janela de simultaneidade de 2 PO; penalidade de genjutsu por grid passa de 5 para 3.', 'sheet_snapshot', 'https://www.shinobisekai.com.br/viewtopic.php?t=52'),
    ('kamui', 'kamui', 'Kamui', 'S', 'ninjutsu', NULL, 'aura', 4, 40, 0, 0, NULL, 40, NULL, NULL, 1, 2, 'fixed', 'Triângulo com base de 3 grids', 0, 1, NULL, 'BA +15 vórtice ou +40 toque, apenas acerto; transporte dimensional; intangibilidade custa 1 PA por fonte de dano e impede usar/manter outros jutsus; teletransporte de viagem não permitido em combate.', 'sheet_snapshot', 'https://www.shinobisekai.com.br/viewtopic.php?t=52'),
    ('shiranui', 'shiranui', 'Shiranui', 'S', 'bukijutsu', NULL, 'agility', 4, 65, 65, 0, NULL, NULL, NULL, NULL, 1, 0, 'fixed', NULL, 0, 0, 2, 'FA = AGI + BA da arma × 4; avanço de 2 grids; cada utilização na missão dobra custos de PC/PS; arma BA até 20; pode causar Em Chamas.', 'sheet_snapshot', 'https://www.shinobisekai.com.br/viewtopic.php?t=52'),
    ('tensaigiri', 'tensaigiri', 'Tensaigiri', 'A', 'bukijutsu', NULL, 'agility', 4, 40, 40, 0, NULL, NULL, NULL, NULL, 0, 5, 'fixed', 'Linha de 2 metros', 0, 0, NULL, 'FA = AGI + BA da arma × 2; termina 1 PO antes; arma de corte com BA até 20; pode causar Hemorragia.', 'sheet_snapshot', 'https://www.shinobisekai.com.br/viewtopic.php?t=52'),
    ('hirazuki', 'hirazuki', 'Hirazuki', 'A', 'bukijutsu', NULL, 'agility', 3, 40, 20, 0, NULL, NULL, NULL, NULL, 0, 0, 'fixed', NULL, 0, 0, 1, 'FA = AGI + BA da arma × 2,5; postura Imobilizado, mover ou agir interrompe; diferença FA e FD/FA do alvo até 10 implica dano igual ao BA base; arma BA até 20.', 'sheet_snapshot', 'https://www.shinobisekai.com.br/viewtopic.php?t=52'),
    ('tsubasa_keshin', 'tsubasa_keshin', 'Tsubasa Keshin', 'B', 'ninjutsu', 'fuuton', NULL, 3, 50, 0, 0, NULL, 15, NULL, NULL, 0, 0, 'fixed', NULL, 0, 1, NULL, 'BA +7 corpo a corpo após 3 grids; voo 3 grids/PA em linha reta, mudança de direção custa PA no próximo grid; dois setores extras de asa com resistência 10 e acerto de braços; sem dano/debuff ao usuário nem armadura nas asas.', 'sheet_snapshot', 'https://www.shinobisekai.com.br/viewtopic.php?t=52'),
    ('seiryuken', 'seiryuken', 'Seiryuken', 'B', 'ninjutsu', 'katon', NULL, 2, 30, 0, 0, NULL, 15, NULL, NULL, 0, 0, 'fixed', NULL, 0, 1, NULL, 'BA +9 na arma; pode causar Em Chamas.', 'sheet_snapshot', 'https://www.shinobisekai.com.br/viewtopic.php?t=52'),
    ('kasha', 'kasha', 'Kasha', 'B', 'bukijutsu', NULL, 'weapon', 4, 30, 60, 0, NULL, NULL, NULL, NULL, 0, 1, 'fixed', 'Círculo de raio 1 grid', 1, 0, 2, 'FA = atributo da arma + BA × 1,5; pode causar status do elemento/técnica imbuída em toda a área.', 'sheet_snapshot', 'https://www.shinobisekai.com.br/viewtopic.php?t=52'),
    ('kagami', 'kagami', 'Kagami', 'B', 'genjutsu', NULL, 'aura', 2, 30, 0, 0, NULL, NULL, NULL, NULL, 1, 2, 'fixed', NULL, 0, 0, NULL, 'BA +15; visão; interrompe/cessa jutsus de concentração; PC adicional igual ao custo de criação (PC ou PS) das técnicas anuladas.', 'sheet_snapshot', 'https://www.shinobisekai.com.br/viewtopic.php?t=52'),
    ('seiryudan', 'seiryudan', 'Seiryudan', 'C', 'ninjutsu', 'katon', 'main', 2, 20, 0, 0, NULL, NULL, NULL, NULL, 0, 3, 'fixed', '1 grid', 0, 0, NULL, 'FA de acerto = atributo principal / 2; Cegueira por 1 turno.', 'sheet_snapshot', 'https://www.shinobisekai.com.br/viewtopic.php?t=52'),
    ('housenka', 'housenka', 'Housenka', 'C', 'ninjutsu', 'katon', 'agility', 1, 10, 0, 0, NULL, NULL, NULL, NULL, 1, 5, 'fixed', 'Esfera de diâmetro 40 cm', 0, 0, NULL, 'FA = AGI / 2 + 4; cada disparo consecutivo triplica custo anterior de PC; pode causar Em Chamas.', 'sheet_snapshot', 'https://www.shinobisekai.com.br/viewtopic.php?t=52'),
    ('kikousen', 'kikousen', 'Kikousen', 'S', 'ninjutsu', 'katon', 'aura', 4, 110, 0, 0, NULL, NULL, NULL, NULL, 0, 6, 'fixed', NULL, 0, 0, 2, 'Bônus de Ataque +50 (confirmado pela staff no commit 015); área de instabilidade iônica raio 3 grids por 3 turnos durante execução; resistência de não orgânicos na área reduzida 50% se alvejados pela técnica; acerto imediato ao terminar; não reutilizar em área instável.', 'sheet_snapshot', 'https://www.shinobisekai.com.br/viewtopic.php?t=487'),
    ('koku_angyou', 'koku_angyou', 'Koku Angyou', 'A', 'genjutsu', NULL, 'aura', 3, 50, 0, 0, NULL, NULL, NULL, NULL, 0, 2, 'fixed', NULL, 0, 1, NULL, 'BA +15 apenas acerto; Cegueira por 3 turnos; visão.', 'sheet_snapshot', 'https://www.shinobisekai.com.br/viewtopic.php?t=487'),
    ('gensei', 'gensei', 'Gensei', 'B', 'genjutsu', NULL, 'aura', 2, 60, 0, 0, NULL, NULL, NULL, NULL, 0, 2, 'fixed', NULL, 0, 0, NULL, 'BA +0 apenas acerto; visão; início de turno oculto; dura até fim do turno; altera narração pública/oculta; falha revela turno e permite correção do oponente.', 'sheet_snapshot', 'https://www.shinobisekai.com.br/viewtopic.php?t=487'),
    ('zukkoku', 'zukkoku', 'Zukkoku', 'B', 'ninjutsu', 'katon', 'aura', 4, 110, 0, 0, NULL, NULL, NULL, NULL, 0, 0, 'fixed', 'Cilindro altura 2 grids, raio 5 grids', 1, 0, NULL, 'BA +25; expansão de 2 grids/PO; diferença FA-FD >=20 arrasta 3 grids; pode causar Em Chamas.', 'sheet_snapshot', 'https://www.shinobisekai.com.br/viewtopic.php?t=487'),
    ('kokohi', 'kokohi', 'Kokohi', 'C', 'genjutsu', NULL, NULL, 2, 15, 0, 0, NULL, NULL, NULL, NULL, 0, 0, 'fixed', '1 grid', 0, 0, NULL, 'Visão; área até 1 grid, não se desloca; toque desfaz; alvo não pode ver criação; Sharingan/Byakugan veem através.', 'sheet_snapshot', 'https://www.shinobisekai.com.br/viewtopic.php?t=487'),
    ('oto_shuusei', 'oto_shuusei', 'Oto Shuusei', 'C', 'genjutsu', NULL, NULL, 2, 10, 0, 0, NULL, NULL, NULL, NULL, 1, 4, 'fixed', NULL, 0, 0, NULL, 'Audição; PC por indivíduo; sem efeito se AUR alvo >= AUR usuário +20; eficiência PvP a critério do narrador.', 'sheet_snapshot', 'https://www.shinobisekai.com.br/viewtopic.php?t=487'),
    ('chakra_loan', 'chakra_loan', 'Chakra Loan', 'C', 'ninjutsu', NULL, 'aura', 2, 0, 0, 0, 2, NULL, NULL, NULL, 0, 0, 'fixed', NULL, 0, 1, NULL, 'Transferência por turno = AUR / 2, por contato; não excede PC máximo; custos de PA mantidos enquanto ativo.', 'sheet_snapshot', 'https://www.shinobisekai.com.br/viewtopic.php?t=487'),
    ('kanashibari', 'kanashibari', 'Kanashibari', 'C', 'genjutsu', NULL, 'aura', 3, 20, 0, 0, NULL, NULL, NULL, NULL, 1, 1, 'fixed', NULL, 0, 0, NULL, 'BA +8 apenas acerto; tato; 1 turno; cada setor extra -15 FA e repete PC; usuário imóvel; restrições nos braços/pernas; precedência sobre ações simultâneas do alvo.', 'sheet_snapshot', 'https://www.shinobisekai.com.br/viewtopic.php?t=487'),
    ('goukakyuu', 'goukakyuu', 'Goukakyuu', 'C', 'ninjutsu', 'katon', 'aura', 4, 65, 0, 0, NULL, NULL, NULL, NULL, 0, 5, 'fixed', '1-1-1-1-1', 1, 0, NULL, 'BA +15; termina 1 PO antes; pode causar Em Chamas.', 'sheet_snapshot', 'https://www.shinobisekai.com.br/viewtopic.php?t=487'),
    ('kamaitachi', 'kamaitachi', 'Kamaitachi', 'C', 'ninjutsu', 'fuuton', 'aura', 1, 10, 0, 0, NULL, NULL, NULL, NULL, 1, 6, 'fixed', 'Linha de 40 cm de largura', 0, 0, NULL, 'FA = AUR / 2 +5; disparos consecutivos triplicam PC anterior; pode causar Hemorragia.', 'sheet_snapshot', 'https://www.shinobisekai.com.br/viewtopic.php?t=487')
ON CONFLICT(id) DO NOTHING;

INSERT INTO jutsus (id, family_id, name, rank, category, element_id, base_attribute, pa_cost, cp_cost, sp_cost, hp_cost, maintenance_pa, maintenance_cp, maintenance_sp, maintenance_hp, variable_cost, range_grids, range_kind, area_description, area_tag, concentration, hands_required, rules_text, rules_status, source_url)
VALUES
    ('raikou_kenka', 'raikou_kenka', 'Kuchiyose: Raikou Kenka', 'C', 'ninjutsu', NULL, NULL, 1, 10, 0, 0, NULL, NULL, NULL, NULL, 1, 0, 'fixed', NULL, 0, 0, NULL, 'Invocação: 1 PA e 10 PC. Selamento: 3 PA e 25 PC por objeto. Armazenamento em pergaminhos conforme suas regras; cabeça, braços e pernas até 3 kg por setor; torso até 5 kg. Aprendizado: 10 pontos.', 'official', 'https://www.shinobisekai.com.br/viewtopic.php?t=43'),
    ('henge', 'henge', 'Henge', 'D', 'ninjutsu', NULL, NULL, 2, 5, 0, 0, NULL, 5, NULL, NULL, 0, 0, 'fixed', NULL, 0, 1, NULL, 'Transformação não altera atributos/peso; dano >= 5 desfaz; limites de tamanho humano médio e cão médio.', 'official', 'https://www.shinobisekai.com.br/viewtopic.php?t=43'),
    ('hiraishin', 'hiraishin', 'Hiraishin', 'S', 'ninjutsu', NULL, NULL, 2, 50, 0, 0, NULL, NULL, NULL, NULL, 1, NULL, 'unlimited', NULL, 0, 0, NULL, 'Bônus de esquiva +60; segue esquiva comum quando aplicável; deslocamento instantâneo a selo; até 10 selos na missão, 11º desfaz mais antigo; sem selos de mão; criar selo 2 PA/30 PC por contato, golpe simples se alvo involuntário.', 'official', 'https://www.shinobisekai.com.br/viewtopic.php?t=43'),
    ('shoushagan', 'shoushagan', 'Shoushagan', 'B', 'ninjutsu', NULL, NULL, 4, 25, 0, 0, NULL, NULL, NULL, NULL, 0, 0, 'fixed', NULL, 0, 0, NULL, 'Copia rosto; Sharingan/Byakugan não identificam; dano de pelo menos 1 na cabeça pode desfazer.', 'official', 'https://www.shinobisekai.com.br/viewtopic.php?t=43'),
    ('kinobori', 'kinobori', 'Kinobori', 'D', 'ninjutsu', NULL, NULL, 1, 10, 0, 0, NULL, 5, NULL, NULL, 0, 0, 'fixed', NULL, 0, 1, NULL, 'Fixação em superfícies inclusive líquidos; superfícies escorregadias podem inutilizar.', 'official', 'https://www.shinobisekai.com.br/viewtopic.php?t=43')
ON CONFLICT(id) DO UPDATE SET
    family_id = excluded.family_id,
    name = excluded.name,
    rank = excluded.rank,
    category = excluded.category,
    element_id = excluded.element_id,
    base_attribute = excluded.base_attribute,
    pa_cost = excluded.pa_cost,
    cp_cost = excluded.cp_cost,
    sp_cost = excluded.sp_cost,
    hp_cost = excluded.hp_cost,
    maintenance_pa = excluded.maintenance_pa,
    maintenance_cp = excluded.maintenance_cp,
    maintenance_sp = excluded.maintenance_sp,
    maintenance_hp = excluded.maintenance_hp,
    variable_cost = excluded.variable_cost,
    range_grids = excluded.range_grids,
    range_kind = excluded.range_kind,
    area_description = excluded.area_description,
    area_tag = excluded.area_tag,
    concentration = excluded.concentration,
    hands_required = excluded.hands_required,
    rules_text = excluded.rules_text,
    rules_status = excluded.rules_status,
    source_url = excluded.source_url
WHERE jutsus.family_id IS NOT excluded.family_id
   OR jutsus.name IS NOT excluded.name
   OR jutsus.rank IS NOT excluded.rank
   OR jutsus.category IS NOT excluded.category
   OR jutsus.element_id IS NOT excluded.element_id
   OR jutsus.base_attribute IS NOT excluded.base_attribute
   OR jutsus.pa_cost IS NOT excluded.pa_cost
   OR jutsus.cp_cost IS NOT excluded.cp_cost
   OR jutsus.sp_cost IS NOT excluded.sp_cost
   OR jutsus.hp_cost IS NOT excluded.hp_cost
   OR jutsus.maintenance_pa IS NOT excluded.maintenance_pa
   OR jutsus.maintenance_cp IS NOT excluded.maintenance_cp
   OR jutsus.maintenance_sp IS NOT excluded.maintenance_sp
   OR jutsus.maintenance_hp IS NOT excluded.maintenance_hp
   OR jutsus.variable_cost IS NOT excluded.variable_cost
   OR jutsus.range_grids IS NOT excluded.range_grids
   OR jutsus.range_kind IS NOT excluded.range_kind
   OR jutsus.area_description IS NOT excluded.area_description
   OR jutsus.area_tag IS NOT excluded.area_tag
   OR jutsus.concentration IS NOT excluded.concentration
   OR jutsus.hands_required IS NOT excluded.hands_required
   OR jutsus.rules_text IS NOT excluded.rules_text
   OR jutsus.rules_status IS NOT excluded.rules_status
   OR jutsus.source_url IS NOT excluded.source_url;

-- Compatibilidade com a carga provisória do commit 007: transfere todos os
-- vínculos, inclusive de outros personagens, antes de retirar os dois IDs antigos.
INSERT INTO character_jutsus (character_id, jutsu_id)
SELECT character_id, 'raikou_kenka' FROM character_jutsus
WHERE jutsu_id IN ('raikou_kenka_takeshi', 'raikou_kenka_sasame')
ON CONFLICT(character_id, jutsu_id) DO NOTHING;

DELETE FROM character_jutsus
WHERE jutsu_id IN ('raikou_kenka_takeshi', 'raikou_kenka_sasame');
DELETE FROM jutsus
WHERE id IN ('raikou_kenka_takeshi', 'raikou_kenka_sasame');

INSERT INTO character_jutsus (character_id, jutsu_id)
VALUES
    ('takeshi', 'sharingan'),
    ('takeshi', 'kamui'),
    ('takeshi', 'shiranui'),
    ('takeshi', 'tensaigiri'),
    ('takeshi', 'hirazuki'),
    ('takeshi', 'tsubasa_keshin'),
    ('takeshi', 'seiryuken'),
    ('takeshi', 'kasha'),
    ('takeshi', 'kagami'),
    ('takeshi', 'seiryudan'),
    ('takeshi', 'housenka'),
    ('takeshi', 'raikou_kenka'),
    ('takeshi', 'henge'),
    ('sasame', 'kikousen'),
    ('sasame', 'hiraishin'),
    ('sasame', 'koku_angyou'),
    ('sasame', 'shoushagan'),
    ('sasame', 'gensei'),
    ('sasame', 'zukkoku'),
    ('sasame', 'raikou_kenka'),
    ('sasame', 'kokohi'),
    ('sasame', 'oto_shuusei'),
    ('sasame', 'chakra_loan'),
    ('sasame', 'kanashibari'),
    ('sasame', 'goukakyuu'),
    ('sasame', 'kamaitachi'),
    ('sasame', 'kinobori'),
    ('sasame', 'henge')
ON CONFLICT(character_id,jutsu_id) DO NOTHING;

INSERT INTO character_traits (character_id, trait_id)
VALUES
    ('takeshi', 'uchiha'),
    ('sasame', 'generalist')
ON CONFLICT(character_id,trait_id) DO NOTHING;

INSERT INTO character_elements (character_id, element_id)
VALUES
    ('takeshi', 'katon'),
    ('takeshi', 'fuuton'),
    ('sasame', 'katon'),
    ('sasame', 'fuuton')
ON CONFLICT(character_id,element_id) DO NOTHING;


-- Commit 015: correção confirmada pela staff, inclusive em bancos existentes.
-- Substitui somente a descrição anterior conhecida, preservando o restante.
UPDATE jutsus SET rules_text = replace(rules_text, 'Bônus de DANO +50, não BA',
    'Bônus de Ataque +50 (confirmado pela staff no commit 015)')
WHERE id = 'kikousen' AND instr(rules_text, 'Bônus de DANO +50, não BA') > 0;
