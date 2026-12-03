# SQLite — implementação v6 (commit 012)

Baseado no [modelo aprovado](DATABASE.md). Os oito esquemas iniciais estão em
`database/schema.sql`. Não há importação automática.
`database/seed.sql` contém as três categorias de armadura aprovadas.
Desde os commits 005 e 006, `database/data/` contém SQL manual de fichas,
equipamentos, inventário, setores, slots, técnicas/habilidades, efeitos, status e debuffs. Execute `scripts/load_mvp_data.py`
explicitamente para aplicar essa carga em um banco novo ou existente.

## Inicialização local

Na raiz do repositório, com o ambiente virtual ativo e o pacote instalado:

```bash
python -m pip install -e ".[dev]"
python scripts/init_database.py
python scripts/load_mvp_data.py
python -m pytest -q
python -m ruff check .
```

O SQLite embarcado deve ser >= 3.37 para suportar tabelas `STRICT`. Consulte com
`python -c "import sqlite3; print(sqlite3.sqlite_version)"`.

O script cria `database/shinobi_sekai.db` (ignorado pelo Git). É possível escolher
outro caminho usando `--db <caminho>`. O DDL e o seed são aplicados em uma única
transação; falhas desfazem a criação. A segunda execução apenas valida o banco
existente (versão, tabelas esperadas, FKs, integridade SQLite e faixas de BD).
Ela não aplica alterações nos scripts SQL a um banco previamente inicializado.
A carga explícita do MVP valida os seis setores e seus slots antes de confirmar
a transação. Consulte [Setores](SECTORS.md).
O commit 007 aplica a migração aditiva `database/migrations/002_jutsus.sql`
ao executar o inicializador com um banco v1. O commit 008 adiciona
`database/migrations/003_effects.sql`: bancos novos recebem v1/v2/v3 em uma
transação; a migração `004_statuses.sql` adiciona status e debuffs. Bancos v1/v2/v3
recebem as migrações necessárias. A migração `005_block_profiles.sql` acrescenta
BD ativo independente do BA. A migração `006_elemental_interactions.sql`
acrescenta o catálogo de vantagens direcionais. Bancos v1 a v5 migram para v6;
v6 é validado sem apagar registros. Execute a carga explícita para inserir os
três perfis de escudo e as cinco relações elementais. Faça backup.
Consulte [Jutsus](JUTSUS.md), [Efeitos](EFFECTS.md) e [Status](STATUSES.md).
Não apagar um banco com dados manuais sem backup e scripts que permitam restaurá-lo.

## DBeaver

Crie uma conexão SQLite e aponte para o arquivo existente. Use uma versão do driver
SQLite compatível com tabelas STRICT. Habilite chaves estrangeiras em **cada**
conexão, inclusive no editor de dados (configure o driver/conexão conforme necessário).
No editor SQL, fora de uma transação, confira:

```sql
PRAGMA foreign_keys = ON;
PRAGMA foreign_keys; -- deve retornar 1
PRAGMA user_version; -- deve retornar 6
PRAGMA integrity_check; -- deve retornar ok
PRAGMA foreign_key_check; -- deve retornar zero linhas
SELECT * FROM armor_categories ORDER BY min_bd;
```

O PRAGMA vale somente para a conexão que o executa. Não desligue as FKs nem use
`INSERT OR REPLACE` para editar registros: prefira `INSERT` e `UPDATE` explícitos.
Faça backup antes de edições administrativas. O banco local é uma cópia de trabalho;
reproduza as alterações aprovadas no SQL versionado, sem publicar dados privados
sem autorização. Alterações no seed precisam de atualização explícita ou migração
para chegar aos bancos já inicializados.

## Restrições implementadas

- `STRICT`, PK, FK e `CHECK` para tipos, domínios, nível, atributos e quantidades.
  O vocabulário de `damage_type` permanece aberto; nomes técnicos em snake_case
  são convenção de cadastro, não restrição sintática completa.
- Modalidades de armas e perfis de armaduras exigem a categoria correta do item.
  A categoria do item é imutável após cadastro nesta versão; use um novo registro
  para uma reclassificação ou uma migração explícita.
- Armaduras no inventário exigem perfil correspondente e quantidade 1. Um slot
  equipado é exclusivo, inclusive quando a peça está destruída. Peças reservas
  podem coexistir se não estiverem equipadas. Não mover nem excluir um perfil
  enquanto houver instâncias dele no inventário.
- `armor_slot_sectors` só aceita o mapeamento de slots aprovado/proposto no modelo
  (incluindo a hipótese simétrica para pernas); não exige que todos os setores já
  estejam cadastrados nesta etapa. FK impede vínculo a setor inexistente.
- Faixas de BD não podem se sobrepor. A continuidade, ordem, três categorias e
  cobertura ilimitada são verificadas por `validate_armor_categories` em Python,
  pois a edição de múltiplas linhas pode precisar de uma transação intermediária.
  Execute o inicializador novamente após alterações aprovadas para validar.
- A resistência vem do catálogo; `is_destroyed` é o estado inicial da instância.
  Nenhuma regra de dano ou de quebra é executada pelo banco.

## Uso em Python

```python
from contextlib import closing
from shinobi_sekai.infrastructure.sqlite_database import connect_database
from shinobi_sekai.infrastructure.sqlite_repository import (
    get_character,
    list_character_weapon_modes,
)

with closing(connect_database("database/shinobi_sekai.db")) as connection:
    character = get_character(connection, "takeshi")
    modes = list_character_weapon_modes(connection, "takeshi")
```

Enquanto a ficha não for cadastrada, `character` será `None` e `modes` uma lista
vazia. A consulta retorna dados da arma possuída e do modo (inclusive itens
quebrados ou não equipados); não declara a ação legal. Use `load_character` ou `list_characters` para obter modelos validados, conforme
[Personagens](CHARACTERS.md). As validações de ações e combate serão implementadas
em commits posteriores.

Consulte [Interações elementais](ELEMENTAL.md) para o cadastro v6.
