# acoes-lote Specification

## Purpose

Permite aplicar a mesma ação a várias manifestações de uma vez, mantendo o rastro individual.

## Requirements

### Requirement: RF-LOT-01 Encaminhar e concluir em lote
O ouvidor SHALL encaminhar ou concluir várias manifestações de uma vez; cada uma MUST receber o seu próprio trâmite.

#### Scenario: Mesmo buraco
- **GIVEN** 30 reclamações sobre o mesmo buraco
- **WHEN** o ouvidor encaminha todas a Obras em lote
- **THEN** cada uma tem o seu encaminhamento e o seu trâmite
