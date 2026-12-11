# O hot-reload precisa ocorrer antes das importações dos submódulos: recarrega a
# árvore inteira do pacote (recarregar.py) — a lista manual anterior cobria só 50
# dos 700 módulos e deixava o addon num estado misto no update (topo novo,
# submódulos velhos; ver recarregar.py).
# ruff: noqa: E402
import importlib
import bpy  # type: ignore
from bpy.app.handlers import persistent  # type: ignore

from . import recarregar as _recarregar
try:
    importlib.reload(_recarregar)
    _recarregar.recarregar_submodulos(__name__)
except Exception as _erro_recarregar:  # noqa: BLE001 - o hot-reload nunca pode impedir o carregamento
    print("[CAFFMob] hot-reload não executado:", _erro_recarregar)

# Import modern modules
from . import compat as compat
from . import data
from . import standards
from . import geometry as geometry
from . import cutting as cutting
from . import inspection
from . import move_over
from . import walls2d
from . import geometry_free
from . import customize
from . import aggregates
from . import stick
from .stick import migrate as _stick_migrate  # noqa: F401
from . import collision
from . import cabinet_editor
from . import armario_v2  # feature 017: construtor de armário v2 (registra depois de customize)
from . import object_library
from . import openings
from . import cladding
from . import edgeband  # feature 067 onda 4: fita de borda visual
from .selection import component_overlay, component_props, component_select, component_pick, medidas, overlap_select
from . import target  # feature 067: alvo da seleção, depois de selection e antes de ui
from . import mechanisms  # feature 067 onda 5: mecanismos e editor animado
from .selection import migration_front_roles  # feature 067 onda 5: M-08
from . import legacy
from . import library_panel
from . import texture_library
from . import mobi
from . import updater  # feature 029: verificação de atualização uma vez por sessão
from . import onboarding  # feature 030: tela inicial, contribuição e bug
from . import mcp_server  # servidor MCP embutido: agentes externos operam o Blender pelo addon
from . import render_presets  # PR 2: presets de render Cycles 4K da pesquisa 2026-12-09
from . import sol_ceu  # PR 2: painel Sol e Céu (Nishita + luz Sun, estilo Corona)
from . import mcp_remote  # PR 2: janela de controle remoto do MCP
from . import annaai  # cliente de IA AnnaAi + janela Controle Remoto/AnnaAi (2026-12-11)
from . import viewport_icons  # PR 2: ícones Sol/Céu e Controle Remoto no cabeçalho da View3D
from . import promob  # feature 071: projeto importado no Blender
from . import stairs  # feature 071: editor de escadas
from . import drawers  # feature 072: construtor de gavetas
from . import mesh_measure  # feature 027: janela V-Ray Mesh Measure
from . import compat_identity
from . import ui
from . import overlays
from . import operators as btm_operators

# Import legacy modules
from . import hb_props
from . import hb_project
from . import hb_props_obstacles
from . import ops
from .ui import view3d_sidebar
from .ui import menu_apend
from .ui import menus
from .operators import walls
from .operators import doors_windows
from .operators import layouts
from .operators import rooms
from .operators import details
from .operators import ops_obstacles
from .operators import export
from .operators import ops_stairs
from .operators import scene_navigator
from .operators import viewport_hud
from .operators import ops_general
from .product_libraries import closets
from .product_libraries import face_frame
from .product_libraries import frameless
from .product_libraries.common import wood_hoods
from . import molding
from . import hb_layouts as hb_layouts
from . import hb_assets


@persistent
def load_file_post(scene):
    """ Load Default Drivers and ensure project data exists """
    import inspect
    from . import hb_driver_functions
    from . import hb_project

    # Load driver functions
    for name, obj in inspect.getmembers(hb_driver_functions):
        if name not in bpy.app.driver_namespace:
            bpy.app.driver_namespace[name] = obj

    # Ensure a main scene is tagged for project data
    main_scene = hb_project.ensure_main_scene()

    # Ensure a default frameless style is created
    if main_scene and hasattr(main_scene, "hb_frameless"):
        main_scene.hb_frameless.ensure_default_style()

    # Padrão de Dimensões: definições embutidas e migrações M-01/M-02 (uma vez por arquivo).
    standards.migration.run(main_scene)

    # 067 onda 8 (D-37, M-10): a unidade da cena segue a do projeto, inclusive em arquivo novo.
    from .data import units as btm_units
    for each in bpy.data.scenes:
        btm_units.alinhar_cena(each)

    # Módulos já postos na parede viram elementos filhos dela (feature 004, D-08); nada se move.
    stick.migrate.run(bpy.context.scene)

    # Modal operators do not survive a .blend load -- re-arm the HUD listener.
    from .operators import viewport_hud
    viewport_hud.ensure_listener()


