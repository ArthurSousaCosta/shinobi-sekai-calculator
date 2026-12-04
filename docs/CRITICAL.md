# Golpe Crítico — commit 015

## Regra e escopo

Fontes: [Status](https://www.shinobisekai.com.br/viewtopic.php?t=13) (Golpe
Crítico) e [Combate](https://www.shinobisekai.com.br/viewtopic.php?t=14)
(ordem de cálculos). O catálogo já contém `critical_hit` como evento; não é
necessária migração SQLite. A revisão 015 requer nova carga para corrigir
o Kikousen. O motor não insere o evento na
lista de condições persistentes.

Para cada ataque de uma única fonte que alcance um personagem:

1. A FA inicial é a FA inteira após elemento e precisão, antes de oposição.
2. A base do crítico é somente `AttackResidual.damage_force`, antes da DI
   e do fator de dano setorial, excluindo bônus exclusivos de dano.
3. Se essa parcela residual for positiva e atingir pelo menos 70% da FA
   inicial, duplicar somente a parcela residual para PV. O bônus de dano
   é somado uma vez, sem participar do limiar nem da duplicação. O limiar é inclusivo e exato (`Fraction(7, 10)`); não
   arredondar o limiar. Ex.: FA 75 exige pelo menos 52,5 (53 se inteiro).
4. Ataques em área não concedem crítico. Ataques expansivos podem conceder.
   Contra-ataque dirigido exclusivamente a ataque opositor, falha no
   confronto, Genjutsu e acerto exclusivo sem dano não produzem crítico físico.
   Não somar danos de fontes diferentes. A FA e FD do confronto não mudam.
5. Preservar o dano base sem adicional crítico para resistência. O adicional
   não é subtraído da resistência nem contado para quebra. A verificação de
   bloqueador do commit 014 continua independente do crítico.

## Contrato da API

`resolve_critical_hit(residual, *, critical_allowed=True, resolved_damage=None)`
recebe o `AttackResidual` de `compare_attack_defense`,
`resolve_attack_defense` ou um dos lados de `resolve_attack_collision`.
Se houver colisão e defesa adicional, o chamador precisa antes resolver
ambas conservando a FA inicial e a oposição acumulada; não reconstruir a FA
inicial a partir da força que restou. O contrato não resolve múltiplas
colisões nem comprova que a geometria/cronologia permite atingir o alvo.

O `CriticalResult` é imutável e contém o residual original, `threshold`,
`damage_ratio` (somente residual / FA inicial), `critical_basis`, `base_damage`, `critical_extra`, `is_critical`,
`hp_damage_before_sector`, `equipment_damage_before_sector` e `reason`.
Danos são `Fraction`, preservando precisão intermediária. Um acerto exclusivo
sem regra de dano resolvida retorna `None` nas parcelas de dano, em vez de
transformar a FA de acerto em dano. Falhas e contra-ataques que não atingem
personagem retornam zero. Genjutsu é rejeitado pela API física.

```python
from shinobi_sekai.domain.contest import ContestAttack, compare_attack_defense
from shinobi_sekai.domain.critical import resolve_critical_hit

contest = compare_attack_defense(
    ContestAttack(50, "single", 50), 15, defense_kind="block",
)
result = resolve_critical_hit(contest.residual)
assert result.is_critical
assert result.threshold == 35
assert result.hp_damage_before_sector == 70
assert result.equipment_damage_before_sector == 35
```

FA 100 antes da precisão na cabeça resulta em FA 50; FD 15 deixa 35 de
residual. O crítico produz 70 para PV e mantém 35 para resistência. O fator
setorial da cabeça (1,10) produzirá 77 e 39, respectivamente, antes da DI.
O commit 016 fará essa transformação sobre as parcelas; o 017 tratará DI,
e o 018 atualizará PVs, equipamentos e consequências. Nunca somar a parcela
para resistência aos PVs. Não arredondar nem deduzir DI neste commit.

## Casos especiais e limites

- Para ataques comuns, `base_damage` inclui o residual e o bônus exclusivo
  de dano uma única vez. O adicional crítico, quando aplicável, é igual
  apenas à parcela residual da FA apta a causar dano. Ex.: FA 100, FD 60,
  bônus +50 → 90 sem crítico; FA 100, FD 30, bônus +50 → 190 com crítico.
  O dano sem crítico, inclusive eventual bônus, é encaminhado à etapa de
  resistência comum; regras especiais de resistência continuam pendentes.
- Para regras especiais com parcela de dano distinta da FA, o chamador
  fornece `resolved_damage`, o total pré-setorial já resolvido, incluindo
  bônus eventualmente aplicáveis. O total não redefine o limiar ou adicional
  crítico. Se inferior ao residual, exige regra específica (ou exclusão de
  crítico). Não se soma novamente `damage_bonus` ao total explícito.
- Kikousen: a staff confirmou +50 BA, não bônus de dano. A FA de Sasame
  passa a 150. A ficha tem `area_tag=0`; a zona iônica ao redor do usuário
  não basta para presumir ataque em área. A modalidade continua sendo
  informada pelo contexto. O cadastro e os efeitos corrigidos são aplicados
  com `load_mvp_data.py`; o ID histórico `kikousen_damage` é preservado.
- Shuriken: `critical_allowed=False` permite representar a exclusão do
  catálogo quando sua regra de dano for implementada. Não implementa seu
  dano direto ou bypass de armadura/DI. Acerto exclusivo que não cause dano
  comum não recebe crítico. Dano especial de acerto exclusivo só pode ser
  fornecido nesta API com exclusão explícita de crítico.
- Hirazuki: seu eventual dano mínimo requer resolução da regra própria.
  O eventual adicional de dano não entra no limiar; casos de acerto/dano
  especiais continuam a exigir validação própria.
- O limiar de 50% de status próprios de técnicas é independente. Não foi
  definida aqui a fase exata desse outro limiar.

## Terminal e testes

```bash
python scripts/calculate_critical.py --fa 50 --fd 15
python scripts/calculate_critical.py --fa 100 --fd 60 --damage-bonus 50
python scripts/calculate_critical.py --fa 100 --fd 30 --damage-bonus 50
python scripts/calculate_critical.py --fa 100 --fd 0 --kind area
python scripts/calculate_critical.py --fa 101 --fd 31
python -m pytest -q -W error
python -m ruff check .
```
