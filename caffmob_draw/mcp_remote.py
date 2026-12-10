"""Janela de Controle Remoto do MCP (Leonardo, 2026-12-09; teste 115).

Abre uma JANELA NOVA igual à do editor de armário (`canvas2d.window.open_new_window`,
área Image Editor sem imagem, painel lateral na aba "Controle Remoto") com:

- botão TOGGLE do MCP (a MESMA preferência `mcp_server_ativo` do toggle das
  preferências do addon — sem estado próprio);
- porta atual do servidor ligado (ou da preferência, quando desligado);
- lista de conexões ativas (`mcp_server.conexoes_ativas()`);
- lista das 14 ferramentas MCP (nome + descrição);
- PROMPT DIRETO: campo p/ digitar o pedido e executar.

Honestidade sobre o prompt direto: o protocolo MCP aqui é requisição/resposta
iniciado pelo cliente externo — o servidor no Blender NÃO empurra prompt para o
agente. O que o campo faz de verdade:

- modo "Código Python": executa o código pelo MESMO caminho `execute` do MCP
  (`servidor._processar_pedido`) e mostra o resultado na janela;
- modo "Ferramenta (JSON)": chama uma ferramenta do catálogo
  (`ferramentas.chamar`, ex.: {"name": "listar_paredes", "arguments": {}})
  e mostra o resultado na janela.

Texto em linguagem natural, sem agente conectado, NÃO executa sozinho — o painel
diz isso. Para linguagem natural é preciso um agente conectado ao servidor MCP
(o botão "Copiar instruções" copia conexão + ferramentas + regra de trava).
"""

import json

import bpy  # type: ignore

from .canvas2d import window as janela_editor
from .data.i18n import tr
from .mcp_server import ferramentas
from .mcp_server import servidor as servidor_mcp

CATEGORIA_PAINEL = "Controle Remoto"

# Linhas máximas do resultado mostradas no painel (o resto fica na propriedade).
_MAX_LINHAS_RESULTADO = 12
_MAX_CHARS_RESULTADO = 4000


class _SessaoJanela:
    """Sessão mínima p/ `canvas2d.window.open_new_window` (só guarda ponteiros)."""

    def __init__(self):
        self.window_ptr = None
        self.area_ptr = None
        self.restore_area_type = None


_SESSAO = None


def _prefs(context):
    """Preferências do addon, ou None quando não há entrada em `preferences.addons`."""
    registro = context.preferences.addons.get("caffmob_draw")
    return getattr(registro, 'preferences', None)


def _formatar_resposta(resposta):
    """Resposta do protocolo MCP (dict) → texto curto p/ mostrar na janela."""
    if not isinstance(resposta, dict):
        return str(resposta)
    partes = []
    status = resposta.get("status", "?")
    if "result" in resposta:
        resultado = resposta["result"]
        texto = resultado if isinstance(resultado, str) else json.dumps(
            resultado, ensure_ascii=False, indent=2, default=str)
        partes.append(f"status: {status}\n{texto}")
    elif "error" in resposta:
        partes.append(f"status: {status}\nerro: {resposta['error']}")
    else:
        partes.append(f"status: {status}")
    stdout = resposta.get("stdout") or ""
    if stdout:
        partes.append(f"saída:\n{stdout}")
    return "\n".join(partes)


def executar_prompt(cena):
    """Executa o prompt direto da cena; devolve (ok, texto do resultado).

    Modo PYTHON: código pelo caminho `execute` do MCP. Modo FERRAMENTA: JSON
    {"name": ..., "arguments": {...}} chamando o catálogo. Erro de sintaxe,
    JSON inválido ou ferramenta desconhecida vira (False, mensagem) — nunca
    derruba o chamador.
    """
    pedido = (cena.caffmob_mcp_prompt or "").strip()
    if not pedido:
        return False, "digite o pedido no campo Prompt direto."
    if cena.caffmob_mcp_prompt_modo == 'PYTHON':
        resposta = servidor_mcp._processar_pedido(
            {"type": "execute", "code": pedido, "strict_json": False})
        texto = _formatar_resposta(resposta)
        return resposta.get("status") == "ok", texto
    try:
        dados = json.loads(pedido)
    except json.JSONDecodeError as erro:
        return False, f"JSON inválido: {erro}"
    if not isinstance(dados, dict) or "name" not in dados:
        return False, 'o JSON precisa ter {"name": "<ferramenta>", "arguments": {...}}.'
    try:
        resultado = ferramentas.chamar(dados["name"], dados.get("arguments", {}))
    except ValueError as erro:
        return False, f"ferramenta recusada: {erro}"
    except Exception as erro:  # noqa: BLE001 — erro de ferramenta vira texto, não exceção
        return False, f"{type(erro).__name__}: {erro}"
    try:
        texto = json.dumps(resultado, ensure_ascii=False, indent=2, default=str)
    except (TypeError, ValueError):
        texto = str(resultado)
    return True, f"status: ok\n{texto}"


