# PRE-PRODUCTION TECHNICAL AUDIT — VOX.ia

**Escopo:** Fases 1 (Descoberta e Arquitetura), 2 (Funcional), 3 (Backend/API), 5 (Banco e Integridade), 6 (Performance/Escalabilidade) e 7 (Infraestrutura/Deployment).

---

## Fase 1 — Descoberta e Arquitetura

| Componente | Tecnologia / Versão | Status de auditoria |
|---|---|---|
| Aplicação Web | Django 5.2 LTS (`Python 3.12`), HTMX 2.0, Alpine.js 3.14, Cytoscape 3.35, Tailwind CSS 4.3 | Validado com sucesso |
| Serviço de IA | FastAPI (`services/ia/`), autenticação por `X-Chave-Interna`, mascaramento local | Validado com sucesso |
| Banco de Dados | PostgreSQL 17 (local Docker / Supabase remoto), schema `public` (RLS) + `analitico` (RO) | Validado com sucesso (local) / Bloqueado externamente (revalidação remota neste ciclo) |
| Deploy atual | Vercel (`vercel.json`, `api/index.py`, `requirements.txt`) + blueprint alternativo Render (`render.yaml`, `web/Dockerfile`) | Validado com falha (`us-west-2` / `cdg1` e divergência de storage/cron) |
| Apps Django | `nucleo`, `manifestacoes`, `notificacoes`, `relatorios`, `migracao`, `whatsapp`, `ia`, `denuncias`, `automacao`, `geointeligencia` | Validado com sucesso |
| Storage de anexos | `FileSystemStorage` (`web/config/settings.py:116`) — `django-storages[s3]` instalado, porém não ativado | Validado com falha |
| Jobs agendados / workers | Management commands existentes (`gerar_boletim_semanal` etc.), sem agendamento em produção | Não validado / Pendente |
| Observabilidade | `logging.StreamHandler` para console (`web/config/settings.py:143-148`) + `/health`; sem APM/Sentry | Validado com falha (básico) |

### Divergências entre documentação e implementação real
- `render.yaml` e `docs/decisoes/0001-stack.md` preveem Render (`ouvidoria-web` + serviço privado `ouvidoria-ia`) + Supabase em **São Paulo (`sa-east-1`)**. Na prática, o ambiente atual está publicado na **Vercel** (`ouvidoria-lemon.vercel.app`) apontando para Supabase em **`aws-0-us-west-2`**, sem `ouvidoria-ia` provisionado separadamente (usando motor local no Django).
- `web/config/settings.py:116` mantém comentário `# Supabase Storage (S3) na E2`, mas ainda utiliza `FileSystemStorage`.

---

## Fase 2 — Validação Funcional

- **Validado com sucesso (via `pytest -q`, 163 testes incluindo Playwright E2E):**
  - Portal do cidadão: registro identificado, sigiloso e anônimo; bloqueio de LAI anônimo; consulta por protocolo e código; complementação; pesquisa de satisfação.
  - Formulário dinâmico `/<slug>/nova`: regressões de `campo_cfg.ajuda`, campos fixos não duplicados, exibição condicional por assunto (`Saúde` → `Unidade de saúde`) e fuso horário `America/Sao_Paulo`.
  - Login, logout, bloqueio, recuperação de senha e 2FA/TOTP obrigatório para `ADMIN_ORGAO` e `OUVIDOR`.
  - Prazos legais (Lei 13.460 / LAI), feriados 2026 e 2027 (`01/01/2027` → `04/01/2027`), recursos LAI 1ª e 2ª instância.
  - Tramitação interna/externa, pareceres, modelos de resposta, reabertura, vínculos e grafo Cytoscape.
  - Denúncias sigilosas (`RN-DEN-01`), pseudonimização (`RN-DEN-02`), canal de assédio e indicadores de integridade.
  - Regras quando-se-então (`RN-AUT-02`), ações em lote (`RF-LOT-01`), reiteração e escalonamento (`RN-REI-02`).
  - Geo-inteligência E12 (`RF-GEO-01`..`08`): anti-duplicidade, apoio 1 clique, mapas painel/público sem denúncias, alertas de crise, rotas por polígono, triagem multimodal mascarada, ROI, boletim semanal e evidências antes/depois.
  - Relatórios analíticos, exportações CSV/XLSX/DOCX/PDF/ZIP e migração CSV/LGPD.
