# MVP 1 — Takeshi e Sasame

## Objetivo

Resolver confrontos individuais com as fichas, técnicas, armas, armaduras,
equipamentos, passivas e condições relevantes dos dois personagens.

## Dentro do escopo

- Ataques, esquivas, bloqueios, contra-ataques e genjutsus pertinentes às fichas.
- Modificadores simultâneos, interações elementais, precisão e dano setorial.
- Defesa inconsciente, status, debuffs e recursos (PV, PC, PS, PA e PO).
- Contexto informado manualmente, validação de ações e memória de cálculo.
- SQLite, testes automatizados e interface Streamlit.

## Fora do escopo

Importação automática, mapa interativo, simulação automática de turnos,
evolução de personagem, painel administrativo web e catálogo de outras fichas.

## Sequência incremental

1. Inicialização do pacote e testes de ambiente (commit 001).
2. Esquema SQLite mínimo, conexão e teste de integridade.
3. Primeiro cenário: ataque comum com naginata versus esquiva comum.
4. Adicionar técnicas e suas interações de forma incremental, com testes.
5. Completar o catálogo das duas fichas e validar cenários com a staff.
6. Implementar e publicar a interface.

As fórmulas, exceções e resultados esperados precisam ser validados com as
regras oficiais antes de entrar nos testes de combate.

## Referências

- Combate: https://www.shinobisekai.com.br/viewtopic.php?t=14
- Status: https://www.shinobisekai.com.br/viewtopic.php?t=13
- Perícias: https://www.shinobisekai.com.br/viewtopic.php?t=12
- Natureza de Chakra: https://www.shinobisekai.com.br/viewtopic.php?t=10
- Evolução de Personagens: https://www.shinobisekai.com.br/viewtopic.php?t=882
