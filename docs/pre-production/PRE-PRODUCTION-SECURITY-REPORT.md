# PRE-PRODUCTION SECURITY REPORT — VOX.ia

**Referência:** OWASP Top 10 (2021) + LGPD (Lei 13.709/2018) + Lei 13.608/2018  
**Nota:** Nenhuma credencial, senha, chave ou token é reproduzido neste relatório.

---

## Resumo por Categoria OWASP

| Categoria | Status | Evidência / Observação |
|---|---|---|
| **A01 — Broken Access Control** | **Atenção (MEDIUM)** | Isolamento multi-órgão em duas camadas (`OrgaoManager` + RLS `ouvidoria_app`) e sigilo de comissão (`RN-DEN-01`) cobertos por testes. Porém, `/admin/` (`web/config/urls.py:160`) não impõe o fluxo TOTP customizado (`RF-ACE-04`). |
| **A02 — Cryptographic Failures** | **Falha (CRITICAL)** | Senhas usam hash padrão Django; webhook usa `hmac.compare_digest`; `SECURE_SSL_REDIRECT`/`HSTS`/`SECURE_COOKIE` ativos com `DEBUG=0`. Contudo, credenciais de homologação (`SUPABASE_SERVICE_ROLE_KEY`, senha do Postgres e senha do `admin`) foram compartilhadas durante o setup e precisam ser **rotacionadas** (`CRIT-01`). |
| **A03 — Injection (SQLi / XSS)** | **Aprovado** | `0` ocorrências de `mark_safe` ou `\|safe`; todas as chamadas `cursor.execute` analisadas são parametrizadas (`%s`) ou comandos fixos internos (`RESET ROLE`, `SET LOCAL TRANSACTION READ ONLY`). |
| **A04 — Insecure Design** | **Falha (HIGH)** | Endpoints públicos E12 (`api_public_chamados_proximos` e `api_public_triagem_multimodal` em `web/geointeligencia/views.py:177,215`) são `@csrf_exempt` sem rate limiting nem CAPTCHA (`HIGH-03`). |
| **A05 — Security Misconfiguration** | **Falha (HIGH)** | Ausência de header `Content-Security-Policy` (CSP) (`HIGH-02`); `FileSystemStorage` ativo em vez de bucket privado S3/Supabase (`CRIT-02`); `security.W021` (HSTS preload) silenciado até definição de domínio próprio. |
| **A06 — Vulnerable Components** | **Aprovado** | `pip-audit`: `0` CVEs conhecidas. `npm audit`: `0` vulnerabilidades. |
| **A07 — Auth & Session Failures** | **Atenção** | TOTP obrigatório implementado para `OUVIDOR` e `ADMIN_ORGAO` em `/login`; bloqueio de sessão e recuperação de senha com token de uso único. Falta estender 2FA/allowlist ao `/admin/` (`MED-04`). |
| **A08 — Data Integrity** | **Aprovado** | `tramites`, `auditoria` e `acessos_dados_pessoais` com triggers de imutabilidade e `REVOKE UPDATE, DELETE` para `ouvidoria_app`; webhook WhatsApp exige assinatura HMAC-SHA256. |
| **A09 — Logging & Monitoring** | **Atenção (LOW)** | `health` não vaza detalhes do driver de banco ao cliente e telefones em SMS/WhatsApp são mascarados (`***XXXX`). Falta centralização de logs/alertas (Sentry/SIEM) (`LOW-02`). |
| **A10 — SSRF** | **Aprovado** | Nenhuma chamada HTTP arbitrária controlada por URL fornecida pelo usuário foi identificada nos fluxos auditados. |

---

## Avaliação Específica de Privacidade / LGPD
- **Mascaramento para IA (`RNF-IA-03`):** CPF, CNPJ, e-mail e telefone são substituídos por marcadores antes da classificação (`web/ia/servicos.py` e `services/ia/app/mascaramento.py`).
- **Sigilo de denúncias (`RN-DEN-01`, `RN-DEN-02`, `RF-GEO-01/02/08`):** denúncias ficam excluídas de chamados próximos, do mapa público de transparência e de evidências públicas antes/depois.
- **Residência de dados (`HIGH-04`):** divergência crítica de governança — o banco Supabase atual (`aws-0-us-west-2`) e o edge Vercel (`cdg1`/`iad1`) operam fora do Brasil, em desacordo com a premissa arquitetural de São Paulo (`sa-east-1`).

---

## Auditoria de `@csrf_exempt`
Foram encontrados **10** decoradores `@csrf_exempt`:
- `web/whatsapp/views.py:25` — protegido por HMAC-SHA256 obrigatório (`RNF-WPP-01`).
- `web/manifestacoes/views_api.py` (6 endpoints) — verificar que cada endpoint de escrita aplica rate limiting/CAPTCHA ou validação de protocolo + código.
- `web/notificacoes/views.py:114` — protegido por token único de pesquisa.
- `web/geointeligencia/views.py:177,215` — **sem** rate limiting nem CAPTCHA (**corrigir em `HIGH-03`**).
