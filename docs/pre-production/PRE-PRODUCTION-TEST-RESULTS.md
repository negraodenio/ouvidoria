# PRE-PRODUCTION TEST RESULTS — VOX.ia

**Data:** 23/12/2026  
**Commit avaliado:** `f798daa`

---

## Resumo Consolidado

| # | Verificação | Ferramenta / Comando | Resultado | Detalhe / Evidência |
|---|---|---|---|---|
| 1 | Lint Python (`web/`) | `uv run ruff check .` | **PASS** | `All checks passed!` (exit `0`) |
| 2 | Formatação Python (`web/`) | `uv run ruff format --check .` | **PASS** | `185 files already formatted` (exit `0`) |
| 3 | Consistência de migrações | `manage.py makemigrations --check --dry-run` | **PASS** | `No changes detected` (exit `0`) |
| 4 | Validação de especificações | `openspec validate --all --strict` | **PASS** | `Totals: 24 passed, 0 failed` (exit `0`) |
| 5 | Checagem de segurança Django | `manage.py check --deploy --fail-level WARNING` | **PASS** | `System check identified no issues (1 silenced).` (`security.W021`) |
| 6 | CVE scan Python (`web/`) | `uv run pip-audit --progress-spinner off` | **PASS** | `No known vulnerabilities found` (exit `0`) |
| 7 | CVE scan Node (`web/`) | `npm audit --json` | **PASS** | `info: 0, low: 0, moderate: 0, high: 0, critical: 0, total: 0` |
| 8 | Verificação de `.env` no Git | `git ls-files \| Select-String "\.env"` | **PASS** | Apenas `.env.example` versionado |
| 9 | Suíte `services/ia` | `cd services/ia; uv run pytest -q` | **PASS** | **`3 passed in 0.44s`** (`0` falhas, `0` ignorados) |
| 10 | Suíte completa `web/` (Unit + Integração + RLS + Schema + API + E2E Playwright) | `cd web; uv run pytest -q` | **PASS** | **`163 passed in 203.89s (0:03:23)`** (`0` falhas, `0` ignorados) |
| 11 | Busca estática XSS (`mark_safe` / `\|safe`) | `Select-String` em `*.py` e `*.html` | **PASS** | `0` ocorrências |
| 12 | Busca estática `@csrf_exempt` | `Select-String` em `*\*.py` | **ATENÇÃO** | `10` endpoints (`2` novos em `geointeligencia/views.py` sem rate limit/CAPTCHA) |
| 13 | Sonda HTTP/TLS ao vivo (`ouvidoria-lemon.vercel.app`) | `Invoke-WebRequest` | **BLOCKED** | Timeout de rede local (`TIMEOUT_OR_ERR`) nesta rodada |
| 14 | Auditoria ao vivo de catálogo no Supabase | `showmigrations --plan` / `verificacoes_schema` | **BLOCKED** | `Connection timed out (10060)` para `aws-0-us-west-2.pooler.supabase.com:5432` |
| 15 | Ferramentas externas (`semgrep`, `trivy`, `gitleaks` local, `OWASP ZAP`) | — | **Não validado** | `gitleaks` configurado no CI (`.github/workflows/ci.yml:80-88`); demais não instaladas localmente |
| 16 | Testes de carga / concorrência | — | **Não validado** | Requer ambiente de staging autorizado |
| 17 | Cobertura de código (`coverage.py`) | — | **Não validado** | Plugin `pytest-cov` não configurado no `pyproject.toml` |

---

## Observações de Execução
- Em execução anterior imediata após o deploy da E12 (`237b924`) e UI (`f798daa`), os endpoints `https://ouvidoria-lemon.vercel.app/`, `/health`, `/vila-esperanca/mapa` e `/static/img/hero-vox-ia.jpg` responderam `200 OK`; nesta reexecução automatizada houve timeout de rede de saída do ambiente local, razão pela qual os itens 13 e 14 estão marcados rigorosamente como **BLOCKED**.
- Todos os `163` testes em `web/` e `3` testes em `services/ia` passaram sem nenhuma modificação ou desativação de regra.
