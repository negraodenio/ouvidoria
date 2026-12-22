# Tasks

> **Pré-requisito de governança (`AGENTS.md`):** antes de executar as tarefas que criam migrações, alteram RLS/papéis ou adicionam dependências (`2.2`, `3.2`, `4.3`, `6.1`), confirmar aprovação explícita conforme listado em `design.md` (*Approvals Required*).

## 1. Testes de aceite primeiro (ATDD / TDD)

- [x] 1.1 Transformar todos os 24 cenários (`#### Scenario`) dos 20 requisitos de `openspec/changes/e1-orgaos-acesso/specs/` (`RN-ACE-01` a `RF-ACE-07`, `RF-CFG-01` a `RF-CFG-05`, `RF-UNI-01` a `RN-UNI-03`, `RNF-DAD-01` a `RNF-DAD-04`, `RNF-VIS-01`) em testes automatizados que falham em `web/nucleo/tests/test_aceite_e1_*.py`, cada um citando o código do requisito; verificar com `uv run pytest -q` em `web/` que todos os cenários são coletados e falham antes da implementação.

## 2. Modelo de dados 3FN, comentários e endereços

- [x] 2.1 Criar os models geográficos (`UF`, `Municipio`, `Bairro`, `Endereco`, `Regiao`) com comentários no banco e implementar `nucleo/servicos_endereco.py` (`buscar_ou_criar_endereco` com preservação do CEP de 8 dígitos com zero à esquerda e reutilização de endereço existente) (`RNF-DAD-01`, `RNF-DAD-02`, `RNF-DAD-04`); verificar com os testes de `RNF-DAD-04`.
- [x] 2.2 *(Requer aprovação de migração e papéis)* Criar os models de negócio e acesso em `web/nucleo/models.py` (`Orgao`, `OrgaoConfiguracao`, `StatusExibicao`, `Unidade`, `Assunto`, `CampoFormulario`, `CampoFormularioOpcao`, `Feriado`, `Pessoa`, `Lotacao`, `DispositivoTotp`, `CodigoRecuperacaoTotp`, `BloqueioLogin`, `TokenRedefinicaoSenha`, `Auditoria`) em 3FN estrita com `db_table_comment` e `db_comment` em todos os campos, gerar `nucleo/migrations/0001_initial.py` e aplicar no Postgres local (`RN-ACE-01`, `RN-ACE-02`, `RN-ACE-03`, `RF-ACE-04` a `RF-ACE-07`, `RF-CFG-01` a `RF-CFG-05`, `RF-UNI-01` a `RN-UNI-03`, `RNF-DAD-01`, `RNF-DAD-02`); verificar com `uv run python manage.py migrate` e `makemigrations --check --dry-run`.
- [x] 2.3 Implementar o comando `gerar_glossario_dados` (gerando `docs/glossario-dados.md` a partir do `pg_catalog`) e os testes automatizados que inspecionam o `pg_catalog` para reprovar colunas/objetos sem comentário e colunas JSON fora das exceções da decisão `0006` (`RNF-DAD-01`, `RNF-DAD-02`, `RNF-DAD-03`); verificar que os testes de `RNF-DAD-01` a `RNF-DAD-03` passam e o arquivo `docs/glossario-dados.md` é gerado.

## 3. Isolamento multi-órgão (Manager + RLS) e Auditoria no Postgres

- [x] 3.1 Implementar contexto da requisição (`nucleo/contexto.py`), `OrgaoManager`/`OrgaoQuerySet` com comportamento *fail-closed* e `OrgaoMiddleware` configurando `set_config('app.orgao_id', ..., true)` e `app.user_id`/`app.ip` por transação (`RN-ACE-01`, `RN-ACE-03`); verificar com testes unitários de manager e middleware.
- [x] 3.2 *(Requer aprovação de migração e RLS)* Criar `nucleo/migrations/0002_rls_triggers_comentarios.py` (`RunSQL`) com papel `ouvidoria_app` (`NOBYPASSRLS`), `ENABLE/FORCE ROW LEVEL SECURITY` + políticas em todas as tabelas multi-órgão, função `nucleo_registrar_tentativa_cruzada`, triggers de auditoria `nucleo_auditar_alteracao` / `nucleo_impedir_alteracao_auditoria`, trigger `nucleo_impedir_edicao_registro_imutavel` e `COMMENT ON` para funções (`RN-ACE-01`, `RN-ACE-03`, `RN-CFG-03`, `RNF-DAD-02`); verificar com os testes reais de leitura/gravação cruzada no Postgres e auditoria antes/depois.

