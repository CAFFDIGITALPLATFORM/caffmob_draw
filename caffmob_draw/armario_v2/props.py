"""PropertyGroups do construtor de armário v2 (feature 017, T003; data-delta §2 a §4).

Três grupos persistidos no `.blend`, cada um no seu dono:

- `Object.btm_armario` (`BTM_PG_ArmarioV2`): o spec completo do armário, as quatro flags de presença das chapas da
  caixa (D-18: presença por peça, sem enum de montagem rápida), o estado de abertura, a aba ativa e o snapshot.
- `Object.btm_armario_parte` (`BTM_PG_ArmarioParte`): uma instância por chapa gerada, fonte do corte (RN-24) e do
  alvo de animação (RN-10).
- `Scene.btm_armario_contrato` (`BTM_PG_ContratoChapas`): chapa máxima, as oito espessuras por papel, a montagem e as
  orientações padrão (RN-02).

Medidas em milímetros, como no motor de referência: o spec não converte unidade, quem converte é a geração (T020).
Os rótulos são desenhados pelo painel, que lê o texto do catálogo `data/translations/armario_v2.json`; aqui ficam só o
dado e os itens dos enums, lidos por atributo (`obj.btm_armario.largura`), nunca por `obj["..."]`.
"""

import bpy  # type: ignore

from . import live as live_mod
from ..data.i18n import tr
from .exibicao import EXIBICAO_ITEMS
from .exibicao import VISTA_ITEMS
from .frentes import ESTILOS as FRENTE_ESTILOS

# Estilos de porta/frente (032, Pacote E — Imagem 9): Reta e Lisa são diferentes; os perfilados ficam
# registrados no spec e a folha nasce plana até o relevo geométrico existir (P3).
FRENTE_ESTILO_ITEMS = [(estilo[0], estilo[1], estilo[2]) for estilo in FRENTE_ESTILOS]

# Itens do enum de corrediça (spec §4.1); os dados de cada modelo ficam em corredica.MODELOS, lidos pelo build.
# Layouts de frente e montagem (spec 3.1 e 3.2).
# Base do modulo (spec 1.1).
BASE_ITEMS = [('NENHUMA', "Sem base", ""), ('RODAPE', "Rodape em MDF", ""),
              ('PES', "Pes niveladores", ""), ('RODIZIO', "Rodizios", ""),
              ('SUSPENSO', "Suspenso (sarrafo na parede)", "")]
# Sistemas de puxador (spec 5).
PUXADOR_ITEMS = [('NENHUM', "Sem puxador", ""), ('CAVA', "Cava usinada no MDF", ""),
                 ('PERFIL', "Perfil de alumínio", ""), ('GOLA', "Perfil gola na caixaria", ""),
                 ('TIP_ON', "Tip-On (toque)", ""), ('ALCA', "Alça / ponto", "")]
# Orientação do puxador e cantos da galeria (032, Pacote E).
PUXADOR_ORIENTACAO_ITEMS = [('HORIZONTAL', "Horizontal", ""), ('VERTICAL', "Vertical", ""),
                            ('VERTICAL_2L', "Vertical nos 2 lados", "")]
CORNER_KIND_ITEMS = [('NONE', "Reto", ""), ('L', "Em L", ""), ('OBLIQUE', "Oblíquo", ""),
                     ('CR', "Canto reto", ""), ('CONCAVO', "Côncavo", ""),
                     ('CURVO', "Curvo", "Canto com frente em quarto de círculo (127)")]
CORNER_SIDE_ITEMS = [('ESQ', "Esquerda", ""), ('DIR', "Direita", "")]
LAYOUT_FRENTES_ITEMS = [('IGUAIS', "Gavetas iguais", ""), ('GAVETAO_2', "2 gavetões", ""),
                        ('GAVETA_2_GAVETOES', "1 gaveta + 2 gavetões", ""),
                        ('2_GAVETAS_1_GAVETAO', "2 gavetas + 1 gavetão", ""),
                        ('GAVETAS_4', "4 gavetas iguais", ""),
                        ('GAVETAS_5', "5 gavetas iguais", "")]
FRENTE_MONTAGEM_ITEMS = [('SOBREPOSTA', "Sobreposta (externa)", ""),
                         ('EMBUTIDA', "Embutida (interna)", "")]
CORREDICA_ITEMS = [("TELESCOPICA", "Telescópica 45 mm", ""),
                   ("TELESCOPICA_H45", "Telescópica FGVTN H45", ""),
                   ("TELESCOPICA_PESADA", "Telescópica pesada H50-H53", ""),
                   ("OCULTA", "Oculta (sob a gaveta)", ""),
                   ("OCULTA_TANDEM", "Oculta Blum TANDEM / MOVENTO", ""),
                   ("OCULTA_QUADRO", "Oculta Hettich Quadro V6", ""),
                   ("OCULTA_TOQUE", "Oculta push-to-open", ""),
                   ("SLIM", "Lateral metálica slim", ""),
                   ("LEGRABOX", "Blum Legrabox", ""),
                   ("MERIVOBOX", "Blum Merivobox", ""),
                   ("ROLDANA", "Roldana epóxi (econômica)", "")]
# Dobradiça do catálogo v2 (031): tipo, ângulo, tecnologia, caneco e fixação (o lado fica em `porta_dobradica`).
DOBRADICA_TIPO_ITEMS = [('RETA', "Reta (cobertura total)", ""),
                        ('CURVA', "Curva (cobertura parcial)", ""),
                        ('SUPERCURVA', "Supercurva (embutida)", "")]
DOBRADICA_ANGULO_ITEMS = [('110', "110° (padrão)", ""), ('105', "105° (padrão)", ""),
                          ('155', "155° (abertura zero)", ""), ('165', "165° (abertura zero)", ""),
                          ('95', "95° (canto falso)", ""), ('135', "135° (canto em L)", ""),
                          ('30', "30° (chanfrado)", ""), ('45', "45° (chanfrado)", ""),
                          ('-30', "-30° (chanfrado)", ""), ('-45', "-45° (chanfrado)", "")]
DOBRADICA_TECNOLOGIA_ITEMS = [('SOFT_CLOSE', "Soft-close", ""),
                              ('TIP_ON', "Tip-On (sem mola)", "")]
DOBRADICA_CANECO_ITEMS = [('35', "Caneco Ø35 mm", ""), ('26', "Caneco Ø26 mm (perfil de alumínio)", "")]
DOBRADICA_FIXACAO_ITEMS = [('CLICK', "Click (engate rápido)", ""),
                           ('SLIDE_ON', "Slide-on (deslizante)", "")]

# Itens dos enums --------------------------------------------------------------------------------------------------

