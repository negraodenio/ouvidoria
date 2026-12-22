# Referência: DDL do SOIWEB v3 (SQL Server)

Resumo estrutural do script `DB_SOIWEB_V3_SCRIPT_COMPLETO.sql` (74 tabelas, 99 procedures, 76 views, 50 FKs).
O script não traz dados de cidadãos; mesmo assim, o original fica fora do repositório. Lei 13.460 prevalece
em caso de conflito (ver `soi-legado.md`).

## Significados confirmados no código
| Termo da tela | Onde | Significado |
| --- | --- | --- |
| Status | `Status`, procs de conclusão e retorno | 2 = Andamento (alocado); 3 = Concluído (órgão concluiu); 4 = Pendente (job diário marca o que passou do prazo); 5 = Retornado (retorno dado ao cidadão; anônimo, sugestão e elogio vão direto para 5) |
| Retornado | `UP2_ACOMPANHAMENTO_RETORNAR` | Atendente registra o retorno ao cidadão: quem, como (`TipoRetorno`) e quando (`DataRetorno`) |
| Chancela | `up2_Chancela_Atualizacao_Diaria05/15/30` | Marco de prazo (5, 15, 30 dias) gravado por job diário; em 15 dias úteis vira Pendente |
| Visão | `UP2_DETALHE_ATUALIZAON` | 1 = o responsável já abriu o detalhe (ciência) |
| Tipo Admin. | `OrgaoEntidade.TipoAdministracao` (bit) | Administração direta ou indireta |
| CQ | view com `OrgaoEntidade AS CQ` | Órgão de controle de qualidade que recebe e redistribui |

## Estruturas que viram ideias
- **Tramitação:** `UsuarioAtendimentoHistorico` com origem e destino por usuário, setor e órgão, despacho,
  data de recebimento, data de despacho e conclusão.
- **Histórico completo:** `AtendimentoHistorico` grava a foto do atendimento a cada mudança.
- **Registro de acesso:** `LogUsuarioAtendimento` e `HistoricoUsuario` (quem abriu o quê e quando).
- **Concorrência:** tabela `Concorrencia` trava o atendimento aberto por um usuário.
- **Reiteração:** tabela própria (`Reiteracao`) e segunda reiteração.
- **Perfil e satisfação ligados ao atendimento, não ao cidadão:** gênero, faixa etária, escolaridade, condição
  de ocupação, meio de contato, satisfação com o atendimento e com a resposta.
- **Consulta à base de informações registrada** (`ConsultaInformacao`: item consultado, usuário, data).
- **Classificação:** Área (tema) ↔ Assunto (N:N `TemaAssunto`), Órgão ↔ Tema (`OrgaoEntidadeTema`),
  área estratégica no órgão, texto padrão por assunto.
- **Denúncia:** tipo, órgão envolvido, número do processo, data de autuação, encerramento em dois níveis.
- **Permissões finas por usuário:** ver dados do cidadão, chancela, apoio, informação, conclusão, resposta,
  pesquisa; por órgão (`UsuarioOrgaoEntidade.Principal`, `DadosCidadao`) e por tipo de atendimento.
- **Telefonia:** tabelas `voip*` e busca de cidadão por telefone (integração com a central 156).
- **Carga "truck":** atendimentos gravados fora (unidade móvel) e carregados depois.
- **Endereços:** base de logradouros dos Correios (CEP) local.
- **Informações:** `Category` em árvore (órgão, categoria, grupo, item, local de atendimento) e `Detalhe`.

## O que não repetir
- Senha em texto (`varchar(40)`) e troca obrigatória semestral → hash do Django e 2FA.
- Telefones repetidos em colunas e texto livre no cidadão; tabela de atendimento com 41 colunas.
- Quase nenhum comentário no banco (só `Cidadao.TipoPessoa`) → RNF-DAD-02.
- Views e tabelas com nome de pessoa (cargas e relatórios avulsos) → relatórios pela camada analítica.
