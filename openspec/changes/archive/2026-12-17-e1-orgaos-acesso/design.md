# Design

## Context

A motivação de negócio e o escopo funcional desta entrega estão em `openspec/changes/e1-orgaos-acesso/proposal.md` e em `docs/SPEC.md` (seções *Arquitetura*, *Modelo de dados*, *Entregas › E1*, *Segurança e LGPD* e *Base visual*).

Estado atual do repositório:
- A fundação E0 está ativa em `web/` (Django 5.2, Python 3.12, Postgres 17 local / Supabase São Paulo, Tailwind 4, HTMX, Alpine.js), com `nucleo/models.py` ainda vazio.
- Existem 17 componentes em `web/templates/componentes/`, os tokens visuais em `web/assets/entrada.css` (`--marca`, `--marca-escura`, `--marca-clara`) e o catálogo `/componentes`.
- As decisões arquiteturais `0006` (3FN no transacional, exceções de JSONB e comentários obrigatórios no banco) e `0008` (endereço em 3FN com coordenadas e texto para CPF/CNPJ/CEP) restringem toda modelagem desta mudança.

## Goals / Non-Goals

**Goals:**
- Garantir isolamento multi-órgão em duas camadas (aplicação + Row-Level Security no Postgres) em todas as tabelas de negócio (`RN-ACE-01`).
- Entregar RBAC com os papéis do órgão (`RN-ACE-02`), auditoria imutável por trigger no Postgres (`RN-ACE-03`) e autenticação segura (TOTP com códigos de recuperação, bloqueio após 5 tentativas, expiração por inatividade e redefinição de senha de uso único: `RF-ACE-04` a `RF-ACE-07`).
- Modelar o núcleo em 3FN com comentários em português em todas as tabelas, colunas, views e funções, gerando `docs/glossario-dados.md` automaticamente (`RNF-DAD-01` a `RNF-DAD-04`).
- Implementar configuração por órgão (status exibidos, formulário configurável sem remover campos legais fixos, prazos/feriados e identidade visual com validação WCAG AA: `RF-CFG-01` a `RF-CFG-05`) e estrutura organizacional (`Unidade` interna/externa em árvore, `Pessoa` e `Lotacao` com desligamento preservando histórico: `RF-UNI-01` a `RN-UNI-03`).
- Garantir telas da E1 construídas apenas com o kit de componentes e catálogo `/componentes` livre de violações de acessibilidade no `axe-core` (`RNF-VIS-01`).

**Non-Goals:**
- Tabelas e telas do cidadão e do protocolo (`solicitantes`, `manifestacoes`, `tramites`, `anexos` — entram na E2/E3).
- Execução do motor de prazos e recursos LAI (E4), filas de notificação (E5/E7) e serviço de IA (E8).
- Autenticação gov.br ou LDAP (Fase 2).

## Decisions

### D1. Isolamento multi-órgão em duas camadas (`RN-ACE-01`)

- **Camada de aplicação:** `nucleo/contexto.py` mantém `orgao_id`, `user_id` e `ip` em `ContextVar` por requisição, preenchidos pelo `OrgaoMiddleware` (a partir de subdomínio/rota/sessão e vínculo ativo do usuário). Todos os models de negócio herdam de um model base com `objects = OrgaoManager()`, cujo queryset filtra automaticamente por `orgao_id` e opera em *fail-closed* (retorna vazio se não houver órgão no contexto). Consultas globais necessárias ao login/roteamento usam explicitamente o manager secundário `todos_orgaos`.
- **Camada de banco (Postgres RLS):**
  - Papel de banco dedicado não-superusuário `ouvidoria_app` (`NOSUPERUSER NOBYPASSRLS`) para a conexão de runtime e testes de isolamento, já que superusuários ignoram políticas RLS mesmo com `FORCE ROW LEVEL SECURITY`.
  - Em toda tabela multi-órgão: `ALTER TABLE <tabela> ENABLE ROW LEVEL SECURITY;` e `ALTER TABLE <tabela> FORCE ROW LEVEL SECURITY;`.
  - Políticas usando subconsulta escalar para cache de plano (conforme boas práticas do Supabase Postgres):
    - `USING (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint))`
    - `WITH CHECK (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint))`
  - Índices B-tree explícitos em `orgao_id` (e índices compostos por órgão) e em todas as chaves estrangeiras.
  - O middleware grava `SELECT set_config('app.orgao_id', %s, true)` (escopo de transação, compatível com pooler em modo *session* e *transaction*) e também `app.user_id` / `app.ip` para as triggers de auditoria.
  - Tentativas de leitura/gravação cruzada barradas pela aplicação ou por violação RLS registram evento `ACESSO_NEGADO` na tabela `auditoria` por meio de função `SECURITY DEFINER` (`nucleo_registrar_tentativa_cruzada`, com `SET search_path = ''`), garantindo registro mesmo quando a transação principal sofre rollback.