# Chapas padrão do fornecedor (6, 15, 18, 25 mm). Desde a decisão 11 (FloatProperty) o enum é só o
# armazenamento legado: arquivos antigos gravam a espessura aqui, e a migração (exibicao.VERSAO_ATUAL 2) copia
# para o campo `_mm`. O painel e o motor leem o `_mm`; o enum continua sendo gravado junto (nearest) para o
# arquivo seguir legível pela versão antiga do addon.
THICKNESS_ITEMS = [
    ('6', "6 mm", ""),
    ('15', "15 mm", ""),
    ('18', "18 mm", ""),
    ('25', "25 mm", ""),
]
MOUNT_ITEMS = [
    ('LATERAL_PASSANTE', "Lateral passante", "Laterais do piso ao topo"),
    ('BASE_PASSANTE', "Base passante", "Bases cobrem as laterais"),
]
ORIENTATION_ITEMS = [
    ('EM_PE', "Em pé", "Chapa em pé"),
    ('DEITADA', "Deitada", "Chapa deitada"),
]
TAB_ITEMS = [
    ('ESTRUTURA', "Estrutura", ""),
    ('DIVISOES', "Divisões", ""),
    ('GAVETAS', "Gavetas", ""),
    ('INTERNOS', "Internos", ""),
    ('PORTAS', "Portas", ""),
    ('DESLIZANTES', "Deslizantes", ""),
    ('FUNDOS', "Fundos", ""),
]
SUBTAB_DIVISION_ITEMS = [
    ('VERTICAL', "Vertical", ""),
    ('HORIZONTAL', "Horizontal", ""),
    ('MULTIPLA', "Múltipla", ""),
]
SUBTAB_DRAWER_ITEMS = [
    ('INTERNAS', "Internas", ""),
    ('SAPATEIRAS', "Sapateiras", ""),
    ('PRAT_CORREDICA', "Prat. c/ Corrediça", ""),
    ('EXTERNAS', "Externas", ""),
]
DIVISION_AXIS_ITEMS = [
    ('VERTICAL', "Vertical", ""),
    ('HORIZONTAL', "Horizontal", ""),
]
DIVISION_TYPE_ITEMS = [
    ('FIXA', "Fixa", ""),
    ('MOVEL', "Móvel", ""),
    ('ESPACADOR', "Distanciador", ""),
]
DOOR_HINGE_ITEMS = [
    ('ESQUERDA', "Esquerda", ""),
    ('DIREITA', "Direita", ""),
    ('ALTERNADA', "Alternada", ""),
]
# Sentido de abertura da porta de giro (044, direção do armário): para fora (ambiente) ou para dentro (armário).
PORTA_SENTIDO_ITEMS = [
    ('FORA', "Para fora (ambiente)", ""),
    ('DENTRO', "Para dentro (armário)", ""),
]
# Tipo da porta desligada pelo botão "Portas" do editor (091): OFF guarda o tipo para o ON trazer
# de volta a mesma porta (giro ou deslizante); 'NENHUMA' = sem porta desligada por esse botão.
PORTA_OFF_TIPO_ITEMS = [
    ('NENHUMA', "Nenhuma", "Sem porta desligada pelo botão Portas"),
    ('GIRO', "Giro", "A porta desligada era de giro"),
    ('DESLIZANTE', "Deslizante", "A porta desligada era deslizante"),
]
# Lado do misto lado a lado (Leonardo, 2026-12-04): a coluna de gavetas fica à direita (padrão) ou à
# esquerda; as portas ficam na outra coluna. A escolha sobrevive ao Gerar (o spec manda, a estrutura segue).
MISTO_LADO_ITEMS = [
    ('DIREITA', "Gavetas à direita", "Portas na coluna da esquerda, gavetas na da direita"),
    ('ESQUERDA', "Gavetas à esquerda", "Portas na coluna da direita, gavetas na da esquerda"),
]
# Dobradiça da porta do misto lado a lado (Leonardo, 2026-12-04): o padrão segue a dobradiça do
# armário; externa é a borda externa, divisória é a borda junto à divisória fixa.
MISTO_DOBRADICA_ITEMS = [
    ('PADRAO', "Padrão (dobradiça do armário)", "Segue a dobradiça do armário, como hoje"),
    ('EXTERNA', "Borda externa", "Dobradiça na borda externa do armário"),
    ('DIVISORIA', "Junto à divisória", "Dobradiça na borda junto à divisória fixa do misto"),
]
SLIDING_MATERIAL_ITEMS = [
    ('MDF', "MDF", ""),
    ('VIDRO', "Vidro", ""),
    ('ALUMINIO', "Alumínio", ""),
]
SLIDING_BASE_ITEMS = [
    ('DENTRO', "Dentro", ""),
    ('FRENTE', "Frente", ""),
]
BACK_FIX_ITEMS = [
    ('CANAL', "Em canal", ""),
    ('SOBREPOSTO', "Sobreposto", ""),
]
FINISH_ITEMS = [
    ('BRANCO', "Branco", ""),
    ('MADEIRADO', "Madeirado", ""),
    ('CINZA', "Cinza", ""),
    ('PRETO', "Preto", ""),
]
DIVISION_VARIANT_ITEMS = [
    ('movel_s_recuo', "Móvel sem recuo", ""),
    ('movel_c_recuo', "Móvel com recuo", "Recua 15 mm na traseira"),
    ('montante', "Montante", ""),
    ('distanciador', "Distanciador", "Duplo de 30 mm"),
]
SHELF_VARIANT_ITEMS = [
    ('prat_s_recuo', "Prateleira sem recuo", ""),
    ('prat_c_recuo', "Prateleira com recuo", "Recua 15 mm na traseira"),
    ('prat_fixa', "Prateleira fixa", "Recua 20 mm na frente"),
    ('prat_corredica', "Prateleira c/ corrediça", ""),
]
INTERIOR_TYPE_ITEMS = [
    ('CABIDEIRO', "Cabideiro", ""),
    ('CALCEIRO', "Calceiro", ""),
    ('SAPATEIRA', "Sapateira", ""),
    ('MALEIRO', "Maleiro", ""),
]
DRAWER_MODEL_ITEMS = [
    ('s_cf_reta', "s/ CF Reta", "Gaveta sem contra-frente, puxador reto"),
    ('s_cf_normal', "s/ CF Normal", "Gaveta sem contra-frente, normal"),
    ('s_cf_vidro', "s/ CF Vidro", "Gaveta sem contra-frente, frente vidro"),
    ('s_cf_gola', "s/ CF Gola", "Gaveta sem contra-frente, perfil gola"),
    ('s_cf_cava', "s/ CF Cava", "Gaveta sem contra-frente, puxador cava"),
    ('c_cf_reta', "c/ CF Reta", "Gaveta com contra-frente, puxador reto"),
    ('c_cf_normal', "c/ CF Normal", "Gaveta com contra-frente, normal"),
    ('c_cf_vidro', "c/ CF Vidro", "Gaveta com contra-frente, frente vidro"),
    ('c_cf_gola', "c/ CF Gola", "Gaveta com contra-frente, perfil gola"),
    ('c_cf_cava', "c/ CF Cava", "Gaveta com contra-frente, puxador cava"),
]
# Posição da fita LED do nicho (032) e temperatura de cor (mesmas grafias de `nicho.py`).
LED_POSICAO_ITEMS = [('PRAT_FRENTE', "Prateleiras — Frente", "Rasgo inferior, a 30 mm da borda frontal"),
                     ('PRAT_FUNDO', "Prateleiras — Fundo", "Rasgo inferior, encostado no fundo"),
                     ('LATERAIS', "Laterais Verticais", "Rasgo vertical nas faces internas, 25 mm da frente"),
                     ('TOPO_BASE', "Topo e Base", "Rasgo na face inferior do topo e superior da base")]
LED_TEMPERATURA_ITEMS = [('2700', "2700K Quente", ""), ('3000', "3000K Aconchegante", ""),
                         ('4000', "4000K Neutra", ""), ('6000', "6000K Fria", "")]
GRAIN_ITEMS = [
    ('NONE', "Sem veio", ""),
    ('HORIZONTAL', "Horizontal", ""),
    ('VERTICAL', "Vertical", ""),
]


def _angle_changed(self, context):
    """(018, T020) Mudar o ângulo gira o veio da chapa; o corte fica com o múltiplo de 90 mais próximo (RN-10)."""
    from ..texture_library import grain
    grain.on_grain_changed(self, context)
AXIS_ITEMS = [
    ('Y', "Y", ""),
    ('X', "X", ""),
    ('GIRO', "Giro", ""),
]
# Papel de ferragem da corrediça (D-19) e da dobradiça (026): a peça tem `papel` vazio e este campo preenchido,
# fora do plano de chapa.
FERRAGEM_ITEMS = [
    ('NENHUMA', "Nenhuma", ""),
    ('TRILHO_EXT', "Trilho externo", ""),
    ('TRILHO_INT', "Trilho interno", ""),
    ('GAIOLA', "Gaiola", ""),
    ('DOBRADICA', "Dobradiça", ""),
    ('DOBRADICA_PLACA', "Placa da dobradiça", ""),
    ('DOBRADICA_COPO', "Copo da dobradiça", ""),
    ('DOBRADICA_BRACO', "Braço da dobradiça", ""),
    ('DOBRADICA_ELO_2', "Elo 2 da dobradiça", ""),
    ('DOBRADICA_ELO_3', "Elo 3 da dobradiça", ""),
    ('CORREDICA_QUADRO', "Corrediça Quadro V6", ""),
]

def _espessura_mm_changed(self, context):
    """Sincroniza o enum legado de espessura com o float `_mm` (decisão 11).

    O painel escreve o float direto (sem passar por `_gravar_spec`/`gravar_divisoes`/`semear_contrato`), então
    sem este callback o enum ficaria velho — e a migração o copiaria de volta por cima do float na próxima
    abertura, desfazendo a edição do usuário. O callback não dispara na leitura do arquivo (o Blender não
    chama `update` ao carregar), e escrever o enum não recursiona (o enum não tem callback).
    """
    from . import spec as spec_mod

    if hasattr(self, 'espessura_mm') and hasattr(self, 'espessura'):
        self.espessura = spec_mod.espessura_item(self.espessura_mm)
    for campo in spec_mod.THICKNESS_FIELDS:
        mm = campo + '_mm'
        if hasattr(self, mm):
            setattr(self, campo, spec_mod.espessura_item(getattr(self, mm)))


def _raiz_das_props(self):
    """Objeto dono do PropertyGroup (a raiz do armário), ou None fora da cena."""
    try:
        obj = self.id_data
    except (AttributeError, ReferenceError):
        return None
    return obj if obj is not None and hasattr(obj, 'location') else None


def _localizacao_mm(self):
    """(X, Y, Z) da raiz em milímetros (0, 0, 0 sem raiz)."""
    raiz = _raiz_das_props(self)
    if raiz is None:
        return (0.0, 0.0, 0.0)
    return (float(raiz.location.x) * 1000.0, float(raiz.location.y) * 1000.0,
            float(raiz.location.z) * 1000.0)


def _definir_localizacao_mm(self, x_mm=None, y_mm=None, z_mm=None):
    """Escreve a localização da raiz (mm); o que for None fica como está."""
    raiz = _raiz_das_props(self)
    if raiz is None:
        return
    if x_mm is not None:
        raiz.location.x = float(x_mm) / 1000.0
    if y_mm is not None:
        raiz.location.y = float(y_mm) / 1000.0
    if z_mm is not None:
        raiz.location.z = float(z_mm) / 1000.0


