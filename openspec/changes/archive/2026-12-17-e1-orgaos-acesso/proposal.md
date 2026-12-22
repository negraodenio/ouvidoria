# Proposal: E1 – Órgãos, usuários e acesso

**Fase:** MVP · semana 1

## Why

O produto é multi-órgão: vazar um dado entre prefeituras inviabiliza o negócio. Isolamento, perfis e auditoria precisam existir antes de qualquer manifestação.

## What Changes

Adiciona os requisitos RN-ACE-01, RN-ACE-02, RN-ACE-03, RF-ACE-04, RF-ACE-05, RF-ACE-06, RF-ACE-07, RF-CFG-01, RF-CFG-02, RN-CFG-03, RF-CFG-04, RF-CFG-05, RNF-VIS-01, RF-UNI-01, RF-UNI-02, RN-UNI-03, RNF-DAD-01, RNF-DAD-02, RNF-DAD-03, RNF-DAD-04. Detalhes de negócio e de arquitetura estão em `docs/SPEC.md` (Entregas › E1).

**Fora desta mudança:** Cidadão e manifestações.

## Capabilities

### New Capabilities

- `orgaos-acesso`: Define como órgãos, usuários e papéis são isolados, autenticados e auditados.
- `configuracao-orgao`: Permite que cada órgão adapte nomes, formulário, prazos e identidade sem mudar código e sem violar os campos legais.
- `base-visual`: Garante que todas as telas usem o mesmo kit de componentes acessíveis, reduzindo erro e retrabalho.
- `unidades-pessoas`: Cadastra as unidades internas e os entes externos que recebem demandas, e as pessoas que atuam em cada um.
- `modelo-dados`: Mantém o banco transacional normalizado e autodocumentado, base do glossário de dados, do BI e da consulta em linguagem natural.

### Modified Capabilities

Nenhuma.

## Impact

Código em `web/` (e `services/ia/` quando indicado). `design.md` e `tasks.md` são gerados na fase de planejamento (modo Plan do Bob) e revisados antes da implementação.
