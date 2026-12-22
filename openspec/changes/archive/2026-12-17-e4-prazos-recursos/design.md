# Design — E4: Motor de prazos e recursos

## Context

Com a conclusão e arquivamento da E1 (`configuracao-orgao`, `orgaos-acesso`, `unidades-pessoas`, `base-visual`, `modelo-dados`), da E2 (`portal-cidadao`) e da E3 (`atendimento-interno`, `tramitacao`), o sistema já persiste manifestações e pedidos LAI, gera encaminhamentos em cadeia e executa ações transacionais centralizadas em `executar_acao()`.

Esta entrega substitui a contagem simplificada da entrada por um motor completo de prazos legais (dias corridos ou úteis com feriados nacionais/locais, suspensão, retomada, prorrogação única, arquivamento automático e alertas diários) e implementa o fluxo completo de recursos LAI em 1ª e 2ª instâncias definidos em [proposal.md](proposal.md) e [docs/SPEC.md](../../../docs/SPEC.md).

## Goals / Non-Goals

**Goals:**
- Calcular `prazo_final` determinístico considerando contagem configurável do órgão (`corridos` vs `uteis`), fins de semana, feriados nacionais (`orgao=None`) e municipais/locais (`Feriado`), suspensão por pedido de complementação, retomada, prorrogação única e ajuste automático para o próximo dia útil quando o vencimento cair em dia sem expediente (`RN-PRZ-01`, `RN-PRZ-02`, `RN-PRZ-03`, `RN-PRZ-04`).
- Disponibilizar processo diário idempotente (via serviço e comando CLI para o cron do Render + registro em `jobs`) que arquiva manifestações sem complementação após 20 dias (`RN-PRZ-05`), atualiza `alerta_prazo` (`verde`, `amarelo`, `laranja`, `vermelho`) e registra alertas para ouvidor e setor em 5 dias, 1 dia e no vencimento (`RF-PRZ-06`).
- Permitir interposição de recurso LAI pelo cidadão (portal e API pública) em até 10 dias a partir da ciência da resposta, e decisão pela `AUTORIDADE_RECURSO` em até 5 dias em 1ª e 2ª instâncias (`RN-REC-01`, `RN-REC-02`).

**Non-Goals:**
- Disparo efetivo de e-mails ou SMS pelos alertas e recursos (entra na E5 — na E4 os eventos ficam estruturados em `alertas_prazo` e `tramites` prontos para a fila de notificações).
- Adição de novas bibliotecas Python ou Node (calendário de dias úteis e feriados é resolvido diretamente em Python sobre a tabela `feriados` em 3FN).

## Decisions

### 1. Extensão de esquema em 3FN e novas migrações

**Alternativa escolhida:** manter prazos configuráveis tipados em `OrgaoConfiguracao`, métricas de contagem/semáforo em `Manifestacao`, e criar 3 tabelas dedicadas (`recursos_lai`, `alertas_prazo` e `jobs`) com colunas tipadas em 3FN.  
**Alternativa descartada:** guardar histórico de alertas, recursos ou payloads de job em campos `JSONB` — violaria a Decisão 0006 (`RNF-DAD-01`) e dificultaria índices por data/instância.

**Migrações necessárias (requerem aprovação antes da execução):**
1. **`nucleo/migrations/0004_configuracao_e4_prazos_recursos.py`:**
   - Em `OrgaoConfiguracao`:
     - `prazo_prorrogacao_setor_dias` (`PositiveSmallIntegerField`, default `20`, `RN-PRZ-01`)
     - `prazo_complementacao_dias` (`PositiveSmallIntegerField`, default `20`, `RN-PRZ-01`)
     - `prazo_recurso_interposicao_dias` (`PositiveSmallIntegerField`, default `10`, `RN-REC-01`)
     - `prazo_recurso_decisao_dias` (`PositiveSmallIntegerField`, default `5`, `RN-REC-02`)
