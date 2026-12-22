# Design — E5: Notificações e pesquisa de satisfação

## Context

Com a conclusão das entregas E1 a E4, o cidadão já registra manifestações e pedidos LAI, consulta protocolos, envia complementações e interpõe recursos; porém o envio de avisos ainda se restringe ao e-mail síncrono na criação da manifestação (E2), sem modelos parametrizáveis por órgão, sem fila com retentativas nem pesquisa de satisfação vinculada à resposta conclusiva.

Esta entrega implementa a fila transacional de avisos e a pesquisa de satisfação previstas em [proposal.md](proposal.md) e [docs/SPEC.md](../../../docs/SPEC.md) (`RF-NOT-01`, `RNF-NOT-02`, `RF-NOT-04`).

## Goals / Non-Goals

**Goals:**
- Garantir que todo evento visível ao cidadão (registro, andamento/encaminhamento, pedido de complementação, resposta intermediária/conclusiva, prorrogação e recurso LAI) enfileire notificação com o modelo configurado pelo órgão e link direto para acompanhamento (`RF-NOT-01`).
- Processar a fila via worker/comando agendado usando `FOR UPDATE SKIP LOCKED`, registrando cada tentativa e realizando até 3 retentativas em caso de falha do provedor (`RNF-NOT-02`).
- Disponibilizar pesquisa de satisfação por link único após a resposta conclusiva (nota 1 a 5, "foi resolvido?", comentário), respondível uma única vez; reabrir o link exibe a avaliação já salva (`RF-NOT-04`).
- Suportar SMS opcional por órgão com registro de custo em centavos (`custo_centavos`) sem adicionar dependências externas.

**Non-Goals:**
- Disparo ativo de mensagens pelo WhatsApp (fica para a entrega E7).
- Adição de broker externo como Celery/Redis: o worker opera diretamente sobre PostgreSQL + tabela `notificacoes`, conforme arquitetura do MVP.

## Decisions

### 1. App dedicado `web/notificacoes` e esquema em 3FN

**Alternativa escolhida:** criar o app Django `web/notificacoes` (conforme estrutura declarada em `AGENTS.md`) com 4 tabelas normalizadas em 3FN, todas com `orgao` FK, `OrgaoManager` + `ENABLE/FORCE ROW LEVEL SECURITY` para `ouvidoria_app` e 100% de comentários `db_comment`.  
**Alternativa descartada:** guardar tentativas em `JSONField` dentro de `notificacoes` — violaria a Decisão 0006 (`RNF-DAD-01`) e dificultaria auditoria e consulta SQL das falhas.

**Migrações necessárias (requerem aprovação antes da execução):**
1. **`nucleo/migrations/0005_configuracao_e5_notificacoes.py`:**
   - Em `OrgaoConfiguracao`:
     - `sms_avisos_ativos` (`BooleanField`, default `False`, `docs/SPEC.md` E5)
     - `url_base_portal` (`URLField`, blank=True, default `""`, usada para montar o link absoluto do protocolo e da pesquisa de satisfação nos e-mails)
2. **`notificacoes/migrations/0001_initial.py`:**
   - `TemplateNotificacao` (`db_table = "templates_notificacao"`): `orgao`, `evento` (`registro`, `andamento`, `pedido_complementacao`, `prorrogacao`, `resposta_intermediaria`, `resposta_conclusiva`, `recurso`, `decisao_recurso`), `canal` (`email` | `sms`), `assunto`, `corpo` (com variáveis `{nome}`, `{protocolo}`, `{codigo_acesso}`, `{link_protocolo}`, `{link_pesquisa}`, `{prazo}`, `{orgao}`, `{texto}`), `ativo`, `atualizado_em`; único por `(orgao, evento, canal)`.
   - `Notificacao` (`db_table = "notificacoes"`): `orgao`, `manifestacao`, `canal`, `evento`, `destino`, `assunto`, `corpo`, `status` (`pendente`, `enviada`, `falha`, `esgotada`), `tentativas`, `max_tentativas` (default `4` = tentativa inicial + 3 retentativas), `proxima_tentativa_em`, `enviado_em`, `ultimo_erro`, `custo_centavos` (default `0`), `criado_em`.
   - `TentativaNotificacao` (`db_table = "tentativas_notificacao"`): `orgao`, `notificacao` FK, `numero_tentativa`, `sucesso` bool, `erro`, `ocorrido_em`.
   - `PesquisaSatisfacao` (`db_table = "pesquisas_satisfacao"`): `orgao`, `manifestacao` (`OneToOneField`), `token_hash` (SHA-256 único), `nota` (`PositiveSmallIntegerField`, `null=True`), `resolvido` (`BooleanField`, `null=True`), `comentario` (`TextField`, default `""`), `respondido_em` (`DateTimeField`, `null=True`), `criado_em`.
3. **`notificacoes/migrations/0002_rls_triggers_notificacoes.py`:**
   - `GRANT SELECT, INSERT, UPDATE, DELETE` nas 4 tabelas para `ouvidoria_app` + sequences.
   - `ENABLE/FORCE ROW LEVEL SECURITY` + policy `p_isolamento_orgao` nas 4 tabelas.
   - `CHECK` constraints: `nota BETWEEN 1 AND 5` em `pesquisas_satisfacao`, `max_tentativas >= 1` em `notificacoes`.
   - Triggers de auditoria (`nucleo_auditar_alteracao()`) em `templates_notificacao`, `notificacoes` e `pesquisas_satisfacao`.

### 2. Fila transacional, retentativas e compatibilidade com E2 (`RF-NOT-01`, `RNF-NOT-02`)

