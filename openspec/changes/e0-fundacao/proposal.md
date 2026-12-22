# Proposal: E0 – Fundação

**Fase:** MVP · semana 1

## Why

Sem repositório, CI e deploy confiáveis, nenhuma entrega seguinte pode ser verificada. O esqueleto já existe; esta mudança registra o contrato que ele precisa cumprir.

## What Changes

Adiciona os requisitos RF-PLA-01, RF-PLA-02, RNF-PLA-03, RNF-PLA-04. Detalhes de negócio e de arquitetura estão em `docs/SPEC.md` (Entregas › E0).

**Fora desta mudança:** Qualquer tela de negócio.

## Capabilities

### New Capabilities

- `plataforma`: Garante que a aplicação está publicada, observável e portável entre provedores, com verificação automática a cada mudança.

### Modified Capabilities

Nenhuma.

## Impact

Código em `web/` (e `services/ia/` quando indicado). `design.md` e `tasks.md` são gerados na fase de planejamento (modo Plan do Bob) e revisados antes da implementação.
