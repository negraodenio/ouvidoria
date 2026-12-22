# Design

## Context

A motivação e o escopo funcional desta entrega estão em `openspec/changes/e2-portal-cidadao/proposal.md` e em `docs/SPEC.md` (seções *Entregas › E2*, *Modelo de dados*, *Identificação: anônima é diferente de sigilosa*, *API* e *Base visual*).

Estado atual após o fechamento da E1 (`openspec/specs/`):
- O núcleo multi-órgão (`web/nucleo/`) entrega `Orgao`, `OrgaoConfiguracao`, `StatusExibicao`, `Unidade`, `Assunto`, `CampoFormulario`, `CampoFormularioOpcao`, `Feriado`, `Pessoa`, `Lotacao`, `Auditoria`, geografia em 3FN (`UF`, `Municipio`, `Bairro`, `Endereco`, `Regiao`) com `buscar_ou_criar_endereco`, `OrgaoManager` *fail-closed*, `OrgaoMiddleware` e RLS no Postgres com o papel `ouvidoria_app`.
- A função `nucleo_impedir_edicao_registro_imutavel()` e a trigger de auditoria `nucleo_auditar_alteracao()` já existem no Postgres prontas para serem reutilizadas pelas tabelas de manifestações.
- O kit visual (`web/templates/componentes/` e `web/templates/base_portal.html`) já contém os componentes base e passa no `axe-core`.

## Goals / Non-Goals

**Goals:**
- Disponibilizar o portal público do cidadão em `/{slug}/` com identidade visual do órgão, link para a Carta de Serviços e navegação 100% por teclado e em tela de 360 px (`RF-POR-10`, `RNF-POR-09`).
- Garantir registro completo de ouvidoria e pedido LAI com protocolo `AAAA000001` e código de acesso de 8 caracteres (armazenado só como hash), envio de confirmação por e-mail quando houver e-mail e consentimento LGPD versionado (`RF-POR-01`, `RN-POR-07`).
- Aplicar no banco e nos serviços os três modos de identificação (`identificada`, `sigilosa`, `anonima`), bloqueio de LAI anônima, tipo sem valor padrão com definições legais e explicação de anônima vs sigilosa (`RN-POR-02`, `RN-POR-03`, `RN-POR-14`, `RF-POR-15`).
- Suportar solicitante PF (CPF) e PJ (CNPJ) validados, sugestão de recorrente no registro interno, endereço do solicitante separado do local da ocorrência e geocodificação reversa local com validação de precisão (`RF-POR-11`, `RF-POR-12`, `RF-POR-13`, `RF-POR-16`).
- Permitir consulta segura por protocolo + código sem enumeração, complementação retomando análise/prazo, upload de anexos seguro (<= 10 MB, validação por conteúdo real e URL assinada) e proteção das rotas públicas contra abuso (`RF-POR-04`, `RF-POR-05`, `RF-POR-06`, `RNF-POR-08`).

**Non-Goals:**
- Painel completo de triagem, encaminhamento entre setores e resposta conclusiva (E3).
- Motor completo de dias úteis/alertas e recursos LAI (E4).
- Filas de notificação transacional externa e WhatsApp (E5 e E7 — a E2 usa a interface de e-mail padrão do Django para envio da confirmação de protocolo).
- Sugestões de IA (E8).

## Decisions

### D1. Novo app Django `web/manifestacoes/`

- Seguindo a estrutura do `AGENTS.md`, o domínio de manifestações e atendimento ao cidadão fica isolado no app `manifestacoes`, reutilizando os models, managers, contexto e permissões de `nucleo`.
- **Alternativa considerada:** colocar tudo em `nucleo`. Rejeitada para não acoplar o domínio de acesso/órgãos ao ciclo de manifestações e facilitar a evolução da E3 em diante.

### D2. Modelagem em 3FN comentada e restrições no Postgres (`RNF-DAD-01`..`04`)

Todas as tabelas terão `db_table_comment`, `db_comment` em 100% das colunas, `OrgaoManager` + `todos_orgaos`, índices em `orgao_id` e chaves estrangeiras:

1. **`TermoLgpdVersao` (`termos_lgpd_versoes`):** `id`, `orgao` FK, `versao` (`CharField(20)`), `texto` (`TextField`), `publicado_em`, `ativo`. Garante registro histórico exato da versão aceita pelo cidadão (`RN-POR-07`).
2. **`Solicitante` (`solicitantes`):** `id`, `orgao` FK, `tipo_pessoa` (`fisica` | `juridica`), `nome`, `cpf_cifrado` (texto cifrado com chave derivada de ambiente via algoritmo simétrico autenticado, nunca texto aberto), `cpf_hash` (HMAC-SHA256 indexado para busca exata sem expor CPF), `cnpj` (`CharField(14)` texto validado), `email`, `endereco` FK `nucleo.Endereco` opcional, `termo_lgpd_versao` FK opcional, `consentimento_em` opcional, `origem` (`portal` | `interno`), `criado_em`.
3. **`SolicitanteContato` (`solicitante_contatos`):** `id`, `orgao` FK, `solicitante` FK, `tipo` (`telefone` | `whatsapp` | `email`), `valor` (texto sem máscara fixa — 3FN da Decisão `0008`).
4. **`SequenciaProtocolo` (`sequencias_protocolo`):** `id`, `orgao` FK, `ano` (`PositiveSmallIntegerField`), `ultimo_numero` (`PositiveIntegerField`), com unicidade `(orgao, ano)` e função Postgres `public.manifestacoes_gerar_protocolo(p_orgao_id bigint, p_ano smallint)` atômica (`INSERT ... ON CONFLICT DO UPDATE ... RETURNING`) gerando `AAAA` + 6 dígitos (`2026000001`).
5. **`Manifestacao` (`manifestacoes`):** `id`, `orgao` FK, `protocolo` (`CharField(10)`), `codigo_acesso_hash` (`CharField(128)` — hash PBKDF2/SHA-256 com sal do código de 8 caracteres), `fluxo` (`ouvidoria` | `lai`), `tipo` (`reclamacao` | `denuncia` | `sugestao` | `elogio` | `solicitacao` | `pedido_informacao`), `assunto` FK `nucleo.Assunto`, `canal` (`web` | `whatsapp` | `email` | `presencial` | `telefone` | `app`), `identificacao` (`identificada` | `sigilosa` | `anonima`), `perfil_manifestante` (`municipe` | `colaborador` | `fornecedor` | `outro`), `solicitante` FK `Solicitante` opcional, `descricao` (`TextField`), `local_ocorrencia` FK `nucleo.Endereco` opcional, `local_complemento`, `local_referencia`, `local_lat`, `local_lng`, `local_precisao_metros` (`PositiveIntegerField` opcional), `regiao` FK `nucleo.Regiao` opcional, `status` (`EstadoInterno`), `prazo_final` (`DateField`), `prorrogada` (`BooleanField`), `suspensa_desde` (`DateTimeField` opcional), `dias_suspensos` (`PositiveIntegerField`), `criado_em`, `respondida_em` opcional, `encerrada_em` opcional.
   - **Restrições no Postgres:**
     - `uq_manifestacoes_orgao_protocolo` em `(orgao, protocolo)`.
     - `ck_manifestacoes_anonima_sem_solicitante`: `NOT (identificacao = 'anonima' AND solicitante_id IS NOT NULL)` (`RN-POR-02`).
     - `ck_manifestacoes_lai_nao_anonima`: `NOT (fluxo = 'lai' AND identificacao = 'anonima')` (`RN-POR-03`).
6. **`ValorCampoFormulario` (`valor_campo`):** `id`, `orgao` FK, `manifestacao` FK, `campo` FK `nucleo.CampoFormulario`, `valor_texto`, `valor_data` opcional, `opcao` FK `nucleo.CampoFormularioOpcao` opcional (3FN da Decisão `0006`).
7. **`Tramite` (`tramites`):** `id`, `orgao` FK, `manifestacao` FK, `evento` (`registro`, `pedido_complementacao`, `complementacao_recebida`, etc.), `autor_pessoa` FK `nucleo.Pessoa` opcional, `texto`, `visivel_cidadao` (`BooleanField`), `criado_em`. Protegida por trigger `BEFORE UPDATE OR DELETE` (somente inclusão).
8. **`Anexo` (`anexos`):** `id`, `orgao` FK, `manifestacao` FK, `tramite` FK opcional, `storage_path`, `nome_original`, `mime_detectado`, `tamanho_bytes` (`CheckConstraint <= 10485760`), `origem` (`cidadao` | `servidor`), `criado_em`.
9. **`UploadAssinado` (`uploads_assinados`):** `id`, `orgao` FK, `token_hash` (`CharField(128)` único), `storage_path`, `nome_original`, `mime_esperado`, `tamanho_max_bytes`, `expira_em`, `usado_em` opcional, `criado_em`.
10. **`LimiteRequisicaoIp` (`limites_requisicao_ip`):** `id`, `ip` (`GenericIPAddressField`), `escopo` (`CharField(40)`), `criado_em` (índice composto `(ip, escopo, criado_em)` para contagem na janela de 10 minutos).