2. **`manifestacoes/migrations/0005_prazos_recursos.py`:**
   - Em `Manifestacao`:
     - `dias_prorrogados` (`PositiveIntegerField`, default `0`) — compõe explicitamente `registro + fluxo + dias_prorrogados + dias_suspensos` (`RN-PRZ-02`).
     - `prazo_complementacao_final` (`DateField`, `null=True`, `blank=True`) — data limite para resposta do cidadão à complementação (`RN-PRZ-05`).
     - `alerta_prazo` (`CharField`, escolhas `verde`, `amarelo`, `laranja`, `vermelho`, default `verde`, `RF-PRZ-06`).
     - `ciencia_resposta_em` (`DateTimeField`, `null=True`, `blank=True`) — marco inicial para contagem dos 10 dias de recurso LAI (`RN-REC-01`).
   - **Novas tabelas (`orgao` FK, `OrgaoManager`, `db_comment`):**
     - `recursos_lai` (`RecursoLai`): `manifestacao` FK, `instancia` (`1` ou `2`), `recurso_anterior` (`FK self`, `null=True`), `justificativa` (`TextField`), `prazo_decisao` (`DateField`), `situacao` (`aberto`, `deferido`, `indeferido`, `parcialmente_deferido`), `autoridade_pessoa` (`FK Pessoa`, `null=True`), `decisao_texto` (`TextField`), `criado_em`, `decidido_em`, único por `(manifestacao, instancia)`.
     - `alertas_prazo` (`AlertaPrazo`): `manifestacao` FK, `encaminhamento` (`FK Encaminhamento`, `null=True`), `nivel` (`amarelo`, `laranja`, `vermelho`), `destinatario_tipo` (`ouvidor`, `setor`), `unidade` (`FK Unidade`, `null=True`), `data_referencia` (`DateField`), `mensagem` (`TextField`), `criado_em`.
     - `jobs` (`JobAgendado`): `orgao` (`FK Orgao`, `null=True` para execução global), `tipo` (`CharField`), `referencia` (`CharField`), `executar_em` (`DateTimeField`), `status` (`pendente`, `em_execucao`, `concluido`, `erro`), `tentativas` (`PositiveSmallIntegerField`, default `0`), `erro` (`TextField`), `executado_em` (`DateTimeField`, `null=True`), `criado_em`.
3. **`manifestacoes/migrations/0006_rls_triggers_e4.py`:**
   - `GRANT SELECT, INSERT, UPDATE, DELETE` nas 3 tabelas para `ouvidoria_app` + sequences.
   - `ENABLE/FORCE ROW LEVEL SECURITY` em `recursos_lai`, `alertas_prazo` e `jobs` (em `jobs`, policy permitindo `orgao_id = app.orgao_id` ou `orgao_id IS NULL` quando execução global de cron, seguindo `Feriado`).
   - `CHECK` constraints: `instancia IN (1, 2)` e `btrim(justificativa) <> ''` em `recursos_lai`; `alerta_prazo IN ('verde', 'amarelo', 'laranja', 'vermelho')` em `manifestacoes`.
   - Triggers de auditoria (`nucleo_auditar_alteracao()`) em `recursos_lai` e `alertas_prazo`.
   - Comentários SQL garantindo 0 pendências em `listar_objetos_sem_comentario()`.

### 2. Motor de cálculo de prazos (`web/manifestacoes/servicos_prazos.py`)

- **Calendário de feriados:** consulta `Feriado.todos_orgaos.filter(Q(orgao=orgao) | Q(orgao__isnull=True))` em memória por intervalo, reduzindo idas ao banco em processamento em lote.
- **Regras de contagem (`RN-PRZ-01`, `RN-PRZ-02`, `RN-PRZ-03`):**
  - `eh_dia_util(orgao, data, feriados=None) -> bool`: retorna `False` para sábado/domingo (`weekday >= 5`) ou data presente em `Feriado` (nacional ou do órgão).
  - `ajustar_para_proximo_dia_util(orgao, data, feriados=None) -> date`: avança dia a dia até `eh_dia_util() == True` — aplicado mesmo quando `contagem_dias == 'corridos'` sempre que o vencimento cair em sábado, domingo ou feriado (`RN-PRZ-03`: *"prazo que vence em dia sem expediente MUST passar para o próximo dia útil"*).
  - `calcular_data_prazo(orgao, data_inicio, total_dias, *, feriados=None) -> date`:
    - Se `contagem_dias == 'uteis'`: avança `total_dias` dias úteis a partir de `data_inicio` (pulando fins de semana e feriados).
    - Se `contagem_dias == 'corridos'`: calcula `data_inicio + timedelta(days=total_dias)` e aplica `ajustar_para_proximo_dia_util()`.
  - `recalcular_prazo_final(orgao, manifestacao, data_referencia=None) -> date`: aplica a fórmula explícita da spec: soma `prazo_base + manifestacao.dias_prorrogados + manifestacao.dias_suspensos` (considerando `Assunto.prazo_dias` quando definido, senão `prazo_lai_dias` ou `prazo_ouvidoria_dias` conforme `fluxo`), com ajuste final para dia útil.
