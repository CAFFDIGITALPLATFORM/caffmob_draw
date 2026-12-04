"""Galeria nativa do construtor v2 (spec, blocos 1 a 9).

A aba GALERIA desenhava as bibliotecas herdadas (frameless, face frame, closets): o módulo saía no motor antigo e
precisava da ponte de `galeria.py` para virar v2. Aqui a **mesma prateleira de modelos** do catálogo da biblioteca
(`data/library_models.json`, o arquivo que o painel BIBLIOTECA CAFFMob já desenha) monta o armário **direto no motor
novo**: medidas do Padrão de Dimensões, caixa completa, fundo, frente, base do módulo, prateleiras e bloco de gavetas
entram no spec e o armário já nasce gerado.

O catálogo não guarda altura e profundidade (elas vêm do Padrão de Dimensões da linha e do tipo), então:

* altura e `z` de pé saem de `standard_defaults(context, linha, tipo)` — o mesmo caminho do painel da biblioteca;
* profundidade usa o valor de mercado por tipo (`PROFUNDIDADES`), porque o Padrão não a define por modelo;
* os dois ficam editáveis no construtor depois de inserir.

Nada aqui lê ou escreve nas bibliotecas herdadas: a galeria v2 funciona com elas desligadas.
"""

import bpy  # type: ignore

from . import build
from . import gavetas as gavetas_mod
from . import ops
from . import spec as spec_mod
from . import vaos as vaos_mod

LINHAS = ('COZ', 'DOR', 'BAN', 'SAL', 'ESC')
LINHA_PADRAO = 'COZ'

# Grupos da galeria, na ordem de leitura do catálogo: (tipo do catálogo, rótulo, ícone)
GRUPOS = (('BASE', "Balcões", 'CUBE'), ('WALL', "Aéreos", 'TRIA_UP'), ('TALL', "Torres", 'MOD_BUILD'))

# Reserva quando o Padrão de Dimensões não responde (mesma da biblioteca) e a profundidade de mercado por tipo.
ALTURAS = {'BASE': 720.0, 'WALL': 700.0, 'TALL': 2200.0}
ALTURAS_Z = {'BASE': 0.0, 'WALL': 1500.0, 'TALL': 0.0}
PROFUNDIDADES = {'BASE': 560.0, 'WALL': 350.0, 'TALL': 560.0}
LARGURA_PADRAO = 800.0
# Base do módulo por tipo (spec 1.1): balcão e torre em rodapé, aéreo suspenso no sarrafo.
BASES = {'BASE': 'RODAPE', 'WALL': 'SUSPENSO', 'TALL': 'RODAPE'}
VARIANTE_PRATELEIRA = 'prat_s_recuo'

# Layout de frente das gavetas por modelo do catálogo (spec 3.1), enquanto o catálogo não traz o campo
# `drawer_layout`: o gaveteiro "2 gavetões + 1 gaveta" é o mesmo conjunto do layout 1 gaveta + 2 gavetões.
LAYOUTS_POR_MODELO = {'gaveteiro_pan': 'GAVETA_2_GAVETOES'}
LAYOUT_GAVETAS = {4: 'GAVETAS_4', 5: 'GAVETAS_5'}
LAYOUT_PADRAO_GAVETAS = 'IGUAIS'


def _layouts_do_catalogo():
    """{id: layout} do campo opcional `drawer_layout` do catálogo — respeitado quando a biblioteca passar a trazê-lo."""
    import json
    try:
        from ..library_panel import models_core
        dados = json.loads(models_core.CATALOG.read_text(encoding='utf-8'))
    except (ImportError, OSError, ValueError, AttributeError):
        return {}
    itens = list(dados.get('models') or []) + list(dados.get('presets') or [])
    return {str(item.get('id')): str(item['drawer_layout']).upper() for item in itens
            if isinstance(item, dict) and item.get('drawer_layout')}


def layout_das_gavetas(modelo, quantidade):
    """Layout de frente do bloco: o do catálogo, o da tabela por modelo ou o de 4/5 gavetas iguais."""
    if quantidade <= 0:
        return LAYOUT_PADRAO_GAVETAS
    do_catalogo = _layouts_do_catalogo().get(str(getattr(modelo, 'id', '')))
    tabela = LAYOUTS_POR_MODELO.get(str(getattr(modelo, 'id', '')))
    return do_catalogo or tabela or LAYOUT_GAVETAS.get(quantidade, LAYOUT_PADRAO_GAVETAS)


