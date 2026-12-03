# Shinobi Sekai Calculator

Calculadora de combate do RPG Shinobi Sekai, desenvolvida em Python. O MVP 1
será restrito às fichas de Uchiha Takeshi e Shoganai Sasame e às mecânicas
necessárias para resolver confrontos entre os dois.

## Estado atual

Fundação do projeto, SQLite v1, modelos de personagem e equipamentos,
regras isoladas de armaduras, setores corporais e cadastro SQL manual disponíveis.
O commit 006 revisado inclui arredondamento oficial, dano em área com fatores
setoriais e atualização conjunta dos PVs gerais e setoriais após a DI.
O motor de combate completo e a interface ainda não foram implementados.

## Ambiente de desenvolvimento

Requisitos: Python 3.12 ou superior e Git. SQLite é fornecido pelo módulo `sqlite3`
da biblioteca padrão. A alimentação de dados será manual, via SQL ou DBeaver.

No PowerShell, na raiz do repositório:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
python -m pytest -q
python -m ruff check .
```

Se o ambiente virtual já existir, basta ativá-lo e seguir da instalação editável.

## Banco de dados local

Após instalar o projeto, execute na raiz do repositório:

```bash
python scripts/init_database.py
```

O arquivo `database/shinobi_sekai.db` será criado e ignorado pelo Git. Uma nova
execução valida o banco existente sem apagar nem reinserir dados. Consulte
[SQLite](docs/SQLITE.md) para detalhes de administração e validação.

## Personagens

O cadastro manual inicial das fichas e equipamentos está em `database/data/`.
Após inicializar o SQLite, aplique explicitamente o SQL e confira a leitura:

```bash
python scripts/load_mvp_data.py
python scripts/show_characters.py
python scripts/show_equipment.py --id takeshi
python scripts/show_equipment.py --id sasame
python scripts/show_sectors.py --id takeshi
python scripts/show_sectors.py --id sasame
```

A carga preserva fichas e inventários existentes e atualiza os campos oficiais
dos itens e modos revisados. Veja [Personagens](docs/CHARACTERS.md)
e [Equipamentos](docs/EQUIPMENT.md), inclusive as pendências do catálogo. Veja também [Setores](docs/SECTORS.md).

## Decisões do MVP

- Motor de combate independente do SQLite e da interface Streamlit.
- Banco local gerado a partir de SQL versionado; dados inseridos manualmente.
- Sem scraping, Google Sheets, APIs externas ou ORM.
- Nenhum HTML autenticado, credencial ou dado privado sem autorização no Git.
- Regras não implementadas deverão ser explicitamente sinalizadas.

Consulte [arquitetura](docs/ARCHITECTURE.md) e [escopo](docs/MVP1.md).
