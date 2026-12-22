"""Protótipos navegáveis das telas (dados fictícios). Só em desenvolvimento ou para a equipe.

Servem de referência visual para as entregas E2 e E3; não são código de produção.
"""

from django import forms
from django.conf import settings
from django.http import Http404
from django.shortcuts import render

ORGAO = {
    "nome": "Prefeitura Municipal de Vila Esperança",
    "nome_curto": "Vila Esperança",
    "sigla": "VE",
    "subtitulo": "Ouvidoria-Geral do Município",
    "endereco": "Praça da Matriz, 100 – Centro · CEP 00000-000",
    "horario": "Segunda a sexta, das 8h às 17h · WhatsApp (00) 0000-0000",
}
MENU_PORTAL = [
    {"texto": "Início", "href": "/prototipos/portal", "ativo": True},
    {"texto": "Nova manifestação", "href": "/prototipos/nova"},
    {"texto": "Acompanhar", "href": "#"},
    {"texto": "Carta de Serviços", "href": "#"},
]
MENU_PAINEL = [
    {"texto": "Fila", "href": "/prototipos/fila", "ativo": True, "contagem": 47},
    {"texto": "Pedidos LAI", "href": "#", "contagem": 9},
    {"texto": "Recursos", "href": "#", "contagem": 2},
    {"texto": "WhatsApp", "href": "#", "contagem": 5},
    {"texto": "Relatórios", "href": "#"},
    {"texto": "Carta de Serviços", "href": "#"},
    {"texto": "Configurações", "href": "#"},
]
USUARIO = {"nome": "Ana Souza", "papel": "Ouvidora"}


class NovaManifestacaoForm(forms.Form):
    tipo = forms.ChoiceField(
        label="Tipo de manifestação",
        widget=forms.RadioSelect,
        choices=[
            ("reclamacao", "Reclamação"),
            ("denuncia", "Denúncia"),
            ("solicitacao", "Solicitação"),
            ("sugestao", "Sugestão"),
            ("elogio", "Elogio"),
            ("simplifique", "Simplifique"),
        ],
        initial="reclamacao",
    )
    assunto = forms.ChoiceField(
        label="Assunto",
        choices=[
            ("", "Selecione"),
            ("buraco", "Vias públicas – buracos"),
            ("luz", "Iluminação pública"),
            ("saude", "Saúde – atendimento em UBS"),
            ("lixo", "Coleta de lixo"),
        ],
    )
    relato = forms.CharField(
        label="Relato",
        widget=forms.Textarea(attrs={"rows": 5}),
        help_text="Descreva o que aconteceu, quando e onde. Não informe dados de terceiros.",
    )
    local = forms.CharField(
        label="Local (opcional)", required=False, help_text="Endereço ou ponto de referência."
    )
    anexos = forms.FileField(
        label="Fotos ou documentos (opcional)",
        required=False,
        help_text="Até 5 arquivos de 10 MB: PDF, JPG, PNG ou vídeo curto.",
    )
    identificacao = forms.ChoiceField(
        label="Como você quer se identificar?",
        widget=forms.RadioSelect,
        choices=[
            ("identificada", "Identificado"),
            ("sigilosa", "Sigiloso (só a ouvidoria vê)"),
            ("anonima", "Anônimo (sem dados pessoais)"),
        ],
        initial="identificada",
    )


class RespostaForm(forms.Form):
    modelo = forms.ChoiceField(
        label="Modelo de resposta",
        required=False,
        choices=[
            ("", "Sem modelo"),
            ("obras", "Obras – serviço agendado"),
            ("encerra", "Encerramento padrão"),
        ],
    )
    texto = forms.CharField(
        label="Resposta",
        widget=forms.Textarea(attrs={"rows": 4}),
        initial="Prezado(a) cidadão(ã), informamos que a Secretaria de Obras agendou o reparo da via "
        "para 18/12/2026. Agradecemos o seu contato.",
    )


def _so_equipe(request):
    if not (settings.DEBUG or request.user.is_staff):
        raise Http404


