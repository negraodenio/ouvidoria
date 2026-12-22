import re
from datetime import date, timedelta

from django.core.exceptions import ValidationError
from django.db.models import Max
from django.utils import timezone

from manifestacoes.models import Manifestacao, Solicitante, SolicitanteContato
from manifestacoes.servicos_solicitante import gerar_hash_cpf
from nucleo.models import Orgao
from nucleo.servicos_configuracao import obter_configuracao_orgao
from relatorios.servicos_analiticos import atualizar_camada_analitica


def exportar_dados_titular(orgao: Orgao, identificador: str) -> dict:
    """Exporta dados pessoais e manifestações exclusivamente de um titular no órgão (RNF-CON-01)."""
    termo = str(identificador or "").strip()
    if not termo:
        raise ValidationError("Informe o CPF ou e-mail do titular.")

    digitos = re.sub(r"\D", "", termo)
    solicitante = None
    if len(digitos) == 11:
        cpf_hash = gerar_hash_cpf(digitos)
        solicitante = Solicitante.todos_orgaos.filter(orgao=orgao, cpf_hash=cpf_hash).first()
    if solicitante is None and "@" in termo:
        solicitante = Solicitante.todos_orgaos.filter(orgao=orgao, email__iexact=termo).first()
    if solicitante is None:
        raise ValidationError("Nenhum titular localizado neste órgão com o identificador informado.")

    contatos = list(
        SolicitanteContato.todos_orgaos.filter(orgao=orgao, solicitante=solicitante).values("tipo", "valor")
    )
    manifestacoes = list(
        Manifestacao.todos_orgaos.select_related("assunto")
        .filter(orgao=orgao, solicitante=solicitante)
        .order_by("criado_em", "id")
    )

    return {
        "orgao": orgao.slug,
        "gerado_em": timezone.now().isoformat(),
        "titular": {
            "id": solicitante.id,
            "nome": solicitante.nome,
            "tipo_pessoa": solicitante.tipo_pessoa,
            "email": solicitante.email,
            "cnpj": solicitante.cnpj,
            "consentimento_em": (
                solicitante.consentimento_em.isoformat() if solicitante.consentimento_em else None
            ),
            "contatos": contatos,
        },
        "manifestacoes": [
            {
                "protocolo": m.protocolo,
                "fluxo": m.fluxo,
                "tipo": m.tipo,
                "assunto": m.assunto.nome,
                "canal": m.canal,
                "status": m.status,
                "descricao": m.descricao,
                "criado_em": m.criado_em.isoformat(),
                "prazo_final": m.prazo_final.isoformat(),
            }
            for m in manifestacoes
        ],
    }


def anonimizar_dados_retencao(
    orgao: Orgao | None = None,
    *,
    referencia: date | None = None,
) -> dict:
    """Anonimiza dados pessoais além do prazo de retenção preservando estatísticas (RNF-CON-02)."""
    hoje = referencia or timezone.localdate()
    orgaos = [orgao] if orgao is not None else list(Orgao.todos_orgaos.filter(ativo=True))

    total_anonimizados = 0
    for org in orgaos:
        cfg = obter_configuracao_orgao(org)
        dias_retencao = int(cfg.retencao_dados_meses or 60) * 30
        corte = hoje - timedelta(days=dias_retencao)

        candidatos = (
            Solicitante.todos_orgaos.filter(orgao=org)
            .exclude(nome="Titular anonimizado", email="", cpf_hash="", cnpj="")
            .annotate(ultima_manif=Max("manifestacoes__criado_em"))
            .filter(ultima_manif__date__lte=corte)
        )
        for sol in candidatos:
            SolicitanteContato.todos_orgaos.filter(orgao=org, solicitante=sol).delete()
            sol.nome = "Titular anonimizado"
            sol.email = ""
            sol.cpf_cifrado = ""
            sol.cpf_hash = ""
            sol.cnpj = ""
            sol.endereco = None
            sol.save(update_fields=["nome", "email", "cpf_cifrado", "cpf_hash", "cnpj", "endereco"])
            total_anonimizados += 1

    atualizar_camada_analitica()
    return {"solicitantes_anonimizados": total_anonimizados, "data_referencia": hoje.isoformat()}