- **Alternativa considerada:** filtrar apenas no ORM Django. Rejeitada porque um erro de query ou `raw()` vazaria dados entre órgãos; o RLS no Postgres atua como segunda trava independente.

### D2. Modelo de dados em 3FN e comentários obrigatórios (`RNF-DAD-01` a `RNF-DAD-04`, Decisões `0006` e `0008`)

Todos os models residem em `web/nucleo/` com nomes de tabelas, colunas e domínio em português, `db_table_comment` e `db_comment` em todos os campos (inclusive PKs explícitas e FKs, com `COMMENT ON` complementar na migração para funções e índices/objetos criados via `RunSQL`):

1. **Geografia e Endereços 3FN (`RNF-DAD-04`, Decisão `0008`):**
   - `UF` (`ufs`: `sigla` PK `CharField(2)`, `nome`)
   - `Municipio` (`municipios`: `codigo_ibge` PK `CharField(7)`, `uf` FK, `nome`)
   - `Bairro` (`bairros`: `id`, `municipio` FK, `nome`; unicidade `(municipio, nome)`)
   - `Endereco` (`enderecos`: `id`, `bairro` FK, `cep` `CharField(8)` preservando zeros à esquerda, `logradouro`, `lat` `DecimalField(9, 6)` opcional, `lng` `DecimalField(9, 6)` opcional; unicidade `(bairro, cep, logradouro)`)
   - `Regiao` (`regioes`: `id`, `orgao` FK, `nome`, `contorno` texto GeoJSON/WKT — preparação sem exigir PostGIS nesta entrega)
   - Serviço `nucleo/servicos_endereco.py`: `buscar_ou_criar_endereco(cep, logradouro=None, cliente_cep=...)` com cliente injetável (ViaCEP/BrasilAPI em produção, mock/adaptador nos testes), normalizando CEP para 8 dígitos em string sem descartar zero inicial e reaproveitando o mesmo `Endereco` em chamadas repetidas.

