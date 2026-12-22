# vinculos Specification

## Purpose

Mostra e sugere relações entre manifestações em forma de grafo, com alternativa textual acessível.

## Requirements

### Requirement: RF-VIN-01 Grafo de vínculos
A tela da manifestação SHALL mostrar o grafo dos vínculos, alcançando qualquer vínculo em até 2 cliques, com lista textual equivalente.

#### Scenario: Navegação
- **GIVEN** uma manifestação com vínculos de segundo nível
- **WHEN** o ouvidor clica num nó
- **THEN** abre a manifestação vinculada

### Requirement: RF-VIN-02 Sugestão automática
O sistema SHALL sugerir vínculos por mesmo manifestante, mesmo endereço ou mesmo assunto em 90 dias; a sugestão MUST ser confirmada por um servidor.

#### Scenario: Mesmo endereço
- **GIVEN** duas manifestações no mesmo endereço em 30 dias
- **WHEN** o ouvidor abre uma
- **THEN** vê a outra como vínculo sugerido
