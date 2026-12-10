"""Sol e céu (Leonardo, 2026-12-09; teste 115).

Painel estilo Corona p/ o sol e o céu, com hora do dia e presets. Valores da
pesquisa "Blender Cycles — Fast, High-Quality 4K" (report.md §3):

- Mundo = Sky Texture → Background → World Output + uma luz Sun separada.
- Céu físico do Blender 5.2/5.3: o nó Sky Texture NÃO tem mais o tipo Nishita
  (a pesquisa cita o Nishita, mas a introspecção do 5.2/5.3 mostra só
  PREETHAM, HOSEK_WILKIE, SINGLE_SCATTERING e MULTIPLE_SCATTERING) — o usado
  aqui é o MULTIPLE_SCATTERING, o céu físico atual, com disco solar.
  O "Dust" da pesquisa é o `aerosol_density` do nó (o `dust_density` não existe).
- Elevação do sol: 30–45° luz neutra, 10–20° golden hour, 0–5° pôr do sol.
- Background Strength 0.25–0.3 p/ interiores é DISPUTADO nas fontes (outras dizem
  1.0): por isso é um slider (padrão 0.3), não um valor fixo.
- Sol: Strength 3–5 W/m², Angle 0.526° (sombra nítida); só a rotação importa
  (a posição da luz Sun não muda a direção). O padrão de energia do Blender 5.2
  é 10.0 — os presets usam a faixa pesquisada 3–5.
- O addon Sun Position (citado na pesquisa) NÃO vem instalado no Blender 5.2/5.3
  destas máquinas: `addon_enable(module='sun_position')` não encontra o módulo e
  não há `sun_position` em `addons_core/` — por isso a hora do dia usa um modelo
  simplificado próprio (não astronômico): nascer 6h, pôr 18h, elevação máxima 65°
  ao meio-dia. É aproximação p/ enquadrar a luz, não posição solar real.

O mundo Sky é montado REUTILIZANDO o operador existente
`caffmob_walls.setup_world_lighting` (modo SKY) quando ele está registrado; sem
ele registrado, o mesmo layout de nós é montado aqui (`_montar_mundo_ceu`) —
os dois caminhos convergem p/ o mesmo mundo (OutputWorld + Background + TexSky).
"""

import math

import bpy  # type: ignore
from mathutils import Vector

from .data.i18n import tr

NOME_SOL = "Sol CAFFMob"

# Azimute em graus: 0° = norte (+Y), 90° = leste (+X), 180° = sul (−Y), 270° = oeste (−X).
# Elevação máxima ao meio-dia no modelo simplificado de hora do dia.
_ELEVACAO_MEIO_DIA_GRAUS = 65.0
_HORA_NASCER = 6.0
_HORA_POR = 18.0

# Presets de céu/sol (pesquisa §3.1/§3.3): elevação, azimute, ar, aerossol, ozônio,
# força do sol, ângulo do sol, força do céu (Background Strength).
PRESETS_CEU = {
    'MANHA': {
        'elevacao': 30.0, 'azimute': 120.0, 'ar': 1.0, 'aerosol': 1.0, 'ozonio': 1.0,
        'forca_sol': 4.0, 'angulo_sol': 0.526, 'forca_ceu': 0.3,
        'descricao': "Manhã: luz neutra, sol a leste.",
    },
    'MEIO_DIA': {
        'elevacao': 60.0, 'azimute': 180.0, 'ar': 1.0, 'aerosol': 0.5, 'ozonio': 2.0,
        'forca_sol': 5.0, 'angulo_sol': 0.526, 'forca_ceu': 0.3,
        'descricao': "Meio-dia: sol alto ao sul, sombras curtas.",
    },
    'GOLDEN_HOUR': {
        'elevacao': 12.0, 'azimute': 255.0, 'ar': 1.0, 'aerosol': 3.0, 'ozonio': 2.0,
        'forca_sol': 3.5, 'angulo_sol': 1.0, 'forca_ceu': 0.3,
        'descricao': "Golden hour: sol baixo, luz quente (elevação 5–12°).",
    },
    'POR_DO_SOL': {
        'elevacao': 3.0, 'azimute': 270.0, 'ar': 1.0, 'aerosol': 4.0, 'ozonio': 1.5,
        'forca_sol': 3.0, 'angulo_sol': 1.0, 'forca_ceu': 0.3,
        'descricao': "Pôr do sol: sol no horizonte a oeste.",
    },
    'NUBLADO': {
        'elevacao': 45.0, 'azimute': 180.0, 'ar': 1.0, 'aerosol': 9.0, 'ozonio': 0.5,
        'forca_sol': 1.5, 'angulo_sol': 5.0, 'forca_ceu': 0.5,
        'descricao': "Nublado: céu plano, sombras suaves (aerossol 8–10).",
    },
}

