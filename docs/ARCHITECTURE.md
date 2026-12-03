# Arquitetura — decisões iniciais

## Responsabilidades

| Camada | Responsabilidade | Dependências |
| --- | --- | --- |
| Domain | Modelos e regras de combate, sem I/O | Biblioteca padrão e, quando necessário, Pydantic |
| Application | Orquestração de cenários | Domain e contratos de acesso aos dados |
| Infrastructure | SQLite e implementação dos repositórios | Domain e contratos |
| Presentation | Interface Streamlit | Application |

O domínio não importará SQLite, Streamlit ou infraestrutura. O banco é uma
fonte de dados, não o local de execução das regras de combate.

A estrutura de pacotes será criada à medida que houver código concreto, evitando
arquivos vazios e abstrações prematuras.

## Banco de dados

- Usar `sqlite3` e ativar `PRAGMA foreign_keys = ON` em cada conexão.
- Versionar o esquema e os dados autorizados em SQL; gerar o arquivo `.db` localmente.
- Separar registros de catálogo, vínculos com fichas e estado circunstancial de combate.
- Cadastro manual. Nenhum parser ou scraper será desenvolvido.
- Efeitos declarativos simples e handlers Python para exceções, quando necessários.
- Validar a modelagem com casos concretos antes de expandir o catálogo.

## Motor

A entrada será um cenário contendo ações, participantes e contexto. O resultado
terá valores, consequências e memória de cálculo. O motor deverá preservar a
origem de cada modificador e respeitar a ordem oficial de resolução do combate.

O conjunto de regras e arredondamentos será documentado e testado antes de ser
considerado implementado. Mecânicas não suportadas não deverão ser ignoradas.
