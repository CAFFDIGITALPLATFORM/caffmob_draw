"""Janela Controle Remoto / AnnaAi — centro ocupado, design da Biblioteca.

Corrige o bug do print do Leonardo (2026-12-11): a janela do MCP abria um
Editor de Imagens com a tela central vazia e só o painel encostado na direita,
com textos cortados. Agora a janela é uma tela própria desenhada na GPU com o
mesmo design da Biblioteca CAFF MOBI (página creme, cartões, laranja/teal),
com duas abas:

- **Controle Remoto**: estado do servidor MCP, ligar/desligar, porta, conexões
  ativas, as 14 ferramentas, prompt direto e instruções para o agente;
- **AnnaAi**: o cliente de IA — provedor/modelo, login na plataforma ou chave
  de API, conversa sobre o projeto e controle do addon pelas ferramentas MCP,
  com confirmação do usuário antes de qualquer alteração na cena.

A chamada ao modelo roda numa thread (rede fora do thread principal); as
ferramentas executam no thread principal, drenadas pelo timer do modal —
nenhuma thread toca `bpy`.
"""

import json
import queue
import threading

import bpy  # type: ignore

from ..canvas2d import window as janela_editor
from ..data.i18n import tr
from ..library_panel import draw_kit
from ..mcp_server import ferramentas, servidor as servidor_mcp
from . import agente, cliente, contexto, desenho, estado as estado_mod
from . import ferramentas_ia, layout, provedores

_ESTADO = estado_mod.EstadoJanela()
_CONVERSA = None
_FILA = queue.Queue()
_ELEMENTOS = []
_ROLAGEM_MAX = [0.0]
_HOVER = [None]
_draw_handle = []


def estado():
    return _ESTADO


def _prefs(context):
    """Preferências do addon pelo nome real do pacote (extensão instalada inclusive)."""
    pacote = (__package__ or "").rsplit(".", 1)[0]
    registro = context.preferences.addons.get(pacote)
    return getattr(registro, "preferences", None)


def _provedor(prefs):
    provedor_id = getattr(prefs, "annaai_provedor", "openai") if prefs else "openai"
    return provedores.provedor(provedor_id) or provedores.PROVEDORES[0]


def _chave_salva(prefs, info):
    campo = info["campo_preferencia"]
    if not campo or prefs is None:
        return ""
    return (getattr(prefs, campo, "") or "").strip()


def _mascarada(chave):
    if not chave:
        return ""
    return "••••" + chave[-4:] if len(chave) > 4 else "••••"


def _modelo(prefs, info):
    texto = (_ESTADO.modelo_texto or "").strip()
    if texto:
        return texto
    salvo = (getattr(prefs, "annaai_modelo", "") or "").strip() if prefs else ""
    return salvo or info["modelo_padrao"]


def _conectado(prefs, info):
    if not info["precisa_chave"]:
        return True
    if _chave_salva(prefs, info):
        return True
    variavel = info["variavel_ambiente"]
    if variavel:
        import os
        return bool(os.environ.get(variavel, "").strip())
    return False


def _estado_texto(prefs, info):
    if info["id"] == "ollama":
        return ("Local, sem chave: o modelo roda no seu computador pelo Ollama "
                "(endereço 127.0.0.1:11434).")
    if info["id"] == "compativel":
        endereco = (getattr(prefs, "annaai_base_url", "") or "").strip() if prefs else ""
        return (f"Serviço compatível em {endereco}." if endereco else
                "Informe o endereço do serviço nas preferências do addon (AnnaAi).")
    chave = _chave_salva(prefs, info)
    if chave:
        return f"Conectado à plataforma {info['nome']} com a sua chave ({_mascarada(chave)})."
    if _conectado(prefs, info):
        return f"Conectado à plataforma {info['nome']} pela chave do ambiente ({info['variavel_ambiente']})."
    return f"Sem chave ainda para a plataforma {info['nome']}."