def _update_fundo_viewport(self, context):
    """Fundo claro/escuro trocado: reaplica o modo de vista na cena aberta para valer na hora."""
    from .ui import view_mode
    view_mode.apply(context)


def _update_use_viewport_hud(self, context):
    """Flipping the HUD preference: redraw every 3D viewport so the change shows immediately."""
    if bpy.context.window_manager:
        for window in bpy.context.window_manager.windows:
            if window.screen:
                for area in window.screen.areas:
                    if area.type == 'VIEW_3D':
                        area.tag_redraw()


def _update_mobi_url(self, context):
    """Servidor trocado: encerra a rede e relê a sessão (ela vale só para o servidor em que foi feita)."""
    from .texture_library import auth, downloads
    from .mobi import tarefas
    tarefas.cancel_all()
    auth.cancel_login()
    downloads.shutdown()
    auth.reload()


def _update_mcp_server(self, context):
    """Toggle do servidor MCP: liga na porta da preferência ou desliga de vez."""
    from . import mcp_server
    try:
        if self.mcp_server_ativo:
            mcp_server.iniciar(porta=int(self.mcp_server_porta))
        else:
            mcp_server.parar()
    except Exception as erro:  # noqa: BLE001 — a preferência nunca pode quebrar por causa do MCP
        print("[CAFFMob MCP] falha ao aplicar a preferência do servidor:", erro)


def _update_mcp_server_porta(self, context):
    """Porta trocada com o servidor ligado: reinicia o servidor na porta nova."""
    from . import mcp_server
    try:
        if self.mcp_server_ativo and mcp_server.esta_ativo():
            mcp_server.iniciar(porta=int(self.mcp_server_porta))
    except Exception as erro:  # noqa: BLE001 — a preferência nunca pode quebrar por causa do MCP
        print("[CAFFMob MCP] falha ao trocar a porta do servidor:", erro)


