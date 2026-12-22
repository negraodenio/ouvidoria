# Proposal: E8 – IA de apoio

**Fase:** MVP · trilha paralela do Denio (semanas 2 a 5); entra na demonstração se estiver pronta

## Why

Triagem e sugestão de resposta reduzem o tempo do ouvidor; é diferencial pontuado em vários editais. Responsável: Denio.

## What Changes

Adiciona os requisitos RN-IA-01, RF-IA-02, RNF-IA-03, RF-IA-04, RF-IA-06, RF-IA-07, RF-IA-08. Detalhes de negócio e de arquitetura estão em `docs/SPEC.md` (Entregas › E8).

**Fora desta mudança:** Envio automático de resposta ao cidadão no fluxo de ouvidoria.

## Capabilities

### New Capabilities

- `ia-apoio`: Define as sugestões de IA para triagem e resposta, sempre revisadas por um servidor.

### Modified Capabilities

Nenhuma.

## Impact

Código em `web/` (e `services/ia/` quando indicado). `design.md` e `tasks.md` são gerados na fase de planejamento (modo Plan do Bob) e revisados antes da implementação.
