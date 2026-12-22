# Roteiro de Demonstração — Prefeitura de Vila Esperança (PoC ≤ 60 min)

Este roteiro conduz a demonstração completa do MVP do VOX.ia usando o ambiente sintético da **Prefeitura de Vila Esperança** (`slug="vila-esperanca"`, 12 setores, 40 assuntos, 300 manifestações distribuídas em 6 meses).

## Preparação (antes da sessão)

```bash
cd web
uv run python manage.py migrate
uv run python manage.py seed_vila_esperanca
uv run python manage.py runserver
```

Credenciais fictícias de demonstração (senha definida por `SEED_SENHA_PADRAO`, padrão `VoxDev#2026local`):
- **Admin do órgão (TOTP):** `admin_ve`
- **Ouvidor (TOTP):** `ouvidor_ve`
- **Gestor:** `gestor_ve`
- **Autoridade de Recurso LAI:** `autoridade_ve`
- **Respondente (Secretaria de Saúde):** `respondente_ve`

## Sequência sugerida (55 minutos)

1. **00–10 min · Portal do Cidadão (`/vila-esperanca/`)**
   - Mostrar identidade visual parametrizada, barra de acessibilidade (alto contraste, fonte, VLibras) e responsividade em 360px.
   - Registrar uma manifestação **anônima** e uma **identificada** (com aceite LGPD e CEP).
   - Consultar pelo protocolo + código de acesso gerado.
2. **10–25 min · Painel do Ouvidor e Tramitação (`/painel/fila`)**
   - Filtrar a fila com 300 registros por status, tipo, assunto, setor e semáforo de prazo.
   - Abrir uma manifestação, mostrar linha do tempo imutável, máscara de dados pessoais para o setor e reclassificação preservando a classificação original.
   - Encaminhar para unidade interna/ente externo com despacho e prazo próprio; registrar mensagem interna.
3. **25–35 min · Prazos Legais e Recursos LAI (`/painel/recursos`)**
   - Demonstrar prorrogação única com justificativa, suspensão por complementação e semáforo de SLA.
   - Interpor recurso LAI de 1ª instância no portal e decidir pela autoridade de recurso no painel.
4. **35–42 min · Notificações e Pesquisa de Satisfação (`/painel/notificacoes`)**
   - Exibir fila transacional com histórico de tentativas/falhas e edição de modelo de e-mail por órgão.
   - Responder pesquisa de satisfação pelo link único e reabrir o mesmo link mostrando avaliação registrada sem edição.
5. **42–50 min · Camada Analítica e Relatórios (`/painel/relatorios`)**
   - Filtrar o semestre de Vila Esperança, mostrar indicadores por tipo, assunto, setor, canal e bairro, além de integridade.
   - Salvar um painel parametrizado, exportar CSV/XLSX/DOCX/PDF, gerar **Dados Abertos** sem dado pessoal e emitir em 1 clique o **Relatório Anual (Lei 13.460/2017, art. 15)** em PDF.
6. **50–55 min · Migração CSV, LGPD e Encerramento (`/painel/migracao`)**
   - Importar CSV contendo linhas válidas e linha sem data; mostrar relatório de recusadas com motivo.
   - Demonstrar exportação de dados do titular (LGPD), rotina de retenção/anonimização e geração do pacote completo ZIP + protocolo de exclusão comprovada com Termo em PDF.
