# Geração de FA — commit 010

## Escopo

`domain/attack.py` fornece `AttackRequest` e `generate_attack_force`, que
combinam os snapshots de ficha, equipamento, habilidades e condições com os
efeitos declarativos carregados do SQLite. Nenhuma gravação, consumo de
recursos, ativação automática, aplicação de status ou alteração de snapshot
ocorre. Não há migração: o esquema permanece v4.

Fontes: [Combate](https://www.shinobisekai.com.br/viewtopic.php?t=14),
[Status](https://www.shinobisekai.com.br/viewtopic.php?t=13), fichas e efeitos
manualmente transcritos, incluindo as confirmações da staff do commit 008.
A geração precede interação elemental, precisão setorial, confronto e dano.
Não interpreta descrições como código e não certifica a legalidade da ação.

## Entradas

- `kind`: `simple`, `weapon` ou `jutsu`; técnica deve estar aprendida.
- Ataques de arma e Bukijutsu requerem `inventory_id` e `weapon_mode_id` de
  uma arma possuída e intacta. A seleção explícita permite armas ainda não
  equipadas no snapshot inicial (empunhadura e selamento são pendências).
- `active_jutsu_ids`: conjunto de técnicas efetivamente ativas, aprendidas.
  Não ativar efeitos apenas por constarem na ficha. `imbued_inventory_id`
  identifica a instância da arma com Seiryuken; não transfere a imbuição.
- `distance_grids`: obrigatório para Genjutsu. `melee` e `moved_grids`:
  contexto para Tsubasa Keshin; distância de movimento não é alcance do alvo.
- `attribute_used`: redução voluntária do atributo usado, limitada ao valor
  da ficha, para ataques não Genjutsu. `main_attribute` é explícito quando
  a técnica exige atributo principal; não presumir qual é em uma ficha.
- `used_sectors`: membros efetivamente utilizados. O resolvedor deverá
  fornecê-los para validar debuffs. `blindness`: avaliação explícita do
  narrador (`suppress_base` ou `unaffected`) quando Cegueira está ativa.
  Antes de usar o primeiro modo, o chamador deve decidir se a ação é possível
  pelo alcance/PO/sentidos. Não resolve Genjutsu sob Cegueira automaticamente.
- `facts`: fatos circunstanciais específicos; Kamui exige `mode` (`vortex`
  ou `touch`), Kanashibari exige `affected_sector_count`, Kikousen exige
  `caster_in_ionic_area`, Gensei exige `turn_start` e `hidden_turn`. BA base,
  tipo de dano da arma, contato corpo a corpo e imbuição são fatos derivados;
  não podem ser sobrescritos por `facts`.

Requisitos declarativos não satisfeitos geram erro. Paralisia, membro
informado como inutilizável, arma destruída e técnica não aprendida também
são rejeitados. Isso não substitui a validação integral de ação.

## Cálculo e resultado

1. Golpe simples: FOR; arma: atributo de seu modo; Ninjutsu/Bukijutsu:
   atributo indicado pela técnica (ou arma/principal quando aplicável).
   Genjutsu: ENE + AUR/3, em vez de AUR isolada.
2. Aplicar os fatores de atributo do módulo de status e efeitos do componente
   `attribute`. Derrubado aplica seu fator para arma/jutsu/equipamento; não
   para golpe simples conforme o texto da regra. Exausto e Derrubado são
   multiplicativos. Para Genjutsu, aplicar provisoriamente os fatores à
   soma ENE + AUR/3; confirmar essa interação específica antes de finalizar.
3. Aplicar modificadores sobre `weapon_base_ba`, `attack_bonus`, `hit_bonus`
   separadamente. Tensaigiri multiplica apenas BA original; Seiryuken soma
   +9 posteriormente. Tsubasa Keshin adiciona +7 em corpo a corpo após pelo
   menos 3 grids. Cegueira com supressão retira esses bônus base, sem remover
   o atributo; efeitos de dano posteriores continuam pendentes de avaliação.
4. Em Genjutsu, subtrair 5 por grid (3 com Sharingan ativo). Aplicar os efeitos
   de `total_fa`, incluindo -15 por setor extra no Kanashibari.
5. Manter aritmética racional e arredondar o resultado gerado com `round_half_up`.
   O piso 0 para FA negativa e o ponto exato de arredondamento intermediário
   de fórmulas compostas são decisões provisórias. Não confundir o resultado
   com FA após precisão. `fa_exact` preserva a fração antes do arredondamento.

`AttackResult` contém `force_kind` (damage/hit_only/genjutsu), `fa`,
`fa_exact`, `damage_force` (None para acerto sem dano convencional),
`damage_bonus` (a ser aplicado na etapa de dano, não na FA), `element_id`
(natureza declarada da técnica, não a natureza efetiva de arma imbuída),
`area_tag` (tag original, não regra de distribuição), `steps` e `pending`.
`steps` registra base, modificadores e arredondamento, inclusive condições
não atendidas. `pending` deve ser mostrado ao usuário. FA 0 não confirma
que a ação é inválida ou válida. `damage_force` não é dano final.

## Cobertura

- Modos comuns cadastrados (incluindo Kunai, Arco, Naginata e Kiragi) e
  golpe simples. A FA do golpe principal da Kiragi não calcula o eco de luz.
- Tensaigiri, Hirazuki, Shiranui, Kasha, Housenka, Kikousen, Zukkoku,
  Goukakyuu, Kamaitachi, Kamui ofensivo (acerto) e Seiryudan (acerto).
- Kagami, Koku Angyou, Gensei e Kanashibari (FA de Genjutsu, sem dano de PV).
- Efeitos ativos numéricos existentes e fatores de atributo de status.
- Shuriken, granadas, selos explosivos, Kokohi, Oto Shuusei e habilidades
  não ofensivas: nenhuma fórmula genérica inventada. Seus modos especiais
  ainda não estão disponíveis neste gerador. Não resolver Hiraishin/Kamui
  intangível aqui; defesa ficará no commit 011 e efeitos especiais depois.
- A lista de IDs suportados é explícita no Python para este MVP; adicionar
  uma técnica ao banco não a habilita automaticamente. Futuramente separar
  perfis de fórmula de ataque no catálogo. Não foi criada tabela neste commit.

## Exemplos pelo terminal

Após carregar os dados do MVP:

```bash
python scripts/calculate_fa.py --id takeshi --weapon-mode naginata_cut
python scripts/calculate_fa.py --id takeshi --jutsu tensaigiri --weapon-mode naginata_cut --active seiryuken --imbue-selected
python scripts/calculate_fa.py --id sasame --jutsu kikousen --no-ionic-area
python scripts/calculate_fa.py --id sasame --jutsu koku_angyou --distance 2
```

Resultado nas fichas originais: 120, 149, 150 (inclui +50 BA, confirmado no commit 015) e
86 respectivamente. Com `--active tsubasa_keshin --melee --moved-grids 3`
acrescentado ao segundo comando, a FA numérica é 156; isso pressupõe contexto
válido, não valida a quantidade de PA/PO disponível para o deslocamento.
Para ver Exausto e Derrubado, acrescente `--status exhausted --status knocked_down`
ao primeiro comando (FA 58). Para Kagami a 2 grids com Sharingan ativo:

```bash
python scripts/calculate_fa.py --id takeshi --jutsu kagami --distance 2 --active sharingan
```

Retorna FA 75. Nenhum dos comandos altera recursos ou o banco.

## Próximas etapas

FD de esquiva, bloqueio, inconsciente e Genjutsu, interações elementais,
precisão, ataques simultâneos, acerto, crítico, DI, dano real, status da fonte,
PAs, custos, PO, mãos, sensoriamento, restrições e cronologia de técnicas.
O limiar de aplicação de status do tópico 106 continua aguardando a fase
exata do dano. Os exemplos deste commit são cálculos isolados, não lutas.