def _teto_mm():
    """Altura do pé-direito (mm): a da cena, ou 2600 mm sem ela (mockup)."""
    try:
        import bpy  # type: ignore

        from ..measure import scene_cotas as scene_cotas_mod

        return float(scene_cotas_mod.ceiling_height(bpy.context.scene)) * 1000.0
    except Exception:
        from . import posicao as posicao_mod

        return posicao_mod.TETO_PADRAO_MM


def _get_pos_x(self):
    return _localizacao_mm(self)[0]


def _set_pos_x(self, valor):
    _definir_localizacao_mm(self, x_mm=max(-6000.0, min(6000.0, float(valor))))


def _get_pos_z(self):
    return _localizacao_mm(self)[1]


def _set_pos_z(self, valor):
    _definir_localizacao_mm(self, y_mm=max(-6000.0, min(6000.0, float(valor))))


def _get_cota_inferior(self):
    return _localizacao_mm(self)[2]


def _set_cota_inferior(self, valor):
    _definir_localizacao_mm(self, z_mm=max(0.0, min(6000.0, float(valor))))


def _get_cota_superior(self):
    from . import posicao as posicao_mod

    _x, _y, inferior = _localizacao_mm(self)
    return posicao_mod.cota_superior_mm(_teto_mm(), inferior, float(self.altura))


def _set_cota_superior(self, valor):
    from . import posicao as posicao_mod

    inferior = posicao_mod.cota_inferior_de_superior_mm(_teto_mm(), float(valor), float(self.altura))
    _definir_localizacao_mm(self, z_mm=inferior)


def _get_afastamento(self):
    # No canto, o afastamento da parede direita é a posição ao longo da parede esquerda: os dois
    # são o Y da raiz (ver `posicao.py`). Sem raiz, zero.
    return _localizacao_mm(self)[1]


def _set_afastamento(self, valor):
    _definir_localizacao_mm(self, y_mm=max(0.0, min(6000.0, float(valor))))


def _abertura_portas_changed(self, _context):
    """Aplica o ângulo do slider às portas do L (pose ao vivo, sem passo de desfazer).

    Só vale no L: nas outras frentes o slider não aparece. A pose é absoluta a partir do repouso
    (`anim.aplicar`), então arrastar o slider não acumula giro; o Gerar reaplica o valor gravado
    (`ops.gerar_armario`) para as portas não fecharem na regeneração.
    """
    if str(getattr(self, 'corner_kind', 'NONE') or 'NONE').upper() != 'L':
        return
    raiz = _raiz_das_props(self)
    if raiz is None:
        return
    from . import anim as anim_mod

    graus = float(getattr(self, 'abertura_portas_graus', 0.0) or 0.0)
    for filho in list(getattr(raiz, 'children', ()) or ()):
        parte = getattr(filho, 'btm_armario_parte', None)
        if parte is not None and parte.papel == 'PORTA' and float(parte.curso_mm) > 0.0:
            anim_mod.aplicar(filho, graus / float(parte.curso_mm))


def _dimensao_alterada(self, _context):
    """`update=` das medidas do spec: clamp de A/B + regeneração ao vivo (ver `live.py`).

    Sem este callback, editar o campo escrevia o spec e as cotas mas a malha ficava velha até o
    próximo Gerar (bug da incoerência, B5). O callback só agenda: a regeneração sai no timer.
    """
    live_mod.dimensao_alterada(self)


# Coleções do armário ---------------------------------------------------------------------------------------------


class BTM_PG_ArmarioDivisao(bpy.types.PropertyGroup):
    uid: bpy.props.StringProperty()  # type: ignore
    eixo: bpy.props.EnumProperty(items=DIVISION_AXIS_ITEMS, default='VERTICAL')  # type: ignore
    vao: bpy.props.StringProperty()  # type: ignore
    posicao: bpy.props.FloatProperty(subtype='DISTANCE', unit='LENGTH', default=0.0)  # type: ignore
    tipo: bpy.props.EnumProperty(items=DIVISION_TYPE_ITEMS, default='FIXA')  # type: ignore
    espessura: bpy.props.EnumProperty(items=THICKNESS_ITEMS, default='15')  # type: ignore
    # Espessura em mm (decisão 11): o campo canônico é este float; o enum acima é só o legado do arquivo.
    espessura_mm: bpy.props.FloatProperty(update=_espessura_mm_changed, name="Espessura (mm)", default=15.0, min=6.0,  # type: ignore
                                          max=25.0)


class BTM_PG_ArmarioGaveta(bpy.types.PropertyGroup):
    uid: bpy.props.StringProperty()  # type: ignore
    vao: bpy.props.StringProperty()  # type: ignore
    indice: bpy.props.IntProperty(min=0, default=0)  # type: ignore
    altura: bpy.props.FloatProperty(subtype='DISTANCE', unit='LENGTH', default=0.0)  # type: ignore
    modelo: bpy.props.EnumProperty(items=DRAWER_MODEL_ITEMS, default='s_cf_reta')  # type: ignore
    separador_colunas: bpy.props.IntProperty(min=1, max=6, default=1)  # type: ignore
    separador_linhas: bpy.props.IntProperty(min=1, max=5, default=1)  # type: ignore
    afastador_frente: bpy.props.BoolProperty(default=True)  # type: ignore
    afastador_tras: bpy.props.BoolProperty(default=True)  # type: ignore
    afastador_esq: bpy.props.BoolProperty(default=True)  # type: ignore
    afastador_dir: bpy.props.BoolProperty(default=True)  # type: ignore
    corredica_3d: bpy.props.BoolProperty(default=True)  # type: ignore
    interna: bpy.props.BoolProperty(name="Gaveta interna (oculta)", default=False)  # type: ignore


class BTM_PG_ArmarioInterno(bpy.types.PropertyGroup):
    uid: bpy.props.StringProperty()  # type: ignore
    vao: bpy.props.StringProperty()  # type: ignore
    tipo: bpy.props.EnumProperty(items=INTERIOR_TYPE_ITEMS, default='CABIDEIRO')  # type: ignore
    altura: bpy.props.FloatProperty(subtype='DISTANCE', unit='LENGTH', default=0.0)  # type: ignore


class BTM_PG_ArmarioAjuste(bpy.types.PropertyGroup):
    """Ajuste manual de uma peça gerada (mover/espelhar/apagar em lote), reaplicado no Gerar (023, T020).

    A chave é `uid` + `papel` + `nome`: se uma inserção mudar a ordem das peças, o ajuste deixa de casar e não é
    aplicado na peça errada — fica guardado para quando a mesma peça voltar.
    """
    uid: bpy.props.StringProperty()  # type: ignore
    nome: bpy.props.StringProperty()  # type: ignore
    papel: bpy.props.StringProperty()  # type: ignore
    dx: bpy.props.FloatProperty(subtype='DISTANCE', unit='LENGTH', default=0.0)  # type: ignore
    dy: bpy.props.FloatProperty(subtype='DISTANCE', unit='LENGTH', default=0.0)  # type: ignore
    dz: bpy.props.FloatProperty(subtype='DISTANCE', unit='LENGTH', default=0.0)  # type: ignore
    espelho_x: bpy.props.BoolProperty(default=False)  # type: ignore
    removida: bpy.props.BoolProperty(default=False)  # type: ignore
    duplicada: bpy.props.BoolProperty(default=False)  # type: ignore


# Spec do armário -------------------------------------------------------------------------------------------------


