# Jutsus e habilidades — commit 007

## Esquema v2

O esquema original v1 (`database/schema.sql`) permanece intacto. A migração
`database/migrations/002_jutsus.sql` cria seis tabelas, de forma aditiva:
`jutsus`, `character_jutsus`, `traits`, `character_traits`, `elements` e
`character_elements`. Desde o commit 008, o inicializador cria ou migra para
v3 em transação, preservando os registros v2. Faça backup antes de migrar.
`PRAGMA user_version` deve retornar 3; veja [Efeitos](EFFECTS.md).

`jutsus` contém metadados e um resumo textual das regras, não código executável.
O catálogo contém categoria, rank (NULL para habilidade sem rank, como Sharingan),
natureza quando identificada, atributo indicado pela técnica, custos de ativação
PA/PC/PS/PV e manutenção quando explicitamente indicados. Custo base zero indica
que não consta cobrança fixa do recurso; não prova que a técnica seja gratuita.
NULL na manutenção indica que não há valor de manutenção explícito; não inferir
manutenção de concentração. `variable_cost` sinaliza que o custo depende do
contexto ou da modalidade; a base não é necessariamente o custo final. `range_kind`
distingue alcance fixo, ilimitado e não especificado. `hands_required` é NULL
quando a ficha não indica um número explícito; não significa que não requer mãos.
`area_tag` representa a presença da tag Área, não a decisão automática de dividir
dano. `area_description` preserva a geometria textual; efeitos e condições serão
estruturados no commit 008 (ver [Efeitos](EFFECTS.md)). `element_id` NULL não distingue técnica explicitamente
não elemental de ausência de natureza declarada; validar antes de resolver interações.
`character_elements` armazena pertinência às naturezas sem inferir sua ordem.

`family_id` permite identificar registros provisórios de uma mesma técnica; o domínio
rejeita duas versões da mesma família numa ficha carregada. PKs/FKs e CHECKs
validam referências e campos essenciais. Henge é compartilhado entre os personagens.
`rules_status`: `sheet_snapshot` (fonte é ficha, não catálogo oficial validado),
`source_conflict` (divergência que impede implementar a regra), `official`
(conferido no catálogo oficial). O catálogo de técnicas isoladamente não resolve FA, FD ou dano.
O commit 008 adiciona modificadores e requisitos parciais, sem resolver ações.

## Dados manuais

`database/data/jutsus.sql` contém 26 registros de técnica/habilidade e 28 vínculos:
13 para Takeshi e 15 para Sasame. Henge e Kuchiyose: Raikou Kenka são compartilhados.
Há duas naturezas (Katon, Fuuton) e duas características (Uchiha, Generalista).
Fontes: fichas fornecidas (tópicos 52 e 487) e catálogo oficial de
[Ninjutsu não elemental](https://www.shinobisekai.com.br/viewtopic.php?t=43).
Não há importação automática ou HTML no banco. Cinco técnicas conferidas no
catálogo oficial (Raikou Kenka, Henge, Kinobori, Shoushagan e Hiraishin) são
atualizadas pela carga explícita quando seus campos diferem. As demais mantêm
as edições existentes e a marca `sheet_snapshot` até conferência.

### Raikou Kenka — regra oficial confirmada

Rank C, 10 pontos de aprendizado, Ninjutsu não elemental, alcance 0 grids.
Invocação: 1 PA e 10 PC. Selamento: 3 PA e 25 PC por objeto.
Pergaminhos seguem suas próprias regras; cabeça, braços e pernas armazenam
até 3 kg por setor e torso até 5 kg. A regra de redução do peso a 1/10 da ficha
antiga de Takeshi não consta no catálogo oficial e não deve ser aplicada.
O aprendizado e os limites de peso ficam documentados em texto nesta etapa;
o motor de selamento e custos alternativos ainda não foi implementado.

O identificador canônico é `raikou_kenka`. Se o banco recebeu a carga provisória,
a nova carga transfere todos os vínculos dos IDs `raikou_kenka_takeshi` e
`raikou_kenka_sasame` para o ID único, sem duplicação, e remove apenas esses
dois registros provisórios. A operação ocorre dentro da transação do script.
Os demais dados das fichas, inventários e técnicas não verificadas são preservados.
Não é necessário recriar o banco nem incrementar a versão do esquema.

## Uso

```bash
python scripts/init_database.py
python scripts/load_mvp_data.py
python scripts/show_jutsus.py --id takeshi
python scripts/show_jutsus.py --id sasame
python -m pytest -q
python -m ruff check .
```

`load_character_abilities` carrega um snapshot validado, com tuplas imutáveis de
Jutsu, Trait e Element, sem gravar no SQLite. As descrições não são interpretadas
por `eval`, regex ou outro mecanismo automático. Regras declarativas são modeladas separadamente em `effects` e `conditions`;
handlers explícitos serão acrescentados nos módulos de resolução. Em especial, BA de acerto,
BA +50 (Kikousen, corrigido no commit 015), bônus de esquiva (Hiraishin), multiplicadores de arma,
concentração, manutenção e custos escalonados não são intercambiáveis.