def _dados(context):
    prefs = _prefs(context)
    info = _provedor(prefs)
    conexoes = [f"{c['endereco']} (desde {c['desde']})"
                for c in servidor_mcp.conexoes_ativas()]
    pendente = None
    if _ESTADO.pendente:
        argumentos = _ESTADO.pendente["argumentos"]
        texto = json.dumps(argumentos, ensure_ascii=False, default=str)
        pendente = {"nome": _ESTADO.pendente["nome"],
                    "argumentos_texto": texto if len(texto) <= 300 else texto[:297] + "…"}
    return {
        "aba": _ESTADO.aba,
        "foco": _ESTADO.foco,
        "rolagem": _ESTADO.rolagem.get(_ESTADO.aba, 0.0),
        "mcp": {
            "ligado": servidor_mcp.esta_ativo(),
            "endereco": f"127.0.0.1:{servidor_mcp.porta_ativa()}",
            "porta_texto": _ESTADO.porta_texto,
            "conexoes": conexoes,
            "ferramentas": [(f["nome"], f["descricao"]) for f in ferramentas.FERRAMENTAS],
            "modo_prompt": _ESTADO.prompt_modo,
            "prompt_texto": _ESTADO.prompt_texto,
            "resultado": _ESTADO.prompt_resultado,
            "prefs_ok": prefs is not None,
            "foco": _ESTADO.foco,
        },
        "annaai": {
            "provedores": [(p["id"], p["nome"]) for p in provedores.PROVEDORES],
            "provedor_ativo": info["id"],
            "provedor_nome": info["nome"],
            "modelo_texto": _ESTADO.modelo_texto,
            "modelo_padrao": info["modelo_padrao"],
            "precisa_chave": info["precisa_chave"],
            "tem_chave": bool(_chave_salva(prefs, info)),
            "chave_texto": _ESTADO.chave_texto,
            "chave_mascarada": _mascarada(_chave_salva(prefs, info)),
            "tem_pagina_chave": bool(info["pagina_chave"]),
            "conectado": _conectado(prefs, info),
            "estado_texto": _estado_texto(prefs, info),
            "aviso": _ESTADO.aviso,
            "bolhas": _ESTADO.bolhas,
            "pendente": pendente,
            "ocupada": _ESTADO.ocupada,
            "pergunta_texto": _ESTADO.pergunta_texto,
            "sugestoes": estado_mod.SUGESTOES,
            "foco": _ESTADO.foco,
        },
    }


def _desenhar():
    context = bpy.context
    if context.area is None or context.area.as_pointer() != _ESTADO.area_ptr:
        return
    region = next((r for r in context.area.regions if r.type == 'WINDOW'), None)
    if region is None:
        return
    escala = context.preferences.system.ui_scale or 1.0
    elementos, rolagem_max = layout.montar(
        region.width, region.height, escala, _dados(context), draw_kit.width_of)
    _ELEMENTOS[:] = elementos
    _ROLAGEM_MAX[0] = rolagem_max
    aba = _ESTADO.aba
    if _ESTADO.rolagem.get(aba, 0.0) > rolagem_max:
        _ESTADO.rolagem[aba] = rolagem_max
    desenho.desenhar(elementos, region.width, region.height, escala, _HOVER[0])


def _redesenhar(context):
    for janela in context.window_manager.windows:
        for area in janela.screen.areas:
            if area.as_pointer() == _ESTADO.area_ptr:
                area.tag_redraw()


def _rolar_para_o_fim():
    _ESTADO.rolagem[_ESTADO.aba] = 1e9      # o layout prende no máximo real


# Conversa com o modelo ---------------------------------------------------------------------------------

