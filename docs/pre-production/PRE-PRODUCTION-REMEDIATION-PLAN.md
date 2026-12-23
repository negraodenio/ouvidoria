# PRE-PRODUCTION REMEDIATION PLAN — VOX.ia

## Prioridade P0 — Obrigatório antes de GO (Bloqueadores de Produção)

| Item | Risco | Ação | Critério de aceitação |
|---|---|---|---|
| P0.1 | `CRIT-01` | Rotacionar senha do Postgres Supabase, chaves Supabase (`service_role`/`anon`), `SECRET_KEY` e senha de `admin`. | Credenciais antigas retornam falha de autenticação; novas funcionam apenas via env vars. |
| P0.2 | `HIGH-04` / `LOW-01` | Criar projeto Supabase de **produção** separado em **São Paulo (`sa-east-1`)**, sem dados de seed. | `migrate` concluído no novo projeto; `/health` responde `200 OK` sem `vila-esperanca`. |
| P0.3 | `CRIT-02` | Configurar `django-storages[s3]` no `STORAGES["default"]` apontando para o bucket privado `anexos-ouvidoria` (URLs assinadas temporárias). | Upload de anexo e evidência antes/depois persiste após novo deploy serverless e não é acessível sem assinatura. |
| P0.4 | `HIGH-03` | Adicionar `verificar_e_registrar_limite_ip`, limite de payload/áudio e validação anti-abuso/CAPTCHA em `api_public_chamados_proximos` e `api_public_triagem_multimodal`. | Testes automatizados confirmam HTTP `429` no excesso e `400` para payload/áudio inválido. |

## Prioridade P1 — Recomendado antes ou no lançamento assistido

| Item | Risco | Ação | Critério de aceitação |
|---|---|---|---|
| P1.1 | `HIGH-01` | Configurar credenciais reais de SMTP, SMS (opcional), WhatsApp BSP e IA externa em staging. | Recebimento real de aviso de protocolo, webhook HMAC válido e resposta mascarada validados. |
| P1.2 | `HIGH-02` | Extrair JS inline para arquivos em `web/static/js/` e ativar header `Content-Security-Policy`. | Header CSP presente em produção; telas principais sem violações no console do navegador. |
| P1.3 | `HIGH-05` | Agendar crons de prazos/alertas, fila de notificações, `analitico.atualizar_camada_analitica()` e `gerar_boletim_semanal`. | Execução registrada com sucesso em staging e alerta em caso de falha. |
| P1.4 | `MED-04` | Restringir `/admin/` por allowlist de IP, desabilitar em produção ou exigir TOTP no acesso. | Tentativa sem 2FA/allowlist recebe `403` ou redireciona para verificação. |
| P1.5 | `MED-01` | Reexecutar sondas HTTP/TLS ao vivo, cabeçalhos de segurança e auditoria de catálogo remoto a partir de rede estável/CI. | Todos os endpoints retornam status esperado (`200`/`302`/`403`) e `listar_objetos_sem_comentario() == []` no banco de produção. |

## Prioridade P2 — Pós-lançamento / Evolução contínua

| Item | Risco | Ação | Critério de aceitação |
|---|---|---|---|
| P2.1 | `MED-03` | Ajustar `conn_max_age` para serverless e executar teste de carga controlado (k6/Locust). | Relatório p95 < 1 s e 0 erros de conexão no pooler. |
| P2.2 | `MED-02` | Refatorar `painel_detalhe`, `api_relatorios` e modularizar `web/manifestacoes/models.py`. | Archify Code Analysis sem avisos de complexidade > 30 e suíte `pytest` verde. |
| P2.3 | `LOW-02` | Ativar Sentry/monitor de uptime (`/health`) e executar drill documentado de backup/restore. | Alerta disparado em falha simulada e RTO/RPO medidos. |
