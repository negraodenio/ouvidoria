# Proposal: E5 – Notificações e pesquisa de satisfação

**Fase:** MVP · semana 4

## Why

O cidadão precisa saber o que aconteceu sem entrar no portal, e a satisfação alimenta o indicador de resolutividade exigido pela Lei 13.460.

## What Changes

Adiciona os requisitos RF-NOT-01, RNF-NOT-02, RF-NOT-04. Detalhes de negócio e de arquitetura estão em `docs/SPEC.md` (Entregas › E5).

**Fora desta mudança:** Avisos por WhatsApp (E7).

## Capabilities

### New Capabilities

- `notificacoes`: Define os avisos ao cidadão e aos servidores e a pesquisa de satisfação após a resposta.

### Modified Capabilities

Nenhuma.

## Impact

Código em `web/` (e `services/ia/` quando indicado). `design.md` e `tasks.md` são gerados na fase de planejamento (modo Plan do Bob) e revisados antes da implementação.
