# Shinobi Sekai Calculator

Calculadora de combate do RPG Shinobi Sekai, desenvolvida em Python. O MVP 1
será restrito às fichas de Uchiha Takeshi e Shoganai Sasame e às mecânicas
necessárias para resolver confrontos entre os dois.

## Estado atual

Fundação do projeto, SQLite v6, modelos de personagem e equipamentos,
regras isoladas de armaduras, setores corporais e cadastro SQL manual disponíveis.
O commit 006 revisado inclui arredondamento oficial, dano em área com fatores
setoriais e atualização conjunta dos PVs gerais e setoriais após a DI.
O commit 007 inclui catálogo de técnicas, características e naturezas, com
Raikou Kenka unificado e cinco técnicas verificadas no catálogo oficial.
O commit 008 inclui regras declarativas e condições com log por componente.
O commit 009 inclui status, debuffs e snapshots de condições temporárias.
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
execução migra v1/v2/v3/v4/v5 para v6 ou valida v6 sem apagar dados. Consulte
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
python scripts/show_jutsus.py --id takeshi
python scripts/show_jutsus.py --id sasame
python scripts/show_effects.py --jutsu tensaigiri
python scripts/show_statuses.py
```

A carga preserva fichas e inventários existentes e atualiza os campos oficiais
dos itens, modos e técnicas verificadas; consolida os IDs provisórios de Raikou Kenka. Veja [Personagens](docs/CHARACTERS.md)
e [Equipamentos](docs/EQUIPMENT.md), inclusive as pendências do catálogo. Veja também [Setores](docs/SECTORS.md) e [Jutsus](docs/JUTSUS.md). Consulte também [Efeitos](docs/EFFECTS.md) e [Status](docs/STATUSES.md).

## Decisões do MVP

- Motor de combate independente do SQLite e da interface Streamlit.
- Banco local gerado a partir de SQL versionado; dados inseridos manualmente.
- Sem scraping, Google Sheets, APIs externas ou ORM.
- Nenhum HTML autenticado, credencial ou dado privado sem autorização no Git.
- Regras não implementadas deverão ser explicitamente sinalizadas.

Consulte [arquitetura](docs/ARCHITECTURE.md) e [escopo](docs/MVP1.md).

Revisão 009: seleção determinística de status (automático ou limiar de 50%),
alternância e fechamento de Sufocamento antes da Exaustão. Consulte
[Status e debuffs](docs/STATUSES.md) para as regras e os pontos de integração.

## Geração de FA (commit 010)

O domínio `attack.py` combina ficha, arma, técnica, efeitos ativos e status.
O resultado é parcial: anterior às interações elementais, precisão setorial e FD.
Veja [Geração de FA](docs/ATTACK.md) para exemplos e limites.

## Geração de FD (commit 011)

O domínio `defense.py` gera esquiva, bloqueio, DI e defesa de Genjutsu,
com memória de cálculo e rastreamento de bônus já contabilizados.
A revisão 011 separa BD de BA no catálogo `block_profiles`; após migrar,
execute `python scripts/load_mvp_data.py` para cadastrar os escudos.
Consulte [Geração de FD](docs/DEFENSE.md) para exemplos, hipóteses e limites.

## Interações elementais (commit 012)

O domínio `elemental.py` ajusta duas forças já geradas segundo a vantagem
oficial (PA original da técnica favorecida × 3, sem modificadores de custo). A migração v6 cria
`elemental_interactions`; execute a carga explícita para cadastrar o ciclo.
Veja [Interações elementais](docs/ELEMENTAL.md) para API, exemplos, terminal e
pendências. A imbuição não transfere natureza elemental ao ataque. O resolvedor
ainda precisa determinar se as técnicas colidem.

## Precisão setorial (commit 013)

O domínio `precision.py` integra a FA gerada e a vantagem elemental aos
fatores de precisão cadastrados em `sectors`. Distingue ataques de alvo
único, expansivos, em área, contra-ataques à distância direcionados à
ofensiva adversária e Genjutsu. Não altera o esquema SQLite v6.
Consulte [Precisão setorial](docs/PRECISION.md) para API, exceções e limites.

```bash
python scripts/calculate_precision.py --fa 149 --kind expansive --sector head
```

## Confronto FA × FA/FD (commit 014)

O domínio `contest.py` compara forças após interação elemental e precisão.
Distingue colisão assimétrica de alvo único contra área, contra-ataques à
ofensiva adversária, FD ativa e defesa de Genjutsu (FA > FD inclusive na
manutenção). Sinaliza quebra de bloqueador sem descontar resistência do dano.
Não aplica quebra ao inventário, dano final ou DI. SQLite permanece v6. Consulte
[Confronto](docs/CONTEST.md) para API, exemplos e pendências.

```bash
python scripts/calculate_contest.py defense --fa 120 --fd 80 --defense-kind block
```

## Golpe Crítico (commit 015)

O domínio `critical.py` avalia o limiar exato de 70% da FA após precisão
sobre o dano residual de uma única fonte, antes do fator setorial e da DI.
Separa o adicional crítico do dano usado para resistência. Não concede
crítico em área ou em contra-ataque dirigido somente à ofensiva adversária.
Consulte [Golpe Crítico](docs/CRITICAL.md) para API, limites e exemplos.
SQLite permanece v6. A revisão corrige Kikousen para +50 BA e exclui bônus
exclusivos de dano do limiar e da duplicação do crítico. Execute novamente
`python scripts/load_mvp_data.py` para atualizar o cadastro existente.

```bash
python scripts/calculate_critical.py --fa 50 --fd 15
```

## Dano setorial (commit 016)

O domínio `damage.py` integra precisão e Golpe Crítico aos fatores de dano
cadastrados em `sectors`. Separa dano para PVs e para resistência, divide
área entre os seis setores com parcelas exatas e arredonda após o fator.
Não aplica DI, perda de PVs, quebra ou status. SQLite permanece v6.
Consulte [Dano setorial](docs/DAMAGE.md) para API, exemplos e limites.

```bash
python scripts/calculate_damage.py --fa 50 --fd 15 --sector head
python scripts/calculate_damage.py --fa 100 --kind area
```