def _padrao(context, linha, tipo):
    """(largura, altura, z, profundidade) em mm do Padrão de Dimensões para a linha e o tipo, com reserva por tipo."""
    try:
        from ..operators.cabinet_builder import standard_defaults
        encontrado, _definicao = standard_defaults(context, linha, tipo)
        profundidade = float(getattr(encontrado, 'depth', 0.0) or 0.0) * 1000.0
        return (float(encontrado.width) * 1000.0, float(encontrado.height) * 1000.0,
                float(encontrado.z) * 1000.0, profundidade)
    except (ImportError, AttributeError, KeyError, TypeError, ValueError):
        return LARGURA_PADRAO, ALTURAS.get(tipo, 720.0), ALTURAS_Z.get(tipo, 0.0), 0.0


def modelos(linha=LINHA_PADRAO):
    """Modelos de armário do catálogo da biblioteca que servem na linha (`environments` vazio = todos)."""
    try:
        from ..library_panel import models_core
        lista, _avisos = models_core.load_all_cabinets()
    except (ImportError, OSError, ValueError):
        return []
    if not linha:
        return list(lista)
    return [modelo for modelo in lista
            if not getattr(modelo, 'environments', ()) or linha in modelo.environments]


def modelo_por_id(modelo_id, linha=LINHA_PADRAO):
    """Modelo do catálogo pelo identificador (`balcao_2p`), ou `None`."""
    for modelo in modelos(linha):
        if modelo.id == modelo_id:
            return modelo
    return None


def preset(context, modelo, linha=LINHA_PADRAO):
    """O armário v2 que o modelo do catálogo vira: medidas em mm, frentes, base e o que vem montado."""
    tipo = modelo.cabinet_type
    padrao_largura, padrao_altura, padrao_z, padrao_profundidade = _padrao(context, linha, tipo)
    largura = float(modelo.width_mm) if getattr(modelo, 'width_mm', 0) else padrao_largura
    # Profundidade do Padrão de Dimensões (por linha e tipo); a reserva só entra quando ele não responde.
    profundidade = padrao_profundidade if padrao_profundidade > 0.0 else PROFUNDIDADES.get(tipo, 560.0)
    gavetas = int(getattr(modelo, 'drawers', 0) or 0)
    abertura = (getattr(modelo, 'door_swing', '') or 'NONE').upper()
    folhas = {'LEFT': 1, 'RIGHT': 1, 'DOUBLE': 2, 'FLIP': 1}.get(abertura, 0)
    if gavetas:
        folhas = 0                       # gaveteiro tem frente de gaveta, não porta
    return {
        'id': modelo.id,
        'label': str(getattr(modelo, 'label', '') or modelo.id),
        'tipo': tipo,
        'largura': largura,
        'altura': padrao_altura,
        'profundidade': profundidade,
        'z': padrao_z,
        'folhas': folhas,
        'dobradica': 'DIREITA' if abertura == 'RIGHT' else 'ESQUERDA',
        'prateleiras': int(getattr(modelo, 'shelves', 0) or 0),
        'gavetas': gavetas,
        'layout': layout_das_gavetas(modelo, gavetas),
        'base': BASES.get(tipo, 'RODAPE'),
    }


def linha_da_cena(context):
    """Linha de ambiente escolhida na galeria (`Scene.btm_galeria_linha`), com reserva na linha padrão."""
    cena = getattr(context, 'scene', None)
    return str(getattr(cena, 'btm_galeria_linha', LINHA_PADRAO) or LINHA_PADRAO)


def catalogo(context, linha=None):
    """{tipo: [presets]} dos modelos do catálogo, na ordem dos grupos (só os tipos que têm modelo).

    Sem `linha`, usa a linha escolhida na cena; a linha filtra os modelos e define altura e pé de cada um.
    """
    linha = linha or linha_da_cena(context)
    grupos = {chave: [] for chave, _rotulo, _icone in GRUPOS}
    for modelo in modelos(linha):
        dados = preset(context, modelo, linha)
        grupos.setdefault(dados['tipo'], []).append(dados)
    return {tipo: itens for tipo, itens in grupos.items() if itens}



