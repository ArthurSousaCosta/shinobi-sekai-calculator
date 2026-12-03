# Banco de dados — proposta revisada v0.2 (commit 002)

**Estado:** proposta de modelagem; ainda sem DDL ou dados inseridos. Escopo: MVP 1, Takeshi e Sasame.

## Decisões

- SQLite com `sqlite3`; habilitar `PRAGMA foreign_keys = ON` por conexão. SQL de criação e dados aprovados versionados; `.db` gerado localmente e ignorado pelo Git.
- Cadastro exclusivamente manual. Preferir `INSERT`/`UPDATE` em SQL versionado; DBeaver é uma ferramenta de consulta e edição. Alterações feitas pela interface devem ser reproduzidas no SQL versionado antes da publicação.
- O catálogo define regras e propriedades; a ficha vincula personagens a registros e mantém sua configuração inicial; o estado da simulação é temporário em Python. Nenhum cálculo altera automaticamente a ficha persistida.
- IDs textuais estáveis (`snake_case`), independentes do nome exibido. IDs de instâncias de inventário são inteiros. Colunas técnicas em inglês, nomes e descrições em português. Usar `INTEGER` para inteiros e booleanos 0/1, `REAL` para fatores fracionários, `TEXT` para identificadores e descrições. Validar domínios, referências e limites com `CHECK`, `NOT NULL`, `UNIQUE`, FK e validação Python conforme necessário.
- `NULL` representa ausência ou não aplicabilidade apenas quando documentado; dados obrigatórios ainda desconhecidos não viram zero. Não limitar FOR/AUR/AGI artificialmente a 100.
- O catálogo oficial é a fonte das propriedades de cada item, prevalecendo sobre descrições desatualizadas nas fichas. As fontes originais continuam sendo as regras oficiais do fórum e os esclarecimentos do responsável da staff registrados nesta revisão. Não guardar HTML autenticado nem publicar fichas privadas sem autorização.

## Primeira implementação (commit 003)

O núcleo inicial abaixo permite carregar personagens, uma arma com mais de um modo de ataque e o contexto de setor do primeiro cenário. Os perfis de armadura, o mapa de slots e as categorias defensivas completam a modelagem de equipamentos defensivos para o MVP. Não pretendem suportar ainda todos os jutsus ou todas as defesas.

### `characters`

| Coluna | Tipo | Restrição / significado |
| --- | --- | --- |
| `id` | TEXT | PK; identificador estável |
| `name` | TEXT | Obrigatório; nome exibido |
| `level` | INTEGER | 1–60 |
| `energy` | INTEGER | ENE, >= 0 |
| `strength` | INTEGER | FOR, >= 0 |
| `aura` | INTEGER | AUR, >= 0 |
| `agility` | INTEGER | AGI, >= 0 |
| `reflexes` | INTEGER | REF, >= 0; atributo independente |
| `max_hp` | INTEGER | PV máximos cadastrados, > 0 |
| `max_cp` | INTEGER | PC máximos, >= 0 |
| `max_sp` | INTEGER | PS máximos, >= 0 |
| `source_url` | TEXT | Referência da ficha, opcional |

PV, PC e PS são os valores finais da ficha, não os subpontos de Energia. O MVP não implementará distribuição de atributos, XP ou pontos de aprendizado. Valores atuais, PA e PO são fornecidos pelo cenário ou calculados pelas regras aplicáveis.

### `items`

| Coluna | Tipo | Restrição / significado |
| --- | --- | --- |
| `id` | TEXT | PK |
| `name` | TEXT | Obrigatório |
| `category` | TEXT | `weapon`, `armor`, `equipment`; escudos são equipamentos de defesa ativa, não peças de armadura |
| `base_resistance` | INTEGER | Limiar original do catálogo, >= 0 quando aplicável; NULL caso contrário |
| `description` | TEXT | Descrição da regra, quando necessária |
| `source_url` | TEXT | Referência de origem |

Não haverá BA ou BD genérico obrigatório para todos os itens. Valores dependentes do tipo de ataque ou defesa pertencem ao perfil correspondente. Itens com peculiaridades sem suporte não devem ser utilizados como se fossem itens comuns.

