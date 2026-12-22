# migracao-dados Specification

## Purpose

Define a entrada de dados de sistemas anteriores e a saída completa dos dados do órgão.

## Requirements

### Requirement: RF-MIG-01 Importação em lote
O admin SHALL importar manifestações por CSV, com relatório das linhas recusadas e o motivo.

#### Scenario: Linha inválida
- **GIVEN** um CSV com uma linha sem data
- **WHEN** o admin importa
- **THEN** as válidas entram e a inválida aparece no relatório com o motivo