ITENS_PRESET_CEU = [(chave, chave.replace('_', ' ').title(), PRESETS_CEU[chave]['descricao'])
                    for chave in ('MANHA', 'MEIO_DIA', 'GOLDEN_HOUR', 'POR_DO_SOL', 'NUBLADO')]


def hora_para_sol(hora):
    """Hora do dia (6–18) → (elevação, azimute) em radianos. Modelo simplificado.

    Nascer às 6h (leste, 90°), meio-dia às 12h (sul, 180°, elevação máxima 65°),
    pôr às 18h (oeste, 270°). Fora de 6–18h a elevação fica em 0° (noite).
    Não é posição astronômica: não usa data, latitude nem longitude.
    """
    hora = max(_HORA_NASCER, min(_HORA_POR, hora))
    t = (hora - _HORA_NASCER) / (_HORA_POR - _HORA_NASCER)
    elevacao = math.sin(t * math.pi) * math.radians(_ELEVACAO_MEIO_DIA_GRAUS)
    azimute = math.radians(90.0 + t * 180.0)
    return elevacao, azimute


def direcao_sol(elevacao, azimute):
    """Vetor unitário da cena em direção ao sol (elevação/azimute em radianos)."""
    return Vector((math.sin(azimute) * math.cos(elevacao),
                   math.cos(azimute) * math.cos(elevacao),
                   math.sin(elevacao)))


def _no_ceu(mundo):
    """O nó Sky Texture do mundo, ou None quando o mundo não tem esse nó."""
    if mundo is None or not mundo.use_nodes:
        return None
    for no in mundo.node_tree.nodes:
        if no.bl_idname == 'ShaderNodeTexSky':
            return no
    return None


def _montar_mundo_ceu(cena, elevacao, azimute, forca_ceu):
    """Monta o mundo Sky com o MESMO layout do `setup_world_lighting` (modo SKY).

    Só é usado quando o operador não está registrado; o caminho normal chama o
    operador. Depois de montar, atualiza o nó Sky no lugar (sem limpar o mundo).
    """
    mundo = cena.world
    if mundo is None:
        mundo = bpy.data.worlds.new("World")
        cena.world = mundo
    mundo.use_nodes = True
    nos = mundo.node_tree.nodes
    ligacoes = mundo.node_tree.links
    ceu = _no_ceu(mundo)
    if ceu is None:
        nos.clear()
        saida = nos.new(type='ShaderNodeOutputWorld')
        saida.location = (400, 0)
        fundo = nos.new(type='ShaderNodeBackground')
        fundo.location = (200, 0)
        ceu = nos.new(type='ShaderNodeTexSky')
        ceu.location = (-100, 0)
        ligacoes.new(ceu.outputs['Color'], fundo.inputs['Color'])
        ligacoes.new(fundo.outputs['Background'], saida.inputs['Surface'])
    ceu.sky_type = 'MULTIPLE_SCATTERING'
    ceu.sun_elevation = elevacao
    ceu.sun_rotation = azimute
    fundo = next((n for n in nos if n.bl_idname == 'ShaderNodeBackground'), None)
    if fundo is not None:
        fundo.inputs['Strength'].default_value = forca_ceu
    return ceu


