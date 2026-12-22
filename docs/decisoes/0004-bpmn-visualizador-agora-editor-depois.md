# 0004 – BPMN: só visualizador no MVP; editor com execução na fase 2

**Data:** 2026-12-10 · **Status:** aceita

## Contexto
O Carlos sugeriu o bpmn.io (bpmn-js) para dar profissionalismo e facilitar a customização do processo.
O bpmn-js desenha e edita diagramas BPMN 2.0, mas não executa processos. Um editor livre também permitiria
desenhar fluxos que quebram regras legais (prazos da LAI, recurso, sigilo da denúncia).

## Decisão
- **MVP (E10):** bpmn-js como **visualizador** (só leitura). O diagrama de cada órgão é gerado a partir da
  configuração existente (nomes de etapas, setores, prazos por tipo, caminho da comissão). O motor de prazos e de
  estados continua sendo o nosso, já testado.
- **Fase 2 (backlog):** editor BPMN com paleta restrita às peças permitidas, validação das etapas legais
  obrigatórias e execução por motor BPMN em Python (candidato: SpiffWorkflow, LGPL).
- Biblioteca servida pelo próprio projeto (sem CDN).

## Consequências
- Licença do bpmn.io: permite uso comercial, mas o logo do bpmn.io deve permanecer visível e não pode ser
  removido, alterado nem sobreposto.
- Esforço no MVP: 2 a 3 dias dentro da E10, sem mudar o prazo de 6 semanas.
