# Personagens — commit 004

A ficha `Character` representa uma leitura imutável dos dados permanentes de
`characters` no SQLite. Pydantic valida tipos estritos, nível 1–60, atributos
não negativos e recursos máximos (PV > 0; PC e PS >= 0). FOR, AUR, AGI, ENE e
REF não recebem um teto artificial. Regras de criação/evolução não fazem parte
do MVP: não verificamos o orçamento de pontos por nível nem deduzimos os
recursos máximos a partir de Energia. Os valores finais são cadastrados.

`CharacterState` representa um snapshot imutável de recursos atuais de combate.
`from_character` inicia com os recursos máximos ou valores informados pelo
cenário. `with_resources` retorna outro estado validado; não modifica o estado
anterior, a ficha nem o SQLite. Zero é permitido. Nesta etapa são aceitos
valores inteiros de recursos, entre zero e os máximos base. Exceções por buffs,
valores fracionários e arredondamentos serão tratados quando as regras exigirem.
Não usar `model_copy(update=...)` para alterar recursos, pois esse método do
Pydantic não revalida o conteúdo. Nenhuma ação é resolvida por esses modelos.

PA/PO, jutsus, clãs, perícias, elementos, status e buffs serão acrescentados
nos respectivos módulos. Inventário e setores têm snapshots independentes
(veja [Equipamentos](EQUIPMENT.md) e [Setores](SECTORS.md)). Não usar PV geral
como substituto dos PVs setoriais; `resolve_sector_impact` no commit 006
revisado atualiza os dois snapshots pela perda setorial efetiva.
Não há alteração do esquema SQLite.

## Cadastro manual

1. Inicie ou valide o banco: `python scripts/init_database.py`.
2. No DBeaver, com FKs habilitadas, insira os dados finais conferidos na ficha.
   Use IDs estáveis (`takeshi`, `sasame`), sem duplicar o registro. A coluna
   `source_url` pode ficar NULL. Não cole HTML autenticado no repositório.
3. Confirme a transação e execute `python scripts/show_characters.py`.
   Para uma ficha específica, use `python scripts/show_characters.py --id takeshi`.
   Se o banco ainda estiver vazio, a listagem informa isso sem inserir dados.
4. Registre em SQL versionado apenas dados cuja publicação esteja autorizada.
   Dados privados podem ficar em `data/private/` (ignorado pelo Git), com backup.
   O inicializador não executa novamente seed ou scripts privados em bancos existentes.

Exemplo **fictício**, apenas para ilustrar a estrutura do INSERT:

```sql
INSERT INTO characters (
    id, name, level, energy, strength, aura, agility, reflexes,
    max_hp, max_cp, max_sp
) VALUES ('example', 'Exemplo', 10, 10, 5, 5, 10, 7, 50, 100, 100);
```

Não inserir esse exemplo como uma ficha real do MVP. Se o ID já existir,
use `UPDATE ... WHERE id = ...` após conferir o registro. Não use
`INSERT OR REPLACE`, que pode remover a linha anterior e afetar relações.

## Exemplo de leitura

```python
from contextlib import closing

from shinobi_sekai.domain.character import CharacterState
from shinobi_sekai.infrastructure.sqlite_database import connect_database
from shinobi_sekai.infrastructure.sqlite_repository import load_character

with closing(connect_database("database/shinobi_sekai.db")) as connection:
    character = load_character(connection, "takeshi")

if character is not None:
    initial = CharacterState.from_character(character)
    updated = initial.with_resources(current_cp=0)
    assert initial.current_cp == character.max_cp
    assert updated.current_cp == 0
```

`get_character` continua retornando `sqlite3.Row` para manter compatibilidade
com o commit 003. `load_character` e `list_characters` convertem as linhas em
`Character` e falham explicitamente se houver valores inválidos. A conexão deve
ser aberta pelo helper `connect_database`.