class CAFFMOB_OT_mcp_prompt_executar(bpy.types.Operator):
    """Executa o prompt direto (código Python ou chamada de ferramenta em JSON)."""

    bl_idname = "caffmob.mcp_prompt_executar"
    bl_label = "Executar prompt direto"
    bl_description = ("Executa o prompt direto: código Python (caminho 'execute' do MCP) "
                      "ou JSON de ferramenta")
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        ok, texto = executar_prompt(context.scene)
        context.scene.caffmob_mcp_prompt_resultado = texto[:_MAX_CHARS_RESULTADO]
        if ok:
            self.report({'INFO'}, tr("Prompt direto executado"))
            return {'FINISHED'}
        self.report({'WARNING'}, tr("Prompt direto falhou (ver o resultado na janela)"))
        return {'FINISHED'}


class CAFFMOB_OT_mcp_remote_window(bpy.types.Operator):
    """Abre a janela do Controle Remoto do MCP (janela nova, igual à do editor)."""

    bl_idname = "caffmob.mcp_remote_window"
    bl_label = "Controle Remoto (Remote Control)"
    bl_description = "Abre a janela do Controle Remoto do MCP (toggle, ferramentas e prompt direto)"
    bl_options = {'REGISTER'}

    def execute(self, context):
        global _SESSAO  # noqa: PLW0603 — sessão única da janela, por design
        sessao = _SessaoJanela()
        aberta = janela_editor.open_new_window(
            context, sessao, "Não foi possível abrir uma janela nova para o Controle Remoto")
        if aberta is None:
            self.report({'WARNING'}, tr("Não foi possível abrir uma janela nova"))
            return {'CANCELLED'}
        _SESSAO = sessao
        _janela, area, _regiao = aberta
        # A aba só existe depois do primeiro desenho da região lateral: o `focus_tab` direto falha
        # e a janela abria um editor vazio (item 3, V2). O timer tenta de novo até a aba ficar ativa.
        if not janela_editor.focus_tab(area, CATEGORIA_PAINEL):
            janela_editor.focar_aba_retry(area.as_pointer(), CATEGORIA_PAINEL)
        return {'FINISHED'}