def _aplicar_mundo_ceu(cena, elevacao, azimute, forca_ceu, ar, aerosol, ozonio):
    """Mundo Sky via `setup_world_lighting` (quando registrado) ou montagem direta.

    Devolve (usou_operador, nó Sky).
    """
    usou_operador = False
    try:
        operador = getattr(bpy.ops.caffmob_walls, 'setup_world_lighting', None)
    except AttributeError:
        operador = None
    if operador is not None:
        operador('EXEC_DEFAULT', lighting_type='SKY', sky_type='MULTIPLE_SCATTERING',
                 sun_elevation=elevacao, sun_rotation=azimute, sky_strength=forca_ceu)
        usou_operador = True
    ceu = _no_ceu(cena.world)
    if ceu is None:
        ceu = _montar_mundo_ceu(cena, elevacao, azimute, forca_ceu)
    ceu.sky_type = 'MULTIPLE_SCATTERING'
    ceu.sun_elevation = elevacao
    ceu.sun_rotation = azimute
    ceu.air_density = ar
    ceu.aerosol_density = aerosol
    ceu.ozone_density = ozonio
    return usou_operador, ceu


def obter_ou_criar_sol(cena):
    """A luz Sun do addon (reutiliza a existente, senão cria uma nova)."""
    sol = cena.objects.get(NOME_SOL)
    if sol is not None and sol.type == 'LIGHT' and sol.data.type == 'SUN':
        return sol
    dados = bpy.data.lights.new(NOME_SOL, 'SUN')
    sol = bpy.data.objects.new(NOME_SOL, dados)
    cena.collection.objects.link(sol)
    return sol


def aplicar_sol_ceu(cena, elevacao, azimute, forca_sol=4.0, angulo_sol=None,
                    forca_ceu=0.3, ar=1.0, aerosol=1.0, ozonio=1.0):
    """Aplica sol e céu à cena: mundo Sky + luz Sun seguindo a mesma direção.

    Elevação e azimute em radianos. A luz Sun aponta na direção oposta à do sol
    (o eixo −Z local dela é a direção da luz): a rotação vem de `to_track_quat`.
    Devolve o resumo do que foi aplicado.
    """
    if angulo_sol is None:
        angulo_sol = math.radians(0.526)
    usou_operador, _ceu = _aplicar_mundo_ceu(
        cena, elevacao, azimute, forca_ceu, ar, aerosol, ozonio)
    sol = obter_ou_criar_sol(cena)
    sol.data.energy = forca_sol
    sol.data.angle = angulo_sol
    # A luz viaja de −direção: −Z local aponta p/ a cena.
    sol.rotation_euler = (-direcao_sol(elevacao, azimute)).to_track_quat('-Z', 'Y').to_euler()
    return {
        'mundo': 'SKY (Multiple Scattering)',
        'usou_setup_world_lighting': usou_operador,
        'sol': sol.name,
        'elevacao_graus': math.degrees(elevacao),
        'azimute_graus': math.degrees(azimute),
        'forca_sol': forca_sol,
        'angulo_sol_graus': math.degrees(angulo_sol),
        'forca_ceu': forca_ceu,
        'aerosol': aerosol,
        'ozonio': ozonio,
    }


def aplicar_preset_ceu(cena, nome):
    """Aplica um preset de céu/sol; devolve o resumo (mesmo de `aplicar_sol_ceu`)."""
    if nome not in PRESETS_CEU:
        raise ValueError(f"preset de céu desconhecido: {nome!r}")
    preset = PRESETS_CEU[nome]
    return aplicar_sol_ceu(
        cena,
        math.radians(preset['elevacao']), math.radians(preset['azimute']),
        forca_sol=preset['forca_sol'], angulo_sol=math.radians(preset['angulo_sol']),
        forca_ceu=preset['forca_ceu'], ar=preset['ar'],
        aerosol=preset['aerosol'], ozonio=preset['ozonio'])