### `weapon_modes`

| Coluna | Tipo | Restrição / significado |
| --- | --- | --- |
| `id` | TEXT | PK; modo identificável |
| `item_id` | TEXT | FK -> items.id; item deve ser weapon |
| `name` | TEXT | Nome do modo, ex.: corte/perfuração |
| `base_attribute` | TEXT | `strength`, `aura`, `agility` para modos simples; extensível |
| `attack_bonus` | INTEGER | BA do modo |
| `damage_type` | TEXT | Tipo de dano, vocabulário a confirmar |
| `description` | TEXT | Observações e restrições |

Uma arma pode ter vários modos. Não assumir que todos os modos compartilham atributo, BA, alcance ou fórmula. Alcance, custos, modos de defesa e fórmulas especiais serão adicionados após validação das regras. Para o primeiro cenário, a legalidade da ação será uma precondição declarada, não um resultado validado.

### `character_items`

| Coluna | Tipo | Restrição / significado |
| --- | --- | --- |
| `id` | INTEGER | PK; instância individual |
| `character_id` | TEXT | FK -> characters.id |
| `item_id` | TEXT | FK -> items.id |
| `quantity` | INTEGER | > 0; itens com resistência individual devem ser instâncias separadas |
| `is_destroyed` | INTEGER | 0/1; estado inicial de destruição do item, quando aplicável; 0 = não destruído |
| `is_equipped` | INTEGER | 0/1; configuração inicial da ficha |

Não duplicar BA, BD nem resistência original no inventário. Armaduras devem ser instâncias individuais (`quantity = 1`), inclusive os conjuntos de braços e pernas. Itens agrupados só podem compartilhar uma linha se seu estado for idêntico e a separação em instâncias não for necessária. Uma peça destruída na ficha inicia a simulação destruída. Durante a simulação, o estado é mantido em memória. A resistência das armaduras é um limiar, não um recurso consumível; a regra de quebra das armas será conferida separadamente antes de generalizar esse comportamento para todas as categorias.

### `sectors`

| Coluna | Tipo | Restrição / significado |
| --- | --- | --- |
| `id` | TEXT | PK (head, torso, left_arm, right_arm, left_leg, right_leg) |
| `name` | TEXT | Nome exibido |
| `hp_ratio` | REAL | Fração do PV máximo do personagem |
| `fa_multiplier` | REAL | Multiplicador padrão de precisão |
| `damage_multiplier` | REAL | Multiplicador padrão de dano |

Os fatores são parâmetros do sistema. A ordem de aplicação, exceções, arredondamento, dano acumulado e seleção de setores são responsabilidades do motor e exigem validação contra o fluxograma e as regras oficiais. As linhas serão inseridas manualmente depois dessa conferência.

### `armor_profiles`

| Coluna | Tipo | Restrição / significado |
| --- | --- | --- |
| `item_id` | TEXT | PK e FK -> items.id; categoria armor |
| `defense_bonus` | INTEGER | BD global da peça, >= 0 |
| `equipment_slot` | TEXT | `head`, `torso`, `arms`, `legs` |
| `armor_class` | TEXT | `light`, `medium`, `heavy`; classificação individual do catálogo, não determina o ônus de esquiva |
| `description` | TEXT | Restrições e efeitos |

### `armor_slot_sectors`

| Coluna | Tipo | Restrição / significado |
| --- | --- | --- |
| `equipment_slot` | TEXT | Slot permitido, conforme `armor_profiles` |
| `sector_id` | TEXT | PK e FK -> sectors.id; um setor pertence a um único slot |

Mapeamento fixo inicial (evita repetir os mesmos setores para cada item):

| Slot | Setores |
| --- | --- |
| `head` | `head` |
| `torso` | `torso` |
| `arms` | `left_arm`, `right_arm` |
| `legs` | `left_leg`, `right_leg` |

O catálogo lista braços e pernas como conjuntos. A staff confirmou que a destruição da proteção de qualquer braço destrói o conjunto inteiro. A mesma regra para pernas é adotada como hipótese simétrica de modelagem, a confirmar antes de validar o motor. Não existem duas instâncias independentes para os dois lados de um conjunto. O mapeamento identifica a peça sujeita à destruição, não restringe o BD ao setor atingido.

