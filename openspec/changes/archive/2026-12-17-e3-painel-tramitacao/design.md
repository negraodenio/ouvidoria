# Design — E3: Painel do ouvidor e do setor, com tramitação

## Context

Com a conclusão e arquivamento da E1 (`orgaos-acesso`, `unidades-pessoas`, `configuracao-orgao`, `base-visual`, `modelo-dados`) e da E2 (`portal-cidadao`), o sistema já dispõe da estrutura multi-órgão com `OrgaoManager` + RLS no PostgreSQL, unidades internas e entes externos, autenticação TOTP, campos configuráveis e registro público de manifestações/pedidos LAI com trâmites imutáveis.

Esta mudança implementa o ciclo interno completo de atendimento e tramitação descritos em [proposal.md](proposal.md), cobrindo 23 requisitos e 27 cenários das capacidades `atendimento-interno` e `tramitacao`.

## Goals / Non-Goals

**Goals:**
- Centralizar todas as transições de estado da manifestação e registro obrigatório de trâmite num serviço único transacional (`executar_acao()`), com validação de papel e invariantes reforçados no PostgreSQL.
- Suportar encaminhamento para múltiplos destinos simultâneos (unidade interna, pessoa específica e ente externo), reencaminhamento em cadeia, devolução e retorno pela cadeia inversa até a ouvidoria.
- Garantir sigilo e proteção de dados pessoais para respondentes internos/externos (`RN-ATE-06`, `RN-TRA-03`) e registro explícito de motivo ao revelar dados pessoais por quem tem permissão (`RN-ATE-12`).
- Entregar o painel HTMX + Tailwind 4 com `base_painel.html` e apenas componentes do kit (`tramitar.html`, `mensagens_internas.html`, `prazo.html`, `tabela.html`, `linha_tempo.html`, `selo.html`, `alerta.html`, `botao.html`, `campo.html`), além dos endpoints JSON internos e link seguro externo.

**Non-Goals:**
- Cálculo completo de prazos em dias úteis/feriados, alertas automáticos diários, arquivamento automático de complementação e recursos LAI de 1ª e 2ª instância (entram na E4).
- Envio assíncrono de e-mails/SMS transacionais e pesquisa de satisfação (entram na E5).
- Grafo visual Cytoscape e sugestões automáticas de vínculos ou comissão/pseudonimização completa de denúncias (entram na E10; a E3 cria o vínculo manual `RF-TRA-05` e a versão pseudonimizada básica para proteger o acesso do ente externo).
- Novas dependências Python ou Node (não há pacotes novos nesta entrega).

## Decisions

### 1. Modelo de dados em 3FN e alterações de esquema

**Alternativa escolhida:** manter toda a tramitação em tabelas normalizadas no app `manifestacoes`, ligando `Tramite` opcionalmente ao `Encaminhamento` e registrando respostas em tabela própria (`respostas`), com colunas tipadas em `OrgaoConfiguracao` para regras do órgão.  
**Alternativa descartada:** armazenar lista de encaminhamentos, respostas ou mensagens em `JSONField` dentro de `manifestacoes` — violaria a Decisão 0006 (3FN), impediria consultas eficientes por unidade destinatária na fila (`RF-TRA-08`) e dificultaria o isolamento por RLS.

**Alterações em `nucleo` (`nucleo/migrations/0003_configuracao_e3_tramitacao.py`):**
- Em `OrgaoConfiguracao`:
  - `prazo_reabertura_dias` (`PositiveSmallIntegerField`, default `30`) — limite configurável de reabertura (`RN-ATE-09`).
  - `modo_encaminhamento_assunto` (`CharField` escolhas `sugerir` | `direto`, default `sugerir`) — comportamento do roteamento automático por assunto (`RF-ATE-13`).
  - `permitir_reencaminhamento_unidade` (`BooleanField`, default `True`) — habilita/desabilita reencaminhamento pelas unidades (`RF-TRA-06`).