class BTM_PG_ArmarioV2(bpy.types.PropertyGroup):
    # Medidas em milímetros: sem subtype/unit, senão o Blender lê o número como metros e mostra 1000 mm como
    # 1.000.000 mm no campo (achado da sonda da janela 023).
    # O `update=` regenera ao vivo (bug da incoerência, B5): editar o campo muda a geometria junto
    # com as cotas, sem Gerar manual — ver `live.dimensao_alterada`.
    largura: bpy.props.FloatProperty(default=1000.0, min=100.0, max=6000.0,  # type: ignore
                                     update=_dimensao_alterada)
    altura: bpy.props.FloatProperty(default=2400.0, min=100.0, max=3000.0,  # type: ignore
                                    update=_dimensao_alterada)
    # Profundidade total P no L (mockup: até 2000 mm); no reto a faixa validada continua 100–1200.
    profundidade: bpy.props.FloatProperty(default=510.0, min=100.0, max=2000.0,  # type: ignore
                                          update=_dimensao_alterada)
    tipo_montagem: bpy.props.EnumProperty(items=MOUNT_ITEMS, default='LATERAL_PASSANTE')  # type: ignore
    orientacao_frente: bpy.props.EnumProperty(items=ORIENTATION_ITEMS, default='EM_PE')  # type: ignore
    orientacao_tras: bpy.props.EnumProperty(items=ORIENTATION_ITEMS, default='EM_PE')  # type: ignore
    # Altura da travessa (contra-frente e peça de trás) em mm: 90 padrão, 70 em balcões (antes era fixa em 90).
    travessa_altura: bpy.props.FloatProperty(default=90.0, min=30.0, max=300.0)  # type: ignore

    # Corrediça das gavetas (spec §4.1): o modelo muda a folga lateral e a profundidade da caixa da gaveta; o
    # comprimento 0 escolhe automaticamente o maior nominal que cabe na profundidade.
    corredica: bpy.props.EnumProperty(name="Corrediça", items=CORREDICA_ITEMS,  # type: ignore
                                      default='TELESCOPICA')
    corredica_comprimento: bpy.props.FloatProperty(name="Comprimento da corrediça (mm)", default=0.0,  # type: ignore
                                                   min=0.0, max=600.0)

    # Frentes (spec 3.1 e 3.2): layout do bloco, montagem e folgas configuraveis.
    layout_frentes: bpy.props.EnumProperty(name="Layout das frentes", items=LAYOUT_FRENTES_ITEMS,  # type: ignore
                                           default="IGUAIS")
    frente_montagem: bpy.props.EnumProperty(name="Montagem da frente", items=FRENTE_MONTAGEM_ITEMS,  # type: ignore
                                            default="SOBREPOSTA")
    # Estilo da folha (032, Pacote E — Imagem 9): Reta e Lisa são diferentes; os perfilados nascem
    # com o relevo na malha da folha e a operação CNC no dado de usinagem (`relevo.py`, decisão 13).
    frente_estilo: bpy.props.EnumProperty(name="Estilo da frente", items=FRENTE_ESTILO_ITEMS,  # type: ignore
                                          default="RETA")
    frente_miolo_material: bpy.props.EnumProperty(name="Material do miolo bicolor", items=FINISH_ITEMS,
                                                  default="BRANCO")  # type: ignore
    frente_country_desenho: bpy.props.EnumProperty(name="Desenho das réguas do Country",
                                                   items=[('Z', "Em Z", ""), ('X', "Em X", ""),
                                                          ('DIAGONAL', "Diagonal", "")],
                                                   default="Z")  # type: ignore
    folga_superior: bpy.props.FloatProperty(name="Folga superior (mm)", default=2.0, min=0.0, max=20.0)  # type: ignore
    folga_inferior: bpy.props.FloatProperty(name="Folga inferior (mm)", default=2.0, min=0.0, max=20.0)  # type: ignore
    folga_frentes: bpy.props.FloatProperty(name="Folga entre frentes (mm)", default=3.0, min=0.0, max=40.0)  # type: ignore
    recuo_lateral_frente: bpy.props.FloatProperty(name="Recuo lateral da frente (mm)", default=1.5,  # type: ignore
                                                  min=0.0, max=20.0)

    # Puxadores (spec 5): sistema, modelo livre, altura do perfil e furacao da alca.
    puxador: bpy.props.EnumProperty(name="Puxador", items=PUXADOR_ITEMS, default="NENHUM")  # type: ignore
    puxador_modelo: bpy.props.StringProperty(name="Modelo do puxador", default="")  # type: ignore
    puxador_altura_perfil: bpy.props.FloatProperty(name="Altura do perfil (mm)", default=20.0,  # type: ignore
                                                    min=0.0, max=60.0)
    puxador_furacao: bpy.props.FloatProperty(name="Furação da alça (mm)", default=160.0,  # type: ignore
                                              min=0.0, max=640.0)
    # Orientação do puxador e borda de alumínio (032, Pacote E): a gola e a cava nascem horizontais;
    # a borda é perfil de alumínio nos 4 LADOS da porta, filete visível 2–8 mm, canto meia-esquadria 45°.
    puxador_orientacao: bpy.props.EnumProperty(name="Orientação do puxador", items=PUXADOR_ORIENTACAO_ITEMS,
                                               default="HORIZONTAL")  # type: ignore
    borda_aluminio: bpy.props.BoolProperty(name="Borda de alumínio na frente", default=False)  # type: ignore
    borda_aluminio_filete_mm: bpy.props.FloatProperty(name="Filete visível da borda (mm)", default=4.0,  # type: ignore
                                                      min=2.0, max=8.0)

    # Cantos da galeria (032, Pacote E): tipo, lado, segunda perna/vão cego e testa de ajuste.
    corner_kind: bpy.props.EnumProperty(name="Canto", items=CORNER_KIND_ITEMS, default="NONE")  # type: ignore
    corner_side: bpy.props.EnumProperty(name="Lado do canto", items=CORNER_SIDE_ITEMS,
                                        default="ESQ")  # type: ignore
    right_width_mm: bpy.props.FloatProperty(name="Segunda perna / vão cego (mm)", default=0.0,  # type: ignore
                                            min=0.0, max=6000.0)
    # Medidas A/B do L (editor de armário em L pelo mockup, 2026-12-08): ARMAZENADAS — a profundidade
    # do braço da frente (A) e a largura do braço lateral (B), independentes. Zero é "sem medida"
    # (spec antigo ainda não migrado, ou L novo sem inicializar — ver `cantos.migrar_l_antigo`).
    # O `update=` é o mesmo das medidas: editar A/B regenera ao vivo (B5) com clamp não-bloqueante.
    medida_a_mm: bpy.props.FloatProperty(name="Medida A (mm)", default=0.0,  # type: ignore
                                         min=0.0, max=5900.0, update=_dimensao_alterada)
    medida_b_mm: bpy.props.FloatProperty(name="Medida B (mm)", default=0.0,  # type: ignore
                                         min=0.0, max=5900.0, update=_dimensao_alterada)
    # Deslocamento do origin (Leonardo, 2026-12-09 12:12 -03): o origin da raiz sai do centro da
    # caixa e vai para onde o usuário escolheu (quina interna, canto da parede, cursor 3D ou um
    # ponto clicado). Guardado aqui, em mm, no referencial local da raiz: `build.gerar` desloca
    # cada peça de -offset, então a geometria fica parada no mundo e o origin sobrevive à
    # regeneração. Sem `update=`: mudar o origin não regenera nada — o operador move a raiz e as
    # peças direto — e fora do `Spec`, então não entra na assinatura do ao vivo.
    origem_dx_mm: bpy.props.FloatProperty(name="Origin X (mm)", default=0.0,  # type: ignore
                                          min=-6000.0, max=6000.0)
    origem_dy_mm: bpy.props.FloatProperty(name="Origin Y (mm)", default=0.0,  # type: ignore
                                          min=-6000.0, max=6000.0)
    origem_dz_mm: bpy.props.FloatProperty(name="Origin Z (mm)", default=0.0,  # type: ignore
                                          min=-6000.0, max=6000.0)
    # Posição absoluta e cotas do L (mockup, seções Afastamento/Cotas e Posição Absoluta): leem e
    # escrevem a `location` da raiz (mm), sem entrar no spec — posição não é medida do armário.
    # X é ao longo da parede direita, Z é ao longo da parede esquerda (o Y da raiz) e Y é a altura
    # do piso; o afastamento é o Y da raiz (no canto, afastamento e Z coincidem — ver `posicao.py`).
    pos_x_mm: bpy.props.FloatProperty(name="X (mm)", get=_get_pos_x, set=_set_pos_x,  # type: ignore
                                      min=-6000.0, max=6000.0)
    pos_z_mm: bpy.props.FloatProperty(name="Z (mm)", get=_get_pos_z, set=_set_pos_z,  # type: ignore
                                      min=-6000.0, max=6000.0)
    cota_inferior_mm: bpy.props.FloatProperty(name="Cota inferior (mm)", get=_get_cota_inferior,  # type: ignore
                                              set=_set_cota_inferior, min=0.0, max=6000.0)
    cota_superior_mm: bpy.props.FloatProperty(name="Cota superior (mm)", get=_get_cota_superior,  # type: ignore
                                              set=_set_cota_superior, min=-6000.0, max=6000.0)
    afastamento_mm: bpy.props.FloatProperty(name="Afastamento da parede (mm)", get=_get_afastamento,  # type: ignore
                                            set=_set_afastamento, min=-6000.0, max=6000.0)
    # Abertura das portas do L em graus (slider 0–90° do mockup): a pose ao vivo das duas portas.
    abertura_portas_graus: bpy.props.FloatProperty(name="Abrir portas (°)", default=0.0,  # type: ignore
                                                   min=0.0, max=90.0, update=_abertura_portas_changed)
    testa_ajuste_mm: bpy.props.FloatProperty(name="Testa de ajuste (mm)", default=0.0,  # type: ignore
                                             min=0.0, max=60.0)
    raio_concavo_mm: bpy.props.FloatProperty(name="Raio do côncavo (mm)", default=250.0,  # type: ignore
                                             min=50.0, max=600.0)
    # Raio da frente curva (127): 0 = o menor entre largura e profundidade (o quarto de círculo
    # usa o raio como largura e profundidade ao mesmo tempo — ver `spec.validar`).
    raio_curvo_mm: bpy.props.FloatProperty(name="Raio do curvo (mm)", default=0.0,  # type: ignore
                                           min=0.0, max=1200.0)
    # Frentes especiais da galeria (032, Pacote E).
    bifold: bpy.props.BoolProperty(name="Porta bifold (articulada)", default=False)  # type: ignore
    basculante: bpy.props.BoolProperty(name="Porta basculante", default=False)  # type: ignore
    pistao: bpy.props.BoolProperty(name="Pistão da basculante", default=False)  # type: ignore
    dupla_face: bpy.props.BoolProperty(name="Dupla-face (portas atrás)", default=False)  # type: ignore
    nicho_vazado: bpy.props.BoolProperty(name="Nicho vazado (passante)", default=False)  # type: ignore

    # Base do modulo (spec 1.1).
    base_tipo: bpy.props.EnumProperty(name="Base", items=BASE_ITEMS, default="NENHUMA")  # type: ignore
    base_altura: bpy.props.FloatProperty(name="Altura da base (mm)", default=0.0, min=0.0, max=300.0)  # type: ignore
    rodape_recuo: bpy.props.FloatProperty(name="Recuo do rodapé (mm)", default=0.0, min=0.0, max=200.0)  # type: ignore
    # Espessura do rodapé (032, Pacote E): 15 mm no módulo, 18 mm na peça avulsa do catálogo.
    rodape_espessura: bpy.props.FloatProperty(name="Espessura do rodapé (mm)", default=15.0,  # type: ignore
                                              min=6.0, max=25.0)
    pes_quantidade: bpy.props.IntProperty(name="Pés", default=4, min=4, max=6)  # type: ignore
    rodizio_trava: bpy.props.BoolProperty(name="Rodízio com trava", default=False)  # type: ignore

    # Tamponamento por face (spec 1.2).
    tamponamento_lat_esq: bpy.props.BoolProperty(name="Tamponar lateral esquerda", default=False)  # type: ignore
    tamponamento_lat_dir: bpy.props.BoolProperty(name="Tamponar lateral direita", default=False)  # type: ignore
    tamponamento_topo: bpy.props.BoolProperty(name="Tamponar tampo", default=False)  # type: ignore
    tamponamento_base: bpy.props.BoolProperty(name="Tamponar base", default=False)  # type: ignore
    tamponamento_espessura: bpy.props.FloatProperty(name="Espessura do tamponamento (mm)", default=18.0,  # type: ignore
                                                     min=6.0, max=36.0)
    tamponamento_avanco: bpy.props.FloatProperty(name="Avanço do tamponamento (mm)", default=0.0,  # type: ignore
                                                  min=0.0, max=40.0)

    # Acessorios internos opcionais (spec 7).
    acessorio_tapete: bpy.props.BoolProperty(name="Tapete antiderrapante", default=False)  # type: ignore
    acessorio_divisor: bpy.props.BoolProperty(name="Divisor de talheres", default=False)  # type: ignore
    acessorio_led: bpy.props.BoolProperty(name="Iluminação LED", default=False)  # type: ignore
    acessorio_lixeira: bpy.props.BoolProperty(name="Lixeira embutida", default=False)  # type: ignore
    # Nicho com LED (032): o nicho é um módulo sem portas; o LED tem painel próprio (`panel.desenhar_led`).
    nicho: bpy.props.BoolProperty(name="Nicho (módulo sem portas)", default=False)  # type: ignore
    led_ativo: bpy.props.BoolProperty(name="Ativar Fita LED", default=False)  # type: ignore
    led_posicao: bpy.props.EnumProperty(name="Posição", items=LED_POSICAO_ITEMS,  # type: ignore
                                        default='PRAT_FRENTE')
    led_temperatura: bpy.props.EnumProperty(name="Temperatura de Cor", items=LED_TEMPERATURA_ITEMS,  # type: ignore
                                            default='3000')
    led_intensidade: bpy.props.FloatProperty(name="Intensidade (%)", default=80.0, min=0.0,  # type: ignore
                                             max=100.0)
    # Modulo misto lado a lado (Leonardo, 2026-12-04): portas e gavetas em colunas.
    misto_lado_a_lado: bpy.props.BoolProperty(name="Misto lado a lado (portas e gavetas em colunas)",
                                             default=False)  # type: ignore
    # Lado do misto: a coluna de gavetas fica à direita (padrão) ou à esquerda.
    misto_lado: bpy.props.EnumProperty(name="Lado das gavetas (misto)", items=MISTO_LADO_ITEMS,
                                       default='DIREITA')  # type: ignore
    # Dobradiça da porta do misto: o padrão preserva o comportamento atual.
    misto_dobradica: bpy.props.EnumProperty(name="Dobradiça da porta (misto)", items=MISTO_DOBRADICA_ITEMS,
                                            default='PADRAO')  # type: ignore
    # Modulo misto empilhado (spec 3.1): portas abaixo do bloco de gavetas (basculante).
    porta_abaixo_das_gavetas: bpy.props.BoolProperty(name="Portas abaixo das gavetas", default=False)  # type: ignore

    # Presença das travessas (RF-05, D-22): desligadas como as chapas da caixa (RN-01).
    contra_frente_ativa: bpy.props.BoolProperty(default=False)  # type: ignore
    peca_tras_ativa: bpy.props.BoolProperty(default=False)  # type: ignore

    # Espessuras por papel (decisão 11, Leonardo 2026-12-05): o campo canônico é o float em mm (6–25) —
    # a marcenaria usa 15,5 mm e outras decimais. O enum ao lado é só o legado do arquivo (o Blender descarta o
    # valor gravado quando o tipo da propriedade muda, então o enum continua existindo para o arquivo antigo
    # carregar; a migração copia para o `_mm`). O mínimo/máximo preserva o envelope do enum (6, 15, 18, 25);
    # os defaults são os mesmos de antes (fundo 6, demais 15).
    espessura_lateral: bpy.props.EnumProperty(items=THICKNESS_ITEMS, default='15')  # type: ignore
    espessura_lateral_mm: bpy.props.FloatProperty(update=_espessura_mm_changed, name="Espessura da lateral (mm)", default=15.0,  # type: ignore
                                                  min=6.0, max=25.0)
    espessura_base_inferior: bpy.props.EnumProperty(items=THICKNESS_ITEMS, default='15')  # type: ignore
    espessura_base_inferior_mm: bpy.props.FloatProperty(update=_espessura_mm_changed, name="Espessura da base inferior (mm)",  # type: ignore
                                                        default=15.0, min=6.0, max=25.0)
    espessura_base_superior: bpy.props.EnumProperty(items=THICKNESS_ITEMS, default='15')  # type: ignore
    espessura_base_superior_mm: bpy.props.FloatProperty(update=_espessura_mm_changed, name="Espessura da base superior (mm)",  # type: ignore
                                                        default=15.0, min=6.0, max=25.0)
    espessura_divisoria: bpy.props.EnumProperty(items=THICKNESS_ITEMS, default='15')  # type: ignore
    espessura_divisoria_mm: bpy.props.FloatProperty(update=_espessura_mm_changed, name="Espessura da divisória (mm)",  # type: ignore
                                                    default=15.0, min=6.0, max=25.0)
    espessura_prateleira: bpy.props.EnumProperty(items=THICKNESS_ITEMS, default='15')  # type: ignore
    espessura_prateleira_mm: bpy.props.FloatProperty(update=_espessura_mm_changed, name="Espessura da prateleira (mm)",  # type: ignore
                                                     default=15.0, min=6.0, max=25.0)
    espessura_fundo: bpy.props.EnumProperty(items=THICKNESS_ITEMS, default='6')  # type: ignore
    espessura_fundo_mm: bpy.props.FloatProperty(update=_espessura_mm_changed, name="Espessura do fundo (mm)", default=6.0,  # type: ignore
                                                min=6.0, max=25.0)
    espessura_gaveta: bpy.props.EnumProperty(items=THICKNESS_ITEMS, default='15')  # type: ignore
    espessura_gaveta_mm: bpy.props.FloatProperty(update=_espessura_mm_changed, name="Espessura da gaveta (mm)", default=15.0,  # type: ignore
                                                 min=6.0, max=25.0)
    espessura_porta: bpy.props.EnumProperty(items=THICKNESS_ITEMS, default='15')  # type: ignore
    espessura_porta_mm: bpy.props.FloatProperty(update=_espessura_mm_changed, name="Espessura da porta (mm)", default=15.0,  # type: ignore
                                                min=6.0, max=25.0)
    espessura_folha: bpy.props.EnumProperty(items=THICKNESS_ITEMS, default='15')  # type: ignore
    espessura_folha_mm: bpy.props.FloatProperty(update=_espessura_mm_changed, name="Espessura da folha (mm)", default=15.0,  # type: ignore
                                                min=6.0, max=25.0)
    bloquear_chapa: bpy.props.BoolProperty(default=True)  # type: ignore

    # Presença das chapas da caixa (RN-01, D-18). Montar Caixa liga as quatro; o usuário alterna peça por peça.
    lateral_esq_ativa: bpy.props.BoolProperty(default=False)  # type: ignore
    lateral_dir_ativa: bpy.props.BoolProperty(default=False)  # type: ignore
    base_inf_ativa: bpy.props.BoolProperty(default=False)  # type: ignore
    base_sup_ativa: bpy.props.BoolProperty(default=False)  # type: ignore

    divisoes: bpy.props.CollectionProperty(type=BTM_PG_ArmarioDivisao)  # type: ignore
    gavetas: bpy.props.CollectionProperty(type=BTM_PG_ArmarioGaveta)  # type: ignore
    internos: bpy.props.CollectionProperty(type=BTM_PG_ArmarioInterno)  # type: ignore
    ajustes: bpy.props.CollectionProperty(type=BTM_PG_ArmarioAjuste)  # type: ignore

    porta_ativa: bpy.props.BoolProperty(default=False)  # type: ignore
    porta_folhas: bpy.props.IntProperty(min=1, max=4, default=1)  # type: ignore
    # Marca d'água da porta na última geração (bug da folha apagada que não voltava): `gerar_armario`
    # compara a porta atual com esta marca e só a ação explícita (ligar `porta_ativa` ou mudar
    # `porta_folhas`) restaura as folhas apagadas. Não entra no Spec nem no instantâneo de spec.
    porta_ativa_gerada: bpy.props.BoolProperty(default=False)  # type: ignore
    porta_folhas_gerado: bpy.props.IntProperty(min=1, max=4, default=1)  # type: ignore
    # Tipo da porta desligada pelo botão "Portas" do editor (091): OFF guarda o tipo para o ON trazer
    # de volta a mesma porta. Não entra no Spec (como a marca d'água acima): é estado do botão, e o
    # arquivo antigo carrega 'NENHUMA' (sem porta desligada por esse botão).
    porta_off_tipo: bpy.props.EnumProperty(items=PORTA_OFF_TIPO_ITEMS, default='NENHUMA')  # type: ignore
    porta_dobradica: bpy.props.EnumProperty(items=DOOR_HINGE_ITEMS, default='ESQUERDA')  # type: ignore
    # Sentido de abertura da porta de giro (044, direção do armário): com `porta_dobradica` dá os quatro lados.
    porta_sentido: bpy.props.EnumProperty(items=PORTA_SENTIDO_ITEMS, default='FORA')  # type: ignore
    # Dobradiça do catálogo v2 (031): o lado fica em `porta_dobradica`; aqui vão tipo, ângulo, tecnologia e fixação.
    dobradica_tipo: bpy.props.EnumProperty(items=DOBRADICA_TIPO_ITEMS, default='RETA')  # type: ignore
    dobradica_angulo: bpy.props.EnumProperty(items=DOBRADICA_ANGULO_ITEMS, default='110')  # type: ignore
    dobradica_tecnologia: bpy.props.EnumProperty(items=DOBRADICA_TECNOLOGIA_ITEMS,  # type: ignore
                                                 default='SOFT_CLOSE')
    dobradica_caneco: bpy.props.EnumProperty(items=DOBRADICA_CANECO_ITEMS, default='35')  # type: ignore
    dobradica_fixacao: bpy.props.EnumProperty(items=DOBRADICA_FIXACAO_ITEMS, default='CLICK')  # type: ignore

    deslizante_ativa: bpy.props.BoolProperty(default=False)  # type: ignore
    deslizante_folhas: bpy.props.IntProperty(min=2, max=4, default=2)  # type: ignore
    deslizante_sobreposicao: bpy.props.FloatProperty(default=30.0, min=10.0, max=60.0)  # type: ignore
    deslizante_material: bpy.props.EnumProperty(items=SLIDING_MATERIAL_ITEMS, default='MDF')  # type: ignore
    deslizante_base: bpy.props.EnumProperty(items=SLIDING_BASE_ITEMS, default='DENTRO')  # type: ignore
    trilho_profundidade: bpy.props.FloatProperty(default=70.0, min=30.0, max=120.0)  # type: ignore

    fundo_ativo: bpy.props.BoolProperty(default=False)  # type: ignore
    fundo_fixacao: bpy.props.EnumProperty(items=BACK_FIX_ITEMS, default='CANAL')  # type: ignore
    fundo_recuo: bpy.props.FloatProperty(default=10.0, min=0.0, max=40.0)  # type: ignore

    acabamento: bpy.props.EnumProperty(items=FINISH_ITEMS, default='BRANCO')  # type: ignore

    aba: bpy.props.EnumProperty(items=TAB_ITEMS, default='ESTRUTURA')  # type: ignore
    subaba_divisoes: bpy.props.EnumProperty(items=SUBTAB_DIVISION_ITEMS, default='VERTICAL')  # type: ignore
    subaba_gavetas: bpy.props.EnumProperty(items=SUBTAB_DRAWER_ITEMS, default='INTERNAS')  # type: ignore

    # Campos da inserção (D-21): o painel desenha e os operadores leem daqui, como fazem com `subaba_*`.
    variante_divisoria: bpy.props.EnumProperty(items=DIVISION_VARIANT_ITEMS, default='movel_s_recuo')  # type: ignore
    variante_prateleira: bpy.props.EnumProperty(items=SHELF_VARIANT_ITEMS,
                                                default='prat_s_recuo')  # type: ignore
    interno_tipo: bpy.props.EnumProperty(items=INTERIOR_TYPE_ITEMS, default='CABIDEIRO')  # type: ignore
    matriz_linhas: bpy.props.IntProperty(min=1, max=5, default=2)  # type: ignore
    matriz_colunas: bpy.props.IntProperty(min=1, max=5, default=1)  # type: ignore
    matriz_prioridade: bpy.props.EnumProperty(items=DIVISION_AXIS_ITEMS, default='VERTICAL')  # type: ignore
    bloco_quantidade: bpy.props.IntProperty(min=1, max=10, default=4)  # type: ignore
    # 0 = ocupar o vão inteiro (padrão). Um valor fixo menor deixava uma faixa sem frente no topo do bloco.
    bloco_altura: bpy.props.FloatProperty(default=0.0, min=0.0, max=3000.0)  # type: ignore
    bloco_modelo: bpy.props.EnumProperty(items=DRAWER_MODEL_ITEMS, default='s_cf_reta')  # type: ignore
    # Altura da gaveta avulsa (D-21): o campo que "Adicionar gaveta" lê; 200 mm é a gaveta padrão da marcenaria.
    # O mínimo (70 mm) deixa a caixa com 64 mm — abaixo disso a frente (mínimo 60 mm) passaria da caixa.
    gaveta_altura: bpy.props.FloatProperty(name="Altura da gaveta (mm)", default=200.0, min=70.0,
                                           max=3000.0)  # type: ignore

    aberto: bpy.props.BoolProperty(default=False)  # type: ignore
    gerado: bpy.props.BoolProperty(default=False)  # type: ignore
    origem: bpy.props.StringProperty()  # type: ignore
    snapshot: bpy.props.StringProperty()  # type: ignore

    # Feature 024 (RN-01, RN-04, D-08): marca da migração de exibição e a variante gravada no armário. O default é
    # fixo porque `bpy.props` não herda default de preferência; quem aplica `exibicao_armario` é a geração/migração.
    exibicao_versao: bpy.props.IntProperty(default=0)  # type: ignore
    exibicao: bpy.props.EnumProperty(items=EXIBICAO_ITEMS, default='TEXTURA_SO')  # type: ignore
    # Vista de conferencia (spec 8.2): montado ou raio-X.
    vista: bpy.props.EnumProperty(items=VISTA_ITEMS, default='MONTADA')  # type: ignore


