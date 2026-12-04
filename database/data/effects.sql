-- Cadastro manual das regras das fichas (commit 007), não interpretação de texto.
-- component é uma parcela isolada; a ordem entre componentes é do futuro resolvedor.
INSERT INTO effects (id,jutsu_id,scope,component,operation,value,parameter,priority,note) VALUES
 ('sharingan_window','sharingan','active','simultaneity_po','set','2',NULL,100,'Janela de simultaneidade de 2 PO.'),
 ('sharingan_distance','sharingan','active','genjutsu_distance_penalty','set','3',NULL,100,'Penalidade por grid passa de 5 para 3.'),
 ('kamui_vortex','kamui','action','hit_bonus','add','15',NULL,100,'Vórtice: apenas acerto.'),
 ('kamui_touch','kamui','action','hit_bonus','add','40',NULL,100,'Toque: apenas acerto.'),
 ('kamui_intangible_pa','kamui','action','pa_per_damage_source','set','1',NULL,100,'Intangibilidade: 1 PA por fonte; não custo completo da ativação.'),
 ('shiranui_weapon','shiranui','action','weapon_base_ba','multiply','4',NULL,100,'Multiplica BA base da arma.'),
 ('shiranui_cp','shiranui','action','cp_cost','power','2','prior_mission_uses',100,'PC dobra a cada nova utilização na mesma missão; primeira custa 65.'),
 ('shiranui_sp','shiranui','action','sp_cost','power','2','prior_mission_uses',100,'PS dobra a cada nova utilização na mesma missão; primeira custa 65.'),
 ('tensaigiri_weapon','tensaigiri','action','weapon_base_ba','multiply','2',NULL,100,'Multiplica BA base da arma.'),
 ('tensaigiri_po','tensaigiri','action','execution_po','add','-1',NULL,100,'Finaliza 1 PO antes.'),
 ('hirazuki_weapon','hirazuki','action','weapon_base_ba','multiply','5/2',NULL,100,'Multiplica BA base da arma por 2,5.'),
 ('tsubasa_melee','tsubasa_keshin','active','attack_bonus','add','7',NULL,100,'Corpo a corpo após percorrer pelo menos 3 grids; bônus fixo +7.'),
 ('seiryuken_weapon','seiryuken','active','attack_bonus','add','9',NULL,100,'BA adicional na arma imbuída; não integra o BA original multiplicado pelo Tensaigiri.'),
 ('kasha_weapon','kasha','action','weapon_base_ba','multiply','3/2',NULL,100,'Multiplica BA base da arma por 1,5.'),
 ('kagami_ba','kagami','action','attack_bonus','add','15',NULL,100,'BA +15; resolução de genjutsu ainda pendente.'),
 ('seiryudan_attribute','seiryudan','action','attribute','multiply','1/2',NULL,100,'Metade do atributo principal para acerto.'),
 ('housenka_attribute','housenka','action','attribute','multiply','1/2',NULL,100,'Metade da AGI.'),
 ('housenka_ba','housenka','action','attack_bonus','add','4',NULL,100,'BA +4.'),
 ('housenka_cp','housenka','action','cp_cost','power','3','prior_consecutive_shots',100,'Cada novo disparo triplica o custo anterior.'),
 ('kikousen_damage','kikousen','action','attack_bonus','add','50',NULL,100,'BA +50 confirmado pela staff no commit 015.'),
 ('kikousen_resistance','kikousen','action','effective_resistance','multiply','1/2',NULL,100,'Resistência de não orgânico alvejado dentro da área instável.'),
 ('kikousen_travel','kikousen','action','travel_po','set','0',NULL,100,'Acerto imediatamente ao concluir execução.'),
 ('hiraishin_dodge','hiraishin','action','dodge_bonus','add','60',NULL,100,'Bônus de esquiva +60.'),
 ('hiraishin_seal_pa','hiraishin','action','pa_cost','set','2',NULL,100,'Criação de selo: 2 PA.'),
 ('hiraishin_seal_cp','hiraishin','action','cp_cost','set','30',NULL,100,'Criação de selo: 30 PC.'),
 ('koku_angyou_hit','koku_angyou','action','hit_bonus','add','15',NULL,100,'BA apenas para acerto.'),
 ('zukkoku_ba','zukkoku','action','attack_bonus','add','25',NULL,100,'BA +25.'),
 ('oto_shuusei_cp','oto_shuusei','action','cp_cost','multiply_by_fact',NULL,'target_count',100,'Custo por indivíduo.'),
 ('kanashibari_hit','kanashibari','action','hit_bonus','add','8',NULL,100,'BA apenas para acerto.'),
 ('kanashibari_extra_fa','kanashibari','action','total_fa','add_scaled','-15','extra_sector_count',100,'Cada setor extra reduz FA total em 15.'),
 ('kanashibari_cp','kanashibari','action','cp_cost','multiply_by_fact',NULL,'affected_sector_count',100,'Repete custo de chakra por setor.'),
 ('goukakyuu_ba','goukakyuu','action','attack_bonus','add','15',NULL,100,'BA +15.'),
 ('goukakyuu_po','goukakyuu','action','execution_po','add','-1',NULL,100,'Finaliza 1 PO antes.'),
 ('kamaitachi_attribute','kamaitachi','action','attribute','multiply','1/2',NULL,100,'Metade da AUR.'),
 ('kamaitachi_ba','kamaitachi','action','attack_bonus','add','5',NULL,100,'BA +5.'),
 ('kamaitachi_cp','kamaitachi','action','cp_cost','power','3','prior_consecutive_shots',100,'Cada novo disparo triplica custo anterior.'),
 ('raikou_seal_pa','raikou_kenka','action','pa_cost','set','3',NULL,100,'Selamento oficial: 3 PA.'),
 ('raikou_seal_cp','raikou_kenka','action','cp_cost','set','25',NULL,100,'Selamento oficial: 25 PC.')
