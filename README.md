# VOX.ia — Plataforma Inteligente de Ouvidoria e Gestão de Manifestações

*Toda voz importa.* Ouvidoria, e-SIC/LAI e canal de denúncias com IA, da IA4ALL.

Ouvidoria, e-SIC (LAI) e atendimento ao cidadão, multi-órgão, para prefeituras e câmaras.
Especificação em [`docs/SPEC.md`](docs/SPEC.md). Regras para agentes em [`AGENTS.md`](AGENTS.md).

Stack: Django 5.2 LTS · Postgres (Supabase, São Paulo) · Tailwind · HTMX + Alpine.js · FastAPI (IA) · Docker/Render.

## Preparar o Mac (uma vez)

```bash
brew install uv node@22 git gh
brew install --cask orbstack        # Docker leve para Mac (ou Docker Desktop)
git clone git@github.com:<seu-usuario>/ouvidoria-saas.git && cd ouvidoria-saas
cp .env.example web/.env            # ajuste se precisar
```

## Rodar local

```bash
docker compose up -d                        # Postgres
cd web
uv sync                                     # instala Python 3.12 e dependências
uv run python manage.py migrate
uv run python manage.py createsuperuser     # acesso ao /admin
npm install && npm run css                  # Tailwind (use css:watch enquanto desenvolve)
uv run python manage.py runserver           # http://localhost:8000  e  /health
```

Serviço de IA (opcional na E0):

```bash
cd services/ia && python3.12 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
.venv/bin/uvicorn app.main:app --reload --port 8001     # http://localhost:8001/health
```

## Antes de abrir PR

```bash
cd web && uv run ruff check . && uv run ruff format --check . && uv run pytest -q \
  && uv run python manage.py makemigrations --check --dry-run
```

## Publicar

- **Banco de teste:** projeto Supabase na região São Paulo; use a connection string do pooler (modo session,
  `?sslmode=require`) como `DATABASE_URL`. As migrações rodam no start do container.
- **Aplicação:** no Render, *New → Blueprint* apontando para este repositório (`render.yaml`).
- **Imagens multi-arquitetura (Mac ARM → Render x86):**
  `docker buildx build --platform linux/amd64,linux/arm64 -t ouvidoria-web web`

## Requisitos

Os requisitos verificáveis ficam em `openspec/` (uma mudança por entrega, códigos `RF-`/`RN-`/`RNF-` e cenários dado/quando/então). Fluxo com IBM Bob e OpenCode na decisão `docs/decisoes/0005-openspec-bob-opencode.md`. Rastreabilidade em `docs/rastreabilidade.md`.