# Editor live do armário em L (Fase 2, 2026-12-09) -----------------------------------------------------------------
def _armario_do_l(self):
    """`BTM_PG_ArmarioV2` da mesma raiz, ou None (o grupo existe em todo objeto; o spec, só no armário)."""
    try:
        raiz = self.id_data
    except (AttributeError, ReferenceError):
        return None
    if raiz is None:
        return None
    return getattr(raiz, 'btm_armario', None)


def _get_largura_l(self):
    armario = _armario_do_l(self)
    return float(armario.largura) if armario is not None else live_mod.NOVO_LARGURA_MM


# Faixas declaradas do grupo `caff_l_cabinet`: com get/set o Blender ignora o min=/max= da
# declaração, então o set() trava aqui — senão 900 mm entraria na Medida A (teto 800) e 3000 mm
# na largura (teto 2000). Os valores repetem os da declaração das propriedades, abaixo.
_LARGURA_L_MINIMA_MM = 400.0
_LARGURA_L_MAXIMA_MM = 2000.0
_ALTURA_L_MINIMA_MM = 300.0
_ALTURA_L_MAXIMA_MM = 2600.0
_PROFUNDIDADE_L_MINIMA_MM = 400.0
_PROFUNDIDADE_L_MAXIMA_MM = 2000.0
_MEDIDA_MAXIMA_MM = 800.0