- **Desacoplamento e prova de envio:**
  - `web/notificacoes/provedores.py`: encapsula envio por e-mail via `django.core.mail.send_mail` e envio SMS via provedor configurado em `SMS_PROVEDOR` (`nenhum` em desenvolvimento / `log` / HTTP).
  - `web/notificacoes/servicos.py`:
    - `obter_template_notificacao(orgao, evento, canal)`: busca `TemplateNotificacao` ativo do órgão; quando o órgão ainda não personalizou, utiliza modelos padrão legais em português.
    - `enfileirar_notificacao_evento(orgao, manifestacao, evento, *, codigo_acesso="", texto_evento="", enviar_imediato=False)`: se a manifestação tiver destinatário identificado com e-mail (e/ou telefone com `sms_avisos_ativos=True`), cria `Notificacao` e opcionalmente despacha imediatamente dentro de `_executar_tentativa_envio()`.
    - **Compatibilidade com E2 (`test_rf_por_01`):** no `registrar_manifestacao()` em `web/manifestacoes/servicos.py`, substitui o `send_mail()` avulso pela chamada ao `enfileirar_notificacao_evento(..., evento="registro", enviar_imediato=True)`: continua produzindo exatamente 1 e-mail em `mail.outbox` com protocolo e código de acesso quando há e-mail, mas agora registrado em `notificacoes` e usando o template do órgão!
    - **Demais eventos:** `executar_acao()` (encaminhamento, pedido de complementação, resposta intermediária, resposta conclusiva, prorrogação), `enviar_complementacao()`, `interpor_recurso_lai()` e `decidir_recurso_lai()` enfileiram notificação por evento visível ao cidadão.
    - **Retentativa até 3 vezes (`RNF-NOT-02`):** cada tentativa cria `TentativaNotificacao(numero_tentativa=...)` e incrementa `notificacao.tentativas`. Falhou e `tentativas < max_tentativas` (4)? Marca `status = "falha"`, agenda `proxima_tentativa_em` (backoff exponencial curto) e mantém na fila. Atingiu `max_tentativas`? Marca `status = "esgotada"`. O worker `processar_fila_notificacoes()` usa `select_for_update(skip_locked=True)` para segurança concorrente e expõe o comando `python manage.py processar_notificacoes`.

### 3. Pesquisa de satisfação por link único (`RF-NOT-04`)

- Ao emitir `resposta_conclusiva` em `executar_acao()`, `garantir_pesquisa_satisfacao(orgao, manifestacao)` cria (ou reaproveita) o registro em `pesquisas_satisfacao` e gera o token secreto enviado no corpo do e-mail conclusivo (`link_pesquisa`: `/{slug}/pesquisa/{token}`).
- Ao abrir `GET /{slug}/pesquisa/{token}`:
  - Se `respondido_em is None`: renderiza formulário acessível (`pesquisa_satisfacao.html` com `base_portal.html` e kit, `axe-core` limpo em 360px) pedindo nota 1 a 5, "Sua demanda foi resolvida?" e comentário opcional.
  - No `POST`: valida `nota in 1..5` e `resolvido is not None`, grava com `transaction.atomic()` + `select_for_update()`, e marca `respondido_em`.
  - Se o cidadão (ou script) reabrir o link após `respondido_em` preenchido (GET ou segundo POST), o sistema **não permite alterar** e exibe a avaliação já registrada (e na API retorna `409 Conflict` no segundo POST).

### 4. Rotas, Views e Painel

- Portal e API pública:
  - `GET/POST /<slug:slug>/pesquisa/<str:token>` (`pesquisa_satisfacao`)
  - `POST /api/public/<slug:slug>/pesquisa/<str:token>` (`api_public_pesquisa`)
- Painel interno:
  - `GET/POST /painel/notificacoes` (`painel_notificacoes`): exibe últimas notificações/tentativas do órgão (status, falhas, tentativas e custo SMS) e formulário de customização dos `TemplateNotificacao` para `OUVIDOR`/`ADMIN_ORGAO`, com link no `menu_painel`.

## Risks / Trade-offs

- **Falha no provedor durante registro síncrono no portal:** se o servidor SMTP falhar exatamente durante `registrar_manifestacao()`, deixar a exceção vazar quebraria a gravação do protocolo do cidadão. Mitigação: `_executar_tentativa_envio()` captura falhas de entrega (`Exception`/`OSError`), grava `TentativaNotificacao(sucesso=False)` + `ultimo_erro` e agenda retentativa, sem impedir o protocolo de ser salvo.
- **Privacidade do token da pesquisa:** como `PesquisaSatisfacao` guarda apenas `token_hash` (SHA-256), o token em claro só é gerado no momento da resposta conclusiva para compor o e-mail/notificação. Mitigação: gerar o link uma única vez na transição `responder_conclusiva` antes de chamar `enfileirar_notificacao_evento()`, preservando zero armazenamento do token em claro fora do corpo da notificação.

## Itens que requerem aprovação explícita antes da execução (`AGENTS.md`)

1. Criação do novo app Django `web/notificacoes` e seu registro em `INSTALLED_APPS` em `web/config/settings.py`.
2. Criação das migrações `nucleo/0005_configuracao_e5_notificacoes.py`, `notificacoes/0001_initial.py` e `notificacoes/0002_rls_triggers_notificacoes.py`.
3. Aplicação de políticas `ENABLE/FORCE ROW LEVEL SECURITY` para `ouvidoria_app`, `CHECK` constraints e auditoria nas 4 novas tabelas (`templates_notificacao`, `notificacoes`, `tentativas_notificacao`, `pesquisas_satisfacao`).