**Alterações em `manifestacoes` (`manifestacoes/migrations/0003_tramitacao_atendimento.py`):**
- Em `Manifestacao`:
  - `classificacao_original_tipo` (`CharField`, vazio por padrão) e `classificacao_original_assunto` (`ForeignKey Assunto`, `null=True`, `on_delete=PROTECT`) para preservar a classificação antes de reclassificar (`RF-ATE-03`, `docs/SPEC.md`).
  - `manifestacao_principal` (`ForeignKey "self"`, `null=True`, `on_delete=PROTECT`) para juntada de duplicadas (`RF-ATE-03`).
- Em `Tramite`:
  - `encaminhamento` (`ForeignKey Encaminhamento`, `null=True`, `on_delete=PROTECT`) associando trâmites de envio, devolução, reencaminhamento e parecer ao passo exato da cadeia (mantendo `tramites` somente inclusão).
- **9 novas tabelas com `orgao` FK, `OrgaoManager` e comentários em português (`db_comment`):**
  1. `encaminhamentos` (`Encaminhamento`): `encaminhamento_origem` (`FK self`, null=True), `de_unidade`, `de_pessoa`, `para_unidade`, `para_pessoa` (opcional), `despacho` (`TextField` obrigatório), `prazo_final` (`DateField`), `situacao` (`pendente`, `em_tratamento`, `respondido`, `devolvido`, `reencaminhado`, `vencido`), `automatico` (`BooleanField`), `parecer_resultado` (`resolvido`, `precisa_outra_unidade`, `fora_atribuicao`, `aguardando_terceiro` ou vazio), `parecer_texto`, `visto_em`, `visto_por`, `respondido_em`, `criado_em`.
  2. `acessos_encaminhamento` (`AcessoEncaminhamento`): `encaminhamento` (`FK`), `token_hash` (SHA-256 único), `expira_em`, `usado_em`, `criado_em` (`RN-TRA-03`).
  3. `respostas` (`Resposta`): `manifestacao`, `tipo` (`intermediaria` | `conclusiva`), `texto`, `autor_pessoa`, `meio`, `justificativa_pendencia`, `enviada_em` (`RN-ATE-04`, `RN-ATE-05`).
  4. `modelos_resposta` (`ModeloResposta`): `assunto` (opcional), `titulo`, `corpo` (variáveis `{nome}`, `{protocolo}`, `{prazo}`), `ativo` (`RF-ATE-08`).
  5. `mensagens_internas` (`MensagemInterna`): `manifestacao`, `de_pessoa`, `para_unidade` (opcional), `para_pessoa` (opcional), `texto`, `lida_em`, `lida_por`, `criado_em` (`RF-TRA-04`).
  6. `vinculos` (`VinculoManifestacao`): `origem`, `destino`, `tipo` (`mesmo_fato`, `mesmo_manifestante`, `mesmo_assunto`, `mesmo_local`, `duplicada`, `desdobramento`), `justificativa`, `criado_por`, `origem_vinculo` (`manual` | `sugerido`), `criado_em` (`RF-TRA-05`).
  7. `ciencias_manifestacao` (`CienciaManifestacao`): `manifestacao`, `pessoa`, `visto_em`, único por `(manifestacao, pessoa)` (`RF-ATE-11`).
  8. `acessos_dados_pessoais` (`AcessoDadoPessoal`): `manifestacao`, `solicitante`, `pessoa`, `user`, `motivo` (obrigatório), `ip`, `criado_em` — trilha imutável somente inclusão (`RN-ATE-12`).
  9. `versoes_pseudonimizadas` (`VersaoPseudonimizada`): `manifestacao` (`OneToOneField`), `texto_editado`, `autor_pessoa`, `criado_em`, `atualizado_em` — texto seguro entregue ao ente externo e às áreas quando pseudonimizado (`RN-TRA-03`).

### 2. Segurança no banco: RLS, constraints e triggers (`manifestacoes/migrations/0004_rls_triggers_e3.py`)