class CaffmobSolCeuProps(bpy.types.PropertyGroup):
    """Controles do painel Sol e Céu (guardados na cena)."""

    elevacao: bpy.props.FloatProperty(
        name="Elevação do sol", description="Ângulo do sol acima do horizonte",
        default=math.radians(60.0), min=0.0, max=math.radians(90.0),
        subtype='ANGLE')  # type: ignore
    azimute: bpy.props.FloatProperty(
        name="Azimute", description="Direção do sol: 0° norte, 90° leste, 180° sul, 270° oeste",
        default=math.radians(180.0), min=0.0, max=math.radians(360.0),
        subtype='ANGLE')  # type: ignore
    hora: bpy.props.FloatProperty(
        name="Hora do dia", description="Hora do dia (6h nascer, 12h meio-dia, 18h pôr)",
        default=12.0, min=6.0, max=18.0, step=50)  # type: ignore
    forca_sol: bpy.props.FloatProperty(
        name="Força do sol", description="Energia da luz Sun (W/m²; pesquisa: 3–5)",
        default=5.0, min=0.0, max=10.0)  # type: ignore
    angulo_sol: bpy.props.FloatProperty(
        name="Ângulo do sol", description="Suavidade da sombra: 0.526° nítida, 5° nublado",
        default=math.radians(0.526), min=math.radians(0.1), max=math.radians(15.0),
        subtype='ANGLE')  # type: ignore
    forca_ceu: bpy.props.FloatProperty(
        name="Força do céu", description="Brilho do céu como preenchimento (disputado: 0.25–0.3 ou 1.0)",
        default=0.3, min=0.1, max=1.0)  # type: ignore
    aerosol: bpy.props.FloatProperty(
        name="Aerossol (poeira)", description="Névoa do céu: 0.3–0.8 limpo, 3–6 névoa, 8–10 nublado",
        default=0.5, min=0.0, max=10.0)  # type: ignore
    ozonio: bpy.props.FloatProperty(
        name="Ozônio", description="Azul do céu: 4–8 meio-dia saturado, 1–3 golden hour",
        default=2.0, min=0.0, max=10.0)  # type: ignore


class CAFFMOB_OT_aplicar_sol_ceu(bpy.types.Operator):
    """Aplica o sol e o céu dos controles do painel (ou de um preset)."""

    bl_idname = "caffmob.aplicar_sol_ceu"
    bl_label = "Aplicar sol e céu"
    bl_description = "Monta o mundo Sky e a luz Sun com os valores do painel Sol e Céu"
    bl_options = {'REGISTER', 'UNDO'}

    preset: bpy.props.EnumProperty(
        name="Preset de céu",
        description="Preset de céu/sol (vazio = usa os controles do painel)",
        items=[('', "Controles do painel", "Usa os valores atuais do painel")] + ITENS_PRESET_CEU,
        default='',
    )  # type: ignore

    def execute(self, context):
        props = context.scene.caffmob_sol_ceu
        if self.preset:
            resumo = aplicar_preset_ceu(context.scene, self.preset)
            preset = PRESETS_CEU[self.preset]
            props.elevacao = math.radians(preset['elevacao'])
            props.azimute = math.radians(preset['azimute'])
            props.forca_sol = preset['forca_sol']
            props.angulo_sol = math.radians(preset['angulo_sol'])
            props.forca_ceu = preset['forca_ceu']
            props.aerosol = preset['aerosol']
            props.ozonio = preset['ozonio']
            self.report({'INFO'}, tr("Céu aplicado: {} (sol {:.0f}°, azimute {:.0f}°)").format(
                self.preset, resumo['elevacao_graus'], resumo['azimute_graus']))
        else:
            resumo = aplicar_sol_ceu(
                context.scene, props.elevacao, props.azimute,
                forca_sol=props.forca_sol, angulo_sol=props.angulo_sol,
                forca_ceu=props.forca_ceu, aerosol=props.aerosol, ozonio=props.ozonio)
            self.report({'INFO'}, tr("Sol e céu aplicados (sol {:.0f}°, azimute {:.0f}°)").format(
                resumo['elevacao_graus'], resumo['azimute_graus']))
        return {'FINISHED'}