def _set_largura_l(self, valor):
    armario = _armario_do_l(self)
    if armario is not None:
        armario.largura = min(max(float(valor), _LARGURA_L_MINIMA_MM), _LARGURA_L_MAXIMA_MM)


def _get_altura_l(self):
    armario = _armario_do_l(self)
    return float(armario.altura) if armario is not None else live_mod.NOVO_ALTURA_MM


def _set_altura_l(self, valor):
    armario = _armario_do_l(self)
    if armario is not None:
        armario.altura = min(max(float(valor), _ALTURA_L_MINIMA_MM), _ALTURA_L_MAXIMA_MM)


def _get_profundidade_l(self):
    armario = _armario_do_l(self)
    return float(armario.profundidade) if armario is not None else live_mod.NOVO_PROFUNDIDADE_MM


def _set_profundidade_l(self, valor):
    armario = _armario_do_l(self)
    if armario is not None:
        armario.profundidade = min(max(float(valor), _PROFUNDIDADE_L_MINIMA_MM),
                                   _PROFUNDIDADE_L_MAXIMA_MM)


def _limite_braco(armario, campo):
    """Teto do braço (A: P, B: W), nunca abaixo do braço mínimo (mockup).

    O teto é o mesmo do `live.aplicar_clamp` (`cantos.limite_braco`): o maior valor que deixa o vão
    morto visível (150 mm), não o limite do `validate` (50 mm) — com 51 mm o L vira uma caixa.
    """
    from . import cantos as cantos_mod

    total = float(armario.profundidade) if campo == 'medida_a_mm' else float(armario.largura)
    return cantos_mod.limite_braco(total)