def _conversa(context):
    """Conversa atual; na primeira pergunta, monta o resumo do projeto aberto."""
    global _CONVERSA
    if _CONVERSA is None:
        leituras = {}
        for nome in ("listar_paredes", "listar_armarios", "listar_aberturas",
                     "listar_materiais"):
            try:
                leituras[nome] = ferramentas.chamar(nome, {})
            except Exception as erro:  # noqa: BLE001 — leitura que falha vira linha honesta
                leituras[nome] = erro
        _CONVERSA = agente.Conversa(
            executar_ferramenta=ferramentas.chamar,
            mensagens_sistema=contexto.mensagens_iniciais(contexto.resumo_do_projeto(leituras)),
            ao_evento=_ESTADO.registrar_evento)
    return _CONVERSA


def _chamar_modelo_async(context, mensagens, teste=False):
    """Chamada de rede numa thread; o resultado volta pela fila p/ o timer."""
    prefs = _prefs(context)
    info = _provedor(prefs)
    modelo = f"{info['id']}/{_modelo(prefs, info)}"
    chave = _chave_salva(prefs, info)
    base_url = (getattr(prefs, "annaai_base_url", "") or "").strip() if prefs else ""
    if info["id"] != "compativel":
        base_url = ""
    usar_litellm = bool(getattr(prefs, "annaai_usar_litellm", True)) if prefs else True
    catalogo = None if teste else ferramentas_ia.catalogo()

    def trabalho():
        try:
            resposta = cliente.completion(modelo, mensagens, ferramentas=catalogo,
                                          chave=chave, base_url=base_url or None,
                                          usar_litellm=usar_litellm)
            _FILA.put(("teste_ok" if teste else "resposta", resposta))
        except cliente.ErroCliente as erro:
            _FILA.put(("teste_erro" if teste else "erro", str(erro)))
        except Exception as erro:  # noqa: BLE001 — nunca derrubar a thread em silêncio
            _FILA.put(("teste_erro" if teste else "erro",
                       f"Falha inesperada ao chamar a plataforma: {type(erro).__name__}."))

    threading.Thread(target=trabalho, name="annaai-cliente", daemon=True).start()


def _seguir(context, acao, dados):
    if acao == "chamar_modelo":
        _chamar_modelo_async(context, dados)
    elif acao == "fim":
        _ESTADO.ocupada = False
    _rolar_para_o_fim()
    _redesenhar(context)


def _processar_fila(context):
    """Drena resultados da thread (timer do modal, thread principal)."""
    mudou = False
    while True:
        try:
            tipo, dados = _FILA.get_nowait()
        except queue.Empty:
            break
        mudou = True
        if tipo == "resposta" and _CONVERSA is not None:
            acao, proximo = _CONVERSA.receber_resposta(dados)
            _seguir(context, acao, proximo)
        elif tipo == "erro" and _CONVERSA is not None:
            _CONVERSA.registrar_erro(dados)
            _ESTADO.ocupada = False
            _rolar_para_o_fim()
        elif tipo == "teste_ok":
            _ESTADO.aviso = "Conexão funcionando: a plataforma respondeu."
        elif tipo == "teste_erro":
            _ESTADO.aviso = dados
    if mudou:
        _redesenhar(context)
    return mudou


def enviar_pergunta(context, texto=None):
    """Envia a pergunta do campo (ou um texto dado, ex.: sugestão clicada)."""
    pergunta = (texto if texto is not None else _ESTADO.pergunta_texto).strip()
    if not pergunta:
        return False
    if _ESTADO.pendente:
        _ESTADO.aviso = "Confirme ou recuse a ação pendente antes de perguntar outra coisa."
        _redesenhar(context)
        return False
    if _ESTADO.ocupada:
        return False
    prefs = _prefs(context)
    info = _provedor(prefs)
    if info["precisa_chave"] and not _conectado(prefs, info):
        _ESTADO.aviso = (f"Conecte a sua chave da plataforma {info['nome']} primeiro "
                         "(botão “Entrar na plataforma” + campo da chave).")
        _redesenhar(context)
        return False
    if prefs is not None and _ESTADO.modelo_texto.strip():
        prefs.annaai_modelo = _ESTADO.modelo_texto.strip()
    _ESTADO.pergunta_texto = ""
    _ESTADO.aviso = ""
    _ESTADO.ocupada = True
    conversa = _conversa(context)
    acao, dados = conversa.perguntar(pergunta)
    _seguir(context, acao, dados)
    return True


