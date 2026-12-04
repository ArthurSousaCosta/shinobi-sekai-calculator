# Confronto FA × FA/FD — commit 014

Fonte: [Combate](https://www.shinobisekai.com.br/viewtopic.php?t=14), seções
Força de Ataque x Força de Defesa e Dano, Genjutsus, Colisão de Ataques e
Movimentação. Sem mudanças no SQLite v6 ou nos dados. O domínio `contest.py`
compara forças inteiras depois da interação elemental e da precisão setorial.
Não consome PA, não calcula dano final e não altera estados.

## Colisão física entre duas ações

`attacks_collide(kind1, kind2, distance_grids=..., encounters=...)` pode ser
chamado antes da interação elemental para decidir se há comparação. O
chamador confirma a oportunidade temporal e geométrica (`encounters=True`);
para ataques simultâneos no mesmo grid, deve informar True. Não determina
PO, trajetória ou simultaneidade. Para ataques de alvo único à distância,
ambos dirigidos aos personagens, não há confronto de FA mesmo com True.
Quando um deles é `ranged_counter`, o alvo desse é o ataque adversário.
Em área/expansivo, a colisão distante depende de encontro confirmado.

| Quem reduz / alvo da redução | Único | Expansivo | Área |
| --- | --- | --- | --- |
| Único (inclui ranged_counter) | sim | sim | não |
| Expansivo | sim | sim | sim |
| Área | sim | sim | sim |

A tabela vale somente se houver colisão. `compare_attacks` calcula cada
redução usando as FAs originais já ajustadas, não o residual calculado do
outro lado. Uma FA de alvo único de 120 contra área de 80 mantém 40 de FA
residual, enquanto a área mantém 80. Se forem expansivo 120 e área 80,
restam 40 e zero. Empates com redução recíproca resultam em zero nos dois.
Sem colisão, ambas mantêm a FA. O contexto posterior deve avaliar alcance,
defesas adicionais e efeitos da ordem de execução. Não há suporte a múltiplos
ataques concorrentes: cada chamada resolve um par, e repetir a FA integral
contra várias fontes pode violar a regra de alvo único/expansivo.

`AttackResidual.reaches_character` sinaliza apenas candidato com FA positiva
que tem o personagem como alvo; não comprova acerto após futuras defesas.
`character_damage_force` é None quando não existe tal candidato (inclusive
contra-ataque que vence, mas mirou apenas o projétil). A `damage_force`
residual ainda pode ser positiva no contra-ataque: ela não é dano ao inimigo.
`resolve_attack_collision` recebe os resultados de precisão, verifica distância
quando fornecida e exige que, se houver ajuste elemental, os dois lados
correspondam ao mesmo resultado elemental com lados opostos. Não autoriza
usar vantagem elemental entre ações independentes. A identidade dos eventos
continua sob responsabilidade do chamador.

## FA × FD ativa

`compare_attack_defense` compara FA > FD. Empate ou FD maior impede acerto.
A força residual é max(0, FA - FD). Sem defesa ativa usa FD zero. A função
aceita somente `dodge`, `block` ou `none`, pressupondo defesa válida (inclusive
cobertura e plausibilidade quando em área). `resolve_attack_defense` integra
`AttackPrecisionResult` e `DefenseResult`, recuperando FD elemental do lado
oposto quando aplicável, sem reaplicar o bônus. Preserva `prior_active` para
DI posterior: passe None se não houve defesa ou se ela foi desconsiderada.
`defense_counts=False` desconsidera FD inválida; se houver ajuste elemental
anterior, exige recalculá-lo. Não usa DI como FD ativa. Não é possível usar
um contra-ataque que mira exclusivamente outra ação como ataque ao personagem.

Conforme confirmação da staff, a resistência da arma/escudo **não reduz dano**.
`evaluate_block_resistance(contest, resistance)` recebe a resistência efetiva
do único bloqueador selecionado, compara a FA residual com esse valor e
sinaliza quebra somente se FA residual > resistência. Igualdade não quebra.
FA 130 x FD 80 com resistência 40: quebra e residual 50, não 10.
FA 110 x FD 80 com resistência 40: intacto e residual 30, não zero.
O resultado conserva o confronto original sem alterar dano ou inventário.
A identificação da instância, sua resistência efetiva e a aplicação da quebra
ficam a cargo do resolvedor; não use essa função para armaduras, esquivas ou
regras especiais de acerto/dano distinto. Dano final ainda depende de crítico,
fator setorial e DI.

## Acerto versus dano e Genjutsu

`ContestAttack` conserva FA, modalidade, parcela de FA de dano (ou None) e
bônus adicional de dano. Provisoriamente, aplicamos a mesma redução numérica
por confronto à FA de acerto e à parcela de dano, cada uma limitada a zero.
Ex.: FA 100, parcela de dano 70, FD 60: acerto com residual de FA 40 e parcela
residual de dano 10. Um bônus de dano +50 permanece separado para a etapa
posterior e não participa da comparação. O resultado não decide se um bônus
extra se aplica quando somente a parcela de acerto superou a oposição.
Técnicas exclusivamente de acerto podem superar FD sem dano convencional;
colisões delas com ataques físicos são rejeitadas até definição específica
(p. ex. Shuriken e interceptação). Não executar status automaticamente.

Genjutsu usa `compare_genjutsu`/`resolve_genjutsu_contest`, sem colisão física,
precisão, armadura ou perda de PV. Conforme confirmação da staff, FA > FD
é necessária tanto para início quanto para manutenção; FD >= FA implica
Genjutsu sem efeito, inclusive empate. A validação do sentido, concentração e duração
continua externa. A função não cancela técnicas, apenas indica eficácia.

## Executar

```bash
python scripts/calculate_contest.py collision --left-fa 120 --left-kind single --right-fa 80 --right-kind area --distance 2 --encounters
python scripts/calculate_contest.py defense --fa 130 --fd 80 --defense-kind block --resistance 40
python scripts/calculate_contest.py genjutsu --fa 100 --fd 100 --already-active
python -m pytest -q -W error
python -m ruff check .
```

A CLI usa FA/FD já ajustadas, sem acesso ao banco. Os exemplos dão residual
40/80, residual 50 com quebra e Genjutsu não efetivo, respectivamente. A CLI física assume
FA de dano igual à FA de acerto e a API aceita parcelas separadas.

## Pendências da integração

- Definir confronto de acerto exclusivo e a regra de dano especial de Hirazuki,
  Kamui e outras técnicas. Não inferir a aplicação de dano/status por texto.
- Integrar a identificação do bloqueador e a aplicação de sua quebra no
  inventário. A resistência não absorve dano. A resistência de armadura
  continua no módulo setorial; crítico e DI ainda não foram aplicados.
- Resolver simultaneidade/PO, alcance, área evitável, ataques múltiplos e
  eventuais defesas adicionais sobre força residual. Não somar FD arbitrárias.
- Validar o uso da mesma redução para FA de acerto e FA de dano separada, e a
  base do limiar de status de 50%. A parcela residual é pré-crítico, pré-fator
  de dano setorial, pré-DI e pré-limitação por PV restante.