def _ctx(**extra):
    return {"orgao": ORGAO, "menu": MENU_PORTAL, "menu_painel": MENU_PAINEL, "usuario": USUARIO, **extra}


def portal(request):
    _so_equipe(request)
    numeros = [
        {"valor": "1.284", "rotulo": "manifestações respondidas em 2026"},
        {"valor": "94%", "rotulo": "respondidas dentro do prazo"},
        {"valor": "12 dias", "rotulo": "tempo médio de resposta"},
    ]
    return render(request, "prototipos/portal_inicio.html", _ctx(numeros=numeros))


ETAPAS = [{"nome": "Tipo e relato", "atual": True}, {"nome": "Identificação"}, {"nome": "Revisão"}]


def nova(request):
    _so_equipe(request)
    return render(
        request, "prototipos/nova_manifestacao.html", _ctx(form=NovaManifestacaoForm(), etapas=ETAPAS)
    )


def confirmacao(request):
    _so_equipe(request)
    return render(request, "prototipos/confirmacao.html", _ctx())


def _p(t):
    return {"texto": t, "href": "/prototipos/detalhe"}


def fila(request):
    _so_equipe(request)
    cabecalhos = ["Protocolo", "Tipo", "Assunto", "Canal", "Setor", "Prazo", "Status"]
    linhas = [
        [
            _p("2026000139"),
            "Denúncia",
            "Fiscalização de obras",
            "Web",
            "Fiscalização",
            {"texto": "Vencida há 2 dias", "tom": "perigo"},
            {"texto": "No setor", "tom": "info"},
        ],
        [
            _p("2026000142"),
            "Reclamação",
            "Vias públicas – buracos",
            "WhatsApp",
            "Obras",
            {"texto": "28 dias", "tom": "sucesso"},
            {"texto": "No setor", "tom": "info"},
        ],
        [
            _p("2026000150"),
            "Pedido LAI",
            "Contratos e licitações",
            "Web",
            "Administração",
            {"texto": "Vence em 3 dias", "tom": "aviso"},
            {"texto": "Em triagem", "tom": "aviso"},
        ],
        [
            _p("2026000151"),
            "Solicitação",
            "Iluminação pública",
            "Presencial",
            "Serviços urbanos",
            {"texto": "Vence em 5 dias", "tom": "aviso"},
            {"texto": "Aguardando complemento"},
        ],
        [
            _p("2026000158"),
            "Elogio",
            "Saúde – atendimento em UBS",
            "Web",
            "Saúde",
            {"texto": "27 dias", "tom": "sucesso"},
            {"texto": "Respondida", "tom": "sucesso"},
        ],
        [
            _p("2026000163"),
            "Sugestão",
            "Transporte escolar",
            "App",
            "Educação",
            {"texto": "29 dias", "tom": "sucesso"},
            {"texto": "Recebida"},
        ],
    ]
    indicadores = [
        {"rotulo": "Abertas", "valor": "47"},
        {"rotulo": "No prazo", "valor": "94%"},
        {"rotulo": "Tempo médio", "valor": "12 dias"},
        {"rotulo": "Satisfação", "valor": "4,3 / 5"},
    ]
    filtros = [
        ["Todos os status", "Recebida", "Em triagem", "No setor", "Respondida"],
        ["Todos os setores", "Obras", "Saúde", "Educação"],
        ["Qualquer prazo", "Vencidas", "Vencem em 5 dias"],
    ]
    return render(
        request,
        "prototipos/painel_fila.html",
        _ctx(cabecalhos=cabecalhos, linhas=linhas, indicadores=indicadores, filtros=filtros),
    )


