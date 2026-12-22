# Proposal: E2 – Portal do cidadão

**Fase:** MVP · semana 2

## Why

O cidadão precisa registrar e acompanhar sem depender de ninguém; é a primeira coisa que a banca da prova de conceito testa.

## What Changes

Adiciona os requisitos RF-POR-01, RN-POR-02, RN-POR-03, RF-POR-04, RF-POR-05, RF-POR-06, RN-POR-07, RNF-POR-08, RNF-POR-09, RF-POR-10, RF-POR-11, RF-POR-12, RF-POR-13, RF-POR-16, RN-POR-14, RF-POR-15. Detalhes de negócio e de arquitetura estão em `docs/SPEC.md` (Entregas › E2; Regras de negócio › Identificação).

**Fora desta mudança:** WhatsApp e recurso LAI (E4).

## Capabilities

### New Capabilities

- `portal-cidadao`: Define o registro, o acompanhamento e a complementação de manifestações e pedidos LAI pelo cidadão, sem login obrigatório.

### Modified Capabilities

Nenhuma.

## Impact

Código em `web/` (e `services/ia/` quando indicado). `design.md` e `tasks.md` são gerados na fase de planejamento (modo Plan do Bob) e revisados antes da implementação.
