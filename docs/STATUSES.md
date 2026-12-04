# Status e debuffs — commit 009

## Fontes e escopo

- [Status](https://www.shinobisekai.com.br/viewtopic.php?t=13): treze status.
- [Combate](https://www.shinobisekai.com.br/viewtopic.php?t=14): tabela de debuffs,
  perda setorial em uma única fonte, consequências de setor zerado.
- Imagem oficial de debuffs fornecida pela staff: seis faixas em seis setores.
- [Quando aplicar um Status?](https://www.shinobisekai.com.br/viewtopic.php?t=106):
  limiar de 50% da FA, alternância e ausência de status não declarados.

Cadastro manual em `database/data/statuses.sql`; sem scraping. `statuses`
contém condições persistentes e eventos imediatos. `sector_debuffs` possui
uma linha para cada par setor/limiar. Ambas usam PKs, FKs e CHECKs. A migração
`004_statuses.sql` é aditiva; `PRAGMA user_version` passa a 4. A carga é
explícita e preserva alterações manuais em registros existentes.

## Fronteiras do domínio

`StatusProfile`, `DebuffProfile` e `StatusCatalog` são catálogo validado.
`ConditionsState` e `ConditionInstance` são snapshots em memória: cada
ocorrência tem ID, origem (status ou debuff), turno de aplicação, setor
quando aplicável e expiração. Não são gravados na ficha ou no SQLite.
Um debuff que causa um status referencia seu perfil, sem duplicar o efeito.
`select_debuff` usa `SectorDamage.loss_ratio`, isto é, perda real neste ataque
sobre o PV máximo setorial; seleciona somente o maior limiar elegível para
cada setor atingido. `apply_hit_debuffs` recebe hits de UMA fonte já resolvida;
não reaplica o dano do golpe. Emite evento de interrupção e consequências de
setores zerados para o futuro resolvedor. Não cancela jutsus automaticamente.

`status_modifiers` expõe parâmetros numéricos, restrições e pendências para
composição futura com `evaluate_component` do commit 008: fator do atributo,
PA perdido neste turno, piso de custo da esquiva, adicional de PA por ação e
restrições contextualizadas pelos setores utilizados. O módulo reutiliza a
aritmética exata do motor (`exact`) e o arredondamento oficial. Não altera
`effects`/`conditions` nem simula uma técnica aprendida como fonte de status.
A integração de ordem/prioridade entre os dois módulos ocorrerá no resolvedor.
`remaining_pa_budget` é o teto do turno, não o saldo após ações já gastas.
PA perdido não é devolvido ao remover a condição no mesmo turno.

`apply_condition` recebe uma ocorrência confirmada pelo chamador; o cálculo
não decide se um ataque provoca o status. Aplica imediatamente o pulso
inicial de Hemorragia (e mantém o comportamento anterior de Em Chamas).
Sufocamento cobra PV e PS somente no fim do turno, inclusive no primeiro.
`finish_turn` aplica pulsos das condições ainda ativas de turnos anteriores
e do Sufocamento ativo, expira as temporárias e retorna o próximo turno.
`remove_condition` exige motivo compatível; `source_ended` só deve ser usado
quando o resolvedor/narrador confirmar que a origem efetivamente encerrou.
Não resolve custos de tratamento, reposicionamento ou levantar. Fraturas e
hemorragias são cumulativas; ocorrências das demais condições são preservadas
com expirações independentes, mas o mesmo status não cumulativo é projetado uma
vez. `ConditionUpdate.losses` lista perdas solicitadas por ocorrência; os
recursos efetivos em `ConditionUpdate.resources` saturam em zero. A perda
periódica não afeta armaduras nem setores, conforme confirmação da staff.
Exaustão por PC/PS zero após o pulso é sinalizada como `exhaustion_required`
no fechamento do turno; por torso zerado, como `exhaustion:torso`.
`exhaustion_required` também pode ser chamada separadamente pelo resolvedor.
O percentual de Sufocamento depende de Exausto já ativo, não simplesmente de
PS ou PC iguais a zero. O resolvedor deve aplicar Exausto após o fechamento
quando receber o evento, antes de calcular o próximo turno. A aplicação e
remoção efetivas de Exausto continuam a cargo do resolvedor.

## Golpe Crítico

A regra do tópico Status exclui o adicional crítico da verificação de
resistência do equipamento. `resolve_sector_impact` agora recebe opcionalmente
`armor_damage_after_di_by_sector`, com as mesmas chaves setoriais do dano em PV.
Fornecer o dano de armadura já após DI, sem adicional crítico. Sem o argumento,
usa-se o dano comum, mantendo compatibilidade com o commit 006. O commit 015
implementa o limiar de 70%, duplicação apenas da FA residual apta a causar
dano e exclusão de área em `critical.py`. Bônus exclusivos de dano não
contam para o limiar nem para a duplicação.
Consulte [Golpe Crítico](CRITICAL.md). Nenhum status crítico é inserido como
condição ativa; fator setorial, DI e aplicação das consequências permanecem
separados.

## Aplicação de status próprios de uma arma ou técnica

`StatusGrant(status_id, mode)` distingue `automatic` (causa o status) de
`conditional` (pode causar). `select_attack_statuses` recebe as regras de UMA
fonte na ordem de descrição, sucesso da ação, FA de referência, dano relevante
e índice de alternância. Uma regra automática não exige dano mínimo, mas exige
sucesso e os requisitos específicos já verificados. Para as condicionais,
`2 * dano >= FA` com FA positiva permite selecionar um status. Não há sorteio.
O índice começa em zero, avança apenas em aplicação condicional elegível e
retorna ao primeiro status por módulo da quantidade de regras condicionais.
Uma ação sem status declarado retorna seleção vazia. Golpe Crítico e debuffs
continuam independentes, como eventos do motor de dano.

O resolvedor manterá o índice por fonte e alvo e confirmará a aplicação; por
ora o módulo retorna a seleção e o próximo índice, sem mutar estado ou aplicar
status. Caso a aplicação seja impedida por outra regra, o índice não deve ser
confirmado. O escopo exato da alternância (por fonte/alvo e eventual reset)
precisa de validação. O chamador fornece os valores da fase correta: o tópico
106 não especifica sozinho se o dano de referência é antes/depois de crítico,
multiplicador setorial, DI ou limite de PV. Não há inferência automática.
Regras específicas com requisitos distintos são avaliadas pelo resolvedor.
A transcrição de vínculos de status a jutsus/armas e efeitos combinados fica
para a integração de combate; ainda não existe tabela nova nem extração de
texto. O esquema permanece v4.

Exemplo: `select_attack_statuses((StatusGrant("bleeding", "conditional"),),
catalog, succeeded=True, attack_force=140, threshold_damage=70)` retorna
`("bleeding",)` e próximo índice 1. Com dano 69 retorna seleção vazia e índice 0.

## Regras confirmadas e pendências

- Apenas a faixa mais alta por setor/ataque é aplicada. Debuffs de golpes
  diferentes podem acumular; repetição de mesma lesão ainda pode exigir regra.
- Hemorragia com duração N tem pulso inicial e N-1 pulsos seguintes no fim de
  cada turno. Dano periódico reduz somente PV geral. O pulso de Sufocamento
  que zera PS usa 5% de PV máximo se Exausto ainda não estiver ativo; os próximos
  usam 20% enquanto Exausto estiver ativo. A cobrança de Em Chamas na aplicação
  foi mantida; confirmar cronologia específica quando houver dúvida.
- Derrubado e Exausto combinados multiplicam os fatores (0,75 × 0,5 = 0,375)
  nas ações aplicáveis; arredondamento half-up ao obter o bônus de atributo.
- Status sem declaração de acúmulo continuam tratados como não cumulativos.
  O piso de esquiva não é custo final de jutsu. Cegueira depende de PO, visão
  alternativa e alcance; Imobilizado, dos membros presos; Surpreendido, da
  ação específica; Sufocamento intencional, de três turnos de privação.
  Câimbra exige controle da primeira ação; Limitação de Movimento não indica
  duração na imagem e a extensão aos dois membros requer validação.
  O estado ainda não resolve morte, sensoriamento, extinção do fogo ou toda
  a cronologia de ações. A remoção de Sufocamento antes do fechamento do turno
  evita seu pulso nesta versão; essa interação ainda precisa ser confirmada.

## Consultas

```bash
python scripts/init_database.py
python scripts/load_mvp_data.py
python scripts/show_statuses.py
python scripts/show_statuses.py --sector head
python -m pytest -q
python -m ruff check .
```

Exemplo isolado após carregar o catálogo e a ficha:

```python
from shinobi_sekai.domain.character import CharacterState
from shinobi_sekai.domain.status import (
    ConditionsState, apply_condition, finish_turn, status_modifiers,
)
from shinobi_sekai.infrastructure.sqlite_repository import (
    load_character, load_status_catalog,
)

# db é conexão aberta por connect_database; dados MVP já carregados.
catalog = load_status_catalog(db)
character = load_character(db, "takeshi")
assert character is not None
resources = CharacterState.from_character(character)
state = ConditionsState(character.id)
first = apply_condition(state, resources, catalog, instance_id="cut_1",
                        kind="status", profile_id="bleeding")
second = apply_condition(first.conditions, first.resources, catalog,
                         instance_id="cut_2", kind="status", profile_id="bleeding")
assert second.resources.current_hp == character.max_hp - 10
next_turn = finish_turn(second.conditions, second.resources, catalog)
assert next_turn.resources.current_hp == second.resources.current_hp
assert status_modifiers(next_turn.conditions, catalog).remaining_pa_budget() == 6
```

Nenhum módulo grava condições temporárias no banco. O exemplo não constitui
uma resolução integral de combate.
