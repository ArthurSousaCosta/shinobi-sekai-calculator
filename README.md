# Shinobi Sekai Calculator

Calculadora de combate do RPG Shinobi Sekai, desenvolvida em Python. O MVP 1
será restrito às fichas de Uchiha Takeshi e Shoganai Sasame e às mecânicas
necessárias para resolver confrontos entre os dois.

## Estado atual

Fundação do projeto, esquema SQLite v1 e modelos validados de personagem
e estado de recursos disponíveis. Fichas reais são cadastradas manualmente;
as regras de combate e a interface ainda não foram implementadas.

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

Após cadastrar fichas manualmente, execute `python scripts/show_characters.py`
para conferir a leitura pelo domínio. Veja [Personagens](docs/CHARACTERS.md).

## Decisões do MVP

- Motor de combate independente do SQLite e da interface Streamlit.
- Banco local gerado a partir de SQL versionado; dados inseridos manualmente.
- Sem scraping, Google Sheets, APIs externas ou ORM.
- Nenhum HTML autenticado, credencial ou dado privado sem autorização no Git.
- Regras não implementadas deverão ser explicitamente sinalizadas.

Consulte [arquitetura](docs/ARCHITECTURE.md) e [escopo](docs/MVP1.md).