# Montagem do armário -----------------------------------------------------------------------------------------------
def _prateleiras(raiz, quantidade):
    """Espalha `quantidade` prateleiras no vão inteiro, em faixas iguais (o vão raiz aceita posição absoluta)."""
    if quantidade <= 0:
        return
    armario = raiz.btm_armario
    spec = ops.spec_do_armario(raiz)
    livre = spec_mod.altura_interna(spec)
    divisoes = ops.divisoes_do_armario(armario)
    for indice in range(quantidade):
        posicao = livre * (indice + 1) / (quantidade + 1)
        try:
            divisoes, _nova = vaos_mod.inserir_horizontal(divisoes, spec, vaos_mod.RAIZ, VARIANTE_PRATELEIRA,
                                                          posicao)
        except ValueError:                                      # prateleira que não cabe: fica com as de baixo
            break
    ops.gravar_divisoes(armario, divisoes)


def _bloco_gavetas(raiz, quantidade, layout=LAYOUT_PADRAO_GAVETAS):
    """Cria o bloco de gavetas ocupando a altura interna do armário (o gaveteiro do catálogo)."""
    if quantidade <= 0:
        return
    armario = raiz.btm_armario
    spec = ops.spec_do_armario(raiz)
    try:
        lista = gavetas_mod.bloco(spec_mod.altura_interna(spec), quantidade, vao=vaos_mod.RAIZ,
                                  layout=layout)
    except ValueError:
        return
    ops.gravar_gavetas(armario, lista)


def montar(raiz, dados):
    """Escreve no armário o que o preset define: medidas, caixa, fundo, frente, base, prateleiras e gavetas."""
    armario = raiz.btm_armario
    armario.largura = dados['largura']
    armario.altura = dados['altura']
    armario.profundidade = dados['profundidade']
    # Caixa completa e fundo no canal: o armário já nasce montado, como o módulo da biblioteca.
    armario.lateral_esq_ativa = True
    armario.lateral_dir_ativa = True
    armario.base_inf_ativa = True
    armario.base_sup_ativa = True
    armario.fundo_ativo = True
    armario.base_tipo = dados['base']
    armario.porta_ativa = dados['folhas'] > 0
    armario.porta_folhas = max(1, dados['folhas'])
    armario.porta_dobradica = dados['dobradica']
    armario.layout_frentes = dados['layout']
    _prateleiras(raiz, dados['prateleiras'])
    _bloco_gavetas(raiz, dados['gavetas'], dados['layout'])


def inserir(context, modelo_id, linha=LINHA_PADRAO, largura=None, altura=None, profundidade=None, z=None):
    """Insere o modelo do catálogo como armário v2 no cursor 3D; devolve `(raiz, gerou, avisos)`.

    As medidas do card da biblioteca (`largura`, `altura`, `profundidade`, em mm) entram no lugar das do padrão.
    Sem modelo correspondente devolve `(None, False, ())` sem mexer na cena.
    """
    modelo = modelo_por_id(modelo_id, linha) or modelo_por_id(modelo_id, '')
    if modelo is None:
        return None, False, tuple()
    dados = preset(context, modelo, linha)
    for campo, valor in (('largura', largura), ('altura', altura), ('profundidade', profundidade), ('z', z)):
        if valor is not None and float(valor) > 0.0:
            dados[campo] = float(valor)
    raiz = build.criar_raiz(context.scene, nome=dados['label'])
    montar(raiz, dados)
    cursor = context.scene.cursor.location
    raiz.location = (cursor.x, cursor.y, cursor.z + dados['z'] / 1000.0)
    ops.semear_contrato(context.scene)
    gerou, avisos = ops.gerar_armario(raiz, context)
    if getattr(context, 'view_layer', None) is not None:
        for obj in list(context.view_layer.objects.selected):
            if obj is not None and obj is not raiz:
                obj.select_set(False)
        raiz.select_set(True)
        context.view_layer.objects.active = raiz
    return raiz, gerou, tuple(avisos)