### `armor_categories`

| Coluna | Tipo | Restrição / significado |
| --- | --- | --- |
| `id` | TEXT | PK; `light`, `medium`, `heavy` |
| `min_bd` | INTEGER | Limite inferior inclusivo, >= 0 |
| `max_bd` | INTEGER | Limite superior inclusivo; NULL para faixa sem teto |
| `dodge_fd_multiplier` | REAL | Fator sobre FD de esquiva |
| `dodge_pa_cost` | INTEGER | Custo base da esquiva comum |

| id | min_bd | max_bd | dodge_fd_multiplier | dodge_pa_cost |
| --- | ---: | ---: | ---: | ---: |
| light | 0 | 9 | 1.0 | 1 |
| medium | 10 | 18 | 0.8 | 1 |
| heavy | 19 | NULL | 0.8 | 2 |

As faixas devem ser contínuas e não sobrepostas. A categoria total é derivada do BD das peças equipadas e intactas, sem incluir escudos, jutsus ou outros bônus. Não armazenar a categoria total na ficha.

## Regras das armaduras confirmadas pela staff

- O BD de cada peça equipada e intacta é global, independentemente do setor alvejado. A aplicabilidade do BD em cada modalidade e fase da defesa segue as regras oficiais; não contar o mesmo bônus duas vezes.
- Não equipar simultaneamente duas armaduras no mesmo slot. Validar no repositório e no domínio; na implementação do DDL, usar restrição/trigger se necessário para garantir integridade entre tabelas. Uma peça destruída não libera automaticamente o slot para outra peça sem uma troca de equipamento.
- Cada peça tem resistência máxima definida no catálogo. Dano recebido em um ataque não diminui esse valor para o próximo ataque. Não persistir `current_resistance` para armaduras nem uma barra de durabilidade.
- A peça é destruída somente quando o dano individual destinado ao setor supera a resistência efetiva da peça (`damage > resistance`). Empate não destrói. Exemplo: resistência 40, dano 40 mantém intacta; dano 41 destrói. Efeitos especiais podem modificar a resistência efetiva sem alterar o catálogo.
- Ataques em área distribuem o dano igualmente entre os setores atingidos. Cada parcela é avaliada separadamente contra a armadura correspondente. Se ambos os braços são atingidos, não somar as parcelas para destruir o conjunto; qualquer parcela que supere a resistência destrói a peça uma única vez. Aplicar o mesmo modelo às pernas, sujeito à confirmação acima.
- Uma peça destruída deixa de conceder BD imediatamente, e a categoria defensiva é recalculada para as próximas defesas. Não presumir recálculo retroativo da FA/FD já resolvida.
- Escudos são defesa ativa e têm regras distintas. O catálogo registra Broquel, Escudo Pequeno e Égide; estes não entram na classificação global das armaduras.

O valor exato de dano usado na comparação (fase em relação a modificadores setoriais, defesa inconsciente etc.), o arredondamento em ataques de área e a quebra de armas/escudos devem ser validados contra as regras de combate antes da implementação definitiva. Não assumir que dano à peça é absorvido, descontado do dano ao personagem ou cumulativo. Essas pendências não bloqueiam o esquema inicial.

## Próximos módulos (proposta, não DDL definitivo)

| Tabela | Responsabilidade / relacionamento |
| --- | --- |
| `jutsus` | Catálogo de técnicas: ID, nome, rank, tipo, natureza, descrição, fonte e custos fixos quando aplicáveis. Custos variáveis ficam vinculados à mecânica. |
| `character_jutsus` | PK composta (`character_id`, `jutsu_id`), ambas FKs. Técnicas compartilhadas são cadastradas uma vez. |
| `traits` | Clãs, perícias, habilidades e passivas pertinentes ao combate; classificação explícita. |
| `character_traits` | Relacionamento N:N entre personagens e características. |
| `elements` / `character_elements` | Catálogo e afinidades ordenadas por personagem. |
| `elemental_interactions` | Relação direcional entre naturezas e parâmetros do confronto; sem supor simetria. |
| `shield_profiles` | Futuro perfil dos escudos: BD ativo, custo de PA, possibilidade de bloquear ataques em área e restrições. Não incluído no BD de armaduras. |
| `statuses` | Definições de status, restrições e duração padrão quando houver. |
| `sector_debuffs` | Setor, limiar, efeito e duração; validar progressão, acúmulo e critérios de aplicação. |
| `effects` / `conditions` | Modificadores declarativos, condições e exceções; modelagem após inventário das técnicas. |

