# 0005 – OpenSpec como contrato de requisitos; IBM Bob e OpenCode como executores

**Data:** 2026-12-16 · **Status:** aceita

## Contexto
O desenvolvimento passa a ser feito com IBM Bob (IDE) e OpenCode (terminal), não mais só com o Codex.
A spec do MVP era um documento único, sem código por requisito e sem critério de aceite no formato
"dado / quando / então". Com agentes, requisito sem código e sem cenário vira suposição.

## Decisão
- **OpenSpec 2.x** (`openspec/`) guarda os requisitos verificáveis. Cada entrega (E0 a E10) é uma mudança em
  `openspec/changes/<entrega>/` com `proposal.md` e `specs/<capacidade>/spec.md`. Os requisitos transversais
  ficam em `rnf-transversais`.
- **Código por requisito:** `RF-` funcional, `RN-` regra de negócio, `RNF-` não funcional, mais a sigla da
  capacidade (`RN-PRZ-03`). O código aparece no teste, no commit e no PR.
- **Hierarquia da verdade:** `openspec/specs/` (entregue) → `openspec/changes/` (em curso) → `docs/SPEC.md`
  (contexto, arquitetura e regras). O documento no Claude continua sendo a visão para pessoas e o lugar das
  decisões de negócio.
- **Ciclo por entrega (as quatro fases com porta):**
  1. Especificar: a mudança já existe; o Carlos revisa e aprova.
  2. Planejar: modo **Plan** do Bob gera `design.md` e `tasks.md` (regra em `.bob/rules-plan/`); o Claude revisa.
  3. Implementar: modo **Agent** do Bob (`/openspec-apply-change`), uma tarefa por sessão.
  4. Verificar: agente `revisor` do OpenCode (somente leitura, outro modelo) + CI + demo de sexta; aprovado,
     `/openspec-archive-change` move os requisitos para `openspec/specs/`.
- `docs/planos/` fica só com o histórico da E0; os planos novos vivem dentro da mudança.

## Consequências
- `AGENTS.md` continua o arquivo de regras comum: o Bob e o OpenCode o leem nativamente.
- A CI passa a rodar `openspec validate --all --strict`.
- Mudar um requisito depois de aprovado exige nova mudança com `MODIFIED Requirements`, nunca edição direta
  em `openspec/specs/`.
- Versão fixada em 2.2.0 na CI para evitar quebra por atualização; subir a versão é decisão consciente.