def confirmar_acao(context):
    if _CONVERSA is None or not _ESTADO.pendente:
        return False
    _ESTADO.pendente = None
    acao, dados = _CONVERSA.confirmar()
    _seguir(context, acao, dados)
    return True


def recusar_acao(context):
    if _CONVERSA is None or not _ESTADO.pendente:
        return False
    acao, dados = _CONVERSA.recusar()      # o evento limpa o pendente e registra a bolha
    _seguir(context, acao, dados)
    return True


def limpar_conversa(context):
    global _CONVERSA
    _CONVERSA = None
    _ESTADO.limpar_conversa()
    _ESTADO.ocupada = False
    _redesenhar(context)


def salvar_chave(context):
    prefs = _prefs(context)
    info = _provedor(prefs)
    chave = _ESTADO.chave_texto.strip()
    if prefs is None or not info["campo_preferencia"] or not chave:
        return False
    setattr(prefs, info["campo_preferencia"], chave)
    _ESTADO.chave_texto = ""
    _ESTADO.aviso = (f"Chave da plataforma {info['nome']} salva nas preferências "
                     "do addon, neste computador.")
    _redesenhar(context)
    return True


def testar_conexao(context):
    _ESTADO.aviso = "Testando a conexão…"
    _chamar_modelo_async(context, [{"role": "user", "content": "Responda apenas: ok"}],
                         teste=True)
    _redesenhar(context)


# Ações dos cliques -------------------------------------------------------------------------------------

_CAMPOS = {
    "campo-porta": "porta_texto",
    "campo-prompt": "prompt_texto",
    "campo-modelo": "modelo_texto",
    "campo-chave": "chave_texto",
    "campo-pergunta": "pergunta_texto",
}


def _aplicar_porta(context):
    prefs = _prefs(context)
    if prefs is None:
        return
    try:
        porta = int(_ESTADO.porta_texto.strip())
    except ValueError:
        _ESTADO.porta_texto = str(prefs.mcp_server_porta)
        return
    prefs.mcp_server_porta = max(1024, min(65535, porta))
    _ESTADO.porta_texto = str(prefs.mcp_server_porta)


def _executar_prompt(context):
    from .. import mcp_remote
    cena = context.scene
    cena.caffmob_mcp_prompt = _ESTADO.prompt_texto
    cena.caffmob_mcp_prompt_modo = _ESTADO.prompt_modo
    _ok, texto = mcp_remote.executar_prompt(cena)
    _ESTADO.prompt_resultado = texto
    cena.caffmob_mcp_prompt_resultado = texto[:4000]
    _rolar_para_o_fim()