def detalhe(request):
    _so_equipe(request)
    eventos = [
        {
            "data": "10/12/2026 09:14",
            "autor": "Ana Souza (Ouvidoria)",
            "titulo": "Encaminhada à Secretaria de Obras",
            "texto": "Pedimos vistoria e previsão de reparo.",
        },
        {
            "data": "09/12/2026 16:40",
            "autor": "Ana Souza (Ouvidoria)",
            "titulo": "Nota interna",
            "interno": True,
            "texto": "Mesmo local de 2026000098, arquivada em outubro. Verificar reincidência.",
        },
        {
            "data": "09/12/2026 16:32",
            "autor": "Ana Souza (Ouvidoria)",
            "titulo": "Triagem: assunto confirmado",
            "texto": "Assunto sugerido pela IA aceito.",
        },
        {
            "data": "08/12/2026 21:05",
            "autor": "Cidadão (WhatsApp)",
            "titulo": "Manifestação registrada",
            "texto": "Protocolo 2026000142 enviado na conversa.",
        },
    ]
    sugestao = {
        "campos": [
            {"rotulo": "Tipo", "valor": "Reclamação"},
            {"rotulo": "Assunto", "valor": "Vias públicas – buracos"},
            {"rotulo": "Setor sugerido", "valor": "Secretaria de Obras"},
            {"rotulo": "Urgência", "valor": "Alta (risco de acidente)"},
        ],
        "resposta": "Resumo: buraco na Rua das Acácias, 210, há 3 semanas, perto de escola, com quedas de "
        "motociclistas. Reincidente no mesmo endereço.",
    }
    grafo = {
        "tipos": [
            {"nome": "mesmo local", "cor": "#1351b4"},
            {"nome": "mesmo manifestante", "cor": "#7a3eb1"},
            {"nome": "mesmo assunto", "cor": "#888888"},
            {"nome": "desdobramento", "cor": "#168821"},
        ],
        "nos": [
            {"id": "2026000142", "rotulo": "2026000142\nBuraco R. Acácias", "tom": "info", "atual": True},
            {"id": "2026000098", "rotulo": "2026000098\nBuraco R. Acácias (arquivada)", "tom": "neutro"},
            {"id": "2026000171", "rotulo": "2026000171\nCalçada quebrada", "tom": "aviso"},
            {"id": "2026000120", "rotulo": "2026000120\nBuraco Av. Central", "tom": "sucesso"},
            {"id": "2026000176", "rotulo": "2026000176\nPedido LAI: contrato de pavimentação", "tom": "info"},
            {"id": "2026000133", "rotulo": "2026000133\nAcidente com moto", "tom": "perigo"},
        ],
        "arestas": [
            {"origem": "2026000142", "destino": "2026000098", "tipo": "mesmo local"},
            {"origem": "2026000142", "destino": "2026000171", "tipo": "mesmo manifestante"},
            {"origem": "2026000142", "destino": "2026000120", "tipo": "mesmo assunto"},
            {"origem": "2026000142", "destino": "2026000176", "tipo": "desdobramento"},
            {"origem": "2026000142", "destino": "2026000133", "tipo": "mesmo local"},
            {"origem": "2026000098", "destino": "2026000133", "tipo": "mesmo local"},
        ],
    }
    mensagens = [
        {
            "autor": "Carlos Lima (Obras)",
            "para": "Ouvidoria",
            "data": "10/12 11:02",
            "lida": True,
            "texto": "Equipe de tapa-buraco disponível na terça. Preciso confirmar se é rede de drenagem.",
        },
        {
            "autor": "Ana Souza (Ouvidoria)",
            "para": "Saneamento – Paulo Reis",
            "data": "10/12 11:20",
            "minha": True,
            "texto": "Paulo, consegue verificar a drenagem no local antes de terça?",
        },
    ]
    return render(
        request,
        "prototipos/painel_detalhe.html",
        _ctx(
            eventos=eventos,
            sugestao=sugestao,
            form_resposta=RespostaForm(),
            grafo=grafo,
            mensagens=mensagens,
            setores=["Secretaria de Obras", "Saneamento", "Trânsito", "Fiscalização", "Procuradoria"],
            colaboradores=["Carlos Lima (Obras)", "Paulo Reis (Saneamento)", "Marta Dias (Trânsito)"],
            entes=[
                "Concessionária de Água e Esgoto",
                "Polícia Militar – 3º BPM",
                "Conselho Tutelar",
                "Prefeitura vizinha – Ouvidoria",
            ],
        ),
    )
