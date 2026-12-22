# Referência: modelo redesenhado do SOI ("cidadaoDDL.sql")

Script gerado por ferramenta de modelagem, posterior ao DDL v3: corrige os problemas do v3, mas é parcial
(não tem histórico de tramitação, perfil do cidadão, logs nem concorrência). Usar o v4 como referência de
**modelagem** e o v3 como referência de **comportamento**. Lei 13.460 prevalece.

## O que o v4 melhorou em relação ao v3
- `Atendimento` enxuto; textos separados em `AtendimentoDescricao` (relato, conclusão, resposta ao cidadão,
  informação complementar); denúncia em `AtendimentoDenuncia` (processo, empresa, órgão envolvido, autuação);
  local da ocorrência em `AtendimentoLocalAtendimento` (endereço, complemento, referência).
- Parecer como tabela própria com histórico (`AtendimentoParecer`: data e hora, texto, usuário).
- Três níveis no órgão: `OrgaoEntidade` → `UnidadeOrgao` → `Setor`; órgão com sigla e órgão de administração
  (vinculação a outro órgão).
- Prazo por tema (`Tema.TempoAtendimento` + `UnidadeTempo`).
- Automação por tipo: `TipoAtendimento.ConclusaoAutomatica`, `RetornoAutomatico`, `TextoConclusao`.
- `Criticidade`, `MeioResposta` (como o cidadão quer a resposta) e `UsuarioResponsavel` explícitos.
- Texto-padrão por setor (`Setor.TextoPadrao`).

## Endereço no v4
`UF` → `Cidade` → `Bairro` → `Endereco` (CEP, logradouro, tipo), usado pelo cidadão e pelo local da ocorrência.
Pontos a corrigir no nosso modelo: UF repetida em `Bairro` e `Endereco` e cidade repetida em `Endereco`
(dependências transitivas, fora da 3FN); CEP como inteiro (perde o zero inicial); endereço também gravado como
texto solto em `Cidadao` e `Atendimento`; sem coordenadas nem código IBGE do município.