- **Integração com E2/E3:**
  - `registrar_manifestacao()` em `web/manifestacoes/servicos.py` passa a usar `calcular_data_prazo()` para o cálculo inicial (inclusive pulando feriado quando cair em dia sem expediente).
  - `pedir_complementacao` em `servicos_fluxo.py` grava `prazo_complementacao_final = calcular_data_prazo(orgao, hoje, config.prazo_complementacao_dias)`.
  - `enviar_complementacao()` em `servicos.py` calcula `dias_suspensos` acumulados, limpa `prazo_complementacao_final`, recalcula `prazo_final` via `recalcular_prazo_final()` e registra trâmite com a nova data limite (`RN-PRZ-02`).
  - Nova ação `prorrogar` em `executar_acao()` (`RN-PRZ-04`): permitida uma única vez (`not manifestacao.prorrogada`), apenas por papel com permissão `prorrogar_prazo` (`OUVIDOR`/`ADMIN_ORGAO`), exige `justificativa` não vazia, soma `prazo_prorrogacao_lai_dias` ou `prazo_prorrogacao_ouvidoria_dias` em `dias_prorrogados`, recalcula `prazo_final`, marca `prorrogada=True` e grava `Tramite(evento="prorrogacao", visivel_cidadao=True)`.

### 3. Job diário de alertas e arquivamento automático (`RN-PRZ-05`, `RF-PRZ-06`)

- `processar_prazos_diarios(data_referencia=None, orgao=None) -> dict`: executado sob `transaction.atomic()` para cada órgão ativo (e registrado em `JobAgendado`):
  1. **Arquivamento por falta de complementação (`RN-PRZ-05`):** localiza manifestações em `PENDENTE` com `suspensa_desde IS NOT NULL` e `prazo_complementacao_final < hoje`; muda status para `ENCERRADA`, grava `encerrada_em` e cria `Tramite(evento="encerramento", visivel_cidadao=True)` com justificativa padrão citando o decurso do prazo de complementação.
  2. **Atualização de encaminhamentos vencidos (`RN-TRA-02`):** chama `atualizar_encaminhamentos_vencidos(orgao, referencia=hoje)` gerando alerta para ouvidoria.
  3. **Semáforo e alertas (`RF-PRZ-06`):** calcula dias restantes (`(prazo - hoje).days`) para manifestações ativas (e encaminhamentos pendentes/em tratamento), atualiza `alerta_prazo` (`amarelo` se <= 5 dias, `laranja` se <= 1 dia, `vermelho` se <= 0 / vencido, `verde` caso contrário) e cria registros em `AlertaPrazo` para **setor** e **ouvidor** sem duplicar no mesmo `(manifestacao/encaminhamento, nivel, destinatario_tipo, data_referencia)`.
- Management command `web/manifestacoes/management/commands/processar_prazos.py` chamável no cron diário do Render (e testado via `call_command`).

### 4. Recursos LAI em duas instâncias (`web/manifestacoes/servicos_recursos.py`)