class CAFFMOB_OT_sol_ceu_hora(bpy.types.Operator):
    """Calcula elevação/azimute a partir da hora do dia e aplica sol e céu."""

    bl_idname = "caffmob.sol_ceu_hora"
    bl_label = "Aplicar hora do dia"
    bl_description = "Calcula a posição do sol a partir da hora do dia e aplica sol e céu"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        props = context.scene.caffmob_sol_ceu
        elevacao, azimute = hora_para_sol(props.hora)
        props.elevacao = elevacao
        props.azimute = azimute
        resumo = aplicar_sol_ceu(
            context.scene, elevacao, azimute,
            forca_sol=props.forca_sol, angulo_sol=props.angulo_sol,
            forca_ceu=props.forca_ceu, aerosol=props.aerosol, ozonio=props.ozonio)
        self.report({'INFO'}, tr("{:.0f}h: sol a {:.0f}° de elevação").format(
            props.hora, resumo['elevacao_graus']))
        return {'FINISHED'}


CATEGORIA_JANELA = "Sol e Céu"   # aba da janela própria (Image Editor, item 2, V2)


def _desenhar_painel(layout, context):
    """Conteúdo do Sol e Céu, igual no painel lateral e na janela própria."""
    props = context.scene.caffmob_sol_ceu

    caixa = layout.box()
    caixa.label(text=tr("Presets de céu/sol"), icon='LIGHT_SUN')
    linha = caixa.row(align=True)
    for chave, _nome, _desc in ITENS_PRESET_CEU:
        operador = linha.operator("caffmob.aplicar_sol_ceu", text=chave.replace('_', ' ').title())
        operador.preset = chave

    caixa = layout.box()
    caixa.label(text=tr("Hora do dia"), icon='TIME')
    linha = caixa.row(align=True)
    linha.prop(props, "hora")
    linha.operator("caffmob.sol_ceu_hora", text=tr("Aplicar hora"))

    caixa = layout.box()
    caixa.label(text=tr("Posição do sol"), icon='LIGHT_SUN')
    coluna = caixa.column(align=True)
    coluna.prop(props, "elevacao")
    coluna.prop(props, "azimute")

    caixa = layout.box()
    caixa.label(text=tr("Sol e céu"), icon='WORLD')
    coluna = caixa.column(align=True)
    coluna.prop(props, "forca_sol")
    coluna.prop(props, "angulo_sol")
    coluna.prop(props, "forca_ceu")
    coluna.prop(props, "aerosol")
    coluna.prop(props, "ozonio")

    _desenhar_gerenciamento_cores(layout, context)

    layout.operator("caffmob.aplicar_sol_ceu", text=tr("Aplicar sol e céu"),
                    icon='CHECKMARK')
    layout.operator("caffmob_walls.setup_world_lighting",
                    text=tr("Configurar mundo (HDRI/Céu)…"), icon='WORLD')


