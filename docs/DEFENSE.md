# Geração de FD — commit 011

## Escopo e regras oficiais

Fontes: [Combate](https://www.shinobisekai.com.br/viewtopic.php?t=14),
[Status](https://www.shinobisekai.com.br/viewtopic.php?t=13),
[Equipamentos defensivos](https://www.shinobisekai.com.br/viewtopic.php?t=57),
catálogos e fichas fornecidos pela staff. Migração aditiva SQLite v5: `005_block_profiles.sql`.

- Esquiva: REF + BD de armaduras + bônus específicos; 1 PA normalmente,
  2 PA na categoria pesada ou por status aplicável. Deslocamentos maiores
  geram somente uma FD. Categorias média e pesada aplicam x0,8 à FD.
- Bloqueio: REF/2 + BD das armaduras + bônus do item e específicos. Bloqueio
  simples custa 0 PA. Armas: metade do custo de PA aplicável, registrado no perfil de bloqueio.
  Sem BD explícito, a arma não pode bloquear. BA nunca é BD.
  Escudos: 1 PA conforme catálogo; Broquel +3, Escudo Pequeno +20, Égide +35.
  Escudos Pequeno e Égide autorizam expressamente bloqueio de área.
- Defesa Inconsciente (DI): REF/3 + bônus aplicáveis ainda não contabilizados
  no confronto da mesma fonte de ataque. Não custa PA. Este commit calcula
  a DI, mas não a subtrai de dano; isso cabe à etapa 017.
- Defesa de Genjutsu: ENE + REF/3. Não usa armaduras, escudos, armas ou FD
  ativa física. A avaliação de sentidos e encerramento de ilusões fica para
  a resolução de Genjutsu. Não se deduz PV por esta comparação.

`generate_defense_force` recebe os snapshots de ficha, inventário, técnicas,
condições, catálogos e efeitos, além de `DefenseRequest`. Não grava no banco,
não consome recursos, não muda a posição e não executa ação. Retorna FD inteira,
valor exato, PA previsto (Fraction), categoria de armadura, fontes contabilizadas,
log de componentes e pendências. PA fracionário legítimo não é arredondado.

## Contexto e validação

- `kind`: `dodge`, `block`, `unconscious`, `genjutsu`.
- `plausible=True` obrigatório para defesa ativa. O narrador/resolvedor deve
  confirmar que a defesa é fisicamente plausível. Não inferir isso apenas
  do valor da FD. `area_attack=True` exige `area_avoidable=True` para esquiva
  (sair da área ou evitar o ataque no mesmo grid, conforme geometria).
  Se não houver cobertura suficiente, a FD ativa não é utilizável: rejeitar
  a ação e calcular DI sem `prior_active`. Bloqueios de área com armas ou sem
  escudo e com Broquel não estão validados nesta etapa.
- `inventory_id` seleciona um único equipamento intacto para bloqueio,
  com perfil de BD explícito. `weapon_mode_id` é opcional para armas; não
  altera BD nem custo do perfil.
  Modos arremessados e de disparo não são tratados como bloqueios empunhados.
  Para escudo, apenas `inventory_id`. Seleção explícita não comprova empunhadura.
- `active_jutsu_ids` indica técnicas efetivamente ativas e aprendidas, não
  todas as técnicas da ficha. Hiraishin é selecionado por `jutsu_id` na esquiva,
  exige `hiraishin_valid_seal=True` e `hiraishin_standard_dodge=True` para gerar
  a FD de esquiva comum com +60, usando o efeito existente. Teleporte que
  dispensa esquiva comum e intangibilidade de Kamui não têm FD arbitrária.
- `dodge_grids=0` representa esquiva no próprio grid; positivo representa
  deslocamento. A distância do Hiraishin não consome PA por grid.
- Cegueira em defesa ativa exige decisão explícita (`suppress_base` ou
  `unaffected`). A supressão preserva armaduras e, provisoriamente, escudos;
  elimina bônus de arma e jutsu. Não resolve sentidos nem PO automaticamente.
- Surpreendido e Paralisado impedem defesa ativa. Imobilizado e Derrubado
  impedem deslocamento entre grids; a defesa no próprio grid deve ser
  confirmada pelo contexto. Debuffs de membros são projetados conforme
  `used_sectors`. Exausto reduz contribuição dos atributos e eleva piso de
  PA da esquiva; Derrubado reduz atributo em defesa com item/jutsu e cobra
  acréscimo de PA nesses usos. O orçamento e saldo de PA não são validados.
- `resolved_active_bonuses`: interface opcional para parcelas específicas já
  validadas externamente, com fonte ativa e valor não negativo. Não inventa
  efeitos de uma técnica; não confundir com interpretação automática das
  descrições. Não aceita fontes não ativas, duplicadas ou já avaliadas no
  mesmo cálculo. Para esta versão o único bônus defensivo de jutsu numérico
  cadastrado no motor declarativo é Hiraishin (dodge_bonus). Outros componentes
  declarativos de defesa precisarão ser cadastrados em commit posterior.

## DI e proveniência

`counted_armor_ids` identifica cada instância de armadura intacta contabilizada.
`counted_specific_sources` identifica fontes específicas efetivamente somadas.
Ao gerar DI, passar `prior_active` somente se a FD ativa tiver sido usada no
confronto da mesma fonte de ataque. A DI exclui as peças e as parcelas
contextuais já contabilizadas, mas mantém REF/3. Uma esquiva reduzida por
armadura média/pesada ainda contabiliza as peças. Se a FD for desconsiderada,
não passar `prior_active`. O chamador é responsável por associar a defesa
à fonte correta (não há identificador de ataque/turno nesta interface).
A DI não reaproveita BD de armas ou escudos ativos por padrão. Genjutsu não
contabiliza as peças. A DI gerada não implica que houve dano ou que se aplica
às regras especiais de uma fonte (por exemplo, Shuriken).

## Hipóteses explícitas e pendências

- A staff confirmou: BA exclusivamente ofensivo; somente armas com BD explícito
  bloqueiam. Um único equipamento (arma ou escudo) por bloqueio. O catálogo
  `block_profiles` vincula BD, custo de bloqueio em PA e permissão de área ao item.
  A carga inicial registra somente os três escudos. Naginata, Kiragi, Kunai,
  Arco e Shuriken não têm perfil de bloqueio. Não se presume BD pelo BA.
  Para futuras armas defensivas, cadastrar o custo de bloqueio já calculado
  conforme a regra aplicável (metade do custo de PA da arma). Se houver vários
  custos defensivos válidos por modo, será necessário estender o perfil.
- Hiraishin: os 2 PA da técnica já incluem a esquiva comum; não somar custos.
  Acréscimos de status permanecem separados. Custo de PC e viabilidade do selo
  não são consumidos. A staff confirmou 6 PA para três grids em armadura pesada.
- Para esquiva em vários grids, custo por grid multiplicado pelo piso de PA;
  os pisos de categoria/status não se somam. A regra de Cegueira com escudos
  em longo alcance, restrições de teleporte e fatores de atributo em Genjutsu
  (aplicados provisoriamente à soma) precisam de confirmação.
- Arredondar FD ao final pelo half-up oficial, com piso 0; manter frações
  durante o cálculo. A soma da DI com outros redutores não é efetuada aqui.
- Sem colisão de ataques, geometria automática, bloqueio simultâneo com arma
  e escudo, quebra de armas/escudos, gasto/validação de recursos, manutenção,
  sentidos, resolução de Kamui, setores extras de Tsubasa Keshin ou ordem de PO.
  Um cálculo numérico não comprova uma ação executável. Consultar `pending`.

## Terminal

```bash
python scripts/calculate_fd.py --id takeshi --kind dodge --plausible --show-di-after
python scripts/calculate_fd.py --id takeshi --kind block --plausible
python scripts/calculate_fd.py --id takeshi --kind unconscious --status surprised
python scripts/calculate_fd.py --id sasame --kind genjutsu
python scripts/calculate_fd.py --id sasame --kind dodge --jutsu hiraishin --plausible --valid-seal --standard-dodge
```

`--show-di-after` presume que a FD ativa foi contabilizada, não testa se o
ataque causou dano. O resultado não atualiza o SQLite.
