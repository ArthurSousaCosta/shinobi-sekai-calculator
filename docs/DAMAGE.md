# Dano setorial — commit 016

## Escopo e ordem

Fonte: [Combate](https://www.shinobisekai.com.br/viewtopic.php?t=14), seções
Setores e Colisão de Ataques; [Status](https://www.shinobisekai.com.br/viewtopic.php?t=13),
regra de Golpe Crítico; confirmações da staff nos commits 006 e 015.

O domínio `damage.py` recebe uma única fonte física contra um personagem,
após elemento, precisão, confronto e crítico. Aplica a distribuição e os
fatores de dano já cadastrados nos seis `SectorProfile`. Não usa o fator
`fa_multiplier` novamente, não cria migração e não modifica o SQLite.

| Setor | Fator de dano |
| --- | ---: |
| Cabeça | 1,10 |
| Torso | 0,75 |
| Cada braço/perna | 1,00 |

- Alvo único e expansivo: um setor, torso por padrão.
- Área: dividir o dano pré-setorial igualmente entre os seis setores,
  depois aplicar o fator de cada um. Área não admite crítico.
- Genjutsu não é dano físico; contra-ataque dirigido exclusivamente ao
  ataque opositor não gera dano corporal. Ataque neutralizado retorna
  mapa vazio. Um acerto com dano especial ainda não resolvido gera erro,
  em vez de presumir dano zero ou dano comum.
- O dano para PVs e o dano para resistência são calculados separadamente.
  O segundo exclui o adicional do crítico, mas inclui o bônus exclusivo
  de dano comum quando este tiver sido resolvido pelo commit 015.
  A resistência não é um redutor de dano.

## Aritmética

Reutiliza `split_area_damage`, `SectorProfile.adjust_damage` e o
arredondamento half-up de `rounding.py`. `Fraction` preserva a parcela
exata antes do fator; cada resultado setorial é arredondado uma única vez
nesta etapa. O fator e o arredondamento podem mudar a soma; não há
redistribuição de diferenças, inclusive quando parcelas pequenas viram zero.
É a mesma decisão de arredondamento intermediário adotada no commit 006.

Exemplos pré-DI:

| Caso | PVs | Resistência |
| --- | ---: | ---: |
| Cabeça, FA ajustada 50, FD 15, crítico | 77 | 39 |
| Torso, FA ajustada 100, FD 60, bônus de dano 50 | 68 | 68 |
| Torso, FA ajustada 100, FD 30, bônus de dano 50, crítico | 143 | 90 |
| Área, residual 100, cabeça | 18 | 18 |
| Área, residual 100, torso | 13 | 13 |
| Área, residual 100, cada membro | 17 | 17 |

No último cenário, o total pré-DI é 99, não 100 (18 + 13 + 4 x 17).
O total não é ainda perda efetiva de PVs. DI, saturação por PV restante
(e ausência de transbordamento) e quebra efetiva pertencem aos commits 017/018.
Para bloqueador ativo, a regra própria de `evaluate_block_resistance` do
commit 014 permanece separada; não usar o mapa setorial para repetir essa
verificação.

## API

`prepare_sector_damage(critical, profiles, *, sector=None)` recebe um
`CriticalResult` e o catálogo, com alvo explícito ou torso por padrão.
`resolve_sector_damage(critical, precision, profiles)` é a integração
preferencial: recupera o alvo do `AttackPrecisionResult` original e verifica
que os dados do confronto correspondem aos da precisão. O chamador ainda
é responsável por fornecer a mesma ação (não há identificador único de ação;
dois ataques numericamente idênticos podem ser indistinguíveis).

Retorna `SectorDamagePlan` imutável com `critical`, `portions` e propriedades
`hp_damage_by_sector`, `equipment_damage_by_sector`, `total_hp_damage`,
`total_equipment_damage`. Cada `SectorDamagePortion` contém setor, parcelas
exatas pré-fator, multiplicador, resultados exatos e resultados arredondados.
Os mapas são novos a cada acesso e podem ser usados pelo futuro módulo DI
sem modificar o plano original. Um ataque em área com acerto e parcelas
arredondadas a zero mantém os seis setores; uma falha retorna nenhum setor.

```python
from shinobi_sekai.domain.contest import ContestAttack, compare_attack_defense
from shinobi_sekai.domain.critical import resolve_critical_hit
from shinobi_sekai.domain.damage import prepare_sector_damage

# profiles = load_sector_profiles(connection)
contest = compare_attack_defense(ContestAttack(50, "single", 50), 15,
                                 defense_kind="block")
critical = resolve_critical_hit(contest.residual)
plan = prepare_sector_damage(critical, profiles, sector="head")
assert plan.hp_damage_by_sector == {"head": 77}
assert plan.equipment_damage_by_sector == {"head": 39}
```

## Terminal

```bash
python scripts/calculate_damage.py --fa 50 --fd 15 --sector head
python scripts/calculate_damage.py --fa 100 --kind area
python scripts/calculate_damage.py --fa 100 --fd 30 --sector torso --damage-bonus 50
python -m pytest -q -W error
python -m ruff check .
```

O terminal recebe FA **já ajustada pela precisão** e oposição já validada,
não simula o turno. Sem nova carga SQL se o banco estiver atualizado (v6).

## Limites

- Não aplica DI a cada setor nem define como repartir a DI em área;
  esta questão será tratada no commit 017.
- Não aplica status, debuffs, dano periódico, dano em PV nem muta inventário.
- Dano especial que ignora fator setorial/DI/resistência (ex.: Shuriken),
  setores extras da Tsubasa Keshin, Hirazuki e outras exceções ainda
  dependem de regras específicas. A API aceita apenas dano sujeito aos
  multiplicadores setoriais comuns, mesmo quando fornecido explicitamente.
- Não resolve cobertura parcial de área, simultaneidade, múltiplas fontes
  ou permissões circunstanciais de alvo; os seis setores são tratados
  conforme a regra geral aprovada no commit 006.
