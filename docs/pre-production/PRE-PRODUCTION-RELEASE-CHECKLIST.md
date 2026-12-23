# PRE-PRODUCTION RELEASE CHECKLIST — VOX.ia

Use este checklist para autorizar a mudança de **NO-GO** para **GO** antes de liberar para cidadãos e órgãos reais.

## 1. Qualidade e Código (já verificados nesta rodada)
- [x] `ruff check .` e `ruff format --check .` sem erros (`185` arquivos formatados)
- [x] `makemigrations --check --dry-run` sem pendências
- [x] `openspec validate --all --strict` aprovado (`24 passed, 0 failed`)
- [x] `web/` `pytest -q` aprovado (`163 passed, 0 failed`)
- [x] `services/ia` `pytest -q` aprovado (`3 passed, 0 failed`)
- [x] `pip-audit` (`0` CVEs) e `npm audit` (`0` vulnerabilidades)
- [x] `manage.py check --deploy --fail-level WARNING` sem erros (`security.W021` silenciado)
- [x] Nenhum `.env` versionado no Git

## 2. Bloqueadores de Go-Live (P0 — obrigatórios)
- [ ] **Credenciais rotacionadas** (`CRIT-01`): Postgres, Supabase keys, `SECRET_KEY` e senha `admin`
- [ ] **Banco de produção em São Paulo (`sa-east-1`)** provisionado e limpo, sem `seed_vila_esperanca` (`HIGH-04`, `LOW-01`)
- [ ] **Storage privado persistente** (S3 / Supabase Storage `anexos-ouvidoria`) configurado e testado (`CRIT-02`) — _backend S3 implementado em código via `STORAGE_BUCKET_NAME`; pendente ativar variáveis e bucket no ambiente de produção_
- [x] **Rate limiting + anti-abuso** aplicados em `/api/public/<slug>/chamados-proximos` e `/api/public/<slug>/triagem-multimodal` (`HIGH-03`) — _limite de IP, payload (16 KB), áudio (10 MB) e CAPTCHA cobertos por testes_

## 3. Segurança, Operação e Integrações (P1)
- [ ] **Provedores reais homologados**: SMTP, SMS (se contratado), WhatsApp BSP com `WHATSAPP_WEBHOOK_SECRET` e IA externa (`HIGH-01`)
- [x] **Header `Content-Security-Policy` (CSP)** ativo sem violações no console (`HIGH-02`) — _CSP + `Permissions-Policy` via `SegurancaHeadersEAdminMiddleware` e JS inline extraído para `web/static/js/`_
- [ ] **Jobs/crons agendados** ativos (prazos, notificações, `analitico.atualizar_camada_analitica()`, `gerar_boletim_semanal`) (`HIGH-05`)
- [x] **`/admin/` protegido** por 2FA/allowlist ou desativado em produção (`MED-04`) — _TOTP obrigatório em `DEBUG=False` + kill switch `ADMIN_ENABLED=0` cobertos por testes_
- [ ] **Sonda HTTP/TLS e auditoria de schema no banco de produção** concluídas (`MED-01`)

## 4. Escalabilidade e Continuidade (P2)
- [ ] Teste de carga controlado aprovado e estratégia de pooler confirmada (`MED-03`) — _`conn_max_age=0` em ambiente `VERCEL` já implementado em `settings.py`; pendente teste de carga_
- [ ] Observabilidade (Sentry/monitor `/health`) ativa e backup/restore testado (`LOW-02`)
- [ ] Aprovação explícita de produto/segurança registrada para **GO**

---

**Status atual:** **NO-GO** (itens de código P0/P1 concluídos; restam 3 bloqueadores operacionais P0: rotação de credenciais, banco `sa-east-1` limpo e bucket S3/Supabase Storage ativo em produção).