def _set_medida_l(self, campo, rotulo, valor):
    """Escreve Medida A/B com clamp não-bloqueante: fora do limite, ajusta e avisa no painel."""
    from . import cantos as cantos_mod

    armario = _armario_do_l(self)
    if armario is None:
        return
    minimo = float(cantos_mod.BRACO_MINIMO_MM)
    limite = min(_MEDIDA_MAXIMA_MM, _limite_braco(armario, campo))
    novo = min(max(float(valor), minimo), limite)
    if abs(novo - float(valor)) > 1e-9:
        self.aviso = tr("{} ajustada para {} mm (limite: {} mm)").format(rotulo, f"{novo:g}", f"{limite:g}")
    else:
        self.aviso = ''
    setattr(armario, campo, novo)


def _get_medida_a_l(self):
    armario = _armario_do_l(self)
    return float(armario.medida_a_mm) if armario is not None else live_mod.NOVO_MEDIDA_A_MM


def _set_medida_a_l(self, valor):
    _set_medida_l(self, 'medida_a_mm', "Medida A", valor)


def _get_medida_b_l(self):
    armario = _armario_do_l(self)
    return float(armario.medida_b_mm) if armario is not None else live_mod.NOVO_MEDIDA_B_MM


def _set_medida_b_l(self, valor):
    _set_medida_l(self, 'medida_b_mm', "Medida B", valor)


def _get_espessura_l(self):
    armario = _armario_do_l(self)
    return float(armario.espessura_lateral_mm) if armario is not None else 15.0


def _set_espessura_l(self, valor):
    armario = _armario_do_l(self)
    if armario is not None:
        armario.espessura_lateral_mm = float(valor)


def _get_lado_l(self):
    armario = _armario_do_l(self)
    if armario is None:
        return 0
    # O getter/setter do EnumProperty usa o identificador INTEIRO do item (RAG bpy.props:
    # "the getter/setter callback must use integer identifiers!") — devolver a string
    # 'ESQUERDA' levanta TypeError a cada leitura (o RNA engole e devolve o valor mesmo assim,
    # mas suja o stderr em todo redraw do painel).
    return 0 if str(armario.corner_side or 'ESQ').upper() == 'ESQ' else 1


def _set_lado_l(self, valor):
    armario = _armario_do_l(self)
    if armario is not None:
        # O setter recebe o inteiro do item (0 = ESQUERDA, 1 = DIREITA); aceita a string
        # também, para quem chamar o setter direto em teste.
        esquerda = valor == 0 or str(valor).upper() in ('ESQUERDA', 'ESQ')
        armario.corner_side = 'ESQ' if esquerda else 'DIR'


def _get_mostrar_portas_l(self):
    armario = _armario_do_l(self)
    return bool(armario.porta_ativa) if armario is not None else True


def _set_mostrar_portas_l(self, valor):
    armario = _armario_do_l(self)
    if armario is not None:
        armario.porta_ativa = bool(valor)


def _get_abertura_l(self):
    armario = _armario_do_l(self)
    return float(armario.abertura_portas_graus) if armario is not None else 0.0


def _set_abertura_l(self, valor):
    armario = _armario_do_l(self)
    if armario is not None:
        armario.abertura_portas_graus = float(valor)


def _get_afastamento_l(self):
    armario = _armario_do_l(self)
    return float(armario.afastamento_mm) if armario is not None else 0.0


def _set_afastamento_l(self, valor):
    armario = _armario_do_l(self)
    if armario is not None:
        armario.afastamento_mm = float(valor)


def _get_cota_inferior_l(self):
    armario = _armario_do_l(self)
    return float(armario.cota_inferior_mm) if armario is not None else live_mod.NOVO_COTA_INFERIOR_MM


def _set_cota_inferior_l(self, valor):
    armario = _armario_do_l(self)
    if armario is not None:
        armario.cota_inferior_mm = float(valor)


def _get_cota_superior_l(self):
    armario = _armario_do_l(self)
    if armario is not None:
        return float(armario.cota_superior_mm)
    from . import posicao as posicao_mod

    return posicao_mod.cota_superior_mm(_teto_mm(), live_mod.NOVO_COTA_INFERIOR_MM, live_mod.NOVO_ALTURA_MM)


def _set_cota_superior_l(self, valor):
    armario = _armario_do_l(self)
    if armario is not None:
        armario.cota_superior_mm = float(valor)


class BTM_PG_LCabinet(bpy.types.PropertyGroup):
    """Face editável do armário em L para o painel da viewport (Fase 2).

    Não guarda medida nenhuma: cada campo lê e escreve o spec (`btm_armario`) e a posição da raiz
    — uma só fonte de verdade. O `update=` é o mesmo em todas (`live.update_l_cabinet_realtime`):
    editar agenda a regeneração ao vivo; posição e abertura não mudam o spec, então o tique não
    regenera por elas. Os padrões são os do "Novo armário em L" (aéreo 900×900, braços 350/350,
    a 1100 mm do piso).
    """
    largura: bpy.props.FloatProperty(name="Largura (mm)", get=_get_largura_l, set=_set_largura_l,  # type: ignore
                                     default=live_mod.NOVO_LARGURA_MM, min=400.0, max=2000.0,
                                     update=live_mod.update_l_cabinet_realtime)
    altura: bpy.props.FloatProperty(name="Altura (mm)", get=_get_altura_l, set=_set_altura_l,  # type: ignore
                                    default=live_mod.NOVO_ALTURA_MM, min=300.0, max=2600.0,
                                    update=live_mod.update_l_cabinet_realtime)
    profundidade: bpy.props.FloatProperty(name="Profundidade (mm)", get=_get_profundidade_l,  # type: ignore
                                          set=_set_profundidade_l, default=live_mod.NOVO_PROFUNDIDADE_MM,
                                          min=400.0, max=2000.0,
                                          update=live_mod.update_l_cabinet_realtime)
    medida_a: bpy.props.FloatProperty(name="Medida A (mm)", get=_get_medida_a_l, set=_set_medida_a_l,  # type: ignore
                                      default=live_mod.NOVO_MEDIDA_A_MM, min=150.0, max=800.0,
                                      update=live_mod.update_l_cabinet_realtime)
    medida_b: bpy.props.FloatProperty(name="Medida B (mm)", get=_get_medida_b_l, set=_set_medida_b_l,  # type: ignore
                                      default=live_mod.NOVO_MEDIDA_B_MM, min=150.0, max=800.0,
                                      update=live_mod.update_l_cabinet_realtime)
    espessura_chapa: bpy.props.FloatProperty(name="Espessura da chapa (mm)", get=_get_espessura_l,  # type: ignore
                                             set=_set_espessura_l, default=15.0, min=6.0, max=25.0,
                                             update=live_mod.update_l_cabinet_realtime)
    lado_canto: bpy.props.EnumProperty(name="Lado do canto",  # type: ignore
                                       items=[('ESQUERDA', "Esquerda", "", 0),
                                              ('DIREITA', "Direita", "", 1)],
                                       get=_get_lado_l, set=_set_lado_l,
                                       update=live_mod.update_l_cabinet_realtime)
    mostrar_portas: bpy.props.BoolProperty(name="Mostrar portas", get=_get_mostrar_portas_l,  # type: ignore
                                           set=_set_mostrar_portas_l, default=True,
                                           update=live_mod.update_l_cabinet_realtime)
    abertura_portas: bpy.props.FloatProperty(name="Abertura das portas (°)", get=_get_abertura_l,  # type: ignore
                                             set=_set_abertura_l, default=0.0, min=0.0, max=90.0,
                                             update=live_mod.update_l_cabinet_realtime)
    afastamento_parede: bpy.props.FloatProperty(name="Afastamento da parede (mm)", get=_get_afastamento_l,  # type: ignore
                                                set=_set_afastamento_l, default=0.0, min=0.0, max=6000.0,
                                                update=live_mod.update_l_cabinet_realtime)
    cota_inferior: bpy.props.FloatProperty(name="Cota inferior (mm)", get=_get_cota_inferior_l,  # type: ignore
                                           set=_set_cota_inferior_l, default=live_mod.NOVO_COTA_INFERIOR_MM,
                                           min=0.0, max=6000.0,
                                           update=live_mod.update_l_cabinet_realtime)
    cota_superior: bpy.props.FloatProperty(name="Cota superior (mm)", get=_get_cota_superior_l,  # type: ignore
                                           set=_set_cota_superior_l, min=-6000.0, max=6000.0,
                                           update=live_mod.update_l_cabinet_realtime)
    # Aviso discreto do clamp (A/B ajustada sozinha) e da regeneração; o painel mostra, sem travar.
    aviso: bpy.props.StringProperty(default="")  # type: ignore
    # Seção Avançado do painel recolhida por padrão.
    mostrar_avancado: bpy.props.BoolProperty(default=False)  # type: ignore