2. **Órgão e Configuração (`RF-CFG-01`, `RF-CFG-02`, `RF-CFG-04`, `RF-CFG-05`):**
   - `Orgao` (`orgaos`: `id`, `nome`, `tipo` [`prefeitura`, `camara`, `assembleia`, `autarquia`, `conselho`, `estatal`], `cnpj` `CharField(14)` texto, `municipio` FK `Municipio` — a UF vem de `municipio.uf` para manter 3FN, `slug` único, `ativo`, `criado_em`).
   - `OrgaoConfiguracao` (`orgao_configuracao`, `OneToOneField` com `Orgao`, colunas tipadas — sem JSON):
     - Prazos e sessão: `prazo_ouvidoria_dias` (padrão 30), `prazo_prorrogacao_ouvidoria_dias` (30), `prazo_lai_dias` (20), `prazo_prorrogacao_lai_dias` (10), `prazo_setor_dias` (20), `contagem_dias` (`corridos` | `uteis`), `tempo_inatividade_minutos` (padrão 30), `whatsapp_avisos_ativos` (bool, padrão `False`).
     - Identidade visual: `nome_exibicao`, `brasao_url`, `cor_primaria` (`#RRGGBB`), `cor_secundaria` (`#RRGGBB`), `cor_fundo` (`#RRGGBB`). Validador em `nucleo/servicos_contraste.py` calcula luminância relativa WCAG 2.1 e exige razão de contraste mínima `>= 4.5:1` antes de salvar; cores com contraste insuficiente são rejeitadas sem sobrescrever a configuração vigente (`RF-CFG-05`). Os tokens `--marca`, `--marca-escura` e `--marca-clara` de `web/assets/entrada.css` consomem esses valores no `<html style="...">`.
     - Textos legais: `texto_termo_lgpd`, `link_carta_servicos`.
   - `StatusExibicao` (`status_exibicao`: `id`, `orgao` FK, `estado_interno`, `nome_exibido`, `cor`; unicidade `(orgao, estado_interno)`). Permite renomear rótulos (ex.: `em_analise` → `"Em apuração"`) sem alterar o código interno nem as regras de prazo (`RF-CFG-01`).
   - `CampoFormulario` (`formulario_campos`: `id`, `orgao` FK, `chave`, `rotulo`, `tipo` [`texto`, `lista`, `data`], `obrigatorio`, `campo_legal_fixo` bool, `publico_alvo` opcional, `condicao_tipo_manifestacao` opcional, `condicao_assunto` FK `Assunto` opcional, `ordem`, `ativo`; unicidade `(orgao, chave)`).
   - `CampoFormularioOpcao` (`formulario_campo_opcoes`: `id`, `orgao` FK, `campo` FK `CampoFormulario`, `valor`, `rotulo`, `ordem`) — opções em tabela própria para manter **3FN estrita** (evitando JSON não listado na Decisão `0006`).
   - Campos legais fixos (`campo_legal_fixo=True`, como `relato`, `tipo`, `identificacao`) são protegidos no serviço e no banco contra exclusão ou desativação (`RF-CFG-02`).
   - `Feriado` (`feriados`: `id`, `orgao` FK opcional — `NULL` indica feriado nacional, `data`, `descricao`; restrição única por `(orgao, data)` e índice único parcial para `orgao_id IS NULL`).
   - `Assunto` (`assuntos`: `id`, `orgao` FK, `nome`, `unidade_padrao` FK `Unidade` opcional, `prazo_dias` opcional, `ativo`).

3. **Unidades, Pessoas e Lotações (`RF-UNI-01`, `RF-UNI-02`, `RN-UNI-03`, `RN-ACE-02`):**
   - `Unidade` (`unidades`: `id`, `orgao` FK, `nome`, `sigla`, `tipo` [`interna`, `externa`], `natureza`, `unidade_pai` auto-FK opcional, `email`, `ativo`).
   - `Pessoa` (`pessoas`: `id`, `nome`, `email`, `telefone` texto, `user` `OneToOneField` opcional para `auth.User`). `Pessoa` representa tanto servidores com login quanto técnicos externos.
   - `Lotacao` (`lotacoes`: `id`, `orgao` FK, `pessoa` FK `Pessoa`, `unidade` FK `Unidade`, `papel` [`cidadao`, `ouvidor`, `respondente`, `autoridade_recurso`, `gestor`, `admin_orgao`, `respondente_externo`], `inicio`, `fim` opcional).
   - Desligamento (`RN-UNI-03`): preenche `fim` na `Lotacao` (nunca exclui `Pessoa` nem `Lotacao`), invalida sessões/login do usuário quando não restar outra lotação ativa e exclui a pessoa das listas de encaminhamento ativo mantendo o nome visível em todo histórico.

