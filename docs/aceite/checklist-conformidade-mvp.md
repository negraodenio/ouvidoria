# Checklist de Conformidade do MVP — VOX.ia

| Pilar | Controle implementado | Evidência técnica / teste | Status |
| --- | --- | --- | --- |
| Multi-órgão / Isolamento | Manager por órgão + `ENABLE/FORCE ROW LEVEL SECURITY` para `ouvidoria_app` em todas as tabelas de negócio | `test_rls_*` (E1–E9) | Atendido |
| Camada analítica | Schema `analitico` isolado, papel somente leitura `ouvidoria_analitico`, `statement_timeout`, zero colunas pessoais | `test_rls_e_camada_analitica_e6.py` | Atendido |
| Autenticação e acesso | Login individual, TOTP obrigatório para `ADMIN_ORGAO` e `OUVIDOR`, bloqueio por tentativas, expiração por inatividade | `nucleo/tests/` (E1) | Atendido |
| LGPD | Consentimento versionado, CPF cifrado, máscara para setor, exportação do titular (`RNF-CON-01`), retenção/anonimização (`RNF-CON-02`) | `test_aceite_e9_migracao_lgpd.py` | Atendido |
| Auditoria e imutabilidade | Triggers append-only em `auditoria`, `tramites` imutável (DELETE apenas em exclusão contratual comprovada), imutabilidade de `criado_em`/relato | `test_rls_e_schema_e9.py`, `test_aceite_e2_*` | Atendido |
| Acessibilidade | Templates Django com kit `web/templates/componentes/`, alto contraste, fonte A+/A−, VLibras, Playwright + `axe-core` com 0 violações | `test_*_e2e.py` (E1–E9) | Atendido |
| Modelo 3FN e dicionário | Zero `JSONField` fora das exceções da Decisão 0006; 100% dos objetos e colunas comentados | `verificacoes_schema.py` e `docs/glossario-dados.md` | Atendido |
| Desempenho | Índices compostos por `orgao_id` + paginação; fila e detalhe `< 2s` com 300 registros de Vila Esperança | `test_ensaio_poc_vila_esperanca.py` | Atendido |
| Devolução e encerramento | Exportação completa ZIP (SHA-256) + exclusão comprovada com Termo em PDF (`RF-MIG-02`, `RN-MIG-03`) | `test_aceite_e9_migracao_lgpd.py` | Atendido |
| Backup e disponibilidade | Deploy Docker/Render, `/health` verificado, `check --deploy` limpo; backup diário e monitor externo configurados em produção | Operacional (infraestrutura) | Preparado |
