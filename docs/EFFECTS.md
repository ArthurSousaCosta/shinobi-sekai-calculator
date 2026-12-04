# Efeitos e condições — commit 008

## Escopo

Motor declarativo de modificadores **isolados**, não um resolvedor de ações.
A estrutura separa os parâmetros numéricos, requisitos e mecânicas ainda não
implementadas. Os dados são cadastrados manualmente, com base no catálogo do
commit 007 e nas fichas. Não interpreta `rules_text` e não executa `eval`, SQL
arbitrário a partir dos campos ou expressões Python vindas do banco. A fonte
continua identificada pelo registro de jutsu/item/trait; a confirmação oficial
ou provisória do jutsu permanece em `jutsus.rules_status`. A existência de uma
regra numérica não converte um cadastro de ficha em regra oficial verificada.

## Esquema v3

`database/migrations/003_effects.sql` adiciona duas tabelas, sem alterar as
anteriores. Faça backup e execute `init_database.py` para migrar v2 → v3;
bancos vazios recebem v1, v2 e v3 em uma transação. O inicializador também migra
v1 diretamente. Depois execute `load_mvp_data.py` para carregar `effects.sql`.
A carga insere IDs/condições ausentes; não sobrescreve edições em efeitos
existentes, exceto correções direcionadas conhecidas nas revisões 008 e 015. Na revisão
015, `kikousen_damage` mantém o ID histórico e passa a `attack_bonus` +50. Para balancear uma regra ou remover uma condição, use SQL explícito
versionado e aplique a alteração ao banco local. Não use INSERT OR REPLACE.

| Tabela | Campos principais |
| --- | --- |
| `effects` | `id`, `jutsu_id` / `item_id` / `trait_id` (uma única origem FK), `scope`, `component`, `operation`, `value`, `parameter`, `priority`, `note` |
| `conditions` | `effect_id`, `ordinal`, `fact_key`, `operator`, `expected_json` |

A PK de `conditions` é composta por efeito e ordem. A exclusão explícita de um
efeito exclui suas condições, mas a FK impede excluir uma origem ainda referenciada.
O SQLite valida estrutura e vínculos; `load_effects` valida também os operandos
racionais, os tipos dos valores esperados e requisitos que precisam de condições.
`expected_json` contém somente um número, string ou booleano validado; nunca código.
Exemplos: `3`, `true`, `"cut"`. `value` representa um número racional em texto,
como `5/2`, `0.5` ou `-15`; os cálculos usam `Fraction` exato. Nenhuma etapa
arredonda por conta própria; o motor invocará `round_half_up` nos pontos oficiais.

## Seleção e condições

Um `EffectContext` descreve a ação selecionada (`action`: par tipo/ID ou None),
fontes ativas explicitamente selecionadas (`active_sources`) e fatos calculados
pelo chamador. O contexto é de um participante e de uma operação por vez; para
aplicar o efeito de um atacante sobre a resistência do alvo, use o contexto da
ação atacante e o componente de resistência do objeto alvejado. O motor futuro
validará posse, estado de equipamento, duração, manutenção, acumulação,
compatibilidade e seleção de alvo. Não selecionar todos os jutsus aprendidos como
ativos. `scope=action` só vale se a fonte é a ação atual; `scope=active` exige
presença explícita na seleção de fontes ativas. Não confundir esses dois escopos.

As condições de uma regra são combinadas por E lógico. Operadores `eq`, `ne`,
`lt`, `le`, `gt`, `ge`. Fato ausente ou com tipo incompatível gera `EffectError`,
sem inferir valor zero ou False. Operações condicionais puladas aparecem no log.
Os parâmetros de contagem exigem inteiro não negativo. O motor não deduz fatos
a partir de texto. Condições OR podem exigir efeitos separados ou handler próprio;
não duplicar uma regra acumulável com condições que podem se sobrepor.

| Operação | Significado |
| --- | --- |
| add | valor atual + operando |
| multiply | valor atual × operando |
| set | substituição explícita |
| power | valor atual × operando elevado à contagem contextual |
| add_scaled | valor atual + operando × contagem contextual |
| multiply_by_fact | valor atual × contagem contextual |
| require | condição de legalidade parcial (componente validation) |
| pending | mecânica não implementada (componente manual) |

Os efeitos selecionados são ordenados por prioridade crescente e depois ID.
Escolher prioridades diferentes quando a ordem importa. Dois SET efetivamente
aplicados na mesma prioridade e componente são rejeitados. IDs duplicados na
entrada também são rejeitados. Essa é uma convenção técnica, não uma regra
global de acúmulo do fórum. Efeitos com condições falsas não são aplicados.
`unmet_requirements` é uma consulta separada: não usar uma multiplicação omitida
como autorização para agir. A validação parcial não comprova legalidade global.

## Componentes

| Componente | Aplicação futura |
| --- | --- |
| attribute | parcela de atributo usada na FA, não altera atributo permanente |
| weapon_base_ba | BA base de arma após multiplicador específico |
| attack_bonus | bônus adicional de ataque, separado do BA base |
| hit_bonus | bônus exclusivo de acerto (não de dano) |
| total_fa | modificador sobre FA total, não BA |
| damage_bonus | bônus de dano, aplicado somente quando pertinente |
| dodge_bonus | bônus de esquiva, não bloqueio |
| genjutsu_distance_penalty | magnitude positiva da penalidade por grid |
| simultaneity_po | janela de simultaneidade |
| execution_po / travel_po | tempo de execução / viagem, não custo de PA |
| cp_cost / sp_cost / pa_cost | modificadores sobre custos base da ação |
| pa_per_damage_source | custo unitário de intangibilidade por fonte, separado da ativação |
| effective_resistance | resistência efetiva do alvo/objeto, sem alterar catálogo |

