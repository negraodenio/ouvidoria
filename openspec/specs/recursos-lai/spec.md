# recursos-lai Specification

## Purpose

Define a interposição e a decisão de recursos em pedidos de acesso à informação, em duas instâncias.

## Requirements

### Requirement: RN-REC-01 Prazo para recorrer
O cidadão SHALL recorrer em até 10 dias da ciência da resposta (Lei 12.527, art. 15); fora do prazo o recurso MUST ser recusado.

#### Scenario: Fora do prazo
- **GIVEN** uma resposta LAI com ciência há 11 dias
- **WHEN** o cidadão tenta recorrer
- **THEN** o sistema recusa e mostra a data limite

### Requirement: RN-REC-02 Decisão em duas instâncias
A autoridade SHALL decidir o recurso em 5 dias; negado o de 1ª instância, o cidadão SHALL poder abrir o de 2ª.

#### Scenario: Segunda instância
- **GIVEN** um recurso de 1ª instância negado
- **WHEN** o cidadão recorre de novo no prazo
- **THEN** o recurso vai para a autoridade de 2ª instância