Todas as 9 novas tabelas receberão política RLS (`ENABLE ROW LEVEL SECURITY` + `FORCE ROW LEVEL SECURITY`) para o papel `ouvidoria_app` filtrando `orgao_id = NULLIF(current_setting('app.orgao_id', true), '')::bigint` e triggers de auditoria. Além disso:
- `CHECK` em `manifestacoes.status` garantindo somente os 8 valores de `EstadoInterno`.
- `CHECK` em `encaminhamentos` impedindo `btrim(despacho) = ''` (`RN-TRA-09`) e `CHECK` impedindo auto-vínculo em `vinculos` (`origem_id <> destino_id`).
- `CHECK` em `acessos_dados_pessoais` impedindo `btrim(motivo) = ''` e trigger impedindo `UPDATE`/`DELETE` (`RN-ATE-12`).
- Comentários SQL (`COMMENT ON`) nas novas tabelas/colunas mantendo 100% de cobertura no glossário de dados.

### 3. Máquina de estados e 5 situações configuráveis (`servicos_fluxo.py`, `RN-ATE-01`, `RN-ATE-10`)

- **Camada única:** `executar_acao(orgao, manifestacao, usuario, acao, dados)` em `web/manifestacoes/servicos_fluxo.py` executa dentro de `transaction.atomic()` com `select_for_update()`:
  1. Resolve os papéis vigentes do usuário no órgão (`papeis_ativos_usuario_no_orgao`) e valida permissão (`exigir_permissao`).
  2. Valida o estado atual da manifestação contra a matriz de transições permitidas (por exemplo: `encerrada` recusa `responder_conclusiva`, `encaminhar`, `responder_intermediaria` e aceita somente `reabrir` dentro do prazo configurado).
  3. Atualiza estado, grava `Resposta` / `Encaminhamento` / reclassificação conforme a ação e cria `Tramite` na mesma operação atômica.
- **Cinco situações exibidas + semáforo:** função auxiliar `obter_situacao_manifestacao(orgao, manifestacao)` mapeia os 8 estados internos em 5 situações canônicas (`aberta`, `em_andamento`, `pendente`, `respondida`, `encerrada`), consultando `StatusExibicao` para o nome/cor do órgão; o semáforo (`verde`, `amarelo`, `laranja`, `vermelho`) é calculado à parte para `prazo.html` sem jamais alterar a situação.

### 4. Cadeia de tramitação e retorno inverso (`servicos_tramitacao.py`)

- `encaminhar_manifestacao()` cria um ou mais `Encaminhamento` no mesmo lote (para unidade interna, pessoa ou ente externo), aplica `prazo_setor_dias` (ou `assunto.prazo_dias`), gera `AcessoEncaminhamento` com token único quando destinado a ente externo e atualiza a manifestação para `PENDENTE`.
- `registrar_manifestacao()` da E2 passa a invocar o gancho de roteamento automático por assunto (`RF-ATE-13`) quando `Assunto.unidade_padrao` existe e `config.modo_encaminhamento_assunto == "direto"`, passando pelas mesmas validações de `encaminhar_manifestacao` com `automatico=True`.
- `reencaminhar_encaminhamento()` verifica `config.permitir_reencaminhamento_unidade`, marca o encaminhamento atual como `reencaminhado` e cria o filho apontando para `encaminhamento_origem` (`RF-TRA-06`).
- `responder_encaminhamento()` registra parecer estruturado (`RF-TRA-10`) e texto de retorno:
  - Se houver `encaminhamento_origem` (cadeia), reativa o encaminhamento pai (`em_tratamento`) para que a unidade intermediária complemente e devolva à ouvidoria (`RN-TRA-07`);
  - Se `parecer_resultado == "fora_atribuicao"` ou ação `devolver`, devolve para a origem (ou volta à triagem `EM_ANALISE` se veio da ouvidoria);
  - Quando todos os encaminhamentos raiz da manifestação forem respondidos, `responder_conclusiva` consolida e envia ao cidadão; caso contrário exige `justificativa_pendencia` não vazia (`RN-ATE-04`).

### 5. Permissões, mascaramento e revelação sob demanda (`nucleo/permissoes.py`)