4. **Autenticação Segura (`RF-ACE-04` a `RF-ACE-07`):**
   - `DispositivoTotp` (`dispositivos_totp`: `id`, `user` `OneToOneField`, `segredo`, `confirmado`, `confirmado_em`, `criado_em`).
   - `CodigoRecuperacaoTotp` (`codigos_recuperacao_totp`: `id`, `user` FK, `codigo_hash`, `usado_em` opcional, `criado_em`). Códigos gerados com hash seguro e consumidos de forma atômica (`usado_em` preenchido; reuso recusado).
   - `BloqueioLogin` (`bloqueios_login`: `id`, `identificador` e-mail/usuário, `falhas_consecutivas`, `ultima_falha_em`, `bloqueado_ate` opcional). Após 5 erros seguidos, bloqueia por 15 minutos antes mesmo de validar nova senha (`RF-ACE-05`).
   - `InatividadeMiddleware` (`RF-ACE-06`): grava timestamp de último acesso na sessão e compara com `orgao.configuracao.tempo_inatividade_minutos` (padrão 30 min); ao expirar, encerra a sessão e redireciona ao login sem executar a requisição.
   - `TokenRedefinicaoSenha` (`tokens_redefinicao_senha`: `id`, `user` FK, `token_hash`, `criado_em`, `expira_em` máximo 1 hora, `usado_em` opcional). Consumo atômico em transação garante uso único (`RF-ACE-07`).