### D3. Isolamento RLS e proteção de sigilo (`RN-ACE-01`, `RN-POR-02`)

- Todas as tabelas de `manifestacoes` com `orgao_id` recebem `ENABLE/FORCE ROW LEVEL SECURITY` e política usando `(SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint)`.
- `manifestacoes` recebe trigger `BEFORE UPDATE` impedindo alteração de `descricao` e `identificacao` após o registro (`nucleo_impedir_edicao_registro_imutavel()` adaptada para permitir apenas transições operacionais de status/prazos pela camada de serviço).
- View comentada `public.vw_solicitantes_mascarados` + helper `obter_solicitante_para_papel(manifestacao, papel)` retornam `"manifestante sigiloso"` e omitem nome/CPF/e-mail/endereço para `respondente` e `respondente_externo` em manifestações sigilosas, mantendo os dados visíveis ao `ouvidor`.

### D4. Consulta segura, complementação, anexos e proteção pública (`RF-POR-04`..`06`, `RNF-POR-08`)

- **Consulta sem enumeração (`RF-POR-04`):** `consultar_manifestacao_publica(orgao, protocolo, codigo_acesso)` verifica protocolo + código com comparação em tempo constante (`hmac.compare_digest` / `check_password`) e devolve sempre a mesma mensagem genérica `"Protocolo ou código de acesso inválidos."` tanto quando o protocolo não existe quanto quando o código está errado.
- **Complementação (`RF-POR-05`):** quando `status == 'pendente'` (ou evento pendente de complementação), o cidadão envia texto e anexos válidos; o serviço grava `Tramite(evento='complementacao_recebida', visivel_cidadao=True)`, retorna `status` para `'em_analise'`, calcula os dias suspensos acumulados e retoma o `prazo_final`.
- **Anexos seguros (`RF-POR-06`, `RNF-PLA-04`):**
  - Validação por *magic bytes* do conteúdo real (PDF `%PDF-`, PNG, JPEG, WEBP, GIF, MP4/WebM), recusando executáveis (`MZ`, `\x7fELF`, shebang/scripts) mesmo renomeados para `.pdf`, além de limite estrito de `10 MB` (`10 * 1024 * 1024` bytes).
  - Geração de URL assinada de upload/download com validade curta via `django-storages` (S3 compatível com Supabase Storage na região São Paulo em produção) e adaptador assinado para armazenamento em memória/objeto de teste em CI, sem gravar anexos de manifestação em disco local da camada web em produção.
- **Proteção contra abuso (`RNF-POR-08`):**
  - Limite por IP de no máximo 20 registros em janela móvel de 10 minutos (`> 20` devolve HTTP `429` com aviso amigável para tentar novamente depois).
  - Validador de captcha plugável (Turnstile/hCaptcha configurável por variável de ambiente, com provedor determinístico de teste).

### D5. Validação PF/PJ, busca de recorrente e geocodificação reversa (`RF-POR-11`, `RF-POR-12`, `RF-POR-13`, `RF-POR-16`)

- **CPF/CNPJ:** validadores matemáticos de dígitos verificadores em `manifestacoes/validadores.py`; armazenamento como texto sem máscara (`cnpj` 14 dígitos; `cpf_cifrado` + `cpf_hash` para CPF).
- **Solicitante recorrente (`RF-POR-12`):** `buscar_solicitantes_existentes(orgao, termo)` para atendimento interno pesquisa por `cpf_hash`, `cnpj`, telefone (`solicitante_contatos`) ou `nome__icontains`, devolvendo o cadastro existente com a contagem e lista resumida de manifestações anteriores.
- **Endereço separado e geocodificação reversa (`RF-POR-13`, `RF-POR-16`):**
  - `Solicitante.endereco` e `Manifestacao.local_ocorrencia` são FKs independentes para `nucleo.Endereco`.
  - `geocodificar_reverso_local(orgao, lat, lng, precisao_metros)` exige precisão `<= 100 m` (quando `> 100 m`, ex.: `300 m`, devolve solicitação explícita de ajuste do pino no mapa sem gravar). Quando a precisão é adequada, consulta os endereços/municípios/regiões no Postgres (cálculo de distância Haversine em SQL, compatível com futura ativação de PostGIS/CNEFE sem mudar a interface), devolve confirmação legível (ex.: `"Rua das Flores, perto do nº 120, Centro"`) e grava `local_ocorrencia` + coordenadas exatas + `local_precisao_metros` após confirmação.