def _acao(context, elemento_id):
    """Clique num elemento da tela."""
    prefs = _prefs(context)
    if elemento_id.startswith("aba:"):
        _ESTADO.aba = elemento_id.split(":", 1)[1]
        _ESTADO.foco = None
    elif elemento_id == "fechar":
        fechar(context)
        return
    elif elemento_id == "mcp-toggle":
        if prefs is not None:
            prefs.mcp_server_ativo = not prefs.mcp_server_ativo
    elif elemento_id == "mcp-porta-livre":
        bpy.ops.caffmob_draw.mcp_usar_porta_livre()
        if prefs is not None:
            _ESTADO.porta_texto = str(prefs.mcp_server_porta)
    elif elemento_id == "mcp-copiar-instrucoes":
        bpy.ops.caffmob_draw.mcp_copiar_instrucoes()
    elif elemento_id.startswith("prompt-modo:"):
        _ESTADO.prompt_modo = elemento_id.split(":", 1)[1]
    elif elemento_id == "mcp-executar-prompt":
        _executar_prompt(context)
    elif elemento_id.startswith("provedor:"):
        provedor_id = elemento_id.split(":", 1)[1]
        if prefs is not None:
            prefs.annaai_provedor = provedor_id
        info = provedores.provedor(provedor_id)
        _ESTADO.modelo_texto = info["modelo_padrao"] if info else ""
        _ESTADO.chave_texto = ""
        _ESTADO.aviso = ""
    elif elemento_id == "annaai-entrar":
        info = _provedor(prefs)
        if info["pagina_chave"]:
            bpy.ops.wm.url_open(url=info["pagina_chave"])
            _ESTADO.aviso = (f"Abri a página da plataforma {info['nome']} no navegador: "
                             "faça login, crie a chave e cole aqui.")
    elif elemento_id == "annaai-salvar-chave":
        salvar_chave(context)
    elif elemento_id == "annaai-testar":
        testar_conexao(context)
    elif elemento_id == "annaai-enviar":
        enviar_pergunta(context)
    elif elemento_id == "annaai-confirmar":
        confirmar_acao(context)
    elif elemento_id == "annaai-recusar":
        recusar_acao(context)
    elif elemento_id == "annaai-limpar":
        limpar_conversa(context)
    elif elemento_id.startswith("sugestao:"):
        indice = int(elemento_id.split(":", 1)[1])
        enviar_pergunta(context, estado_mod.SUGESTOES[indice])
    _redesenhar(context)


def _confirmar_campo(context, campo_id):
    """Enter num campo: cada campo tem a sua ação."""
    if campo_id == "campo-pergunta":
        enviar_pergunta(context)
    elif campo_id == "campo-chave":
        salvar_chave(context)
    elif campo_id == "campo-modelo":
        prefs = _prefs(context)
        if prefs is not None:
            prefs.annaai_modelo = _ESTADO.modelo_texto.strip()
        _ESTADO.aviso = "Modelo salvo."
    elif campo_id == "campo-porta":
        _aplicar_porta(context)
    elif campo_id == "campo-prompt":
        _executar_prompt(context)
    _redesenhar(context)


# Abertura / fechamento ---------------------------------------------------------------------------------

class _Sessao:
    """Ponteiros para `canvas2d.window` (mesmo contrato dos editores 2D)."""

    def __init__(self):
        self.window_ptr = _ESTADO.window_ptr
        self.area_ptr = _ESTADO.area_ptr
        self.restore_area_type = _ESTADO.restore_area_type


def _janela_viva(context):
    return janela_editor.editor_area(context, _Sessao())[1] is not None


def abrir(context, aba):
    """Abre a janela na aba pedida (ou só troca a aba, se já estiver aberta)."""
    _ESTADO.aba = aba
    prefs = _prefs(context)
    if prefs is not None:
        _ESTADO.porta_texto = str(prefs.mcp_server_porta)
        if not _ESTADO.modelo_texto:
            _ESTADO.modelo_texto = _modelo(prefs, _provedor(prefs))
    if _ESTADO.area_ptr and _janela_viva(context):
        _redesenhar(context)
        return True
    sessao = _Sessao()
    sessao.window_ptr = sessao.area_ptr = 0
    aberta = janela_editor.open_new_window(
        context, sessao, "Não foi possível abrir uma janela nova para o Controle Remoto")
    if aberta is None:
        return False
    janela, area, regiao = aberta
    _ESTADO.window_ptr = sessao.window_ptr
    _ESTADO.area_ptr = sessao.area_ptr
    _ESTADO.restore_area_type = sessao.restore_area_type
    # Centro ocupado: sem a barra lateral do Image Editor — a tela inteira é o
    # design da Biblioteca (o bug era o centro vazio com painel na direita).
    area.spaces.active.show_region_ui = False
    area.tag_redraw()
    with context.temp_override(window=janela, area=area, region=regiao):
        bpy.ops.caffmob_draw.janela_agente_modal('INVOKE_DEFAULT')
    return True