5. **Auditoria (`RN-ACE-03`):**
   - `Auditoria` (`auditoria`: `id`, `orgao` FK opcional, `user` FK opcional, `acao` [`INSERT`, `UPDATE`, `DELETE`, `ACESSO_NEGADO`], `entidade`, `entidade_id`, `antes` JSONB opcional, `depois` JSONB opcional — exceção #1 formalizada na Decisão `0006`, `ip`, `criado_em`).
   - Trigger `nucleo_auditar_alteracao()` (`AFTER INSERT OR UPDATE OR DELETE`) anexada às tabelas de cadastro e trigger `nucleo_impedir_alteracao_auditoria()` (`BEFORE UPDATE OR DELETE`) bloqueando alterações em `auditoria`.

### D3. Contratos preparados na E1 para uso na E2 (`RN-ACE-02`, `RN-CFG-03`)

- **Matriz de permissões (`nucleo/permissoes.py`):** centraliza as ações por papel (`cidadao`, `ouvidor`, `respondente`, `autoridade_recurso`, `gestor`, `admin_orgao`, `respondente_externo`), garantindo explicitamente que `respondente` não pode `prorrogar_prazo` (apenas `solicitar_prorrogacao`).
- **Imutabilidade de registro (`RN-CFG-03`):** o serviço `nucleo/servicos_imutabilidade.py` e a função de trigger Postgres `nucleo_impedir_edicao_registro_imutavel()` encapsulam a regra de recusa à edição direta após registro, oferecendo o fluxo de nota interna / reclassificação; na E2 a trigger será anexada diretamente à tabela `manifestacoes`.

### D4. Glossário automático e verificação no `pg_catalog` (`RNF-DAD-01` a `RNF-DAD-03`)

- Comando de gerenciamento `python manage.py gerar_glossario_dados` consulta `pg_catalog` (`pg_class`, `pg_attribute`, `pg_proc`, `obj_description`, `col_description`) e gera `docs/glossario-dados.md`.
- Teste automatizado no `pytest` verifica contra Postgres que: (1) nenhuma tabela, coluna, view ou função dos apps do projeto está sem comentário; (2) nenhuma coluna `json`/`jsonb` existe fora da lista explícita da Decisão `0006`.

### D5. Base visual e checagem automatizada de acessibilidade (`RNF-VIS-01`)

- Telas novas da E1 (login, configuração/validação TOTP, redefinição de senha, administração/configuração do órgão) estendem `base.html` ou `base_painel.html` e utilizam exclusivamente componentes de `web/templates/componentes/` (como `campo.html`, `botao.html`, `alerta.html`, `cartao.html`, `tabela.html`, `selo.html`) e tokens de `web/assets/entrada.css`.
- Se algum componente faltar para a E1 (ex.: `modal.html`), será adicionado a `web/templates/componentes/` e exibido em `/componentes`.
- Teste automatizado com `axe-core` sobre `/componentes` garantindo zero violações no CI.

### D6. Seed de desenvolvimento

- Comando `python manage.py seed_desenvolvimento` cria 2 órgãos fictícios (`orgao_a` e `orgao_b`), municípios/endereços de exemplo, unidades internas/externas, assuntos, feriados, status exibidos e usuários fictícios para os papéis (sem nenhum dado real de cidadão).

## Risks / Trade-offs

- **[Superusuário local/CI ignora RLS]** → Criar papel `ouvidoria_app` (`NOSUPERUSER NOBYPASSRLS`) na migração `0002` e executar os testes de isolamento RLS assumindo esse papel (`SET LOCAL ROLE ouvidoria_app`).
- **[Tabelas globais do Django (`auth_user`, `django_session`) não têm `orgao_id`]** → Manter essas tabelas fora das políticas RLS de `orgao_id`, isolando todo acesso de negócio via `Pessoa`/`Lotacao` e middleware.
- **[Pooler do Supabase em modo transaction descarta `SET` de sessão]** → Usar exclusivamente `set_config('app.orgao_id', ..., true)` dentro de bloco transacional por requisição.
- **[Dependência de API externa de CEP em testes offline]** → Isolar a chamada HTTP atrás de adaptador configurável em `nucleo/servicos_endereco.py`, usando mock/stub nos testes.
- **[Instalação de Playwright + browser no CI aumenta tempo do pipeline]** → Executar apenas a checagem enxuta de `axe-core` sobre `/componentes` em Chromium headless com cache no CI.

## Migration Plan

1. **Migração `nucleo/migrations/0001_initial.py`:** criação das tabelas 3FN do núcleo, geografia, configuração, acesso e auditoria, todas com `db_table_comment` e `db_comment`.
2. **Migração `nucleo/migrations/0002_rls_triggers_comentarios.py` (`RunSQL`):**
   - Criação condicional do papel `ouvidoria_app` (`NOBYPASSRLS`) e concessão de permissões nas tabelas/sequences.
   - `ENABLE ROW LEVEL SECURITY` e `FORCE ROW LEVEL SECURITY` + políticas de isolamento em todas as tabelas multi-órgão.
   - Criação das funções e triggers `nucleo_auditar_alteracao`, `nucleo_impedir_alteracao_auditoria`, `nucleo_impedir_edicao_registro_imutavel` e `nucleo_registrar_tentativa_cruzada`.
   - `COMMENT ON` explícito para todas as funções/triggers e colunas não cobertas diretamente.
3. **Rollback:** `migrate nucleo zero` suportado via SQL reverso na operação `RunSQL` da `0002` antes da `0001` (apenas em ambiente local/teste; em produção nunca editar migração já aplicada).

## Approvals Required (AGENTS.md & OpenSpec)

Antes de iniciar a implementação/migrações da E1, solicitam-se aprovações explícitas para:
1. **Migrações de banco:** `nucleo/migrations/0001_initial.py` e `nucleo/migrations/0002_rls_triggers_comentarios.py`.
2. **Políticas RLS e papel de banco:** papel `ouvidoria_app` (`NOBYPASSRLS`) e políticas de isolamento por `app.orgao_id`.
3. **Papéis de aplicação (`RN-ACE-02`):** `cidadao`, `ouvidor`, `respondente`, `autoridade_recurso`, `gestor`, `admin_orgao`, `respondente_externo`.
4. **Novas dependências:**
   - Runtime (`web/pyproject.toml`): `pyotp` (TOTP RFC 6238) e `segno` (QR code SVG sem dependência nativa).
   - Dev/CI (`web/pyproject.toml` / `web/package.json`): `playwright` + `@axe-core/playwright` (ou `axe-playwright-python`) para checagem `axe-core` em `/componentes`.
