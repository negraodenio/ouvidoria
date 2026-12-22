# Comece aqui – VOX.ia no seu Mac

> Leia primeiro `docs/kit-completo-denio.md`: papéis, negócio, produto, roteiro e checklist.

Passo a passo do zero até o Bob planejar a E1. Leva cerca de 1 hora.

## 1. Instalar as ferramentas (uma vez só)

Abra o Terminal e rode, uma linha por vez:

```bash
# Homebrew (se ainda não tiver)
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"

# Git, GitHub CLI, Node e uv (gerenciador de Python)
brew install git gh node uv

# Python 3.12 pelo uv
uv python install 3.12

# Docker Desktop (para o Postgres local)
brew install --cask docker

# OpenSpec (requisitos)
npm install -g @fission-ai/openspec@2.2.0
```

Depois instale os agentes:
- **IBM Bob:** baixe em https://bob.ibm.com e entre com a sua conta.
- **OpenCode:** `brew install opencode` (ou veja https://opencode.ai).

Abra o Docker Desktop uma vez para ele iniciar.

## 2. Descompactar e subir para o GitHub

```bash
cd ~/Projetos            # ou a pasta onde você guarda projetos
unzip ~/Downloads/ouvidoria-saas.zip
cd ouvidoria-saas

gh auth login            # entre na sua conta do GitHub
git init && git add -A && git commit -m "Base do VOX.ia"
gh repo create ouvidoria-saas --private --source=. --push
```

Convide o Denio: `gh repo edit --add-collaborator <usuario-do-denio>` ou pelo site do GitHub
(Settings → Collaborators).

Proteja a `main` no GitHub (Settings → Branches → Add rule): exigir PR e CI verde antes do merge.

## 3. Rodar no seu Mac

```bash
cp .env.example web/.env          # nunca commitar o .env
docker compose up -d              # sobe o Postgres local

cd web
uv sync
npm install && npm run css
uv run python manage.py migrate
uv run python manage.py runserver
```

Abra no navegador:
- http://localhost:8000/health → tem que responder `ok`
- http://localhost:8000/componentes → kit visual
- http://localhost:8000/prototipos/fila → protótipo da fila

Testes: `uv run pytest -q` (11 passando).

## 4. Nuvem (fecha a E0)

1. **Supabase:** crie um projeto de teste na região **São Paulo**. Copie a connection string do pooler (modo session, com `?sslmode=require`)
   para o `web/.env` (`DATABASE_URL`) e para os segredos do Render.
2. **Render:** New → Blueprint → escolha o repositório. Ele lê o `render.yaml` sozinho. Preencha as variáveis
   que ele pedir (as mesmas do `.env.example`).
3. Faça um push na `main` e confira: CI verde no GitHub e `/health` respondendo no endereço do Render.

## 5. Começar a E1 com o Bob

1. Abra a pasta `ouvidoria-saas` no IBM Bob.
2. Mude para o **modo Plan** e peça:
   > Leia AGENTS.md e openspec/changes/e1-orgaos-acesso/. Gere design.md e tasks.md dessa mudança.
   > Não escreva código.
3. Me mande o `design.md` e o `tasks.md` gerados. Eu reviso e você aprova antes de o Bob implementar.

## 6. Mandar para o Denio

Mande o link do repositório e o arquivo `docs/kit-ia-denio.md`. Ele começa pelo checklist do fim do kit.

## Onde está cada coisa

| Arquivo | Para quê |
| --- | --- |
| `docs/SPEC.md` | A especificação completa |
| `openspec/changes/` | Os requisitos de cada entrega (E0 a E11) |
| `docs/rastreabilidade.md` | Lista de todos os requisitos com a fase de cada um |
| `docs/decisoes/` | Por que escolhemos cada coisa |
| `AGENTS.md` | Regras que o Bob e o OpenCode seguem |
| `docs/kit-ia-denio.md` | Instruções da trilha de IA |