def fechar(context):
    if _ESTADO.area_ptr:
        janela_editor.close_later(_ESTADO.window_ptr, _ESTADO.area_ptr,
                                  _ESTADO.restore_area_type)
    _ESTADO.window_ptr = _ESTADO.area_ptr = 0
    _ESTADO.foco = None


# Modal -------------------------------------------------------------------------------------------------

class CAFFMOB_OT_janela_agente_modal(bpy.types.Operator):
    """Interação da janela Controle Remoto / AnnaAi (clique, digitação, rolagem)."""

    bl_idname = "caffmob_draw.janela_agente_modal"
    bl_label = "Janela Controle Remoto / AnnaAi"
    bl_options = {'REGISTER', 'INTERNAL'}

    _timer = None

    def invoke(self, context, event):
        self._timer = context.window_manager.event_timer_add(0.1, window=context.window)
        context.window_manager.modal_handler_add(self)
        return {'RUNNING_MODAL'}

    def _encerrar(self, context):
        if self._timer is not None:
            context.window_manager.event_timer_remove(self._timer)
            self._timer = None
        return {'FINISHED'}

    def cancel(self, context):
        self._encerrar(context)

    def modal(self, context, event):
        if event.type == 'TIMER':
            _processar_fila(context)
            if not _ESTADO.area_ptr or not _janela_viva(context):
                return self._encerrar(context)
            _redesenhar(context)
            return {'RUNNING_MODAL'}
        if context.area is None or context.area.as_pointer() != _ESTADO.area_ptr:
            return {'PASS_THROUGH'}
        region = next((r for r in context.area.regions if r.type == 'WINDOW'), None)
        if region is None:
            return {'PASS_THROUGH'}
        mouse_x = event.mouse_x - region.x
        mouse_y = event.mouse_y - region.y

        if event.type == 'MOUSEMOVE':
            elemento = layout.elemento_em(_ELEMENTOS, mouse_x, mouse_y)
            hover = elemento["id"] if elemento else None
            if hover != _HOVER[0]:
                _HOVER[0] = hover
                _redesenhar(context)
            return {'PASS_THROUGH'}

        if event.type in ('WHEELUPMOUSE', 'WHEELDOWNMOUSE') and event.value == 'PRESS':
            passo = 60.0 * (context.preferences.system.ui_scale or 1.0)
            delta = -passo if event.type == 'WHEELUPMOUSE' else passo
            aba = _ESTADO.aba
            _ESTADO.rolagem[aba] = min(max(0.0, _ESTADO.rolagem.get(aba, 0.0) + delta),
                                       _ROLAGEM_MAX[0])
            _redesenhar(context)
            return {'RUNNING_MODAL'}

        if event.type == 'LEFTMOUSE' and event.value == 'PRESS':
            elemento = layout.elemento_em(_ELEMENTOS, mouse_x, mouse_y)
            if elemento is None:
                _ESTADO.foco = None
                _redesenhar(context)
                return {'RUNNING_MODAL'}
            if elemento["tipo"] == "campo":
                _ESTADO.foco = elemento["id"]
                _redesenhar(context)
                return {'RUNNING_MODAL'}
            _ESTADO.foco = None
            _acao(context, elemento["id"])
            if not _ESTADO.area_ptr:
                return self._encerrar(context)
            return {'RUNNING_MODAL'}

        if event.type == 'ESC' and event.value == 'PRESS':
            if _ESTADO.foco:
                _ESTADO.foco = None
                _redesenhar(context)
                return {'RUNNING_MODAL'}
            fechar(context)
            return self._encerrar(context)

        if _ESTADO.foco in _CAMPOS and event.value == 'PRESS':
            atributo = _CAMPOS[_ESTADO.foco]
            if event.type == 'BACK_SPACE':
                setattr(_ESTADO, atributo, getattr(_ESTADO, atributo)[:-1])
                _redesenhar(context)
                return {'RUNNING_MODAL'}
            if event.type in ('RET', 'NUMPAD_ENTER'):
                _confirmar_campo(context, _ESTADO.foco)
                return {'RUNNING_MODAL'}
            if event.type == 'V' and (event.ctrl or event.oskey):
                colado = context.window_manager.clipboard or ""
                if _ESTADO.foco != "campo-prompt":
                    colado = " ".join(colado.split())
                setattr(_ESTADO, atributo, getattr(_ESTADO, atributo) + colado)
                _redesenhar(context)
                return {'RUNNING_MODAL'}
            if event.unicode and event.unicode.isprintable() and not (event.ctrl or event.oskey):
                if _ESTADO.foco == "campo-porta" and not event.unicode.isdigit():
                    return {'RUNNING_MODAL'}
                setattr(_ESTADO, atributo, getattr(_ESTADO, atributo) + event.unicode)
                _redesenhar(context)
                return {'RUNNING_MODAL'}
        return {'PASS_THROUGH'}