class BTM_AddonPreferences(bpy.types.AddonPreferences):
    bl_idname = __package__ or __name__

    use_viewport_hud: bpy.props.BoolProperty(
        name="Controles na Viewport",
        description=("Desenhar na Viewport 3D os atalhos de navegação, os modos de seleção e as ações do item "
                     "selecionado"),
        default=True,     # feature 005 (RF-11): ligado em instalações novas; o valor salvo pelo usuário prevalece
        update=_update_use_viewport_hud,
    )  # type: ignore

    hide_2d_drawing_panels: bpy.props.BoolProperty(
        name="Ocultar Painéis 2D",
        description="Ocultar as abas de Views 2D, Detalhes e Anotações na barra lateral",
        default=False,
    )  # type: ignore

    # Menu do objeto (item 4, 2026-12-09 15:50 -03): o estado minimizado é preferência do usuário —
    # minimizado, o menu fica minimizado a cada seleção nova até ele tocar na barra para restaurar.
    menu_minimizado: bpy.props.BoolProperty(
        name="Menu do objeto minimizado",
        description="O menu do objeto abre minimizado sempre que um objeto é selecionado",
        default=False,
    )  # type: ignore

    # Feature 012 (D-01): as bibliotecas herdadas (frameless, face frame, closets) e a de molduras saem da interface;
    # o código fica só para abrir e converter arquivos antigos. Ligar é só para suporte.
    show_legacy_libraries: bpy.props.BoolProperty(
        name="Mostrar bibliotecas herdadas",
        description=("Mostra a interface das bibliotecas frameless, face frame, closets e de molduras, que foram "
                     "substituídas pelos armários CAFFMob. Use só para suporte ou para comparar uma conversão"),
        default=False,
    )  # type: ignore

    # Spec do construtor de armários (blocos 1 a 9): a galeria da barra lateral ainda é a das bibliotecas herdadas,
    # então o que se insere por ela nasceria no motor antigo. Com esta preferência ligada, o módulo que aparece na
    # cena é convertido na hora pelo motor novo (`armario_v2/galeria.py`), sem o usuário converter nada à mão.
    converter_galeria_em_v2: bpy.props.BoolProperty(
        name="Converter a galeria no construtor novo",
        description=("Converte automaticamente, pelo construtor v2, os módulos que a galeria insere ou que já estão "
                     "na cena na construção antiga. Desligue para trabalhar com os módulos antigos como eram"),
        default=True,
    )  # type: ignore

    # Feature 067 (D-05): o modo da janela de propriedades é do usuário, não do arquivo: fora da cena e do Undo.
    panel_mode: bpy.props.EnumProperty(
        name="Modo do painel",
        description="Essencial mostra o que mais se usa; Completa mostra todos os campos e ações do selecionado",
        items=[
            ('ESSENTIAL', "Essencial", "Só o que mais se usa"),
            ('COMPLETE', "Completa", "Todos os campos e ações do selecionado"),
        ],
        default='ESSENTIAL',
        update=_update_use_viewport_hud,
    )  # type: ignore

    # Feature 024 (RN-01, D-08): padrão de fábrica da exibição dos armários novos. A cena continua com o estado
    # próprio (`Scene.btm_view_mode`), então abrir outro arquivo não muda a leitura do armário.
    exibicao_armario: bpy.props.EnumProperty(
        name="Textura do armário",
        description="Leitura de exibição dos armários novos: só a textura ou textura com as arestas",
        items=[('TEXTURA_SO', "Somente textura", "Material puro, sem linhas de aresta"),
               ('TEXTURA_LINHAS', "Textura com linhas", "Material com as arestas de todos os objetos")],
        default='TEXTURA_SO',
    )  # type: ignore

    # Feature 027 (RF-03): as arestas do interruptor Linhas são desenhadas em preto com esta espessura, em pixels.
    espessura_aresta: bpy.props.FloatProperty(
        name="Espessura da aresta",
        description=("Espessura da linha preta das arestas no viewport, em pixels. Com o Linhas ligado a linha "
                     "sai engrossada, com no mínimo 2 px; 0,2 é a linha mais fina que a placa de vídeo desenha"),
        default=2.0, min=0.2, max=3.0, precision=2, step=10,
        update=_update_use_viewport_hud,
    )  # type: ignore

    # Frente 2 (viewport branco/escuro): fundo claro é o padrão, com ou sem Linhas; escuro volta ao fundo
    # padrão do Blender. A escolha vale ao abrir o arquivo (mesmo caminho do `load_post` da #68).
    fundo_viewport: bpy.props.EnumProperty(
        name="Fundo do viewport",
        description=("Fundo das vistas 3D: claro (branco) ou escuro (padrão do Blender). "
                     "Com ou sem Linhas, o fundo claro é branco; a escolha vale ao abrir o arquivo."),
        items=[('CLARO', "Claro (branco)", "Fundo branco nas vistas 3D"),
               ('ESCURO', "Escuro (Blender)", "Fundo escuro, padrão do Blender")],
        default='CLARO',
        update=_update_fundo_viewport,
    )  # type: ignore

    # Feature 027 (RF-04): com vários objetos selecionados, editar uma medida pede confirmação e aplica em todos.
    aplicar_em_todos: bpy.props.BoolProperty(
        name="Aplicar transformações em todos os selecionados",
        description=("Com vários objetos selecionados, largura, altura, profundidade e espessura valem para todos: "
                     "o painel pede confirmação antes de aplicar num só passo de Desfazer"),
        default=True,
    )  # type: ignore

    wall_color: bpy.props.FloatVectorProperty(name="Cor das Paredes", size=4, min=0, max=1, default=(0.252832, 0.500434, 0.735662, 1.0), subtype="COLOR")  # type: ignore
    cabinet_color: bpy.props.FloatVectorProperty(name="Cor dos Armários", size=4, min=0, max=1, default=(0.0, 0.5, 0.7, 0.3), subtype="COLOR")  # type: ignore
    door_window_color: bpy.props.FloatVectorProperty(name="Cor de Portas/Janelas", size=4, min=0, max=1, default=(0.0, 0.5, 0.7, 0.1), subtype="COLOR")  # type: ignore
    annotation_color: bpy.props.FloatVectorProperty(name="Cor dos Textos", size=4, min=0, max=1, default=(0.0, 0.0, 0.0, 1.0), subtype="COLOR")  # type: ignore
    annotation_highlight_color: bpy.props.FloatVectorProperty(name="Cor de Destaque", size=4, min=0, max=1, default=(1.0, 1.0, 0.0, 1.0), subtype="COLOR")  # type: ignore
    obstacle_color: bpy.props.FloatVectorProperty(name="Cor dos Obstáculos", size=4, min=0, max=1, default=(0.9, 0.7, 0.4, 0.8), subtype="COLOR")  # type: ignore

    designer_name: bpy.props.StringProperty(
        name="Nome do Designer",
        description="Nome impresso nas pranchas e relatórios técnicos"
    )  # type: ignore

    # Layout view defaults
    line_engine: bpy.props.EnumProperty(
        name="Engine 2D",
        items=[
            ('FREESTYLE', 'Freestyle', 'Freestyle clássico'),
            ('LINEART', 'Grease Pencil Line Art', 'Linhas em tempo real (Line Art)'),
        ],
        default='FREESTYLE'
    )  # type: ignore

    default_paper_size: bpy.props.EnumProperty(
        name="Tamanho de Papel Padrão",
        items=[
            ('LETTER', 'Letter (Carta)', ''),
            ('LEGAL', 'Ofício', ''),
            ('TABLOID', 'Tabloide', ''),
            ('A4', 'A4', ''),
            ('A3', 'A3', ''),
        ],
        default='LEGAL'
    )  # type: ignore

    default_layout_scale: bpy.props.EnumProperty(
        name="Escala Padrão",
        items=[
            ('1:1', '1:1', ''),
            ('1:5', '1:5', ''),
            ('1:10', '1:10', ''),
            ('1:20', '1:20', ''),
            ('1:25', '1:25', ''),
            ('1:50', '1:50', ''),
            ('1:100', '1:100', ''),
        ],
        default='1:50'
    )  # type: ignore

    default_paper_landscape: bpy.props.BoolProperty(
        name="Orientação Paisagem",
        default=True
    )  # type: ignore

    stick_magnet: bpy.props.BoolProperty(
        name="Ímã",
        description=("Ao inserir ou mover pelo plugin, perto de uma face plana o item encosta nela e fica grudado "
                     "(elemento filho). Desligado, só o comando Grudar gruda"),
        default=True,
    )  # type: ignore
    stick_magnet_distance: bpy.props.FloatProperty(
        name="Distância do ímã",
        description="Distância até a face em que o ímã puxa o item",
        default=0.05, min=0.001, max=0.5, subtype='DISTANCE', unit='LENGTH',
    )  # type: ignore

    # Feature 063 (RN-04): endereço único do MOBI; CAFFMOB_BASE sobrepõe nos testes.
    mobi_url: bpy.props.StringProperty(
        name="Endereço do MOBI",
        description="Endereço do CAFF MOBI (sem /api/draw/v1 no final)",
        default="https://mobi.caff.digital",
        update=_update_mobi_url,
    )  # type: ignore

    # Servidor MCP embutido: desligado por padrão (opt-in). Ligado, qualquer programa
    # no mesmo computador pode executar código Python dentro do Blender por TCP local
    # (127.0.0.1, porta abaixo) — ligue só enquanto for usar.
    mcp_server_ativo: bpy.props.BoolProperty(
        name="Servidor MCP",
        description=("Liga o servidor MCP embutido: agentes externos operam o Blender por TCP local "
                     "(127.0.0.1). Com ele ligado, qualquer programa no seu computador pode executar "
                     "código Python dentro do Blender — ligue só enquanto for usar"),
        default=False,
        update=_update_mcp_server,
    )  # type: ignore
    mcp_server_porta: bpy.props.IntProperty(
        name="Porta do servidor MCP",
        description="Porta TCP local do servidor MCP (padrão 9877, igual à skill mcp-blender)",
        default=9877, min=1024, max=65535,
        update=_update_mcp_server_porta,
    )  # type: ignore

    # AnnaAi (2026-12-11): cliente de IA do addon. A chave de cada plataforma fica
    # só nestas preferências, neste computador — nunca no projeto, nunca em log.
    # Campo mascarado (subtype PASSWORD). Sem chave, a AnnaAi não chama a plataforma.
    annaai_provedor: bpy.props.EnumProperty(
        name="Plataforma da AnnaAi",
        description="Plataforma de IA que a AnnaAi usa para responder e controlar o addon",
        items=[
            ('openai', "OpenAI (ChatGPT)", "Plataforma OpenAI, com a sua chave de API"),
            ('anthropic', "Anthropic (Claude)", "Plataforma Anthropic, com a sua chave de API"),
            ('gemini', "Google (Gemini)", "Plataforma Google Gemini, com a sua chave de API"),
            ('openrouter', "OpenRouter (vários modelos)", "Vários modelos com uma chave só"),
            ('groq', "Groq", "Plataforma Groq, com a sua chave de API"),
            ('ollama', "Ollama (no seu computador)", "Modelo local pelo Ollama, sem chave"),
            ('compativel', "Outro serviço compatível", "Serviço com endereço próprio, formato OpenAI"),
        ],
        default='openai',
    )  # type: ignore
    annaai_modelo: bpy.props.StringProperty(
        name="Modelo da AnnaAi",
        description="Nome do modelo na plataforma escolhida (vazio usa o padrão da plataforma)",
        default="",
    )  # type: ignore
    annaai_chave_openai: bpy.props.StringProperty(
        name="Chave OpenAI", description="Sua chave de API da OpenAI (fica só neste computador)",
        default="", subtype='PASSWORD')  # type: ignore
    annaai_chave_anthropic: bpy.props.StringProperty(
        name="Chave Anthropic", description="Sua chave de API da Anthropic (fica só neste computador)",
        default="", subtype='PASSWORD')  # type: ignore
    annaai_chave_gemini: bpy.props.StringProperty(
        name="Chave Google Gemini", description="Sua chave de API do Google Gemini (fica só neste computador)",
        default="", subtype='PASSWORD')  # type: ignore
    annaai_chave_openrouter: bpy.props.StringProperty(
        name="Chave OpenRouter", description="Sua chave de API do OpenRouter (fica só neste computador)",
        default="", subtype='PASSWORD')  # type: ignore
    annaai_chave_groq: bpy.props.StringProperty(
        name="Chave Groq", description="Sua chave de API do Groq (fica só neste computador)",
        default="", subtype='PASSWORD')  # type: ignore
    annaai_chave_compativel: bpy.props.StringProperty(
        name="Chave do serviço compatível",
        description="Chave do serviço compatível, se ele pedir uma (fica só neste computador)",
        default="", subtype='PASSWORD')  # type: ignore
    annaai_base_url: bpy.props.StringProperty(
        name="Endereço do serviço compatível",
        description="Endereço da API compatível com o formato OpenAI (ex.: http://127.0.0.1:11434/v1)",
        default="",
    )  # type: ignore
    annaai_usar_litellm: bpy.props.BoolProperty(
        name="Usar o litellm se estiver instalado",
        description=("Se o litellm estiver instalado no Python do Blender (pip install litellm), "
                     "a AnnaAi usa ele como motor; sem ele, usa o cliente embutido do addon"),
        default=True,
    )  # type: ignore

    # Feature 030: tela inicial e estado premium local.
    mostrar_tela_inicial: bpy.props.BoolProperty(
        name="Mostrar tela inicial ao abrir",
        description="Exibe a tela de contribuição, bug e chave premium uma vez por sessão",
        default=True,
    )  # type: ignore
    versao_boas_vindas: bpy.props.StringProperty(
        name="Versão das boas-vindas",
        description="Última versão cujas boas-vindas já foram exibidas ao abrir o Blender",
        default="",
    )  # type: ignore
    premium_ativo: bpy.props.BoolProperty(name="Premium ativo", default=False)  # type: ignore
    chave_premium: bpy.props.StringProperty(name="Chave premium", default="")  # type: ignore
    premium_validado_em: bpy.props.StringProperty(name="Premium validado em", default="")  # type: ignore

    asset_libraries: bpy.props.CollectionProperty(type=hb_assets.BTM_AssetLibraryEntry)  # type: ignore
    asset_libraries_index: bpy.props.IntProperty(name="Biblioteca Ativa", default=0)  # type: ignore

    def draw(self, context):
        layout = self.layout
        layout.prop(self, "use_viewport_hud")
        layout.prop(self, "hide_2d_drawing_panels")
        box_armario = layout.box()
        box_armario.label(text="Construtor de armários", icon='MOD_SOLIDIFY')
        box_armario.prop(self, "converter_galeria_em_v2")

        advanced = layout.box()
        advanced.label(text="Avançado", icon='PREFERENCES')
        advanced.prop(self, "show_legacy_libraries")

        box = layout.box()
        box.label(text="Padrões do Layout 2D", icon='RENDERLAYERS')
        col = box.column(align=True)
        col.prop(self, "line_engine")
        col.prop(self, "default_paper_size")
        col.prop(self, "default_layout_scale")
        col.prop(self, "default_paper_landscape")

        box = layout.box()
        box.label(text="Grudar em superfície", icon='SNAP_FACE')
        row = box.row(align=True)
        row.prop(self, "stick_magnet")
        sub = row.row(align=True)
        sub.active = self.stick_magnet
        sub.prop(self, "stick_magnet_distance")

        box = layout.box()
        from .data.i18n import tr
        from .ui.sidebar_project import draw_mobi_account
        box.label(text=tr("Conta CAFF MOBI"), icon='USER')
        box.prop(self, "mobi_url")
        draw_mobi_account(box.column())

        box = layout.box()
        box.label(text=tr("CAFFMob Draw"), icon='INFO')
        box.prop(self, "mostrar_tela_inicial")
        if self.premium_ativo:
            box.label(text=tr("Premium ativo"), icon='CHECKMARK')
        else:
            box.operator("caffmob.onboarding_premium", text=tr("Ativar chave premium"), icon='KEY_HLT')
        box.operator("caffmob.onboarding", text=tr("Abrir tela inicial"), icon='HOME')

        box = layout.box()
        box.label(text=tr("Atualizações"), icon='IMPORT')
        updater_prefs = getattr(self, "btm_updater", None)
        if updater_prefs is not None:
            box.prop(updater_prefs, "verificar_no_startup")
            box.prop(updater_prefs, "canal")
            box.operator("caffmob.updater_check", text=tr("Verificar agora"), icon='FILE_REFRESH')

        box = layout.box()
        box.label(text="Servidor MCP", icon='CONSOLE')
        box.label(text="Agentes externos operam o Blender por TCP local (127.0.0.1).")
        box.label(text="Ligado, qualquer programa no seu computador pode executar")
        box.label(text="código Python dentro do Blender — ligue só enquanto for usar.")
        linha = box.row(align=True)
        linha.prop(self, "mcp_server_ativo")
        sub = linha.row(align=True)
        sub.active = self.mcp_server_ativo
        sub.prop(self, "mcp_server_porta")
        box.operator("caffmob.mcp_remote_window", text="Abrir Controle Remoto", icon='CONSOLE')

        box = layout.box()
        box.label(text="AnnaAi (assistente de IA)", icon='COMMUNITY')
        box.label(text="Pergunte sobre o projeto e controle o addon com confirmação.")
        box.label(text="A chave fica só neste computador, nestas preferências.")
        box.prop(self, "annaai_provedor")
        box.prop(self, "annaai_modelo")
        campo_chave = {
            'openai': "annaai_chave_openai", 'anthropic': "annaai_chave_anthropic",
            'gemini': "annaai_chave_gemini", 'openrouter': "annaai_chave_openrouter",
            'groq': "annaai_chave_groq", 'compativel': "annaai_chave_compativel",
        }.get(self.annaai_provedor)
        if campo_chave:
            box.prop(self, campo_chave)
        if self.annaai_provedor == 'compativel':
            box.prop(self, "annaai_base_url")
        box.prop(self, "annaai_usar_litellm")
        box.operator("caffmob.annaai_window", text="Abrir a AnnaAi", icon='COMMUNITY')

        layout.separator()

        box = layout.box()
        box.label(text="Bibliotecas de Ativos", icon='ASSET_MANAGER')
        row = box.row()
        row.template_list("HB_UL_asset_libraries", "", self, "asset_libraries", self, "asset_libraries_index", rows=3)
        col = row.column(align=True)
        col.operator("caffmob.add_asset_library", text="", icon='ADD')
        col.operator("caffmob.remove_asset_library", text="", icon='REMOVE')
        col.separator()
        col.operator("caffmob.refresh_asset_libraries", text="", icon='FILE_REFRESH')

        layout.prop(self, "exibicao_armario")
        layout.prop(self, "espessura_aresta")
        layout.prop(self, "fundo_viewport")
        layout.prop(self, "aplicar_em_todos")
        layout.prop(self, "wall_color")
        layout.prop(self, "cabinet_color")
        layout.prop(self, "door_window_color")
        layout.prop(self, "annotation_color")
        layout.prop(self, "annotation_highlight_color")
        layout.prop(self, "obstacle_color")


