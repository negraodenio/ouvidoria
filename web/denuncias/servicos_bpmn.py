from xml.sax.saxutils import escape

from nucleo.models import Orgao, Unidade
from nucleo.servicos_configuracao import obter_configuracao_orgao


def gerar_bpmn_xml_orgao(orgao: Orgao) -> str:
    """Gera diagrama BPMN 2.0 somente leitura a partir da configuração atual do órgão (RF-BPM-01)."""
    cfg = obter_configuracao_orgao(orgao)
    unidades = list(Unidade.todos_orgaos.filter(orgao=orgao, ativo=True).order_by("id"))

    tarefas_xml: list[str] = []
    fluxos_xml: list[str] = []
    formas_xml: list[str] = []

    prazo_geral = cfg.prazo_ouvidoria_dias or 30
    prazo_setor = cfg.prazo_setor_dias or 20
    tarefas_xml.append(
        f'    <bpmn:userTask id="Task_Triagem" name="Triagem Ouvidoria ({prazo_geral} dias)" />'
    )
    fluxos_xml.append(
        '    <bpmn:sequenceFlow id="Flow_Start_Triagem" sourceRef="StartEvent_1" targetRef="Task_Triagem" />'
    )
    fluxos_xml.append(
        '    <bpmn:sequenceFlow id="Flow_Triagem_Gateway" '
        'sourceRef="Task_Triagem" targetRef="Gateway_Rota" />'
    )

    x = 340
    for idx, un in enumerate(unidades[:6], start=1):
        task_id = f"Task_Unidade_{un.id}"
        nome = escape(f"{un.nome} ({prazo_setor} dias)")
        tarefas_xml.append(f'    <bpmn:userTask id="{task_id}" name="{nome}" />')
        fluxos_xml.append(
            f'    <bpmn:sequenceFlow id="Flow_Gw_{idx}" sourceRef="Gateway_Rota" targetRef="{task_id}" />'
        )
        fluxos_xml.append(
            f'    <bpmn:sequenceFlow id="Flow_Un_{idx}_End" sourceRef="{task_id}" targetRef="EndEvent_1" />'
        )
        formas_xml.append(
            f'      <bpmndi:BPMNShape id="{task_id}_di" bpmnElement="{task_id}">'
            f'<dc:Bounds x="{x}" y="80" width="140" height="60" /></bpmndi:BPMNShape>'
        )
        x += 170

    tarefas_xml.append(
        '    <bpmn:userTask id="Task_Comissao_Denuncia" name="Comissão de Apuração (Sigilo)" />'
    )
    fluxos_xml.append(
        '    <bpmn:sequenceFlow id="Flow_Gw_Comissao" '
        'sourceRef="Gateway_Rota" targetRef="Task_Comissao_Denuncia" />'
    )
    fluxos_xml.append(
        '    <bpmn:sequenceFlow id="Flow_Comissao_End" '
        'sourceRef="Task_Comissao_Denuncia" targetRef="EndEvent_1" />'
    )

    nome_orgao = escape(cfg.nome_exibicao or orgao.nome)
    return "\n".join(
        [
            '<?xml version="1.0" encoding="UTF-8"?>',
            '<bpmn:definitions xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"',
            '  xmlns:bpmn="http://www.omg.org/spec/BPMN/20100524/MODEL"',
            '  xmlns:bpmndi="http://www.omg.org/spec/BPMN/20100524/DI"',
            '  xmlns:dc="http://www.omg.org/spec/DD/20100524/DC"',
            f'  id="Definitions_{orgao.id}" targetNamespace="https://vox.ia/bpmn/{orgao.slug}">',
            f'  <bpmn:process id="Process_{orgao.slug}" name="Fluxo {nome_orgao}" isExecutable="false">',
            '    <bpmn:startEvent id="StartEvent_1" name="Entrada (Portal / WhatsApp / Presencial)" />',
            *tarefas_xml,
            '    <bpmn:exclusiveGateway id="Gateway_Rota" name="Tipo / Área responsável" />',
            '    <bpmn:endEvent id="EndEvent_1" name="Resposta conclusiva / Encerramento" />',
            *fluxos_xml,
            "  </bpmn:process>",
            '  <bpmndi:BPMNDiagram id="BPMNDiagram_1">',
            f'    <bpmndi:BPMNPlane id="BPMNPlane_1" bpmnElement="Process_{orgao.slug}">',
            '      <bpmndi:BPMNShape id="StartEvent_1_di" bpmnElement="StartEvent_1">'
            '<dc:Bounds x="80" y="100" width="36" height="36" /></bpmndi:BPMNShape>',
            '      <bpmndi:BPMNShape id="Task_Triagem_di" bpmnElement="Task_Triagem">'
            '<dc:Bounds x="160" y="80" width="140" height="60" /></bpmndi:BPMNShape>',
            *formas_xml,
            '      <bpmndi:BPMNShape id="Task_Comissao_Denuncia_di" '
            'bpmnElement="Task_Comissao_Denuncia">'
            '<dc:Bounds x="340" y="190" width="160" height="60" /></bpmndi:BPMNShape>',
            "    </bpmndi:BPMNPlane>",
            "  </bpmndi:BPMNDiagram>",
            "</bpmn:definitions>",
        ]
    )
