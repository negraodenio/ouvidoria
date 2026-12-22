# Tasks

> **Pré-requisito de governança (`AGENTS.md`):** antes de executar as tarefas que criam migrações, alteram RLS/objetos no Postgres ou adicionam dependências (`2.1`, `2.2`, `4.2`), confirmar aprovação explícita conforme listado em `design.md` (*Approvals Required*).

## 1. Testes de aceite primeiro (ATDD / TDD)

- [x] 1.1 Transformar todos os 18 cenários (`#### Scenario`) dos 16 requisitos de `openspec/changes/e2-portal-cidadao/specs/portal-cidadao/spec.md` (`RF-POR-01` a `RF-POR-16`) em testes automatizados que falham em `web/manifestacoes/tests/test_aceite_e2_*.py`, cada um citando o código do requisito; verificar com `uv run pytest -q` em `web/` que todos os 18 cenários são coletados e falham antes da implementação.

## 2. App `manifestacoes`, modelagem 3FN, RLS e triggers

- [x] 2.1 *(Requer aprovação de novo app e migração)* Criar o app Django `web/manifestacoes/`, registrar em `INSTALLED_APPS`, modelar `TermoLgpdVersao`, `Solicitante`, `SolicitanteContato`, `SequenciaProtocolo`, `Manifestacao`, `ValorCampoFormulario`, `Tramite`, `Anexo`, `UploadAssinado` e `LimiteRequisicaoIp` em 3FN estrita com `db_table_comment`, `db_comment` em todas as colunas, constraints de integridade (`RN-POR-02`, `RN-POR-03`, `RF-POR-06`) e gerar/aplicar `manifestacoes/migrations/0001_initial.py` (`RNF-DAD-01`, `RNF-DAD-02`, `RNF-DAD-03`); verificar com `migrate`, `makemigrations --check --dry-run` e os testes de schema de `nucleo`.
- [x] 2.2 *(Requer aprovação de migração e RLS)* Criar e aplicar `manifestacoes/migrations/0002_rls_triggers_funcoes.py` (`RunSQL`) com `ENABLE/FORCE ROW LEVEL SECURITY` e políticas para `ouvidoria_app`, função `manifestacoes_gerar_protocolo`, view `vw_solicitantes_mascarados`, triggers de auditoria e imutabilidade em `manifestacoes` e `tramites` e comentários em todas as views/funções (`RN-ACE-01`, `RN-ACE-03`, `RN-CFG-03`, `RF-POR-01`, `RN-POR-02`, `RNF-DAD-02`); verificar com testes reais de isolamento RLS e atualização de `docs/glossario-dados.md`.

## 3. Registro, identificação, PF/PJ, LGPD e consulta segura

- [x] 3.1 Implementar `manifestacoes/validadores.py` (validação de CPF/CNPJ, tipo obrigatório sem valor padrão e com definições legais, bloqueio de LAI anônima, validação de anexos por magic bytes e limite de 10 MB) e `manifestacoes/servicos_solicitante.py` (PF/PJ, cifragem de CPF + `cpf_hash`, busca de recorrente por nome/CPF/CNPJ/telefone, mascaramento sigiloso para setores) (`RN-POR-02`, `RN-POR-03`, `RF-POR-06`, `RF-POR-11`, `RF-POR-12`, `RN-POR-14`); verificar com os testes de aceite correspondentes.
- [x] 3.2 Implementar `manifestacoes/servicos.py` (geração atômica de protocolo + código de acesso em hash + envio de e-mail, registro de aceite LGPD com data/hora/versão, consulta segura por protocolo + código sem enumeração e envio de complementação retomando análise e prazo) (`RF-POR-01`, `RN-POR-02`, `RF-POR-04`, `RF-POR-05`, `RN-POR-07`); verificar com os testes de aceite correspondentes.

## 4. Endereço separado, geolocalização reversa, anexos e proteção pública

- [x] 4.1 Implementar `manifestacoes/servicos_geo.py` separando endereço do solicitante do local da ocorrência (`RF-POR-13`) e realizando geocodificação reversa local no banco com validação de precisão (recusando precisão > 100 m e devolvendo confirmação legível quando válida) (`RF-POR-16`); verificar com os testes de `RF-POR-13` e `RF-POR-16`.
- [x] 4.2 *(Requer aprovação de dependências `django-storages` e `boto3`)* Implementar `manifestacoes/servicos_anexos.py` (emissão de URL assinada, validação de conteúdo real/10 MB e integração S3/Supabase Storage sem gravação local em produção) e `manifestacoes/protecao.py` (limite de 20 requisições por IP em 10 minutos com HTTP 429 e captcha plugável) (`RF-POR-06`, `RNF-POR-08`, `RNF-PLA-04`); verificar com os testes de `RF-POR-06` e `RNF-POR-08`.

## 5. Portal do cidadão, rotas API e acessibilidade ponta a ponta

- [x] 5.1 Implementar formulários, views/rotas públicas (`/{slug}/`, `/{slug}/nova`, `/{slug}/confirmacao`, `/{slug}/consultar`, `/{slug}/complementar`, `/{slug}/carta`) e endpoints API (`/api/public/{slug}/manifestacoes`, `/api/public/{slug}/consulta`, `/api/public/{slug}/manifestacoes/{protocolo}/complemento`, `/api/public/{slug}/anexos/upload-url`, `/api/solicitantes/buscar`) com templates usando apenas `base_portal.html`, componentes do kit e identidade do órgão (`RF-POR-01` a `RF-POR-16`, `RNF-VIS-01`); verificar com testes de views e fluxos completos.
- [x] 5.2 Implementar teste Playwright ponta a ponta do fluxo de registro navegando somente por teclado, em largura 360 px e com `axe-core` sem violações (`RNF-POR-09`, `RNF-VIS-01`), registrar models no Admin, atualizar `seed_desenvolvimento` e executar toda a suíte de verificação (`ruff`, `makemigrations --check`, `pytest -q` contra Postgres, `npm run css`, `check --deploy`, `gerar_glossario_dados`, `openspec validate --all --strict`).

## Workflow follow-up

- Submeter o PR da E2 para revisão do agente `revisor` (OpenCode) conforme `AGENTS.md`.
- Apresentar a demonstração da E2 e aguardar aceite explícito antes de arquivar a mudança (`openspec-archive-change`) e iniciar a E3 (`e3-painel-tramitacao`).