ON CONFLICT(id) DO NOTHING;

-- Requisitos parciais: nunca confundir uma condição falsa com ação permitida.
INSERT INTO effects (id,jutsu_id,scope,component,operation,note) VALUES
 ('tensaigiri_require_weapon','tensaigiri','action','validation','require','Arma de corte e BA base até 20.'),
 ('hirazuki_require_weapon','hirazuki','action','validation','require','BA base da arma até 20.'),
 ('shiranui_require_weapon','shiranui','action','validation','require','BA base da arma até 20.'),
 ('kikousen_require_area','kikousen','action','validation','require','Não reutilizar dentro de área já instável.'),
 ('kanashibari_require_sectors','kanashibari','action','validation','require','Ao menos um e até quatro membros; validar setores efetivos no resolvedor.'),
 ('oto_shuusei_require_targets','oto_shuusei','action','validation','require','Ao menos um alvo.'),
 ('gensei_require_turn','gensei','action','validation','require','Início de turno oculto.'),
 ('chakra_loan_require_contact','chakra_loan','action','validation','require','Contato físico necessário.')
ON CONFLICT(id) DO NOTHING;

INSERT INTO conditions (effect_id,ordinal,fact_key,operator,expected_json) VALUES
 ('kamui_vortex',1,'mode','eq','"vortex"'),
 ('kamui_touch',1,'mode','eq','"touch"'),
 ('kamui_intangible_pa',1,'mode','eq','"intangible"'),
 ('tsubasa_melee',1,'melee','eq','true'),
 ('tsubasa_melee',2,'moved_grids','ge','3'),
 ('seiryuken_weapon',1,'uses_imbued_weapon','eq','true'),
 ('kikousen_resistance',1,'target_nonorganic','eq','true'),
 ('kikousen_resistance',2,'target_in_ionic_area','eq','true'),
 ('hiraishin_dodge',1,'mode','eq','"dodge"'),
 ('hiraishin_seal_pa',1,'mode','eq','"seal"'),
 ('hiraishin_seal_cp',1,'mode','eq','"seal"'),
 ('raikou_seal_pa',1,'mode','eq','"seal"'),
 ('raikou_seal_cp',1,'mode','eq','"seal"'),
 ('tensaigiri_require_weapon',1,'weapon_damage_type','eq','"cut"'),
 ('tensaigiri_require_weapon',2,'weapon_base_ba','le','20'),
 ('hirazuki_require_weapon',1,'weapon_base_ba','le','20'),
 ('shiranui_require_weapon',1,'weapon_base_ba','le','20'),
 ('kikousen_require_area',1,'caster_in_ionic_area','eq','false'),
 ('kanashibari_require_sectors',1,'affected_sector_count','ge','1'),
 ('kanashibari_require_sectors',2,'affected_sector_count','le','4'),
 ('oto_shuusei_require_targets',1,'target_count','ge','1'),
 ('gensei_require_turn',1,'turn_start','eq','true'),
 ('gensei_require_turn',2,'hidden_turn','eq','true'),
 ('chakra_loan_require_contact',1,'physical_contact','eq','true')
