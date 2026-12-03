# Interações elementais — commit 012

## Fonte e escopo

[Natureza de Chakra](https://www.shinobisekai.com.br/viewtopic.php?t=10): a
vantagem adiciona à FA ou FD da técnica favorecida três vezes seu custo original em PA.
O ciclo é Katon > Fuuton > Raiton > Doton > Suiton > Katon. Não há redução
percentual da força adversária. A etapa ocorre entre geração de forças e precisão
setorial, antes do confronto e dano. O módulo não determina colisão ou vitória.
Veja também [Combate](https://www.shinobisekai.com.br/viewtopic.php?t=14).

## SQLite v6

Migração aditiva `006_elemental_interactions.sql`. PK composta pelos IDs dos
involvidos, ambos FKs para `elements`; multiplicador inteiro positivo e URL de
origem. A carga manual `data/elemental_interactions.sql` cadastra os cinco
nomes e relações direcionais, sem duplicar os existentes. Não muda afinidades
em `character_elements` nem atributos, inventários ou técnicas. O carregador
`load_elemental_catalog` exige as cinco relações oficiais, sem entradas extras
ou duplicadas. Os multiplicadores são lidos do banco (3 no cadastro inicial).
Alterações manuais aprovadas devem ser refletidas no SQL versionado.

## API de domínio

```python
from shinobi_sekai.domain.elemental import ElementalForce, resolve_elemental_interaction

# Exemplo: Takeshi Housenka (54 FA, 1 PA) x Sasame Kamaitachi (55 FA, 1 PA).
# catalog = load_elemental_catalog(connection)
result = resolve_elemental_interaction(
    ElementalForce("attack", 54, "katon", 1),
    ElementalForce("attack", 55, "fuuton", 1),
    catalog,
    confronts=True,
)
assert (result.left_force, result.right_force) == (57, 55)
```

Cada força recebe seu valor inteiro já gerado (`AttackResult.fa` ou
`DefenseResult.fd`), a natureza da própria ação e o PA original da técnica.
O resolvedor futuro fornecerá os metadados da técnica participante. A defesa
pode receber vantagem; não há interação FD × FD. Para ações explicitamente
não elementais, informe `element_id=None`; não use None para ocultar elemento
indeterminado. `confronts` é obrigatório, inclusive para ações independentes.
O domínio não usa SQLite nem modifica snapshots. O resultado registra forças
originais e ajustadas, bônus exatos (`Fraction`), lado favorecido, regra/fonte e
motivo. Arredondamento half-up ao final da etapa. Nenhum PA/PC é consumido e
nenhum bônus de dano, DI, status ou precisão é aplicado nesta etapa.

## Terminal

```bash
python scripts/init_database.py
python scripts/load_mvp_data.py
python scripts/calculate_elemental.py --left-force 54 --left-element katon --left-pa 1 --right-force 55 --right-element fuuton --right-pa 1 --confronts
```

O terminal recebe forças já calculadas, não fichas ou IDs de jutsus. Para uma
FD elemental, use `--right-kind defense` (ou `--left-kind defense`). Para
nenhuma colisão, use `--no-confront`; para ação não elemental, `--*-element none`
(substitua `*` por left ou right). O bônus não usa o PA do adversário.

## Regras confirmadas pela staff — revisão 012

- Imbuição elemental não transfere a natureza ao ataque. Tensaigiri com
  Seiryuken ativa continua não elemental e, contra Fuuton, mantém FA 149
  antes da precisão (AGI 100 + BA 20 × 2 + 9).
- A vantagem utiliza o PA original do catálogo, nunca o custo efetivo após
  status, debuffs ou outros modificadores. Goukakyuu (4 PA) recebe +12 contra
  Fuuton mesmo quando Costela Quebrada eleva o custo efetivo para 5 PA.
- Para integrar uma técnica cadastrada, preferir
  `ElementalForce.from_jutsu(kind, force, jutsu)`. Esse método toma o elemento
  e o custo nominal diretamente do catálogo, independentemente de efeitos ativos.
  Se `element_id` for NULL, é obrigatório informar `non_elemental_confirmed=True`
  somente quando a técnica for de fato não elemental. Técnicas divergentes são
  rejeitadas. A API manual anterior continua disponível; nela, o chamador precisa
  fornecer corretamente esses metadados. No terminal, `--left-pa` e `--right-pa`
  significam PA original.

## Pendências explícitas

- Interações de elementos múltiplos e técnicas com regras próprias ainda
  requerem confirmação. Não inferir elemento pela afinidade do personagem
  nem pela mera presença de uma técnica ativa. O MVP aceita um elemento por ação.
- A cronologia, alcance, colisão, regras de ataques expansivos/em área,
  legalidade e escolha de contra-ataque pertencem ao futuro resolvedor.
- A vantagem não garante acerto, dano ou cancelamento da técnica adversária.
- A ordem de afinidades e limites de rank para aprender técnicas não foram
  modelados neste commit; as fichas permanecem como cadastradas.
