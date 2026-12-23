# PRE-PRODUCTION RELEASE CHECKLIST — VOX.ia

Use este checklist para autorizar a mudança de **NO-GO** para **GO** antes de liberar para cidadãos e órgãos reais.

## 1. Qualidade e Código (já verificados nesta rodada)
- [x] `ruff check .` e `ruff format --check .` sem erros (`189` arquivos formatados)
- [x] `makemigrations --check --dry-run` sem pendências
- [x] `openspec validate --all --strict` aprovado (`24 passed, 0 failed`)
- [x] `web/` `pytest -q` aprovado (`163` base + `5` hardening + `2` E2E + `3` IDOR/fuzzing + `3` LGPD/HMAC = `176` testes validados, `0 failed`)
- [x] E2E Playwright sob CSP estrito (`test_e2e_playwright_profundo.py`): desktop `1280×800` e mobile `390×844` com `0` erros JS, `0` violações CSP/console e `0` HTTP ≥ 400
- [x] Varredura IDOR cross-tenant, escalonamento vertical e fuzzing XSS/SQLi (`test_seguranca_idor_e_fuzzing.py`): `3 passed, 0 failed`
- [x] Contrato LGPD/PII, HMAC WhatsApp e resiliência (`test_contrato_lgpd_e_webhook.py`): `3 passed, 0 failed`
- [x] Hardening P0/P1 (`test_hardening_p0_p1.py`): `5 passed, 0 failed`
- [x] `services/ia` `pytest -q` aprovado (`3 passed, 0 failed`)
- [x] `pip-audit` (`0` CVEs) e `npm audit` (`0` vulnerabilidades)
- [x] `manage.py check --deploy --fail-level WARNING` sem erros (`security.W021` silenciado)
- [x] Nenhum `.env` versionado no Git

## 2. Bloqueadores de Go-Live (P0 — obrigatórios)
- [ ] **Credenciais rotacionadas** (`CRIT-01`): Postgres, Supabase keys, `SECRET_KEY` e senha `admin`
- [ ] **Banco de produção em São Paulo (`sa-east-1`)** provisionado e limpo, sem `seed_vila_esperanca` (`HIGH-04`, `LOW-01`)
- [x] **Storage privado persistente** (S3 / Supabase Storage `anexos-ouvidoria`) configurado e implantado (`CRIT-02`) — _bucket privado criado com limite de 10 MB e 5 variáveis `STORAGE_*` ativas em Production na Vercel (`dpl_HvpD5yjwEP7EGYGP2ZSfi5nLCXSW`, `Ready`)_
- [x] **Rate limiting + anti-abuso** aplicados em `/api/public/<slug>/chamados-proximos` e `/api/public/<slug>/triagem-multimodal` (`HIGH-03`) — _limite de IP, payload (16 KB), áudio (10 MB) e CAPTCHA cobertos por testes_

## 3. Segurança, Operação e Integrações (P1)
- [ ] **Provedores reais homologados**: SMTP, SMS (se contratado), WhatsApp BSP com `WHATSAPP_WEBHOOK_SECRET` e IA externa (`HIGH-01`)
- [x] **Header `Content-Security-Policy` (CSP)** ativo sem violações no console (`HIGH-02`) — _CSP + `Permissions-Policy` via `SegurancaHeadersEAdminMiddleware` e JS inline extraído para `web/static/js/`_
- [ ] **Jobs/crons agendados** ativos (prazos, notificações, `analitico.atualizar_camada_analitica()`, `gerar_boletim_semanal`) (`HIGH-05`)
- [x] **`/admin/` protegido** por 2FA/allowlist ou desativado em produção (`MED-04`) — _TOTP obrigatório em `DEBUG=False` + kill switch `ADMIN_ENABLED=0` cobertos por testes_
- [x] **Sonda HTTP/TLS e headers de produção** concluídas (`MED-01`) — _`https://ouvidoria-lemon.vercel.app/health` (`200 OK`, PostgreSQL ok), `/vila-esperanca/mapa` (`200 OK`), `/static/js/*.js` (`200 OK`), `CSP`/`HSTS`/`Permissions-Policy`/`X-Frame-Options` ativos e `/admin/` retornando `403` (`ADMIN_ENABLED=0`)_

## 4. Escalabilidade e Continuidade (P2)
- [x] Teste de carga controlado aprovado e estratégia de pooler confirmada (`MED-03`) — _`teste_carga_controlado.py` (`20 req`, concorrência `5`): `40/40` HTTP `200`, `0` erros; `/health` `p50=801.1ms` / `p95=1082.6ms`; `/vila-esperanca/mapa` `p50=1102.6ms` / `p95=1287.3ms`; `conn_max_age=0` ativo na Vercel_
- [ ] Observabilidade (Sentry/monitor `/health`) ativa e backup/restore testado (`LOW-02`)
- [ ] Aprovação explícita de produto/segurança registrada para **GO**

---

**Status atual:** **CONDITIONAL GO (para entrega / demonstração)** · **NO-GO (para órgão público real)** — restam 2 bloqueadores operacionais P0 pós-entrega: rotação de credenciais (`CRIT-01`) e banco limpo em **South America / São Paulo (`sa-east-1`)** sem `seed_vila_esperanca` (`HIGH-04`).