ON CONFLICT(effect_id,ordinal) DO NOTHING;

-- Cada técnica possui pendência explícita; não apresentar resultado como luta resolvida.
INSERT INTO effects (id,jutsu_id,scope,component,operation,note) VALUES
 ('sharingan_pending','sharingan','active','manual','pending','Ativação/manutenção, percepção e simultaneidade no motor.'),
 ('kamui_pending','kamui','action','manual','pending','Transporte dimensional, intangibilidade por fonte, exclusão de outras técnicas e modos.'),
 ('kamui_active_pending','kamui','active','manual','pending','Imunidade física e bloqueio de uso/manutenção durante intangibilidade.'),
 ('shiranui_pending','shiranui','action','manual','pending','Contabilizar usos anteriores na missão, validar recursos, avanço e Em Chamas.'),
 ('tensaigiri_pending','tensaigiri','action','manual','pending','Alcance, cronologia, legalidade de arma e Hemorragia.'),
 ('hirazuki_pending','hirazuki','action','manual','pending','Postura Imobilizado, interrupção e dano mínimo quando diferença até 10.'),
 ('tsubasa_pending','tsubasa_keshin','active','manual','pending','Voo, mudança de direção, setores extras, manutenção e resistência de asas.'),
 ('seiryuken_pending','seiryuken','active','manual','pending','Imbuição, elemento, manutenção e Em Chamas; BA adicional separado do multiplicador de Tensaigiri.'),
 ('kasha_pending','kasha','action','manual','pending','Área, herança de status da técnica imbuída e escolha do atributo da arma.'),
 ('kagami_pending','kagami','action','manual','pending','Cancelar concentração, custo adicional por criação anulada, visão.'),
 ('seiryudan_pending','seiryudan','action','manual','pending','FA apenas para acerto, atributo principal, área e Cegueira por 1 turno.'),
 ('housenka_pending','housenka','action','manual','pending','Sequência de disparos, viabilidade de custos e Em Chamas.'),
 ('kikousen_pending','kikousen','action','manual','pending','Criar zona iônica 3 grids/3 turnos, temporização e restrição de uso.'),
 ('hiraishin_pending','hiraishin','action','manual','pending','Teleportar a selo válido, limite de selos, contato e esquiva comum quando aplicável.'),
 ('koku_angyou_pending','koku_angyou','action','manual','pending','Acerto de genjutsu, visão, Cegueira por 3 turnos e concentração.'),
 ('shoushagan_pending','shoushagan','action','manual','pending','Cópia facial e término por dano de cabeça >=1.'),
 ('gensei_pending','gensei','action','manual','pending','Acerto, visão, turno oculto e decisão narrativa.'),
 ('zukkoku_pending','zukkoku','action','manual','pending','Expansão, arrastar 3 grids quando FA-FD >=20, área e Em Chamas.'),
 ('raikou_pending','raikou_kenka','action','manual','pending','Selamento, capacidade por setor/pergaminho e invocação de item.'),
 ('kokohi_pending','kokohi','action','manual','pending','Visão, posição, percepção na criação, toque e imunidades de visão.'),
 ('oto_shuusei_pending','oto_shuusei','action','manual','pending','Audição, aura do alvo >= aura do usuário +20 impede efeito, narrador.'),
 ('chakra_loan_pending','chakra_loan','active','manual','pending','Transferir metade da AUR por turno, limites de PC e manutenção de PA.'),
 ('kanashibari_pending','kanashibari','action','manual','pending','Tato, setores escolhidos, usuário imóvel, restrições e precedência.'),
 ('goukakyuu_pending','goukakyuu','action','manual','pending','Área, cronologia e Em Chamas.'),
 ('kamaitachi_pending','kamaitachi','action','manual','pending','Sequência de disparos, alcance e Hemorragia.'),
 ('kinobori_pending','kinobori','active','manual','pending','Superfície e manutenção.'),
 ('henge_pending','henge','active','manual','pending','Transformação, manutenção e término por dano >=5.')