def _desenhar_gerenciamento_cores(layout, context):
    """Gerenciamento de cores (item A, 17:15 -03): o MESMO painel do Blender (Render > Gerenciamento
    de cores, `bl_ui/properties_render.py`), ligado direto às configurações reais da cena — nada aqui
    é valor fixo do print, que só mostrava os valores atuais da cena do Leonardo.

    - Mostrar: `scene.display_settings.display_device` (sRGB no print);
    - Visualizar/Aparência/Exposição/Gama: `scene.view_settings` (AgX, Nenhum, 2.000, 0.200 no print);
    - Sequenciador: `scene.sequencer_colorspace_settings.name`;
    - Curvas: `view_settings.use_curve_mapping` + `curve_mapping` (o editor de curvas do Blender);
    - Balanço dos tons brancos: `view_settings.use_white_balance`, `white_balance_temperature`,
      `white_balance_tint` e o conta-gotas do `white_balance_whitepoint`.
    """
    cena = context.scene
    view = cena.view_settings

    caixa = layout.box()
    caixa.use_property_split = True
    caixa.use_property_decorate = False
    caixa.label(text=tr("Gerenciamento de cores"), icon='COLOR')
    coluna = caixa.column()
    coluna.prop(cena.display_settings, "display_device")
    coluna.separator()
    coluna.prop(view, "view_transform")
    coluna.prop(view, "look")
    coluna.prop(view, "exposure")
    coluna.prop(view, "gamma")
    coluna.prop(cena.sequencer_colorspace_settings, "name")

    # Curvas (como o painel do Blender: o toggle no cabeçalho, o editor abaixo).
    linha = caixa.row()
    linha.prop(view, "use_curve_mapping", text="")
    linha.label(text=tr("Curvas"))
    curvas = caixa.column()
    curvas.active = view.use_curve_mapping
    curvas.template_curve_mapping(view, "curve_mapping", type='COLOR', levels=True)

    # Balanço dos tons brancos (toggle + conta-gotas do ponto branco no cabeçalho).
    linha = caixa.row()
    linha.prop(view, "use_white_balance", text="")
    linha.label(text=tr("Balanço dos tons brancos"))
    conta_gotas = linha.operator("ui.eyedropper_color", text="", icon='EYEDROPPER')
    conta_gotas.prop_data_path = "scene.view_settings.white_balance_whitepoint"
    balanco = caixa.column()
    balanco.active = view.use_white_balance
    balanco.prop(view, "white_balance_temperature")
    balanco.prop(view, "white_balance_tint")


class CAFFMOB_PT_sol_ceu(bpy.types.Panel):
    """Painel Sol e Céu na barra lateral da View3D."""

    bl_label = "Sol e Céu"
    bl_idname = "CAFFMOB_PT_sol_ceu"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "CAFFMob Draw"

    def draw(self, context):
        _desenhar_painel(self.layout, context)


class CAFFMOB_PT_sol_ceu_window(bpy.types.Panel):
    """Janela própria do Sol e Céu (item 2, V2): o mesmo conteúdo do painel lateral, numa janela nova
    (Image Editor, aba "Sol e Céu"), como as demais janelas do addon. Abre pelo ícone de sol do cabeçalho
    (`caffmob.mostrar_painel_sol_ceu`)."""

    bl_label = "Sol e Céu"
    bl_idname = "CAFFMOB_PT_sol_ceu_window"
    bl_space_type = 'IMAGE_EDITOR'
    bl_region_type = 'UI'
    bl_category = CATEGORIA_JANELA

    def draw(self, context):
        _desenhar_painel(self.layout, context)


classes = (CaffmobSolCeuProps, CAFFMOB_OT_aplicar_sol_ceu, CAFFMOB_OT_sol_ceu_hora,
           CAFFMOB_PT_sol_ceu, CAFFMOB_PT_sol_ceu_window)


def register():
    bpy.utils.register_class(CaffmobSolCeuProps)
    bpy.types.Scene.caffmob_sol_ceu = bpy.props.PointerProperty(type=CaffmobSolCeuProps)
    for cls in (CAFFMOB_OT_aplicar_sol_ceu, CAFFMOB_OT_sol_ceu_hora, CAFFMOB_PT_sol_ceu,
                CAFFMOB_PT_sol_ceu_window):
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed((CAFFMOB_OT_aplicar_sol_ceu, CAFFMOB_OT_sol_ceu_hora,
                         CAFFMOB_PT_sol_ceu, CAFFMOB_PT_sol_ceu_window)):
        if cls.is_registered:
            bpy.utils.unregister_class(cls)
    del bpy.types.Scene.caffmob_sol_ceu
    bpy.utils.unregister_class(CaffmobSolCeuProps)