@persistent
def _updater_load_post(_dummy=None):
    """Verificação de atualização depois de abrir um arquivo: uma vez por sessão, em thread (029, T037)."""
    try:
        updater.iniciar_verificacao_no_startup()
    except Exception as erro:                          # noqa: BLE001 - startup nunca pode falhar por causa disso
        print('[CAFFMob] verificação de atualização falhou:', erro)


def register():
    # Register assets first
    hb_assets.register()
    if not hasattr(bpy.types, BTM_AddonPreferences.__name__):
        try:
            bpy.utils.register_class(BTM_AddonPreferences)
        except Exception:
            pass

    # Register modern data layer and translation
    data.register()
    standards.register()
    cutting.register()

    # Register legacy properties
    hb_props.register()
    hb_project.register()
    hb_props_obstacles.register()

    # Register legacy operators
    ops_obstacles.register()
    walls.register()
    layouts.register()
    rooms.register()
    details.register()
    doors_windows.register()
    export.register()
    ops_stairs.register()
    scene_navigator.register()
    viewport_hud.register()
    ops_general.register()
    ops.register()

    # Register modern UI, operators & draw handlers
    btm_operators.register()
    inspection.register()
    move_over.register()
    walls2d.register()
    geometry_free.register()
    ui.register()
    overlays.register()
    customize.register()
    armario_v2.register()      # feature 017: depois de customize e antes do editor 2D (D-03, D-05)
    aggregates.register()
    stick.register()
    collision.register()
    cabinet_editor.register()
    object_library.register()
    openings.register()
    cladding.register()
    edgeband.register()
    # Seleção por componente (feature 011)
    for _module in (component_props, component_select, component_pick, component_overlay, medidas):
        _module.register()
    # Seletor de sobreposição (feature 016, D-09): depois da seleção por componente, que continua com Alt.
    overlap_select.register()
    # Feature 067 (D-02): depois da seleção por componente, para o snapshot ver a seleção já promovida ao dono.
    target.register()
    migration_front_roles.register()
    mechanisms.register()
    legacy.register()           # feature 012: bibliotecas herdadas fora da interface e conversão
    library_panel.register()    # feature 012: painel BIBLIOTECA CAFFMOB
    texture_library.register()  # feature 014: texturas dos fabricantes, conta CAF Mob e download
    mobi.register()  # feature 063: operadores e estado único do aparelho
    promob.register()  # feature 071: importar .promob
    stairs.register()  # feature 071: editor de escadas
    drawers.register()  # feature 072: construtor de gavetas
    mesh_measure.register()  # feature 027: janela de medição de malha
    updater.register()  # feature 029 onda 2: preferências, diálogo e reinício
    onboarding.register()  # feature 030: tela inicial, contribuição e bug
    mcp_server.register()  # servidor MCP embutido: só liga se o toggle estiver salvo ligado
    render_presets.register()  # PR 2: presets 4K (o diálogo de Renderização usa o operador daqui)
    sol_ceu.register()  # PR 2: painel Sol e Céu
    mcp_remote.register()  # PR 2: janela de controle remoto do MCP
    annaai.register()  # AnnaAi: janela Controle Remoto/AnnaAi no design da Biblioteca
    viewport_icons.register()  # PR 2: ícones no cabeçalho da View3D

    # Register legacy UI
    view3d_sidebar.register()
    menu_apend.register()
    menus.register()

    # Register product libraries
    closets.register()
    face_frame.register()
    frameless.register()
    wood_hoods.register()
    molding.register()

    # Identidade CAFFMob Draw: migra dados do usuário da extensão antiga (BUG-20261006-QAVK).
    compat_identity.register(__package__)

    # Re-arm asset library and handlers
    hb_assets.ensure_asset_libraries()
    if load_file_post not in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.append(load_file_post)
    if _updater_load_post not in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.append(_updater_load_post)
    # Sem arquivo aberto o `load_post` não dispara: agenda uma vez no fim do registro (RN-17).
    bpy.app.timers.register(updater.iniciar_verificacao_no_startup, first_interval=2.0)

    import inspect
    from . import hb_driver_functions
    for name, obj in inspect.getmembers(hb_driver_functions):
        if name not in bpy.app.driver_namespace:
            bpy.app.driver_namespace[name] = obj

    _usar_cycles_como_padrao()