# Chapa gerada e contrato de chapas -------------------------------------------------------------------------------


class BTM_PG_ArmarioParte(bpy.types.PropertyGroup):
    papel: bpy.props.StringProperty()  # type: ignore
    componente: bpy.props.StringProperty()  # type: ignore
    comprimento_mm: bpy.props.FloatProperty(subtype='DISTANCE', unit='LENGTH', default=0.0)  # type: ignore
    largura_mm: bpy.props.FloatProperty(subtype='DISTANCE', unit='LENGTH', default=0.0)  # type: ignore
    espessura_mm: bpy.props.FloatProperty(subtype='DISTANCE', unit='LENGTH', default=0.0)  # type: ignore
    material: bpy.props.StringProperty()  # type: ignore
    veio: bpy.props.EnumProperty(items=GRAIN_ITEMS, default='NONE')  # type: ignore
    # (018, T020) Giro livre do veio em graus, somado ao enum no `grain.sync`; o enum não é reescrito, e o corte
    # deriva do total (D-05, D-06).
    grain_angle: bpy.props.FloatProperty(name="Ângulo do veio (graus)", description="Giro do veio na face da chapa; "
                                         "o corte usa o múltiplo de 90 mais próximo", min=-180.0, max=180.0,
                                         default=0.0, update=_angle_changed)  # type: ignore
    fita_l1: bpy.props.BoolProperty(default=False)  # type: ignore
    fita_l2: bpy.props.BoolProperty(default=False)  # type: ignore
    fita_w1: bpy.props.BoolProperty(default=False)  # type: ignore
    fita_w2: bpy.props.BoolProperty(default=False)  # type: ignore
    uid: bpy.props.StringProperty()  # type: ignore
    # (029) `uid` da divisão/prateleira do armário que gerou esta peça; o `uid` acima é estrutural
    # (raiz/PAPEL/índice) e não identifica a linha de onde a chapa veio.
    origem: bpy.props.StringProperty()  # type: ignore
    movel: bpy.props.BoolProperty(default=False)  # type: ignore
    curso_mm: bpy.props.FloatProperty(subtype='DISTANCE', unit='LENGTH', default=0.0)  # type: ignore
    eixo: bpy.props.EnumProperty(items=AXIS_ITEMS, default='Y')  # type: ignore
    ferragem: bpy.props.EnumProperty(items=FERRAGEM_ITEMS, default='NENHUMA')  # type: ignore
    # Usinagens CNC da peca em JSON (spec 6): canal do fundo, furos 32, rebaixo, duplagem.
    usinagens: bpy.props.StringProperty()  # type: ignore


class BTM_PG_ContratoChapas(bpy.types.PropertyGroup):
    comprimento_max: bpy.props.FloatProperty(subtype='DISTANCE', unit='LENGTH', default=2750.0,
                                             min=0.0)  # type: ignore
    largura_max: bpy.props.FloatProperty(subtype='DISTANCE', unit='LENGTH', default=1830.0, min=0.0)  # type: ignore
    espessura_lateral: bpy.props.EnumProperty(items=THICKNESS_ITEMS, default='15')  # type: ignore
    espessura_lateral_mm: bpy.props.FloatProperty(update=_espessura_mm_changed, name="Espessura da lateral (mm)", default=15.0,  # type: ignore
                                                  min=6.0, max=25.0)
    espessura_base_inferior: bpy.props.EnumProperty(items=THICKNESS_ITEMS, default='15')  # type: ignore
    espessura_base_inferior_mm: bpy.props.FloatProperty(update=_espessura_mm_changed, name="Espessura da base inferior (mm)",  # type: ignore
                                                        default=15.0, min=6.0, max=25.0)
    espessura_base_superior: bpy.props.EnumProperty(items=THICKNESS_ITEMS, default='15')  # type: ignore
    espessura_base_superior_mm: bpy.props.FloatProperty(update=_espessura_mm_changed, name="Espessura da base superior (mm)",  # type: ignore
                                                        default=15.0, min=6.0, max=25.0)
    espessura_divisoria: bpy.props.EnumProperty(items=THICKNESS_ITEMS, default='15')  # type: ignore
    espessura_divisoria_mm: bpy.props.FloatProperty(update=_espessura_mm_changed, name="Espessura da divisória (mm)",  # type: ignore
                                                    default=15.0, min=6.0, max=25.0)
    espessura_prateleira: bpy.props.EnumProperty(items=THICKNESS_ITEMS, default='15')  # type: ignore
    espessura_prateleira_mm: bpy.props.FloatProperty(update=_espessura_mm_changed, name="Espessura da prateleira (mm)",  # type: ignore
                                                     default=15.0, min=6.0, max=25.0)
    espessura_fundo: bpy.props.EnumProperty(items=THICKNESS_ITEMS, default='6')  # type: ignore
    espessura_fundo_mm: bpy.props.FloatProperty(update=_espessura_mm_changed, name="Espessura do fundo (mm)", default=6.0,  # type: ignore
                                                min=6.0, max=25.0)
    espessura_gaveta: bpy.props.EnumProperty(items=THICKNESS_ITEMS, default='15')  # type: ignore
    espessura_gaveta_mm: bpy.props.FloatProperty(update=_espessura_mm_changed, name="Espessura da gaveta (mm)", default=15.0,  # type: ignore
                                                 min=6.0, max=25.0)
    espessura_porta: bpy.props.EnumProperty(items=THICKNESS_ITEMS, default='15')  # type: ignore
    espessura_porta_mm: bpy.props.FloatProperty(update=_espessura_mm_changed, name="Espessura da porta (mm)", default=15.0,  # type: ignore
                                                min=6.0, max=25.0)
    montagem_padrao: bpy.props.EnumProperty(items=MOUNT_ITEMS, default='LATERAL_PASSANTE')  # type: ignore
    orientacao_frente_padrao: bpy.props.EnumProperty(items=ORIENTATION_ITEMS, default='EM_PE')  # type: ignore
    orientacao_tras_padrao: bpy.props.EnumProperty(items=ORIENTATION_ITEMS, default='EM_PE')  # type: ignore
    configurado: bpy.props.BoolProperty(default=False)  # type: ignore


class BTM_PG_ArmarioSessao(bpy.types.PropertyGroup):
    """Estado de sessão que precisa sobreviver ao fechamento da janela (029, T038)."""

    vistas_ativas: bpy.props.StringProperty(default='FRONTAL')  # type: ignore


classes = (BTM_PG_ArmarioDivisao, BTM_PG_ArmarioGaveta, BTM_PG_ArmarioInterno, BTM_PG_ArmarioAjuste,
           BTM_PG_ArmarioV2, BTM_PG_LCabinet, BTM_PG_ArmarioParte, BTM_PG_ContratoChapas, BTM_PG_ArmarioSessao)

# Linha de ambiente da galeria nativa (`galeria_v2.LINHAS`): os modelos do catálogo da biblioteca dizem em que linha
# cada um serve, e é pela linha que a altura/pé saem do Padrão de Dimensões. Os códigos são os do esquema de medidas.
GALERIA_LINHAS = [('COZ', "Cozinha", ""), ('DOR', "Dormitório", ""), ('BAN', "Banheiro", ""),
                  ('SAL', "Sala", ""), ('ESC', "Escritório", "")]


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    bpy.types.Object.btm_armario = bpy.props.PointerProperty(type=BTM_PG_ArmarioV2)
    bpy.types.Object.caff_l_cabinet = bpy.props.PointerProperty(type=BTM_PG_LCabinet)
    bpy.types.Object.btm_armario_parte = bpy.props.PointerProperty(type=BTM_PG_ArmarioParte)
    bpy.types.Scene.btm_armario_contrato = bpy.props.PointerProperty(type=BTM_PG_ContratoChapas)
    if not hasattr(bpy.types.WindowManager, 'btm_armario_sessao'):
        bpy.types.WindowManager.btm_armario_sessao = bpy.props.PointerProperty(type=BTM_PG_ArmarioSessao)
    if not hasattr(bpy.types.Scene, 'btm_galeria_linha'):
        bpy.types.Scene.btm_galeria_linha = bpy.props.EnumProperty(
            name="Linha", description="Linha de ambiente da galeria: filtra os modelos e define altura e pé",
            items=GALERIA_LINHAS, default='COZ')


def unregister():
    for owner, name in ((bpy.types.WindowManager, 'btm_armario_sessao'), (bpy.types.Scene, 'btm_armario_contrato'),
                        (bpy.types.Scene, 'btm_galeria_linha'),
                        (bpy.types.Object, 'btm_armario_parte'), (bpy.types.Object, 'caff_l_cabinet'),
                        (bpy.types.Object, 'btm_armario')):
        if hasattr(owner, name):
            delattr(owner, name)
    for cls in reversed(classes):
        if cls.is_registered:
            bpy.utils.unregister_class(cls)
