# Proposal: E10 – Denúncias, comissão de apuração e grafo de vínculos

**Fase:** Pós-MVP · semanas 6 a 8

## Why

Estatais (Lei 13.303) e conselhos profissionais contratam canal de denúncias com apuração formal e proteção ao denunciante (Lei 13.608).

## What Changes

Adiciona os requisitos RN-DEN-01, RN-DEN-02, RF-DEN-03, RF-DEN-04, RF-REL-05, RF-VIN-01, RF-VIN-02, RF-BPM-01. Detalhes de negócio e de arquitetura estão em `docs/SPEC.md` (Entregas › E10; decisão 0004).

**Fora desta mudança:** IA na sugestão de vínculos; editor e execução de BPMN (fase 2).

## Capabilities

### New Capabilities

- `denuncias`: Define a apuração de denúncias por comissão, com sigilo e pseudonimização.
- `vinculos`: Mostra e sugere relações entre manifestações em forma de grafo, com alternativa textual acessível.
- `fluxo-bpmn`: Exibe o fluxo configurado de cada órgão como diagrama BPMN 2.0 somente leitura.

### Modified Capabilities

Nenhuma.

## Impact

Código em `web/` (e `services/ia/` quando indicado). `design.md` e `tasks.md` são gerados na fase de planejamento (modo Plan do Bob) e revisados antes da implementação.
