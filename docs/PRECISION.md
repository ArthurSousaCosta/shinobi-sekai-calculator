# Precisão setorial — commit 013

## Regras e escopo

Fonte: [Combate, seções Setores e Colisão de Ataques](https://www.shinobisekai.com.br/viewtopic.php?t=14).
Reutiliza o catálogo `sectors` e `SectorProfile` do commit 006. Não altera o
SQLite v6 nem os dados existentes. A precisão incide sobre a FA inteira
resultante da geração (010) e vantagem elemental (012), antes do confronto.
Não aplicar multiplicadores de dano nesta etapa.

| Setor | Precisão | Fator de dano (etapa posterior) |
| --- | ---: | ---: |
| Cabeça | 0,50 | 1,10 |
| Torso | 1,00 | 0,75 |
| Braço esquerdo/direito | 0,80 | 1,00 |
| Perna esquerda/direita | 0,80 | 1,00 |

`PrecisionRequest.kind` descreve a modalidade e o alvo real da ação:

- `single`: ataque de alvo único contra um setor do personagem.
- `expansive`: ataque expansivo contra um setor do personagem; pode confrontar
  área, mas não é um ataque em área. Mesma precisão de alvo único.
- `area`: sem alvo setorial único e sem redutor; a distribuição de dano entre
  setores e a vedação de Golpe Crítico serão tratadas nas etapas respectivas.
- `ranged_counter`: contra-ataque de alvo único a distância >= 1 grid,
  explicitamente dirigido ao ataque opositor, sem setor e sem redutor.
  O resultado sinaliza `targets_character=False`; não aplicar seu dano ao
  personagem como se fosse um ataque direcionado a ele.
- `genjutsu`: sem setor e sem redutor; usa a própria FA do Genjutsu.

Para `single` e `expansive`, a ausência de setor implica `torso` (regra
oficial). Para as outras modalidades, informar um setor é erro. Informar
`ranged_counter` a zero grids (ou omitir a distância) é erro. A distância não
modifica o multiplicador; apenas valida a modalidade. Um contra-ataque
corpo a corpo deve continuar direcionado ao setor adversário.

O chamador classifica a ação; não inferimos ataque em área só pela geometria
textual da técnica. A integração rejeita técnica com `area_tag=True` que não
use `area`, e rejeita Genjutsu em modalidade física ou vice-versa. Ausência
da tag não comprova que todo uso seja alvo único. Situações especiais, como
ataques a objetos, setores extras (Tsubasa Keshin), técnicas que não miram
setores comuns e contra-ataques expansivos à distância não foram automatizadas.
O módulo não decide se as técnicas efetivamente colidem, nem se o alvo é
legal. O chamador não deve selecionar uma exceção sem fundamento na regra.

## API e ordem de integração

`apply_sector_precision(fa, profiles, request)` aceita FA inteira e não
negativa. Valida o catálogo de seis setores e retorna a FA original, setor
resolvido, fator exato (`Fraction`), FA antes do arredondamento, FA inteira e
justificativa. A FD não é modificada. A precisão usa o fator da tabela,
não um número fixo no código.

`resolve_attack_precision(attack, profiles, request, elemental=..., side=...)`
recebe o `AttackResult` original do commit 010 e, opcionalmente, o resultado
`ElementalResult` do commit 012. Se houver ajuste elemental, é obrigatório
identificar o lado (`left` ou `right`). O lado deve representar uma FA,
com o mesmo valor original e natureza da ação. Essa checagem não identifica
uma ação de modo único; cabe ao futuro resolvedor associar o mesmo evento.
Não se recalcula vantagem elemental e não se aplicam fatores de precisão à FD.
Para ações independentes, omitir o resultado elemental. Genjutsu não recebe
resultado elemental físico.

A sequência de arredondamento preserva os contratos anteriores:
FA inteira gerada → FA inteira após vantagem elemental → FA × precisão →
`round_half_up`. Por exemplo, FA 149 na cabeça é 74,5 → 75. A partir de uma
FA 54, um bônus elemental +3 produz 57 e, para um setor cabeça, 28,5 → 29.
Este segundo exemplo isola a ordem das operações, não determina se duas
trajetórias reais de técnicas colidem.

A integração preserva `damage_bonus` inalterado (em técnicas com bônus exclusivo de dano) e
`damage_force=None` para acerto exclusivo/Genjutsu. Se a FA tem uma parcela
apta a causar dano separada do bônus exclusivo de acerto, aplicamos a essa
parcela o bônus elemental e a mesma precisão, sem somar bônus de acerto.
A ordem exata de ajustes dessa parcela é uma decisão de integração a validar
no commit 014. Isso não é dano, nem significa que o ataque atingiu alguém.
O resolvedor de confronto definirá como usar as parcelas e calcular dano.
Nenhum PV, status, equipamento, PA ou snapshot original é alterado.

## Terminal

Com o banco já carregado até o commit 012:

```bash
python scripts/calculate_precision.py --fa 149 --kind expansive --sector head
python scripts/calculate_precision.py --fa 149 --kind expansive
python scripts/calculate_precision.py --fa 115 --kind area
python scripts/calculate_precision.py --fa 57 --kind ranged_counter --distance 2
python scripts/calculate_precision.py --fa 75 --kind genjutsu
python -m pytest -q
python -m ruff check .
```

O primeiro comando retorna 75; o segundo, 149 (torso padrão); os demais
mantêm 115, 57 e 75, respectivamente. O comando recebe FA já ajustada
pela interação elemental, quando aplicável. Não repita a mesma etapa em
um valor que já teve precisão aplicada.
