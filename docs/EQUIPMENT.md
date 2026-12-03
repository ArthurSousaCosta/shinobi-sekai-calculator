# Equipamentos — commit 005

## Modelos e fronteiras

O esquema v1 não muda. `Item` é o catálogo; `WeaponMode` e `ArmorProfile`
representam seus perfis específicos. `InventoryItem` contém uma instância,
quantidade, estado de equipamento/destruição e referências ao catálogo.
`EquipmentState` é um snapshot imutável de inventário, separado de
`CharacterState` nesta etapa. A integração dos dois snapshots será feita
na montagem de um cenário de combate. Nenhuma resolução escreve no SQLite.

Os perfis são validados ao carregar. Armaduras exigem quantidade 1 e perfil
compatível. Um slot equipado é exclusivo, inclusive se a peça está destruída.
A ausência de modos de uma arma não significa que ela não pode atacar no RPG:
significa que sua fórmula específica ainda não foi modelada. Ter modos também
não prova que toda a mecânica da arma foi implementada (Kiragi, Arco etc.).
Equipamentos táticos e escudos têm apenas metadados nesta etapa.

O BD global é a soma das armaduras equipadas e intactas, sem incluir escudos.
`classify_armor` usa as três faixas de `armor_categories`, valida sua continuidade
e retorna seus parâmetros de esquiva. Não calcula FD, PA disponíveis nem ação.

`resolve_armor_damage` recebe **dano por setor já apurado, de um único ataque**.
Não divide o dano, não aplica multiplicadores setoriais, não resolve PV, não
arredonda nem aplica defesa inconsciente. Cada parcela é comparada isoladamente
com a resistência efetiva; `damage > resistance` destrói uma peça. Não acumular
dano entre ataques ou entre os dois braços. A peça destruída deixa de contribuir
para o BD nas próximas defesas. A regra usa o mapeamento fixo do esquema v1,
e a leitura dos setores no commit 006 valida o mapa persistido. O compartilhamento da
proteção das pernas segue a hipótese simétrica documentada no commit 002.
A função admite resistência efetiva temporária por ID de instância; isso não
implementa automaticamente Kikousen ou qualquer outro jutsu.

Na revisão do commit 006, a staff confirmou a comparação após a Defesa
Inconsciente. `resolve_sector_impact` usa o dano pós-DI arredondado antes
do limite de PV restante. A função isolada `resolve_armor_damage` continua
recebendo valores já apurados. Não generalizar a quebra para armas/escudos.

## Dados versionados e carga explícita

A staff autorizou publicar as fichas e dados do RPG. Transcrevemos manualmente
os registros em `database/data/characters.sql`, `equipment_catalog.sql` e
`inventory.sql`; nenhum HTML autenticado, sessão ou credencial foi incluído.

```bash
python scripts/init_database.py
python scripts/load_mvp_data.py
python scripts/show_characters.py
python scripts/show_equipment.py --id takeshi
python scripts/show_equipment.py --id sasame
```

`load_mvp_data.py` é uma carga explícita do SQL manual, não um scraper. Executa
os arquivos SQL em uma transação, incluindo `sectors.sql` desde o commit 006. Insere IDs ausentes e pares personagem/item
ausentes. A versão revisada atualiza somente os campos oficiais dos itens e
modos conferidos nos novos catálogos (nome, resistência, descrição, fonte e,
para modos, atributo/BA/tipo de dano). Não modifica fichas, quantidades ou
estados de inventário existentes; não apaga registros extras. A recarga sem
alterações não grava linhas adicionais. Use backup antes de carregar; para
outros ajustes faça `UPDATE`/`DELETE` explícitos. Se outra armadura já ocupar
um slot, o SQLite aborta a carga. Não usar `INSERT OR REPLACE`.
O banco `.db` continua ignorado pelo Git.

## Revisão dos catálogos oficiais

- Defensivos (t=57): 13 armaduras e 3 escudos, já conferidos.
- Corte (t=60): Kunai (25 de resistência; AGI, BA +2 arremessada/+4 empunhada,
  2 PA; alcance de arremesso 5 grids), Shuriken (resistência 10).
- Perfuração (t=58): Arco (resistência 25; BA +18; 4 PA; alcance 7 grids).
- Contusão (t=59): nenhum item desse catálogo integra as duas fichas nesta etapa.
- Equipamento Tático (t=56): Fio de Metal (resistência 40, antes 10; força
  necessária para romper quando envolto 20 por fio, distinta da resistência),
  Selo Explosivo (Tarja Explosiva; mesmo ID), granadas, rádio, Makibishi
  (alcance 1 grid, antes 0 na ficha) e respirador. Metadados revistos no SQL.

Os tópicos oficiais têm prioridade sobre as fichas antigas. A Kunai foi
incluída uma vez no catálogo e vinculada a ambos os personagens (5 cada).
A resistência do Fio de Metal e os metadados oficiais são corrigidos mesmo
se o banco já tiver recebido a carga original do commit 005. Os novos dados
são transcrição manual, não scraping. A versão revisada contém 30 itens,
7 modos e 25 linhas de inventário num banco limpo. Naginata, Kiragi,
Bandoleira e Engrenagem Retrátil não aparecem nos quatro anexos novos;
continuam com dados provisórios das fichas. Não foram inseridos itens de
outros personagens nem HTML bruto. As regras especiais continuam pendentes.

Referências: [Corte](https://www.shinobisekai.com.br/viewtopic.php?t=60),
[Contusão](https://www.shinobisekai.com.br/viewtopic.php?t=59),
[Perfuração](https://www.shinobisekai.com.br/viewtopic.php?t=58),
[Tático](https://www.shinobisekai.com.br/viewtopic.php?t=56).

### Pendências do cadastro

- Shuriken: registrada sem `weapon_modes`, pois FA de acerto e dano são
  especiais e não correspondem a atributo + BA. Arco registrado como uma
  arma por personagem; as 20 flechas ainda não são modeladas.
- Injeção Coagulante de Sasame consta quantidade 0, portanto não foi inserida.
- Naginata selada no braço direito consta no inventário, mas não equipada.
  Armas e equipamentos táticos estão inicialmente não equipados; o estado
  de empunhadura, selamento, munição, mão e acoplamento será fornecido pelo cenário.
- Custos, alcance, PO, efeitos especiais, status, fórmula de FA/FD, restrições
  de uso e defesa ativa de escudos não estão implementados.
- O commit 006 cadastra os setores e o mapa persistido. Veja [Setores](SECTORS.md).
  A regra isolada de dano continua recebendo setores por identificador.

## Exemplo de regra isolada

```python
from contextlib import closing

from shinobi_sekai.domain.equipment import classify_armor, resolve_armor_damage
from shinobi_sekai.infrastructure.sqlite_database import connect_database
from shinobi_sekai.infrastructure.sqlite_repository import (
    load_armor_categories,
    load_equipment_state,
)

with closing(connect_database("database/shinobi_sekai.db")) as db:
    initial = load_equipment_state(db, "takeshi")
    categories = load_armor_categories(db)

assert initial is not None
result = resolve_armor_damage(initial, {"torso": 41})
print(initial.armor_bd)  # 25, no snapshot inicial sem alterações manuais
print(result.state.armor_bd)  # 15
print(classify_armor(result.state.armor_bd, categories).id)  # medium
```

O exemplo presume que os 41 pontos já sejam o dano relevante para verificar
quebra no torso. Não representa um ataque completo. A ficha persistida não muda.
