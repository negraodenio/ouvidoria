# PRE-PRODUCTION EXECUTIVE SUMMARY — VOX.ia

**Data da auditoria:** 23/12/2026  
**Repositório:** `negraodenio/ouvidoria` (commit base `f798daa`)  
**Perfil:** Senior QA Engineer / Software Test Architect / AppSec  
**Modo de execução:** Diagnóstico e validação exclusivos (nenhum código de aplicação modificado)

---

## 1. Decisão Final de Release Readiness

# **NO-GO**

Embora toda a base de código, testes automatizados (`163/163` em `web/` e `3/3` em `services/ia`), linters, migrações locais, `pip-audit` (`0` CVEs), `npm audit` (`0` vulnerabilidades) e validações OpenSpec (`24/24`) estejam verdes, **o lançamento em produção com dados reais de cidadãos NÃO é recomendado neste momento** devido a **2 riscos CRITICAL** e **5 riscos HIGH** abertos (além de validações externas bloqueadas por dependência de infraestrutura/rede).

---

## 2. Estado Geral e Cobertura das Validações

| Dimensão | Status | Evidência principal |
|---|---|---|
| Qualidade estática & CI local | **Validado com sucesso** | Ruff (`0` erros, `185` arquivos formatados), `makemigrations --check` (`0` pendências), OpenSpec (`24/24`) |
| Suíte automatizada (Unit/Int/RLS/E2E) | **Validado com sucesso** | `web/` `pytest -q`: **163 passed** em `203.89s`; `services/ia`: **3 passed** em `0.44s` |
| Segurança de dependências | **Validado com sucesso** | `pip-audit`: `0` CVEs; `npm audit`: `0` vulnerabilidades; zero `.env` versionado |
| Checagem de segurança Django (`check --deploy`) | **Validado com sucesso** | `0` issues (`security.W021` silenciado por decisão documentada) |
| Upload/Storage persistente em produção | **Validado com falha** | `STORAGES["default"]` usa `FileSystemStorage` (`web/config/settings.py:116`) |
| Rate limiting nos novos endpoints públicos E12 | **Validado com falha** | `api_public_chamados_proximos` e `api_public_triagem_multimodal` com `@csrf_exempt` sem rate limit/CAPTCHA |
| Proteção CSP e `/admin/` com 2FA | **Validado com falha** | Sem header `Content-Security-Policy`; `/admin/` não impõe TOTP `RF-ACE-04` |
| Integrações reais (SMTP, SMS, WhatsApp BSP, LLM) | **Bloqueado por dependência externa** | Provedores em modo `log`/local por falta de credenciais reais de homologação |
| Residência de dados (LGPD / São Paulo) | **Validado com falha** | Supabase provisionado em `aws-0-us-west-2` (EUA) e Vercel em `cdg1`/`iad1` |
| Sonda ao vivo Vercel/Supabase neste ciclo | **Bloqueado por dependência externa** | *Timeout* de rede local durante a reexecução HTTP/DB |
| Teste de carga / concorrência e backup/restore | **Não validado** | Não executado em ambiente de staging equivalente |

**Percentagem estimada de validações concluídas com evidência real nesta rodada:** **72%** (8 de 11 dimensões auditadas diretamente; 2 bloqueadas externamente e 1 não validada por ausência de staging de carga).

---

## 3. Quantidade de Problemas por Severidade

| Severidade | Quantidade | Identificadores |
|---|---:|---|
| **CRITICAL** | **2** | `CRIT-01`, `CRIT-02` |
| **HIGH** | **5** | `HIGH-01`, `HIGH-02`, `HIGH-03`, `HIGH-04`, `HIGH-05` |
| **MEDIUM** | **4** | `MED-01`, `MED-02`, `MED-03`, `MED-04` |
| **LOW** | **2** | `LOW-01`, `LOW-02` |
| **Total** | **13** | — |

---

## 4. Os 5 Maiores Riscos

1. **`CRIT-01` — Rotação obrigatória de credenciais expostas durante o setup:** `SUPABASE_SERVICE_ROLE_KEY`, senha do Postgres e senha de `admin` transitaram em histórico de chat durante a implantação de homologação. Exige rotação completa antes de produção.
2. **`CRIT-02` — Perda de uploads em produção (`FileSystemStorage`):** `web/config/settings.py:116` não usa o bucket privado `anexos-ouvidoria` (S3/Supabase Storage). Em serverless (Vercel) ou containers efêmeros, anexos e evidências falham ou são perdidos.
3. **`HIGH-03` — Endpoints públicos E12 sem rate limiting/CAPTCHA:** `/api/public/<slug>/chamados-proximos` e `/api/public/<slug>/triagem-multimodal` estão com `@csrf_exempt` sem `verificar_e_registrar_limite_ip` nem CAPTCHA.
4. **`HIGH-04` — Residência de dados fora do Brasil (`us-west-2`):** o projeto Supabase atual e o deploy Vercel estão fora de São Paulo (`sa-east-1`), divergindo do requisito contratual/LGPD registrado em `render.yaml` e `docs/decisoes/0001-stack.md`.
5. **`HIGH-01` / `HIGH-05` — Provedores externos e crons não ativados:** e-mail transacional, SMS, WhatsApp BSP e IA externa ainda operam em modo `log`/local, e não há worker/cron agendado em produção para prazos, fila de notificações, `analitico.atualizar_camada_analitica()` e `gerar_boletim_semanal`.

---

## 5. Próximos Passos Prioritários

1. Rotacionar todas as credenciais de banco/API/admin e provisionar banco de **produção** separado em **São Paulo (`sa-east-1`)** (sem dados de seed).
2. Integrar `django-storages[s3]` ao bucket privado `anexos-ouvidoria` do Supabase Storage.
3. Adicionar rate limiting, validação de tamanho/tipo e CAPTCHA em `/api/public/<slug>/chamados-proximos` e `/api/public/<slug>/triagem-multimodal`.
4. Proteger `/admin/` (desabilitar em produção ou exigir allowlist + 2FA) e adicionar header `Content-Security-Policy`.
5. Ativar provedores reais em staging, configurar jobs agendados, rodar teste de carga controlado e reexecutar este **Pre-Production Quality Gate**.

---

## 6. Índice dos Relatórios Entregues

- [PRE-PRODUCTION-EXECUTIVE-SUMMARY.md](PRE-PRODUCTION-EXECUTIVE-SUMMARY.md)
- [PRE-PRODUCTION-TECHNICAL-AUDIT.md](PRE-PRODUCTION-TECHNICAL-AUDIT.md)
- [PRE-PRODUCTION-TEST-RESULTS.md](PRE-PRODUCTION-TEST-RESULTS.md)
- [PRE-PRODUCTION-SECURITY-REPORT.md](PRE-PRODUCTION-SECURITY-REPORT.md)
- [PRE-PRODUCTION-RISK-REGISTER.md](PRE-PRODUCTION-RISK-REGISTER.md)
- [PRE-PRODUCTION-REMEDIATION-PLAN.md](PRE-PRODUCTION-REMEDIATION-PLAN.md)
- [PRE-PRODUCTION-RELEASE-CHECKLIST.md](PRE-PRODUCTION-RELEASE-CHECKLIST.md)