## 4. Papéis, Autenticação segura e Sessão

- [x] 4.1 Implementar matriz centralizada de autorização por papel em `nucleo/permissoes.py` cobrindo `cidadao`, `ouvidor`, `respondente`, `autoridade_recurso`, `gestor`, `admin_orgao` e `respondente_externo` (`RN-ACE-02`); verificar com o teste de `RN-ACE-02` (respondente bloqueado para prorrogar prazo, permitido apenas solicitar).
- [x] 4.2 Implementar fluxos de login, bloqueio por 5 tentativas erradas por 15 minutos (`RF-ACE-05`), `InatividadeMiddleware` com expiração configurável pelo órgão (`RF-ACE-06`) e redefinição de senha por token de uso único válido por até 1 hora (`RF-ACE-07`), utilizando apenas componentes do kit em `web/templates/componentes/` (`RNF-VIS-01`); verificar com os testes de `RF-ACE-05`, `RF-ACE-06` e `RF-ACE-07`.
- [x] 4.3 *(Requer aprovação de dependências `pyotp` e `segno`)* Implementar configuração obrigatória de TOTP para `admin_orgao` e `ouvidor` (opcional para os demais) e consumo único de códigos de recuperação (`RF-ACE-04`); verificar com os testes de `RF-ACE-04`.

## 5. Configuração do órgão, Unidades e Pessoas

- [x] 5.1 Implementar serviços de negócio em `nucleo/servicos_configuracao.py` para renomeação de `StatusExibicao` (`RF-CFG-01`), formulário configurável com condição por tipo/público/assunto e bloqueio de remoção dos campos legais fixos (`RF-CFG-02`), contrato de imutabilidade pós-registro com alternativa de nota/reclassificação (`RN-CFG-03`), prazos/feriados por órgão (`RF-CFG-04`) e validação de contraste WCAG AA na identidade visual (`RF-CFG-05`); verificar com todos os testes de `RF-CFG-01` a `RF-CFG-05`.
- [x] 5.2 Implementar serviços de unidades internas/externas em árvore (`RF-UNI-01`), vínculo de pessoas a múltiplas unidades (`RF-UNI-02`) e desligamento sem perda de histórico (`RN-UNI-03`), registrar modelos no Django Admin e criar o comando `seed_desenvolvimento` com 2 órgãos fictícios; verificar com os testes de `RF-UNI-01` a `RN-UNI-03`.

## 6. Base visual, acessibilidade axe e verificação final da E1

- [x] 6.1 *(Requer aprovação de dependência dev/CI para axe-core)* Garantir que todas as telas criadas na E1 usem apenas componentes de `web/templates/componentes/` e tokens de `web/assets/entrada.css` (adicionando eventuais novos componentes ao kit e ao catálogo `/componentes`), e configurar teste automatizado + etapa no `.github/workflows/ci.yml` executando `axe-core` sobre `/componentes` (`RNF-VIS-01`); verificar zero violações de acessibilidade.
- [x] 6.2 Executar a suíte completa de qualidade em `web/` (`uv run ruff check .`, `uv run ruff format --check .`, `uv run python manage.py makemigrations --check --dry-run`, `uv run pytest -q` contra Postgres, `npm run css`, `check --deploy --fail-level WARNING`, `uv run python manage.py gerar_glossario_dados`) e `openspec validate --all --strict`, garantindo 100% dos testes de aceite da E1 verdes e documentação pronta para revisão.

## Workflow follow-up

- Submeter o PR da E1 para revisão do agente `revisor` (OpenCode) conforme `AGENTS.md`.
- Apresentar a demonstração da E1 e aguardar aceite explícito antes de arquivar a mudança (`openspec-archive-change`) e iniciar a E2 (`e2-portal-cidadao`).
