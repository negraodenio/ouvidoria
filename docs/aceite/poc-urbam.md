# Checklist de aceite – prova de conceito URBAM (LCE 103/2026)

Fonte: anexo "Prova de Conceito" do pregão LCE 103/2026 da URBAM (São José dos Campos), sessão em 11/12/2026.
Regra de aprovação deles: 100% dos 32 eliminatórios (E) e pelo menos 70% dos 18 classificatórios (C), testados ao vivo,
sem protótipo, só com funcionalidades nativas. Usamos esta lista como teste de aceite do MVP: na E9 ela é ensaiada inteira.

Atualize a coluna "Situação" conforme as entregas forem aceitas (Pendente → Implementado → Ensaiado).

| Nº | Requisito | Tipo | Entrega | Cobertura planejada | Situação |
| --- | --- | --- | --- | --- | --- |
| 1 | Sistema 100% web | E | E0 | Atende no MVP | Ensaiado |
| 2 | Funcionamento 24x7 | E | E0, E9 | Atende no MVP | Implementado |
| 3 | Multiusuário simultâneo | E | E1 | Atende no MVP | Ensaiado |
| 4 | Controle de acesso por perfis | C | E1 | Atende no MVP | Ensaiado |
| 5 | Autenticação individual | C | E1 | Atende no MVP | Ensaiado |
| 6 | Criptografia de dados | E | E0, E1 | Atende no MVP | Ensaiado |
| 7 | Registro de logs e auditoria | E | E1 | Atende no MVP | Ensaiado |
| 8 | Gestão completa de usuários | C | E1 | Atende no MVP | Ensaiado |
| 9 | Formulário parametrizável | C | E1 | Versão simples no MVP | Ensaiado |
| 10 | Classificação por tipo de manifestação | C | E2 | Atende no MVP | Ensaiado |
| 11 | Registro de manifestação anônima | E | E2 | Atende no MVP | Ensaiado |
| 12 | Upload de evidências (multiformato: DOCX, PDF, JPEG, PNG, MP4) | C | E2 | Atende no MVP | Ensaiado |
| 13 | Diferenciação entre munícipe e colaborador | C | E1, E2 | Atende no MVP | Ensaiado |
| 14 | Geração automática de protocolo | E | E2 | Atende no MVP | Ensaiado |
| 15 | Consulta por protocolo | E | E2 | Atende no MVP | Ensaiado |
| 16 | Aceite LGPD | E | E2 | Atende no MVP | Ensaiado |
| 17 | Painel de controle (dashboard) | E | E3, E6 | Atende no MVP | Ensaiado |
| 18 | Visualização completa das manifestações | C | E3 | Atende no MVP | Ensaiado |
| 19 | Classificação e reclassificação (guardando a original) | C | E3 | Atende no MVP | Ensaiado |
| 20 | Filtros e pesquisa avançada | C | E3 | Atende no MVP | Ensaiado |
| 21 | Histórico completo e linha do tempo | E | E3 | Atende no MVP | Ensaiado |
| 22 | Configuração de fluxo de atendimento | E | E1, E3 | Atende no MVP | Ensaiado |
| 23 | Encaminhamento por área | E | E3 | Atende no MVP | Ensaiado |
| 24 | Registro de etapas do processo | E | E3 | Atende no MVP | Ensaiado |
| 25 | Controle automático de SLA | E | E4 | Atende no MVP | Ensaiado |
| 26 | Alertas automáticos de prazos | C | E4 | Atende no MVP | Ensaiado |
| 27 | Registro de responsáveis por etapa | E | E3 | Atende no MVP | Ensaiado |
| 28 | Garantia de anonimato | E | E2 | Atende no MVP | Ensaiado |
| 29 | Proteção da identidade do denunciante (pseudonimização) | E | E10 | Atende no MVP | Pendente |
| 30 | Segregação de acesso por perfil | E | E1, E10 | Atende no MVP | Pendente |
| 31 | Acesso restrito à comissão | E | E10 | Atende no MVP | Pendente |
| 32 | Registro de análise e parecer | E | E10 | Atende no MVP | Pendente |
| 33 | Registro da decisão final | E | E10 | Atende no MVP | Pendente |
| 34 | Comunicação com o manifestante | E | E2, E3 | Atende no MVP | Ensaiado |
| 35 | Comunicação entre áreas | E | E3 | Atende no MVP | Ensaiado |
| 36 | Registro das interações | C | E3 | Atende no MVP | Ensaiado |
| 37 | Parametrização de indicadores para relatórios e dashboards | E | E6 | Atende no MVP (filtros e painéis salvos) | Ensaiado |
| 38 | Exportação de dados | E | E6 | Atende no MVP | Ensaiado |
| 39 | Canal web 24h e WhatsApp | E | E2, E7 | Atende no MVP | Pendente |
| 40 | Canal adicional (0800, aplicativo etc.) | C | E2 | Parcial: PWA; 0800 com parceiro | Pendente |
| 41 | Preenchimento do formulário inicial em todos os canais | C | E9 | Atende no MVP | Implementado |
| 42 | Classificação correta das manifestações | C | E3, E8 | Atende no MVP | Implementado |
| 43 | Encaminhamento adequado aos usuários e áreas | E | E3 | Atende no MVP | Ensaiado |
| 44 | Configuração de fluxos conforme o termo de referência | E | E9 | Atende no MVP | Implementado |
| 45 | Criação de perfis (ouvidor, comissão etc.) | E | E1, E10 | Atende no MVP | Implementado |
| 46 | Ambiente pronto para operação | E | E9 | Atende no MVP | Ensaiado |
| 47 | Apresentação do plano de treinamento | C | E9 | Serviço: preparar | Pendente |
| 48 | Material de apoio disponível | C | E9 | Serviço: preparar | Pendente |
| 49 | Demonstração do suporte técnico (service desk) | C | E9 | Ferramenta de mercado | Pendente |
| 50 | Exportação completa de base e anexos em formato estruturado | E | E6, E9 | Atende no MVP | Ensaiado |

Eliminatórios: 32 · Classificatórios: 18 · Cobertura planejada: 32/32 eliminatórios e 15/18 classificatórios (83%).

## Outros requisitos do termo de referência que entram no produto

- Tramitação para setor, colaborador específico e ente externo; mensagens internas entre áreas (E3).
- Vínculos entre manifestações com grafo (E3 manual, E10 grafo e sugestões).
- Status com nomes definidos pelo órgão; prazos por tipo de manifestação (E1, E4).
- WhatsApp só receptivo por configuração do órgão (E7).
- Exportação em XLSX, DOCX, CSV e PDF; auditoria exportável (E6).
- Exclusão comprovada dos dados ao fim do contrato e entrega do arquivo de protocolos ao sucessor (E9).
- SLA de suporte: crítico 4h/8h, alto 8h/12h, médio 12h/24h, baixo 24h/5 dias; disponibilidade ≥ 99% (serviço).
- Implantação em até 30 dias corridos após a ordem de serviço (meta: por configuração, sem código).
