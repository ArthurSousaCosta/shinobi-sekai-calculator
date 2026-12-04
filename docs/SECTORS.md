# Setores corporais — commit 006

## Cadastro e fontes

O esquema SQLite v1 não muda. `database/data/sectors.sql` insere manualmente
os seis setores e os seis vínculos de slots, sem substituir linhas existentes.
`load_mvp_data.py` inclui esse arquivo na transação e valida a cobertura total
antes de confirmar. `load_sector_profiles` rejeita catálogo ou mapa incompleto.
Consulte o tópico oficial [Combate](https://www.shinobisekai.com.br/viewtopic.php?t=14),
a tabela de setores e o fluxograma fornecidos pela staff.

| Setor | Fração do PV geral máximo | Fator de precisão | Fator de dano |
| --- | ---: | ---: | ---: |
| head | 0.50 | 0.50 | 1.10 |
| torso | 0.80 | 1.00 | 0.75 |
| left_arm | 0.30 | 0.80 | 1.00 |
| right_arm | 0.30 | 0.80 | 1.00 |
| left_leg | 0.30 | 0.80 | 1.00 |
| right_leg | 0.30 | 0.80 | 1.00 |

PVs setoriais não somam o PV geral. A cabeça de Takeshi tem 230 PV, torso
368 PV e cada membro 138 PV, a partir de 460 PV gerais máximos.

## Contratos do domínio — revisão aprovada pela staff

- `SectorProfile`: catálogo imutável; calcula PV máximo setorial, precisão
  de alvo único e fator de dano. Os três resultados são arredondados.
- `SectorState` e `BodyState`: snapshots dos seis setores da ficha, com PVs
  inteiros, independentes dos PVs gerais. Zero é permitido no PV atual.
- `round_half_up` em `domain/rounding.py`: arredondamento oficial para valores
  não negativos. Fração inferior a 0,5 desce; a partir de 0,5 sobe.
  Não usar `round()` do Python para resultados de jogo.
- `split_area_damage`: parcelas intermediárias exatas entre os seis setores.
  `prepare_area_damage` aplica o fator de dano de **cada setor**, antes da DI.
  Área comum não aplica redutor de precisão nem Golpe Crítico.
- `apply_sector_damage`: recebe dano final, arredonda e limita a perda de
  cada setor aos PVs restantes. Mantém dano solicitado, perda efetiva, PV
  anterior/posterior e proporção perdida naquele ataque sobre o máximo.
- `resolve_sector_impact`: usa um único mapa de dano após a Defesa Inconsciente
  (DI). Arredonda cada parcela; compara o dano final com a resistência da
  armadura antes de limitar aos PVs setoriais. Aplica a perda efetiva aos
  setores e ao PV geral, que não pode ficar negativo. Retorna novos snapshots
  de corpo, equipamentos e personagem, sem alterar o SQLite.

A divisão de área usa `Fraction` como intermediário, para não distorcer a
repartição igualitária. Adotamos arredondamento após o multiplicador de cada
setor (não duas vezes, na divisão e no fator). Exemplo: 100 / 6 x 0,75 = 12,5,
que resulta em 13 de dano no torso antes de DI. Esse ponto de arredondamento
intermediário é uma decisão de implementação a validar caso o fórum arredonde
cada operação aritmética isoladamente. Não redistribuir diferenças de arredondamento.
Os futuros cálculos de DI, recursos, resistências efetivas e demais resultados
numéricos devem usar a mesma função na conclusão de suas respectivas etapas.
A proporção perdida fica exata para futura avaliação de limiares de debuff.

### Ordem e limites desta etapa

1. Confronto FA x FD/FA e crítico, quando aplicável (ainda não implementados).
2. Distribuição em área, quando aplicável, e fator de dano de cada setor.
3. Defesa Inconsciente, quando aplicável (ainda calculada pelo chamador).
4. Arredondamento do dano pós-DI e comparação com a resistência efetiva.
5. Perda de PV setorial = mínimo entre dano final e PV restante do setor.
6. Deduzir a soma das perdas efetivas do PV geral, até zero.

Exemplo: um braço com 10 PV restantes recebe 50 de dano pós-DI. A perda
setorial e a perda geral são de apenas 10 PV (se houver PV geral suficiente).
Uma armadura de resistência 40 é destruída pelo dano de 50, não pela perda
limitada a 10 PV. A armadura não perde resistência cumulativamente.
Se o dano pós-DI for 40, ela permanece intacta, mesmo que antes da DI fosse 50.
O chamador ainda precisa validar a legalidade do alvo e calcular a DI;
a comparação com a resistência não é limitada pelo PV restante.

### Setor que chega a zero

Cabeça: `unconscious`; torso: `exhaustion`; braços/pernas: `unusable_limb`.
O resultado sinaliza a transição, sem ativar status nem declarar morte.
Um setor já em zero não perde mais PV. Não redistribuir excedente aos demais
setores. Não calcular debuff pela perda acumulada; o módulo mantém a parcela
referente a uma única fonte. O compartilhamento de pernas segue a hipótese
documentada no commit 002. O cálculo dos status fica para o commit 009.

## Executar

```bash
python scripts/init_database.py
python scripts/load_mvp_data.py
python scripts/show_sectors.py --id takeshi
python scripts/show_sectors.py --id sasame
python -m pytest -q
python -m ruff check .
```

Exemplo de integração isolada (dano final pós-DI informado pelo chamador):

```python
from contextlib import closing

from shinobi_sekai.domain.character import CharacterState
from shinobi_sekai.domain.sector import BodyState, resolve_sector_impact
from shinobi_sekai.infrastructure.sqlite_database import connect_database
from shinobi_sekai.infrastructure.sqlite_repository import (
    load_character, load_equipment_state, load_sector_profiles,
)

with closing(connect_database("database/shinobi_sekai.db")) as db:
    character = load_character(db, "takeshi")
    equipment = load_equipment_state(db, "takeshi")
    profiles = load_sector_profiles(db)

assert character is not None and equipment is not None
body = BodyState.from_character(character, profiles)
result = resolve_sector_impact(
    body, equipment,
    character_state=CharacterState.from_character(character),
    damage_after_di_by_sector={"torso": 41},
)
print(result.body.state.get("torso").current_hp)  # 327
print(result.armor.state.armor_bd)                 # 15
print(result.character_state.current_hp)          # 419
```

O estado original e os dados SQLite não mudam. Não há alteração de esquema.
A assinatura anterior de `resolve_sector_impact` (dois mapas de dano) foi
substituída pela versão de mapa único pós-DI, para impedir divergência de fase.
Os testes anteriores e os novos casos de arredondamento, área, dano excedente,
PV geral e integração pós-DI foram executados em conjunto.


## Integração do commit 009

`apply_hit_debuffs` usa o resultado de perda setorial por fonte, sem reaplicar
o dano. `resolve_sector_impact` admite `armor_damage_after_di_by_sector` para
separar o dano sem adicional crítico usado na resistência. Sem esse argumento,
mantém o comportamento anterior. O cálculo completo de crítico e DI ainda
será implementado. Consulte [Status](STATUSES.md).

## Integração do commit 013

`domain/precision.py` aplica o fator de precisão antes do confronto e após
a vantagem elemental. Alvo único/expansivo sem setor informado usa o torso.
Área, Genjutsu e contra-ataque de alvo único à distância dirigido ao ataque
opositor não recebem redutor. O multiplicador de dano setorial permanece
exclusivo da fase posterior ao confronto. Veja [Precisão](PRECISION.md).

## Integração do commit 016

`domain/damage.py` usa o resultado de `critical.py` para preparar dois mapas
pré-DI (PV e resistência), reutilizando os fatores e a divisão exata deste
módulo. Não aplique esses mapas diretamente em `resolve_sector_impact` antes
da DI. Consulte [Dano setorial](DAMAGE.md). O esquema permanece v6.