### D6. Portal público, rotas API e acessibilidade (`RNF-POR-09`, `RNF-VIS-01`)

- Rotas públicas em `/{slug}/` (`portal_orgao`, `nova_manifestacao`, `confirmacao_manifestacao`, `consultar_manifestacao`, `complementar_manifestacao`, `carta_servicos`) e APIs `/api/public/{slug}/manifestacoes`, `/api/public/{slug}/consulta`, `/api/public/{slug}/manifestacoes/{protocolo}/complemento`, `/api/public/{slug}/anexos/upload-url` e `/api/solicitantes/buscar`.
- Formulário guiado em `/{slug}/nova`:
  - Tipo de manifestação sem valor pré-selecionado (`RN-POR-14`), exibindo a definição legal de cada tipo (reclamação, denúncia, solicitação, sugestão, elogio, pedido LAI).
  - Modo de identificação com bloqueio da opção anônima quando o tipo for pedido LAI (com explicação legal `RN-POR-03`) e explicação interativa via Alpine.js sugerindo sigilosa quando marcar anônima (`RF-POR-15`).
  - Templates construídos exclusivamente com `base_portal.html` e componentes de `web/templates/componentes/` (incluindo `campo_opcoes.html`, `campo.html`, `alerta.html`, `botao.html`, `linha_tempo.html`, `selo.html`).
  - Teste Playwright verificando fluxo ponta a ponta 100% por teclado, viewport `360x800` e `axe-core` sem violações (`RNF-POR-09`).

## Risks / Trade-offs

- **[PostGIS não habilitado na imagem padrão `postgres:17-alpine` local]** → Implementar a geocodificação reversa local via cálculo Haversine em SQL sobre `enderecos`/`municipios`/`regioes` já na E2, mantendo a interface pronta para uso de índices espaciais PostGIS/CNEFE no Supabase.
- **[Dependência de storage S3 externo em ambiente local/CI]** → Abstrair geração de URL assinada e envio em `manifestacoes/servicos_anexos.py` com driver S3 (`django-storages` + `boto3`) quando `STORAGE_BUCKET` estiver configurado e driver assinado para testes locais sem disco de produção.
- **[Alteração acidental de status bloqueada por trigger genérica de imutabilidade]** → Criar trigger específica `manifestacoes_proteger_campos_imutaveis()` que permite mudanças controladas de `status`/`prazo_final`/`suspensa_desde`/`dias_suspensos` pelos serviços, mas bloqueia `UPDATE` em `descricao`, `protocolo`, `fluxo`, `identificacao` e `criado_em`.

## Migration Plan

1. **`manifestacoes/migrations/0001_initial.py`:** criação das tabelas 3FN (`termos_lgpd_versoes`, `solicitantes`, `solicitante_contatos`, `sequencias_protocolo`, `manifestacoes`, `valor_campo`, `tramites`, `anexos`, `uploads_assinados`, `limites_requisicao_ip`) com `db_table_comment`, `db_comment`, índices e `CheckConstraint`s.
2. **`manifestacoes/migrations/0002_rls_triggers_funcoes.py` (`RunSQL`):**
   - `ENABLE/FORCE ROW LEVEL SECURITY` e políticas de isolamento em todas as tabelas multi-órgão do app + permissões para `ouvidoria_app`.
   - Função comentada `manifestacoes_gerar_protocolo(bigint, smallint)`.
   - View comentada `vw_solicitantes_mascarados`.
   - Triggers de auditoria (`nucleo_auditar_alteracao`) e de imutabilidade em `manifestacoes` e `tramites`.

## Approvals Required (`AGENTS.md`)

Antes de iniciar a implementação/migrações da E2, solicitam-se aprovações explícitas para:
1. **Novo app e migrações:** criação de `web/manifestacoes/` e migrações `0001_initial.py` e `0002_rls_triggers_funcoes.py`.
2. **Políticas RLS, view e função no Postgres:** políticas de `orgao_id` nas tabelas de `manifestacoes`, view `vw_solicitantes_mascarados`, função `manifestacoes_gerar_protocolo` e triggers de imutabilidade.
3. **Novas dependências (`web/pyproject.toml`):** `django-storages[s3]` e `boto3` para URLs assinadas de anexos no Supabase Storage (S3).