# Operador ----------------------------------------------------------------------------------------------------------
class BTM_OT_ArmarioV2GaleriaInserir(bpy.types.Operator):
    """Insere um modelo do catálogo direto como armário v2, já gerado"""

    bl_idname = "caffmob.armario_v2_galeria_inserir"
    bl_label = "Inserir modelo na cena"
    bl_options = {'REGISTER', 'UNDO'}

    modelo: bpy.props.StringProperty(name="Modelo", default="")  # type: ignore
    linha: bpy.props.EnumProperty(name="Linha", items=[(codigo, codigo, "") for codigo in LINHAS],
                                  default=LINHA_PADRAO)  # type: ignore

    @classmethod
    def poll(cls, context):
        return getattr(context, 'scene', None) is not None

    def execute(self, context):
        if not self.modelo:
            self.report({'WARNING'}, "Escolha um modelo da galeria")
            return {'CANCELLED'}
        raiz, gerou, avisos = inserir(context, self.modelo, self.linha)
        if raiz is None:
            self.report({'WARNING'}, f"Modelo da galeria não encontrado: {self.modelo}")
            return {'CANCELLED'}
        for aviso in avisos:
            self.report({'WARNING'}, aviso)
        if not gerou:
            self.report({'WARNING'}, "Armário criado, mas o Gerar recusou: confira o contrato de chapas")
            return {'FINISHED'}
        self.report({'INFO'}, f"{raiz.btm_armario.largura:.0f} × {raiz.btm_armario.altura:.0f} × "
                              f"{raiz.btm_armario.profundidade:.0f} mm")
        return {'FINISHED'}


class BTM_OT_ArmarioV2ModuloRapido(bpy.types.Operator):
    """Cria um armário v2 com as medidas digitadas, já gerado (o Módulo Rápido no construtor novo)"""

    bl_idname = "caffmob.armario_v2_modulo_rapido"
    bl_label = "Módulo Rápido (v2)"
    bl_options = {'REGISTER', 'UNDO'}

    nome: bpy.props.StringProperty(name="Nome", default="")  # type: ignore
    tipo: bpy.props.EnumProperty(name="Tipo", items=[('BASE', "Balcão", ""), ('WALL', "Aéreo", ""),
                                                     ('TALL', "Torre", "")], default='BASE')  # type: ignore
    largura: bpy.props.FloatProperty(name="Largura (mm)", default=800.0, min=100.0, max=6000.0)  # type: ignore
    altura: bpy.props.FloatProperty(name="Altura (mm)", default=720.0, min=100.0, max=3000.0)  # type: ignore
    profundidade: bpy.props.FloatProperty(name="Profundidade (mm)", default=550.0, min=100.0,
                                          max=1200.0)  # type: ignore
    portas: bpy.props.IntProperty(name="Portas", default=0, min=0, max=4)  # type: ignore
    prateleiras: bpy.props.IntProperty(name="Prateleiras", default=1, min=0, max=10)  # type: ignore
    gavetas: bpy.props.IntProperty(name="Gavetas", default=0, min=0, max=6)  # type: ignore

    def invoke(self, context, event):
        return context.window_manager.invoke_props_dialog(self, width=320)

    def execute(self, context):
        dados = {'label': self.nome or f"Módulo {self.tipo.title()} {self.largura:.0f}",
                 'tipo': self.tipo, 'largura': self.largura, 'altura': self.altura,
                 'profundidade': self.profundidade, 'z': ALTURAS_Z.get(self.tipo, 0.0),
                 'folhas': self.portas, 'dobradica': 'ESQUERDA', 'prateleiras': self.prateleiras,
                 'gavetas': self.gavetas,
                 'layout': LAYOUT_GAVETAS.get(self.gavetas, LAYOUT_PADRAO_GAVETAS),
                 'base': BASES.get(self.tipo, 'RODAPE')}
        raiz = build.criar_raiz(context.scene, nome=dados['label'])
        montar(raiz, dados)
        cursor = context.scene.cursor.location
        raiz.location = (cursor.x, cursor.y, cursor.z + dados['z'] / 1000.0)
        ops.semear_contrato(context.scene)
        gerou, avisos = ops.gerar_armario(raiz, context)
        for aviso in avisos:
            self.report({'WARNING'}, aviso)
        if getattr(context, 'view_layer', None) is not None:
            for obj in list(context.view_layer.objects.selected):
                if obj is not None and obj is not raiz:
                    obj.select_set(False)
            raiz.select_set(True)
            context.view_layer.objects.active = raiz
        if not gerou:
            self.report({'WARNING'}, "Módulo criado, mas o Gerar recusou: confira o contrato de chapas")
        return {'FINISHED'}


_CLASSES = (BTM_OT_ArmarioV2GaleriaInserir, BTM_OT_ArmarioV2ModuloRapido)


def register():
    for cls in _CLASSES:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(_CLASSES):
        if cls.is_registered:
            bpy.utils.unregister_class(cls)