- **Bloqueado por dependência externa:**
  - Envio real de e-mail SMTP, SMS, mensagens WhatsApp BSP, transcrição real de áudio por LLM externo e upload binário real para Supabase Storage.
- **Não validado:**
  - Compatibilidade multi-navegador fora de Chromium (Firefox/Safari/WebKit mobile).

---

## Fase 3 — Backend e API

- **Validado com sucesso:**
  - Isolamento multi-órgão em duas camadas (`OrgaoManager` + RLS sob `ouvidoria_app`).
  - Webhook WhatsApp (`web/whatsapp/views.py:25-64`) valida `HMAC-SHA256` obrigatório e audita `ACESSO_NEGADO` (`403`) em caso de falha.
  - Consultas SQL manuais (`cursor.execute`) auditadas: todas parametrizadas (`%s`) ou comandos fixos de role/timeout (`relatorios/servicos_analiticos.py:54-65`).
  - Nenhuma ocorrência de `mark_safe` ou filtro `|safe` nos templates.
- **Validado com falha:**
  - `web/geointeligencia/views.py:177` (`api_public_chamados_proximos`) e `:215` (`api_public_triagem_multimodal`) usam `@csrf_exempt` sem rate limiting nem CAPTCHA (diferente de `api_public_registrar`, que aplica `verificar_e_registrar_limite_ip` e `validar_captcha`).

---

## Fase 5 — Base de Dados e Integridade

- **Validado com sucesso (banco local de teste):**
  - `makemigrations --check --dry-run`: `No changes detected`.
  - Todas as tabelas de negócio de E1–E12 possuem `GRANT` específico para `ouvidoria_app`, `ENABLE/FORCE ROW LEVEL SECURITY`, política `p_isolamento_orgao`, `CHECK` constraints, triggers de imutabilidade/auditoria, 100% de comentários (`listar_objetos_sem_comentario() == []`) e zero JSON não autorizado (`listar_colunas_json_nao_autorizadas() == []`).
  - Camada `analitico` executa sob `SET LOCAL ROLE ouvidoria_analitico` (somente leitura) com `statement_timeout` de `5000ms` e `RESET ROLE` após a consulta.
- **Bloqueado por dependência externa:**
  - Revalidação ao vivo do catálogo do Supabase (a conexão de saída para `aws-0-us-west-2.pooler.supabase.com:5432` sofreu timeout de rede local nesta rodada; migrações `E0..E12` já haviam retornado `OK` na etapa anterior).
- **Não validado:**
  - Política de backup automático, PITR e teste real de restore (RPO/RTO).

---

## Fase 6 — Performance e Escalabilidade

- **Pontos de atenção identificados (evidência estática / Archify):**
  - `painel_detalhe` (`web/manifestacoes/views_painel.py:114`): complexidade ciclomática `47` (`316` linhas).
  - `api_relatorios` (`web/relatorios/views.py:271`): complexidade ciclomática `46` (`183` linhas).
  - `web/manifestacoes/models.py`: `1867` linhas (acima do limiar de `1500`).
  - `buscar_chamados_proximos` e `avaliar_crise_territorial` (`web/geointeligencia/servicos.py`) fazem filtro espacial Haversine em Python sobre até `200` registros recentes — aceitável no MVP, mas exige índice espacial / PostGIS para escala municipal alta.
  - `conn_max_age=60` (`web/config/settings.py:88`) combinado com funções serverless da Vercel pode esgotar conexões do pooler em modo `session` sob picos concorrentes; recomendar modo `transaction` (ou `conn_max_age=0` em serverless).
- **Não validado:**
  - Teste de carga / estresse (k6 / Locust) e análise de `EXPLAIN ANALYZE` em volume real de produção.

---

## Fase 7 — Infraestrutura e Deployment

- **Validado com sucesso:**
  - `web/Dockerfile` multi-stage (Node 22 para Tailwind + Python 3.12-slim com `uv --frozen --no-dev`, usuário não-root `app`).
  - `.github/workflows/ci.yml` completo cobrindo `web`, `ia`, `requisitos` (OpenSpec) e `segredos` (Gitleaks).
  - `manage.py check --deploy --fail-level WARNING` limpo (`0` issues, `security.W021` silenciado).
- **Validado com falha:**
  - `vercel.json` não define headers de segurança de borda (`CSP`, `Permissions-Policy`).
  - Falta separação estrita entre ambiente de **staging/demo** (`vila-esperanca` + `admin`) e **produção**.
  - Ausência de alerta/monitorização ativa de disponibilidade, erros 5xx e latência.