class CAFFMOB_PT_mcp_remote(bpy.types.Panel):
    """Painel do Controle Remoto na janela nova (área Image Editor, aba própria)."""

    bl_label = "Controle Remoto / Remote Control"
    bl_idname = "CAFFMOB_PT_mcp_remote"
    bl_space_type = 'IMAGE_EDITOR'
    bl_region_type = 'UI'
    bl_category = CATEGORIA_PAINEL

    def draw(self, context):
        layout = self.layout
        cena = context.scene

        # Toggle + porta (a mesma preferência do toggle das preferências do addon).
        caixa = layout.box()
        caixa.label(text=tr("Servidor MCP"), icon='CONSOLE')
        if servidor_mcp.esta_ativo():
            caixa.label(text=tr("Ligado em 127.0.0.1:{}").format(servidor_mcp.porta_ativa()),
                        icon='CHECKMARK')
        else:
            caixa.label(text=tr("Desligado"), icon='X')
        prefs = _prefs(context)
        if prefs is None:
            caixa.label(text=tr("Preferências do addon indisponíveis."), icon='ERROR')
        else:
            caixa.prop(prefs, "mcp_server_ativo", text=tr("Servidor MCP"))
            linha = caixa.row(align=True)
            linha.prop(prefs, "mcp_server_porta", text=tr("Porta"))
            linha.operator("caffmob_draw.mcp_usar_porta_livre",
                           text=tr("Usar porta livre"), icon='FILE_REFRESH')
        caixa.label(text=tr("Ligado, qualquer programa neste computador pode executar"))
        caixa.label(text=tr("código Python dentro do Blender — ligue só enquanto for usar."))

        # Conexões ativas.
        caixa = layout.box()
        caixa.label(text=tr("Conexões ativas"), icon='LINKED')
        conexoes = servidor_mcp.conexoes_ativas()
        if not conexoes:
            caixa.label(text=tr("Nenhuma conexão ativa."))
        for conexao in conexoes:
            caixa.label(text="{} (desde {})".format(
                conexao["endereco"], conexao["desde"]), icon='PLUGIN')

        # Ferramentas do catálogo MCP.
        caixa = layout.box()
        ferramentas_lista = ferramentas.listar()["tools"]
        caixa.label(text=tr("Ferramentas MCP ({})").format(len(ferramentas_lista)),
                    icon='TOOL_SETTINGS')
        for ferramenta in ferramentas_lista:
            descricao = ferramenta["description"]
            if len(descricao) > 60:
                descricao = descricao[:57] + "…"
            caixa.label(text="{} — {}".format(ferramenta["name"], descricao))

        # Prompt direto.
        caixa = layout.box()
        caixa.label(text=tr("Prompt direto"), icon='TEXT')
        caixa.label(text=tr("Código Python ou JSON de ferramenta — linguagem natural"))
        caixa.label(text=tr("só executa com um agente conectado ao MCP."))
        coluna = caixa.column(align=True)
        coluna.prop(cena, "caffmob_mcp_prompt_modo", text=tr("Modo"))
        coluna.prop(cena, "caffmob_mcp_prompt", text=tr("Pedido"))
        coluna.operator("caffmob.mcp_prompt_executar", text=tr("Executar"),
                        icon='PLAY')
        resultado = (cena.caffmob_mcp_prompt_resultado or "").strip()
        if resultado:
            for linha_texto in resultado.splitlines()[:_MAX_LINHAS_RESULTADO]:
                caixa.label(text=linha_texto[:120])

        caixa = layout.box()
        caixa.label(text=tr("Instruções para o agente"), icon='TEXT')
        caixa.operator("caffmob_draw.mcp_copiar_instrucoes",
                       text=tr("Copiar instruções"), icon='COPYDOWN')

        layout.operator("wm.window_close", text=tr("Fechar janela"), icon='X')


classes = (CAFFMOB_OT_mcp_prompt_executar, CAFFMOB_OT_mcp_remote_window,
           CAFFMOB_PT_mcp_remote)


def register():
    bpy.types.Scene.caffmob_mcp_prompt = bpy.props.StringProperty(
        name="Prompt direto",
        description="Código Python (modo Python) ou JSON {\"name\", \"arguments\"} (modo Ferramenta)",
        default="")  # type: ignore
    bpy.types.Scene.caffmob_mcp_prompt_modo = bpy.props.EnumProperty(
        name="Modo do prompt",
        description="Python executa código pelo caminho 'execute' do MCP; Ferramenta chama o catálogo",
        items=[('PYTHON', "Código Python", "Executa código Python pelo caminho 'execute' do MCP"),
               ('FERRAMENTA', "Ferramenta (JSON)", "Chama uma ferramenta do catálogo com JSON")],
        default='PYTHON')  # type: ignore
    bpy.types.Scene.caffmob_mcp_prompt_resultado = bpy.props.StringProperty(
        name="Resultado do prompt",
        description="Resultado da última execução do prompt direto",
        default="")  # type: ignore
    for cls in classes:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(classes):
        if cls.is_registered:
            bpy.utils.unregister_class(cls)
    for nome in ("caffmob_mcp_prompt_resultado", "caffmob_mcp_prompt_modo",
                 "caffmob_mcp_prompt"):
        try:
            delattr(bpy.types.Scene, nome)
        except (AttributeError, TypeError):
            pass