## DER conceitual

```mermaid
erDiagram
    characters ||--o{ character_items : possui
    items ||--o{ character_items : instancia
    items ||--o{ weapon_modes : oferece
    items ||--o| armor_profiles : possui
    sectors ||--o| armor_slot_sectors : pertence
    %% armor_profiles.equipment_slot compartilha o dominio dos slots de armor_slot_sectors.
    %% armor_categories classifica o BD total em tempo de execucao; nao e FK de characters.
    characters ||--o{ character_jutsus : aprende
    jutsus ||--o{ character_jutsus : catalogo
    characters ||--o{ character_traits : possui
    traits ||--o{ character_traits : catalogo
    sectors ||--o{ sector_debuffs : possui
```

## Efeitos: contrato conceitual, não esquema definitivo

Uma técnica pode conter múltiplos efeitos, que não se resumem a BA/BD. Um efeito precisa identificar origem, fase de execução, alvo (usuário/adversário), componente afetado, operação, valor, condição, duração e regra de acúmulo quando pertinentes. Distinguir modificadores de atributo, FA, FD, dano, custos e resistência. Condições podem depender do contexto, ação, status, distância e recursos.

Efeitos simples serão dados interpretados por operações autorizadas; casos especiais terão handlers Python explicitamente registrados. Não executar Python arbitrário ou `eval` em valores do banco. Não usar uma referência polimórfica sem integridade (por exemplo, `source_type` + `source_id` sem FK): decidir a modelagem de origem comum ou tabelas de vínculo com FKs ao implementar efeitos.

Tensaigiri, Hirazuki, Sharingan e técnicas de Sasame serão casos de validação da futura modelagem. Ainda não estamos fixando valores, fórmulas ou comportamento desses jutsus.

## Estado em memória

- `CharacterState`: ficha carregada, PV/PC/PS atuais, PV dos setores, estados e itens equipados, indicador de destruição de cada armadura, PA/PO conforme cenário. A resistência efetiva de armaduras é derivada do catálogo e dos efeitos ativos; não é uma reserva de pontos.
- `CombatContext`: atacante e defensor, ações escolhidas, modo de arma, setor, distância, condições de percepção e modificadores manuais permitidos.
- `CombatResult`: FA, FD, resultado, dano, recursos, consequências e memória dos cálculos. Se uma regra necessária não estiver implementada, sinalizar resultado não resolvido ou parcial.

## Critérios de aceitação do commit 003

1. Criar o banco a partir de SQL, sem dependências externas.
2. Habilitar FKs em todas as conexões da aplicação e confirmar integridade.
3. Impedir referência a personagem/item inexistente, atributos negativos e quantidades inválidas.
4. Carregar um personagem com uma arma e dois modos de ataque distintos por consulta relacional.
5. Reconstruir a base em testes com SQLite em memória ou arquivo temporário; não depender de registros privados.
6. Testar que instâncias de um mesmo item usam a resistência original única do catálogo, mas podem ter estados iniciais de destruição diferentes.
7. Validar slots e suas referências aos seis setores; impedir duas armaduras equipadas no mesmo slot, inclusive conjuntos de braços.
8. Validar as três faixas de categoria defensiva e seus limites.

## Cenários de aceitação futuros — motor de armaduras

Os cenários abaixo isolam a regra de armadura e pressupõem dano já apurado na fase apropriada; não são a implementação do commit 003.