# Operadores --------------------------------------------------------------------------------------------

class CAFFMOB_OT_annaai_window(bpy.types.Operator):
    """Abre a janela da AnnaAi (assistente de IA do addon)."""

    bl_idname = "caffmob.annaai_window"
    bl_label = "AnnaAi (assistente de IA)"
    bl_description = "Abre a AnnaAi: pergunte sobre o projeto e controle o addon com confirmação"
    bl_options = {'REGISTER'}

    def execute(self, context):
        if abrir(context, estado_mod.ABA_ANNAI):
            return {'FINISHED'}
        self.report({'WARNING'}, tr("Não foi possível abrir uma janela nova para a AnnaAi"))
        return {'CANCELLED'}


class CAFFMOB_OT_annaai_enviar(bpy.types.Operator):
    """Envia a pergunta digitada na tela da AnnaAi."""

    bl_idname = "caffmob.annaai_enviar"
    bl_label = "Enviar pergunta à AnnaAi"
    bl_options = {'REGISTER'}

    def execute(self, context):
        return {'FINISHED'} if enviar_pergunta(context) else {'CANCELLED'}


class CAFFMOB_OT_annaai_confirmar(bpy.types.Operator):
    """Confirma e executa a alteração que a AnnaAi propôs."""

    bl_idname = "caffmob.annaai_confirmar"
    bl_label = "Confirmar ação da AnnaAi"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        return {'FINISHED'} if confirmar_acao(context) else {'CANCELLED'}


class CAFFMOB_OT_annaai_recusar(bpy.types.Operator):
    """Recusa a alteração que a AnnaAi propôs."""

    bl_idname = "caffmob.annaai_recusar"
    bl_label = "Recusar ação da AnnaAi"
    bl_options = {'REGISTER'}

    def execute(self, context):
        return {'FINISHED'} if recusar_acao(context) else {'CANCELLED'}


classes = (CAFFMOB_OT_janela_agente_modal, CAFFMOB_OT_annaai_window,
           CAFFMOB_OT_annaai_enviar, CAFFMOB_OT_annaai_confirmar,
           CAFFMOB_OT_annaai_recusar)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    if not _draw_handle:
        _draw_handle.append(
            bpy.types.SpaceImageEditor.draw_handler_add(_desenhar, (), 'WINDOW', 'POST_PIXEL'))


def unregister():
    while _draw_handle:
        bpy.types.SpaceImageEditor.draw_handler_remove(_draw_handle.pop(), 'WINDOW')
    for cls in reversed(classes):
        if cls.is_registered:
            bpy.utils.unregister_class(cls)
