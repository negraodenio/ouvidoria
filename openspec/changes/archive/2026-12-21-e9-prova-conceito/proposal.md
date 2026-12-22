# Proposal: E9 – Preparação para a prova de conceito

**Fase:** MVP · semana 5

## Why

Os editais pedem migração do sistema anterior e devolução dos dados no fim do contrato; a demonstração precisa ser ensaiada.

## What Changes

Adiciona os requisitos RF-MIG-01. Detalhes de negócio e de arquitetura estão em `docs/SPEC.md` (Entregas › E9; docs/aceite/poc-urbam.md).

**Fora desta mudança:** Atendimento a edital real (só ensaio).

## Capabilities

### New Capabilities

- `migracao-dados`: Define a entrada de dados de sistemas anteriores e a saída completa dos dados do órgão.

### Modified Capabilities

Nenhuma.

## Impact

Código em `web/` (e `services/ia/` quando indicado). `design.md` e `tasks.md` são gerados na fase de planejamento (modo Plan do Bob) e revisados antes da implementação.