| Cenário | Resultado esperado |
| --- | --- |
| Elmo intacto, resistência 40, dano à cabeça 15 | Intacto; resistência continua 40 |
| Dois ataques separados de 30 à cabeça | Elmo intacto após ambos |
| Dano à cabeça igual a 40 | Elmo intacto |
| Dano à cabeça igual a 41 | Elmo destruído; perda de 5 BD |
| Dano 41 ao braço direito ou esquerdo | Conjunto de Manoplas destruído; perde 5 BD uma única vez |
| Ataque em área a seis setores, 240 de dano dividido igualmente | 40 por setor; peças de resistência 40 intactas |
| Ataque em área a seis setores, 246 de dano dividido igualmente | 41 por setor; peças de resistência 40 destruídas, sem descontar BD duas vezes por conjunto |
| Ataque em área a ambos os braços, 60 de dano (30 cada) | Conjunto de resistência 40 intacto; não somar as parcelas |
| Conjunto de placas completo intacto | 25 BD; pesada |
| Conjunto completo após destruir o peitoral | 15 BD; média |
| Limites 9 / 10 / 18 / 19 BD | Leve / média / média / pesada |
| Alterar setor alvejado, sem destruir peças | BD global não muda |
| Duas peças no mesmo slot equipadas | Configuração inválida |
| Armadura inicialmente destruída | Nenhuma contribuição ao BD |


O primeiro cálculo de combate será um commit posterior. As regras oficiais, seus arredondamentos e as peculiaridades das fichas devem ser conferidos antes de validar resultados numéricos.

## Referências

- Equipamentos Defensivos: https://www.shinobisekai.com.br/viewtopic.php?t=57
- Esclarecimentos da staff (conversa do projeto): resistência não cumulativa para armaduras, limiar estrito de destruição, BD global, ataque em área e conjunto único dos braços.
- Combate: https://www.shinobisekai.com.br/viewtopic.php?t=14
- Status: https://www.shinobisekai.com.br/viewtopic.php?t=13
- Perícias: https://www.shinobisekai.com.br/viewtopic.php?t=12
- Natureza de Chakra: https://www.shinobisekai.com.br/viewtopic.php?t=10
- Evolução de Personagens: https://www.shinobisekai.com.br/viewtopic.php?t=882
- Fichas e imagens fornecidas pelo responsável do projeto (não incluídas neste repositório).

## Revisão de regras — commit 006

A staff confirmou o limite de dano excedente pelos PVs setoriais restantes,
os fatores de todos os setores em ataques em área, a comparação da resistência
após DI e o arredondamento com 0,5 para cima. Veja [Setores](SECTORS.md) para
o contrato atualizado e os pontos de integração. O esquema v1 permanece igual;
as observações de pendência anteriores sobre essas quatro regras são históricas.

## Implementação v2 — commit 007

O esquema v1 permanece como base e a migração aditiva 002 cria os seis
relacionamentos de técnicas, características e naturezas. O dicionário atual
e as limitações das fontes estão em [JUTSUS.md](JUTSUS.md).


## Implementação v3 — commit 008

A migração aditiva `003_effects.sql` acrescenta `effects` e `conditions`.
Cada efeito possui uma origem FK exclusiva (jutsu, item ou trait), escopo de
ação ou fonte ativa, componente, operação, operando racional, parâmetro opcional,
prioridade e descrição. As condições possuem PK (effect_id, ordinal) e valores
esperados tipados. As regras não armazenam código executável. Consulte
[Efeitos](EFFECTS.md) para a semântica das operações e limites.


## Implementação do commit 009 — SQLite v4

A migração `004_statuses.sql` cria `statuses` (catálogo de condições/eventos,
parâmetros periódicos e recuperação) e `sector_debuffs` (FK de setor, limiar,
efeito, eventual FK de status, duração e recuperação). A carga manual registra
13 status e 36 pares setor/faixa. Condições ativas permanecem em memória.
Veja [Status e debuffs](STATUSES.md) para contratos, hipóteses e pendências.


## Revisão do commit 011 — SQLite v5

`block_profiles` associa um perfil de bloqueio a `items.id` (PK/FK), com
`defense_bonus` positivo, `pa_cost` não negativo (custo final de bloqueio),
`area_allowed` booleano e `source_url` opcional. Armaduras não admitem esse
perfil. Ausência de perfil impede bloqueio com o item; não inferir BD a partir
do BA em `weapon_modes`. Apenas um equipamento de bloqueio por ação. A carga
manual cadastra os três escudos oficiais e preserva edições existentes.
