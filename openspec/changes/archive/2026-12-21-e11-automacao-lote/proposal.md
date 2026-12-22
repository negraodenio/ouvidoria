# Proposal: E11 – Regras de automação, ações em lote e reiteração

**Fase:** Pós-MVP · semanas 6 a 8

## Why

Dá ao órgão fluxos automáticos sem programar e sem motor BPMN, e traz do SOI as ações em lote e o escalonamento por reiteração.

## What Changes

Adiciona os requisitos RF-AUT-01, RN-AUT-02, RF-AUT-03, RF-LOT-01, RF-REI-01, RN-REI-02. Detalhes de negócio e de arquitetura estão em `docs/SPEC.md` (Proposta consolidada de 16/12/2026; docs/referencia/soi-legado.md).

**Fora desta mudança:** Editor visual de fluxo e execução BPMN (fase 2).

## Capabilities

### New Capabilities

- `automacao`: Permite ao órgão cadastrar regras do tipo quando-se-então que executam ações do fluxo automaticamente, sem violar regras legais.
- `acoes-lote`: Permite aplicar a mesma ação a várias manifestações de uma vez, mantendo o rastro individual.
- `reiteracao`: Registra quando o cidadão volta a cobrar a mesma demanda e escala as demandas reiteradas.

### Modified Capabilities

Nenhuma.

## Impact

Código em `web/` (e `services/ia/` quando indicado). `design.md` e `tasks.md` são gerados na fase de planejamento (modo Plan do Bob) e revisados antes da implementação.
