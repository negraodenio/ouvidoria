# modelo-dados Specification

## Purpose

Mantém o banco transacional normalizado e autodocumentado, base do glossário de dados, do BI e da consulta em linguagem natural.

## Requirements

### Requirement: RNF-DAD-01 Terceira forma normal
As tabelas transacionais MUST estar na terceira forma normal. Toda exceção (campo JSON, valor calculado guardado) MUST estar registrada em decisão de arquitetura com o motivo.

#### Scenario: Revisão de migração
- **GIVEN** uma migração que cria coluna JSON numa tabela transacional
- **WHEN** o revisor confere o PR
- **THEN** o PR só é aprovado se a coluna estiver listada como exceção na decisão 0006

### Requirement: RNF-DAD-02 Todo objeto do banco comentado
Toda tabela, coluna, view e função criada pelo projeto MUST ter comentário no banco, em português, que defina o termo de negócio.

#### Scenario: Coluna sem comentário
- **GIVEN** um model novo com um campo sem comentário
- **WHEN** o CI roda
- **THEN** o teste de comentários falha e aponta a tabela e a coluna

### Requirement: RNF-DAD-03 Glossário de dados gerado do banco
O glossário de dados SHALL ser gerado a partir dos comentários do banco, nunca escrito à mão.

#### Scenario: Glossário atualizado
- **GIVEN** uma coluna nova comentada
- **WHEN** o comando de glossário roda
- **THEN** o termo aparece em `docs/glossario-dados.md` com a mesma definição do banco

### Requirement: RNF-DAD-04 Endereço normalizado com coordenadas
Endereços MUST ser gravados em 3FN (UF, município pelo código IBGE, bairro, endereço com CEP como texto de 8 dígitos e coordenadas), por busca-ou-cria a partir da API de CEP; a manifestação e o solicitante MUST guardar só o id do endereço.

#### Scenario: Endereço repetido
- **GIVEN** um endereço já cadastrado com o CEP 70040010
- **WHEN** outra manifestação informa o mesmo CEP e logradouro
- **THEN** o mesmo id de endereço é reaproveitado, sem criar duplicata

#### Scenario: CEP com zero
- **GIVEN** o CEP 01001000
- **WHEN** ele é gravado e lido de volta
- **THEN** continua com 8 dígitos, incluindo o zero inicial