A ordem **entre componentes** será determinada pelo resolvedor oficial (não pela
prioridade de efeitos de componentes distintos). A staff confirmou que Tensaigiri multiplica somente o BA original da arma.
Seiryuken soma +9 separadamente, sem alterar o requisito de BA original <= 20.
Exemplo: AGI 100 + 20 × 2 + 9 = 149, antes de outros modificadores.
Não extrapolar essa confirmação para outras combinações ainda não verificadas. Não somar cegamente `hit_bonus` ao dano. O motor
precisará validar limites, arredondamento, custos, uso da arma, interações e
recebedor do efeito. Resultados numéricos podem ser negativos quando representam
redutores; não os tratar como dano/recursos válidos sem resolução apropriada.

## Fatos usados nos registros do MVP

| Fato | Significado |
| --- | --- |
| mode | modalidade escolhida: vortex/touch/intangible, dodge/seal, summon/seal, conforme técnica |
| weapon_damage_type, weapon_base_ba | tipo do modo da arma e BA base antes de multiplicadores |
| melee, moved_grids | contato corpo a corpo e distância percorrida pertinente ao Tsubasa |
| uses_imbued_weapon | ação usa a arma efetivamente imbuída por Seiryuken |
| target_nonorganic, target_in_ionic_area | objeto alvejado pelo Kikousen não orgânico e dentro da área instável |
| caster_in_ionic_area | usuário está numa área já ionicamente instável |
| prior_consecutive_shots | disparos consecutivos anteriores (0 no primeiro) |
| prior_mission_uses | utilizações anteriores de Shiranui na mesma missão (0 na primeira) |
| affected_sector_count, extra_sector_count | quantidade de membros e quantidade além do primeiro, por alvo |
| target_count | quantidade de indivíduos afetados por Oto Shuusei |
| turn_start, hidden_turn | início de turno e turno oculto |
| physical_contact | contato exigido para Chakra Loan |

O chamador deve derivar e validar os fatos, inclusive as modalidades aceitas e
as condições de distância. Kanashibari: no MVP, um alvo, 1–4 membros; se ambas
as contagens forem informadas, devem ser consistentes (extras = total − 1).
A staff confirmou o limiar de Tsubasa >= 3 grids para ataques corpo a corpo;
o bônus é fixo +7, não representa movimento validado pelo motor. A contagem de disparos reinicia quando deixam de
ser consecutivos; o motor de turnos fornecerá essa informação. Não deduzir de
`variable_cost` a fórmula da técnica. Shiranui multiplica cada custo base de PC e PS por 2 elevado a
`prior_mission_uses`: 65, 130, 260, 520, 1040... O PA não aumenta. O contexto
deve fornecer a contagem de utilizações anteriores na missão, não a de
disparos consecutivos ou turnos. A contagem e seu reinício em nova missão
ainda não são gerenciados pelo motor; uso fora da missão não foi validado.

## Exemplos executáveis

```python
from contextlib import closing
from shinobi_sekai.domain.effect import EffectContext, evaluate_component, unmet_requirements
from shinobi_sekai.infrastructure.sqlite_database import connect_database
from shinobi_sekai.infrastructure.sqlite_repository import load_effects

with closing(connect_database('database/shinobi_sekai.db')) as db:
    effects = load_effects(db)

context = EffectContext(
    action=('jutsu', 'tensaigiri'),
    active_sources=frozenset(),
    facts={'weapon_damage_type': 'cut', 'weapon_base_ba': 20},
)
assert not unmet_requirements(effects, context)  # somente requisitos cadastrados
result = evaluate_component(20, 'weapon_base_ba', effects, context)
assert result.value == 40
assert result.trace[0].before == 20
assert result.trace[0].after == 40
assert result.pending  # hemorragia, cronologia etc.: combate não resolvido
```

`EffectResult` inclui valor exato, log antes/depois com origem de cada efeito,
pendências das fontes selecionadas e `unmodeled_sources` (fontes sem regra no
escopo selecionado). O catálogo contém pelo menos uma pendência por técnica,
inclusive as que ainda não têm modificadores numéricos. A ausência de pendências
num resultado não significa que todos os demais módulos do combate estejam
implementados. A origem item/trait já é suportada; um exemplo oficial é o PO
antecipado do Arco quando o disparo é a própria ação. Outros itens e traços ainda
precisam de regras explícitas. Não há executor de handlers especiais nesta etapa.

## Próximos módulos

- 009: status/debuffs, duração, condições de remoção e efeitos setoriais.
- Gerenciamento de ações/turnos: PA, PO, ativação, manutenção de PC/PS, custos
  variáveis, efeitos de concentração e cancelamento de técnicas.
- FA/FD e dano: composição oficial dos componentes, validação, arredondamento,
  elementos, acerto, crítico, DI e integração com setores/armaduras.
- Handlers explícitos em Python: Kamui, Kagami, Kiragi, Hiraishin, Hirazuki,
  setores extras de Tsubasa, Raikou Kenka e demais exceções do catálogo.

## Administração

```bash
python scripts/init_database.py
python scripts/load_mvp_data.py
python scripts/show_effects.py --jutsu tensaigiri
python scripts/show_effects.py --jutsu kikousen
python -m pytest -q
python -m ruff check .
```
