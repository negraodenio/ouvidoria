# Proposal: E6 – Relatórios e painel

**Fase:** MVP · semana 5

## Why

Gestor e Tribunal de Contas cobram números; a Lei 13.460 (art. 15) exige relatório anual de gestão.

## What Changes

Adiciona os requisitos RF-REL-01, RF-REL-02, RN-REL-03, RF-REL-04, RNF-REL-06. Detalhes de negócio e de arquitetura estão em `docs/SPEC.md` (Entregas › E6).

**Fora desta mudança:** BI externo.

## Capabilities

### New Capabilities

- `relatorios`: Define indicadores, painéis, exportações e o relatório anual da ouvidoria.

### Modified Capabilities

Nenhuma.

## Impact

Código em `web/` (e `services/ia/` quando indicado). `design.md` e `tasks.md` são gerados na fase de planejamento (modo Plan do Bob) e revisados antes da implementação.
