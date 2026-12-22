# Proposal: Requisitos não funcionais transversais

**Fase:** Transversal: vale desde a semana 1; RF-MIG-02 e RN-MIG-03 (fim de contrato) depois do MVP

## Why

Itens checados na habilitação e na prova de conceito, que valem para todas as entregas. Arquivar quando a E9 confirmar todos.

## What Changes

Adiciona os requisitos RNF-CON-01, RNF-CON-02, RNF-CON-03, RNF-CON-04, RNF-CON-05, RNF-CON-06, RNF-CON-07, RF-MIG-02, RN-MIG-03. Detalhes de negócio e de arquitetura estão em `docs/SPEC.md` (Requisitos não funcionais).

**Fora desta mudança:** Certificações formais (ISO 27001).

## Capabilities

### New Capabilities

- `conformidade`: Reúne LGPD, acessibilidade, auditoria, desempenho, disponibilidade e backup, válidos para todo o sistema.

### Modified Capabilities

Nenhuma.

## Impact

Código em `web/` (e `services/ia/` quando indicado). `design.md` e `tasks.md` são gerados na fase de planejamento (modo Plan do Bob) e revisados antes da implementação.