- **Interposição (`interpor_recurso_lai`, `RN-REC-01`):**
  - Somente para manifestações com `fluxo == "lai"`.
  - Para **1ª instância**: exige `status == RESPONDIDA`, `justificativa` não vazia e que não exista recurso de 1ª instância ainda. Toma como referência `data_ciencia = (manif.ciencia_resposta_em or manif.respondida_em).date()` (se o cidadão consultar após a resposta e `ciencia_resposta_em` ainda for nulo, grava a ciência na consulta); calcula `data_limite = calcular_data_prazo(orgao, data_ciencia, config.prazo_recurso_interposicao_dias)`. Se `hoje > data_limite`, lança `ValidationError` explicitando a data limite (`RN-REC-01`).
  - Para **2ª instância**: exige recurso de 1ª instância já decidido como `indeferido` ou `parcialmente_deferido`, e respeita o mesmo prazo de 10 dias a partir de `recurso_1.decidido_em.date()` (`RN-REC-02`).
  - Cria `RecursoLai` com `prazo_decisao = calcular_data_prazo(orgao, hoje, config.prazo_recurso_decisao_dias)`, altera `manif.status = EstadoInterno.EM_RECURSO` e cria `Tramite(evento="recurso", visivel_cidadao=True)`.
- **Decisão (`decidir_recurso_lai`, `RN-REC-02`):**
  - Exige papel com permissão `decidir_recurso_lai` (`AUTORIDADE_RECURSO`) via `papeis_ativos_usuario_no_orgao`.
  - Valida `situacao in ("deferido", "indeferido", "parcialmente_deferido")` e `decisao_texto` não vazio.
  - Grava `decidido_em`, `autoridade_pessoa`, ajusta `manif.status = EstadoInterno.RESPONDIDA` (mantendo o histórico do recurso na linha do tempo) e cria `Tramite(evento="decisao_recurso", visivel_cidadao=True)`.

### 5. Portal, Painel e API

- **Portal público:** `consultar_manifestacao_publica()` marca `ciencia_resposta_em` na primeira consulta após resposta LAI; `consultar.html` exibe formulário de recurso LAI quando elegível (`POST /<slug>/recorrer`); `POST /api/public/<slug>/manifestacoes/<protocolo>/recurso` expõe o endpoint previsto em `docs/SPEC.md`.
- **Painel:** `painel_detalhe.html` adiciona ação de prorrogação única (`operacao="prorrogar"`) para ouvidor; nova tela `/painel/recursos` (`painel_recursos.html`) listando recursos LAI para a `AUTORIDADE_RECURSO` e demais papéis autorizados decidirem em 1ª ou 2ª instância; endpoint `POST /api/recursos/<id>/decidir`; atualização do kit `prazo.html` / `painel_fila.html` usando os valores reais de `alerta_prazo` e `AlertasPrazo`.

## Risks / Trade-offs

- **Semáforo em `Manifestacao.alerta_prazo` vs cálculo dinâmico na leitura:** sem atualizar periodicamente, um registro antigo ficaria defasado entre execuções do cron. Mitigação: o job diário (`processar_prazos_diarios`) persiste `alerta_prazo` no banco para filtros rápidos de fila e relatórios, e a camada de exibição (`calcular_semaforo_prazo`) continua refletindo qualquer mudança imediata de data.
- **Execução do job `processar_prazos` sob `ouvidoria_app` com RLS ativo:** em ambiente web ou cron conectado como `ouvidoria_app`, o processo itera por órgão usando `contexto_requisicao(orgao_id=orgao.id)`. Mitigação: o serviço usa `Orgao.todos_orgaos` apenas para listar os IDs dos órgãos ativos e executa cada órgão dentro de `with contexto_requisicao(orgao_id=orgao.id):`.

## Itens que requerem aprovação explícita antes da execução (`AGENTS.md`)

1. Criação das migrações `nucleo/0004_configuracao_e4_prazos_recursos.py`, `manifestacoes/0005_prazos_recursos.py` e `manifestacoes/0006_rls_triggers_e4.py`.
2. Adição de políticas `ENABLE/FORCE ROW LEVEL SECURITY` para `ouvidoria_app`, constraints `CHECK` e triggers de auditoria nas tabelas `recursos_lai`, `alertas_prazo` e `jobs`.
3. Inclusão eventual de permissão de visualização/listagem em `web/nucleo/permissoes.py` apenas se necessário (os papéis `OUVIDOR` -> `prorrogar_prazo` e `AUTORIDADE_RECURSO` -> `visualizar_recursos_lai` / `decidir_recurso_lai` já existem em `nucleo/permissoes.py`).