ON CONFLICT(id) DO NOTHING;
-- Pendências de ativação das técnicas com efeito ativo (visíveis antes de ativar).
INSERT INTO effects (id,jutsu_id,scope,component,operation,note)
SELECT id || '_activation',jutsu_id,'action','manual','pending',note
FROM effects WHERE id IN (
 'sharingan_pending','kamui_active_pending','tsubasa_pending','seiryuken_pending',
 'chakra_loan_pending','kinobori_pending','henge_pending'
)
ON CONFLICT(id) DO NOTHING;

-- Exemplo de fonte item (ataque direto com arco, não uso automático em bukijutsu).
INSERT INTO effects (id,item_id,scope,component,operation,value,note) VALUES
 ('bow_po','bow','action','execution_po','add','-1','Disparo termina 1 PO antes.'),
 ('bow_pending','bow','action','manual','pending',NULL,'Munição, alcance, PA e Hemorragia.'),
 ('shuriken_pending','shuriken','action','manual','pending',NULL,'Acerto/dano separados, quantidade, custos fracionários, sem crítico.'),
 ('kiragi_pending','kiragi','active','manual','pending',NULL,'Ataque adicional de luz após 3 PO e custo extra de PC.')
ON CONFLICT(id) DO NOTHING;

-- Revisão confirmada pela staff. Atualiza apenas notas antigas conhecidas,
-- preservando outras edições manuais e sem gravar novamente notas já corrigidas.
UPDATE effects SET note = 'Corpo a corpo após percorrer pelo menos 3 grids; bônus fixo +7.'
WHERE id = 'tsubasa_melee' AND note = 'Corpo a corpo após percorrer 3 grids.';
UPDATE effects SET note = 'BA adicional na arma imbuída; não integra o BA original multiplicado pelo Tensaigiri.'
WHERE id = 'seiryuken_weapon' AND note = 'Bônus na arma imbuída.';
UPDATE effects SET note = 'Contabilizar usos anteriores na missão, validar recursos, avanço e Em Chamas.'
WHERE id = 'shiranui_pending' AND note = 'Dobrar custos por utilização na missão: confirmar indexação da primeira; avanço e Em Chamas.';
UPDATE effects SET note = 'Imbuição, elemento, manutenção e Em Chamas; BA adicional separado do multiplicador de Tensaigiri.'
WHERE id IN ('seiryuken_pending','seiryuken_pending_activation') AND note = 'Imbuição, elemento, manutenção, interação com multiplicador de BA e Em Chamas.';

-- Commit 015: manter o ID histórico para corrigir bancos já carregados
-- sem duplicar o efeito nem quebrar referências existentes.
UPDATE effects SET component = 'attack_bonus', value = '50',
    note = 'BA +50 confirmado pela staff no commit 015.'
WHERE id = 'kikousen_damage' AND jutsu_id = 'kikousen'
    AND component = 'damage_bonus' AND operation = 'add' AND scope = 'action';
UPDATE effects SET note = 'Criar zona iônica 3 grids/3 turnos, temporização e restrição de uso.'
WHERE id = 'kikousen_pending'
    AND note = 'Criar zona iônica 3 grids/3 turnos, dano após acerto, temporização e restrição de uso.';
