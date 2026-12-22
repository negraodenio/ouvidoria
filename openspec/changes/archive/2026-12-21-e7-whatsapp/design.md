# Design — E7: Canal WhatsApp e controle de conversas

## Context

Com o MVP de 5 semanas concluído e arquivado (E0–E6 e E9), iniciamos as entregas pós-MVP pelo canal **WhatsApp** (`e7-whatsapp`), conforme [proposal.md](proposal.md), [specs/canal-whatsapp/spec.md](specs/canal-whatsapp/spec.md) e [docs/SPEC.md](../../../docs/SPEC.md) (Entregas › E7).

Nota: o envio opcional de SMS com registro de custo (`RF-NOT-03`) já foi entregue na E5 (`sms_avisos_ativos` e `custo_centavos` em `notificacoes`) e será coberto nos cenários de regressão/integração desta entrega.

## Goals / Non-Goals

**Goals:**
- Receber webhooks do BSP WhatsApp com validação obrigatória de assinatura HMAC (`RNF-WPP-01`), recusando e auditando requisições sem assinatura válida.
- Disponibilizar atendimento guiado por estados (`menu`, `nova_manifestacao`, `consultar`, `duvidas`, `humano`) que registra manifestações com `canal="whatsapp"` e devolve o protocolo na própria conversa (`RF-WPP-02`).
- Permitir transbordo para atendimento humano com fila dedicada no painel `/painel/whatsapp` (`RF-WPP-03`).
- Respeitar o modo só receptivo (`whatsapp_avisos_ativos = False`), impedindo qualquer disparo ativo de andamento pelo WhatsApp (`RN-WPP-04`).
- Contabilizar conversas por órgão, mês e categoria (utilidade/serviço/iniciada pelo cidadão) para controle de custo (`RF-WPP-05`).
- Responder dúvidas frequentes a partir da Carta de Serviços do órgão e transferir automaticamente para a fila humana quando não houver correspondência (`RF-IA-05`, usando busca determinística local enquanto o serviço completo de IA da E8 não estiver acoplado).

**Non-Goals:**
- Integração com modelo generativo externo nesta entrega (fica para a E8 em `services/ia`).
- Disparo em massa / campanhas segmentadas.

## Decisions

### 1. Novo app `web/whatsapp` e tabelas 3FN + exceção `conversas_whatsapp.contexto`

- `ConversaWhatsapp` (`db_table = "conversas_whatsapp"`): `orgao`, `telefone`, `estado` (`menu`, `nova_tipo`, `nova_assunto`, `nova_descricao`, `consultar_protocolo`, `consultar_codigo`, `duvida`, `aguardando_humano`, `em_atendimento`, `encerrada`), `contexto` (`JSONField`, exceção 3 já prevista em `EXCECOES_JSON_DECISAO_0006` — limpo ao encerrar), `atendente` (`Pessoa` opcional), `manifestacao_ultima` (FK opcional `Manifestacao`), `ano_mes`, `tipo_conversa` (`servico`, `utilidade`, `atendimento_humano`), `iniciada_em`, `atualizada_em`, `encerrada_em`.
- `MensagemWhatsapp` (`db_table = "mensagens_whatsapp"`): `orgao`, `conversa` (FK `ConversaWhatsapp`), `direcao` (`entrada` | `saida`), `conteudo`, `provedor_id` (único opcional para idempotência), `enviada_em`.
- Todas com `OrgaoManager`, `ENABLE/FORCE ROW LEVEL SECURITY` para `ouvidoria_app`, triggers de auditoria e 100% de `db_comment`.

### 2. Webhook autenticado e idempotente (`RNF-WPP-01`)

- Endpoint `POST /api/webhooks/whatsapp/<slug:slug>` (e `POST /api/webhooks/whatsapp` com resolução pelo `orgao_slug` do payload):
  - Valida cabeçalho `X-Hub-Signature-256` via HMAC-SHA256 usando `WHATSAPP_WEBHOOK_SECRET` (ambiente) e `hmac.compare_digest`.
  - Assinatura ausente ou inválida retorna HTTP `403`, descarta o evento e grava `Auditoria(acao=ACESSO_NEGADO, entidade="webhook_whatsapp")`.
  - Usa `provedor_id` para evitar processamento duplicado em reenvios do BSP.

### 3. Máquina de estados, Carta de Serviços e modo só receptivo

- **`web/whatsapp/servicos_conversa.py`:** processa a mensagem de entrada conforme o estado da conversa:
  - `menu`: `1` nova manifestação, `2` consultar protocolo, `3` tirar dúvida (Carta de Serviços), `4` falar com atendente (`aguardando_humano`).
  - `nova_*`: coleta tipo, assunto e descrição, cria a manifestação via `registrar_manifestacao(..., canal="whatsapp", identificacao="anonima" | "identificada")`, limpa `contexto` e responde com o protocolo e código de acesso.
  - `duvida`: busca termos nos assuntos/serviços do órgão; se não encontrar correspondência clara, transfere imediatamente para `aguardando_humano` (`RF-IA-05`).
- **Modo só receptivo (`RN-WPP-04`):** `notificar_andamento_whatsapp(orgao, manifestacao, texto)` verifica `config.whatsapp_avisos_ativos`; se `False`, retorna imediatamente sem enviar mensagem nem criar saída no provedor.

### 4. Fila humana e controle de custo no painel (`/painel/whatsapp`)

- Tela `/painel/whatsapp` (herda `base_painel.html`, usando apenas componentes do kit) para `OUVIDOR` e `ADMIN_ORGAO`:
  - Fila de conversas em `aguardando_humano` / `em_atendimento` com resposta manual do atendente e encerramento (limpando `contexto`).
  - Resumo mensal de conversas por órgão e `tipo_conversa` (`RF-WPP-05`).

## Itens que requerem aprovação explícita antes da execução (`AGENTS.md`)

1. Criação do novo app `web/whatsapp` e seu registro em `INSTALLED_APPS` em `web/config/settings.py`.
2. Criação das migrações `whatsapp/migrations/0001_initial.py` e `whatsapp/migrations/0002_rls_triggers_whatsapp.py`.
3. Aplicação de políticas RLS para `ouvidoria_app` e triggers de auditoria em `conversas_whatsapp` e `mensagens_whatsapp`.
