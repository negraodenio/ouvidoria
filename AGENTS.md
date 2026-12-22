# AGENTS.md – instruções para agentes (IBM Bob, OpenCode e outros)

Leia isto antes de qualquer tarefa. **Fonte da verdade, nesta ordem:** `openspec/specs/` (comportamento
entregue) → `openspec/changes/<entrega>/` (o que está sendo feito) → `docs/SPEC.md` (contexto, arquitetura e
regras de negócio). Ver `docs/decisoes/0005-openspec-bob-opencode.md`.

## Como trabalhar

1. **Uma entrega por vez** (E0 a E11, uma mudança OpenSpec cada: `openspec list`). Não comece a seguinte sem a
   anterior aceita. A fase de cada uma está no `proposal.md` (decisão 0007): primeiro o MVP de 5 semanas.
2. **Planeje antes de codar.** No modo Plan do Bob, leia a mudança e o código sem alterar nada e escreva
   `design.md` e `tasks.md` dentro de `openspec/changes/<entrega>/`: dúvidas, arquivos, migrações, riscos e
   tarefas de até meio dia. Só implemente (`/openspec-apply-change`) depois que o plano for aprovado.
3. **Testes de aceite primeiro.** A primeira tarefa transforma todos os `#### Scenario` da mudança em testes que
   falham, cada um citando o código do requisito (`RN-PRZ-03`). A entrega termina quando eles passam.
4. **Contexto limpo:** cada tarefa numa sessão nova, só com a entrega, o plano aprovado e os arquivos da tarefa.
5. **PR pequeno** (até ~400 linhas), um branch por entrega, descrição com "o que foi feito" e "como testar".
6. **Ideia nova não entra na entrega atual:** anote em `docs/backlog.md`.
7. **Decisão de arquitetura** vira registro em `docs/decisoes/NNNN-titulo.md` (contexto, decisão, consequência).

## Stack

Django 5.2 LTS (Python 3.12, uv) · Postgres no Supabase (região São Paulo) · Tailwind CSS 4 · HTMX + Alpine.js
(servidos pelo próprio projeto, sem CDN) · serviço de IA em FastAPI · deploy em Docker no Render.

## Estrutura

```
web/                 projeto Django
  config/                 settings, urls, wsgi
  nucleo/                 órgãos, setores, membros, auditoria (E1)
  <app>/                  um app Django por domínio: manifestacoes, prazos, notificacoes, relatorios...
  templates/              base.html e componentes/ (kit da base visual); cada app tem os seus templates
  assets/entrada.css      fonte do Tailwind (gera static/css/app.css)
  static/vendor/          htmx.min.js, alpine.min.js, cytoscape.min.js (grafo de vínculos)
services/ia/         FastAPI (Python 3.12), serviço de IA (dono: Denio)
openspec/            requisitos (specs/ entregues, changes/ por entrega)
docs/                SPEC, decisões, backlog, aceite
docker-compose.yml   Postgres local
```

## Aceite

Além dos critérios de cada entrega, o MVP precisa passar no checklist `docs/aceite/poc-urbam.md`
(prova de conceito real de um edital: 100% dos eliminatórios).

## Regras de código

- **Isolamento entre órgãos em duas camadas:** (1) todo model de negócio tem `orgao` (FK) e é consultado por um
  manager que filtra pelo órgão da requisição; (2) RLS no Postgres como segunda trava, com o órgão da requisição
  passado por `set_config('app.orgao_id', ...)` no middleware. Toda tabela nova nasce com as duas e com teste de
  isolamento. Sem exceção.
- **Regras de negócio num lugar só:** transições de estado e prazos em serviços (`<app>/servicos.py`), nunca em
  views ou templates. Auditoria e restrições críticas também no banco (constraints e triggers via migração).
- **Nomes em português** para models, campos e domínio (`Manifestacao`, `prazo_final`); inglês só para código técnico genérico.
- **Migrações:** só pelo Django (`makemigrations`); nunca editar migração já aplicada; SQL específico via `RunSQL`.
- **Base visual:** tela nova usa só componentes de `web/templates/componentes/` e só tokens de
  `web/assets/entrada.css`; nada de cor ou tamanho fixo na tela. Faltou um componente? Crie no kit, com teste e
  com exemplo no catálogo (`/componentes`), nunca estilo solto. Campos de formulário sempre pelo componente
  `campo.html` (rótulo, ajuda e erro ligados por ARIA).
- **Front:** páginas renderizadas no servidor com Tailwind; HTMX para atualizar partes da página; Alpine.js só
  para detalhes de interface. Acessibilidade eMAG/WCAG AA: rótulos em todo campo, foco visível, navegação por teclado.
- **Sem segredo no código:** tudo por variável de ambiente (`.env.example`).
- **Testes:** pytest-django (unidade, isolamento entre órgãos, fluxos), Playwright para ponta a ponta a partir da E2.
- **IA:** nunca envie dado pessoal a um modelo sem mascarar antes; provedor e modelo vêm de variável de ambiente.

## Comandos

```bash
docker compose up -d                      # Postgres local
cd web && uv sync                         # dependências Python
uv run python manage.py migrate
uv run python manage.py runserver         # http://localhost:8000 e /health
npm install && npm run css:watch          # Tailwind (outro terminal)
uv run ruff check . && uv run ruff format --check . && uv run pytest -q
uv run python manage.py makemigrations --check --dry-run
openspec validate --all --strict          # requisitos bem formados
cd services/ia && uvicorn app.main:app --reload --port 8001 && pytest -q
```

## Limites

| Nível | O agente... |
| --- | --- |
| **Faz sozinho** | Ler qualquer arquivo; criar e editar código e testes dentro da tarefa aprovada; rodar testes, lint e checagens; abrir PR |
| **Pede aprovação antes** | Criar ou alterar migração; mudar regra de acesso, papel ou política RLS; adicionar dependência nova; mudar algo fora dos arquivos previstos no plano; alterar `docs/SPEC.md`, `openspec/specs/`, requisitos de uma mudança já aprovada ou este arquivo |
| **Nunca faz** | Commitar segredo ou `.env`; editar migração já aplicada; acessar ou alterar o banco de produção; desligar teste ou regra de CI para "passar"; usar dado real de cidadão; fazer merge do próprio PR; arquivar mudança sem aceite do Carlos |

## Definition of done

CI verde; critérios de aceite da entrega demonstrados; migrações aplicadas só no banco local/de teste;
todos os cenários da mudança cobertos por teste; agente `revisor` (OpenCode) aprovou;
`openspec validate --all --strict` sem erro; `docs/SPEC.md` atualizado se algo mudou; nenhum dado real usado.