def _usar_cycles_como_padrao():
    """Motor de render padrão do addon (Leonardo, 2026-12-09): Cycles na ativação.

    Só na ativação (`register`), uma vez, na cena aberta: se o motor já é Cycles, nada muda; se o
    usuário trocar o motor depois, o addon não briga — não há handler que force de novo em redraw
    ou em `load_post`. O dispositivo (GPU/CPU) não é tocado, só o motor.
    """
    try:
        cena = bpy.context.scene
    except (AttributeError, RuntimeError):
        return
    if cena is None:
        return
    try:
        if cena.render.engine != 'CYCLES':
            cena.render.engine = 'CYCLES'
    except (AttributeError, RuntimeError, TypeError):
        return


def unregister():
    # O servidor MCP para primeiro: nada de rede depois que o addon começa a sair.
    mcp_server.unregister()
    viewport_icons.unregister()
    annaai.unregister()
    mcp_remote.unregister()
    sol_ceu.unregister()
    render_presets.unregister()

    if load_file_post in bpy.app.handlers.load_post:
        try:
            bpy.app.handlers.load_post.remove(load_file_post)
        except Exception:
            pass

    # Unregister libraries
    closets.unregister()
    molding.unregister()
    wood_hoods.unregister()
    face_frame.unregister()
    frameless.unregister()

    # Unregister legacy UI
    menus.unregister()
    menu_apend.unregister()
    view3d_sidebar.unregister()

    if _updater_load_post in bpy.app.handlers.load_post:
        try:
            bpy.app.handlers.load_post.remove(_updater_load_post)
        except Exception:
            pass

    # Unregister modern UI, operators & draw handlers
    onboarding.unregister()
    updater.unregister()
    mesh_measure.unregister()
    drawers.unregister()
    stairs.unregister()
    promob.unregister()
    mobi.unregister()
    texture_library.unregister()
    library_panel.unregister()
    legacy.unregister()
    mechanisms.unregister()
    migration_front_roles.unregister()
    target.unregister()
    overlap_select.unregister()
    for _module in (medidas, component_overlay, component_pick, component_select, component_props):
        _module.unregister()
    edgeband.unregister()
    cladding.unregister()
    openings.unregister()
    object_library.unregister()
    armario_v2.unregister()    # feature 017: antes de cabinet_editor, como a ação pede (D-05)
    cabinet_editor.unregister()
    collision.unregister()
    stick.unregister()
    aggregates.unregister()
    customize.unregister()
    overlays.unregister()
    ui.unregister()
    geometry_free.unregister()
    walls2d.unregister()
    move_over.unregister()
    inspection.unregister()
    btm_operators.unregister()

    # Unregister legacy operators
    ops.unregister()
    ops_general.unregister()
    viewport_hud.unregister()
    scene_navigator.unregister()
    ops_stairs.unregister()
    export.unregister()
    doors_windows.unregister()
    details.unregister()
    rooms.unregister()
    layouts.unregister()
    walls.unregister()
    ops_obstacles.unregister()

    # Unregister properties
    hb_props_obstacles.unregister()
    hb_project.unregister()
    hb_props.unregister()

    # Unregister modern data
    cutting.unregister()
    standards.unregister()
    data.unregister()

    try:
        bpy.utils.unregister_class(BTM_AddonPreferences)
    except Exception:
        pass
    hb_assets.unregister()


if __name__ == "__main__":
    register()