**Novas permissões por papel (alteração de regras de acesso — requer aprovação):**
- `OUVIDOR` (e `ADMIN_ORGAO` por herança): adicionar `reabrir_manifestacao`, `juntar_duplicadas`, `arquivar_manifestacao`, `vincular_manifestacao`, `revelar_dado_pessoal`, `registrar_atendimento_interno`, `gerenciar_modelos_resposta`, `responder_intermediaria`, `confirmar_encaminhamento_automatico`.
- `RESPONDENTE` e `RESPONDENTE_EXTERNO`: continuam restritos a visualizar apenas manifestações com `Encaminhamento` para a sua unidade/usuário; `obter_solicitante_para_papel()` nunca entrega CPF, e-mail ou telefone para esses papéis, e exibe `"manifestante sigiloso"` quando `identificacao == "sigilosa"` (`RN-ATE-06`, `RN-TRA-03`).
- `OUVIDOR`/`ADMIN_ORGAO`: no detalhe da manifestação, os campos pessoais do solicitante vêm ocultos por padrão e são revelados via `POST /api/manifestacoes/<id>/revelar-solicitante` (ou HTMX equivalente), exigindo `motivo` escrito e gravando em `acessos_dados_pessoais` (`RN-ATE-12`).

### 6. Interface HTMX + kit visual e rotas (`servicos_atendimento.py`, `views_painel.py`, `views_api_interna.py`)

- **Telas internas (`/painel/fila`, `/painel/manifestacoes/<id>`, `/painel/registrar`, `/painel/modelos`):** herdam de `base_painel.html` (injetando tokens `--marca` e `--marca-escura` do órgão) e usam apenas componentes de `web/templates/componentes/`.
- **Atendimento presencial/telefônico (`/painel/registrar`):** reaproveita `registrar_manifestacao()` com `canal` presencial/telefone e o autocomplete existente `/api/solicitantes/buscar` (`RF-POR-12`, `RF-ATE-07`).
- **Acesso externo por link seguro (`/externo/encaminhamento/<token>`):** valida `token_hash`, expiração (`expira_em`) e uso prévio (`usado_em`); renderiza apenas a versão pseudonimizada e permite envio único de parecer/devolução sem login (`RN-TRA-03`).
- **Endpoints JSON internos:** `GET/POST /api/manifestacoes`, `GET /api/manifestacoes/<id>`, `POST /api/manifestacoes/<id>/acoes`, `POST /api/manifestacoes/<id>/revelar-solicitante`, `POST /api/manifestacoes/<id>/mensagens`, `POST /api/mensagens/<id>/ler`, `POST /api/manifestacoes/<id>/vinculos`.

## Risks / Trade-offs

- **Consistência entre `Encaminhamento` e `Manifestacao.status` em múltiplas unidades:** se dois encaminhamentos estiverem abertos e um responder enquanto o outro ainda está `pendente`, a manifestação permanece em `PENDENTE` até todos concluírem ou até o ouvidor justificar a consolidação (`RN-ATE-04`). Mitigação: lock pessimista (`select_for_update()`) na manifestação dentro de `executar_acao` e cálculo explícito de pendências abertas.
- **Uso de link externo por scanners corporativos de e-mail (pré-fetch GET):** se um scanner fizer `GET` no link e o token já expirasse no `GET`, o ente externo perderia o acesso antes de responder. Mitigação: `GET` apenas valida o token e exibe o formulário; `usado_em` só é marcado no `POST` válido que conclui a resposta/devolução (`RN-TRA-03`).
- **Vazamento acidental de dados pessoais em templates ou consultas de fila do setor:** respondente com acesso restrito poderia inferir nome/CPF pelo filtro de busca textual na fila. Mitigação: quando o usuário não possui papel de ouvidor/gestor/admin, a query da fila restringe o filtro textual ao relato/protocolo/assunto e usa `vw_solicitantes_mascarados` / `obter_solicitante_para_papel()`.

## Itens que requerem aprovação explícita antes da execução (`AGENTS.md`)

1. Criação das migrações `nucleo/0003_configuracao_e3_tramitacao.py`, `manifestacoes/0003_tramitacao_atendimento.py` e `manifestacoes/0004_rls_triggers_e3.py`.
2. Adição de 9 tabelas sujeitas a RLS e policies para `ouvidoria_app` + triggers imutáveis/constraints SQL.
3. Inclusão de novas ações de permissão em `web/nucleo/permissoes.py` e atualização de protótipos/kit apenas se necessário manter compatibilidade do `base_painel.html` (sem quebrar `prototipos`).
