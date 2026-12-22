# Proposal: E3 – Painel do ouvidor e do setor, com tramitação

**Fase:** MVP · semana 3

## Why

É o ciclo interno inteiro e o requisito que o Carlos considera fundamental: tramitar entre setores, colaboradores e entes, com histórico completo.

## What Changes

Adiciona os requisitos RN-ATE-01, RF-ATE-02, RF-ATE-03, RN-ATE-04, RN-ATE-05, RN-ATE-06, RF-ATE-07, RF-ATE-08, RN-ATE-09, RN-ATE-10, RF-ATE-11, RF-ATE-13, RN-ATE-12, RF-TRA-01, RN-TRA-02, RN-TRA-03, RF-TRA-04, RF-TRA-05, RF-TRA-06, RN-TRA-07, RF-TRA-08, RN-TRA-09, RF-TRA-10. Detalhes de negócio e de arquitetura estão em `docs/SPEC.md` (Entregas › E3; Regras de negócio › Outras regras).

**Fora desta mudança:** Prazos (E4) e notificações (E5).

## Capabilities

### New Capabilities

- `atendimento-interno`: Define a fila, a triagem, as ações e as respostas da ouvidoria e dos setores sobre uma manifestação.
- `tramitacao`: Define o encaminhamento de uma manifestação a unidades internas, entes externos e pessoas, com reencaminhamento, devolução e retorno, além da comunicação interna e dos vínculos manuais.

### Modified Capabilities

Nenhuma.

## Impact

Código em `web/` (e `services/ia/` quando indicado). `design.md` e `tasks.md` são gerados na fase de planejamento (modo Plan do Bob) e revisados antes da implementação.
