# Proposal: E4 – Motor de prazos e recursos

**Fase:** MVP · semana 4

## Why

Prazo legal é o item mais cobrado na prova de conceito e o mais fácil de errar (feriado, suspensão, prorrogação).

## What Changes

Adiciona os requisitos RN-PRZ-01, RN-PRZ-02, RN-PRZ-03, RN-PRZ-04, RN-PRZ-05, RF-PRZ-06, RN-REC-01, RN-REC-02. Detalhes de negócio e de arquitetura estão em `docs/SPEC.md` (Regras de negócio › Prazos padrão e Motor de prazos).

**Fora desta mudança:** Notificação ao cidadão (E5).

## Capabilities

### New Capabilities

- `prazos`: Calcula e acompanha os prazos legais de ouvidoria, setor e LAI, com alertas e semáforo.
- `recursos-lai`: Define a interposição e a decisão de recursos em pedidos de acesso à informação, em duas instâncias.

### Modified Capabilities

Nenhuma.

## Impact

Código em `web/` (e `services/ia/` quando indicado). `design.md` e `tasks.md` são gerados na fase de planejamento (modo Plan do Bob) e revisados antes da implementação.
