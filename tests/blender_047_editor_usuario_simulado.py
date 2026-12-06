"""Editor de armário usado por uma pessoa de verdade: eventos sintéticos no modal (047).

    blender --background --factory-startup --python-exit-code 1 --python tests/blender_047_editor_usuario_simulado.py

O editor só tinha sido testado por API (043: operadores e núcleo; 046: sincronização): sem clique de mouse, sem o
loop modal, sem o timer de 0,1 s disparando de verdade. Aqui o operador modal é alimentado com eventos sintéticos
— MOUSEMOVE, LEFTMOUSE press/release, RIGHTMOUSE, TIMER, teclas, roda e botão central — pelo caminho de código
real do `modal()`, sem chamar os operadores internos por atalho.

Como o modal é um `bpy.types.Operator`, não dá para instanciá-lo direto (`bpy_struct.__new__` recusa): o ensaio
empresta os métodos reais (`modal`, `_end`, `_avisar`, `_delta_do_arraste`) para um `self` falso via
`types.MethodType`, com `report` capturado. A área da janela não existe headless, então `canvas2d.window.
editor_area` é trocada por uma área falsa (1200 x 800, escala 1 px/mm) e os hits do preview são espelhados de
`preview.estado_da_raiz` — o mesmo que o desenho gravaria, com a caixa real da cena. O resto é o código de
produção: seleção, arraste, edição por delta/valor, fila, sincronização, ESC e Cancelar.

Limites headless, provados na sonda (não escondidos):

- `bpy.ops.render.opengl` não roda em `--background` ("no opengl context") e o Workbench precisa de
  `libEGL.so.1`, ausente aqui: cada passo é renderizado com Cycles CPU (640 x 480, 8 amostras) e a peça da vez
  ganha um material laranja só para o frame, restaurado em seguida. Os PNGs numerados ficam em
  `_reversa_forward/simulação-editor/frames/` com `frames.json`; o vídeo é montado por
  `tests/blender_047_montar_video.py` (PIL + ffmpeg) e NÃO vai para o git.
- `bpy.ops.wm.call_menu` com o menu registrado TRAVA o Blender headless (segfault): o botão direito é alimentado
  com o menu desregistrado — a seleção do modal roda de verdade e o popup levanta `RuntimeError` limpo — e o
  conteúdo do menu preto é conferido desenhando-o num layout falso, como na 043.
- O desenho GPU do preview (`desenhar_preview`) e o popup do menu continuam só testáveis na UI real.
"""

import json
import math
import sys
import traceback
import types
from pathlib import Path

import bpy  # type: ignore

RAIZ_PROJETO = str(Path(__file__).resolve().parents[1])
if RAIZ_PROJETO not in sys.path:
    sys.path.insert(0, RAIZ_PROJETO)

from caffmob_draw.armario_v2 import build  # noqa: E402
from caffmob_draw.armario_v2 import menu as menu_mod  # noqa: E402
from caffmob_draw.armario_v2 import ops  # noqa: E402
from caffmob_draw.armario_v2 import ops_window  # noqa: E402
from caffmob_draw.armario_v2 import preview as preview_mod  # noqa: E402
from caffmob_draw.armario_v2 import props as props_mod  # noqa: E402
from caffmob_draw.armario_v2 import selecao  # noqa: E402
from caffmob_draw.armario_v2 import vaos  # noqa: E402
from caffmob_draw.armario_v2 import window  # noqa: E402
from caffmob_draw.canvas2d import window as canvas_window  # noqa: E402
from caffmob_draw.selection import component_props  # noqa: E402

FALHAS = []
PASSOS = []
_CONTADOR = [0]
PASTA_FRAMES = Path(__file__).resolve().parents[1] / '_reversa_forward' / 'simulação-editor' / 'frames'


def check(nome, ok, detalhe=''):
    print(('OK   ' if ok else 'FALHA ') + nome + (f' ({detalhe})' if detalhe and not ok else ''), flush=True)
    if not ok:
        FALHAS.append(nome)


def registrar_propriedades():
    """Registra os grupos de propriedades e os operadores que o ensaio usa (com --factory-startup nada está ligado)."""
    if not hasattr(bpy.types.Object, 'btm_armario'):
        props_mod.register()
    if not hasattr(bpy.types.Scene, 'btm_component_select'):
        component_props.register()
    if not ops_window.BTM_OT_ArmarioV2WindowDuplicar.is_registered:
        ops_window.register()
    if not ops.BTM_OT_ArmarioV2InserirPrateleira.is_registered:
        ops.register()


# Eventos sintéticos e o modal emprestado --------------------------------------------------------------------------

def evento(tipo, valor='PRESS', x=0, y=0, shift=False, ctrl=False, alt=False):
    """Evento do Blender, com os campos que o modal lê (`type`, `value`, `mouse_x/y`, modificadores)."""
    return types.SimpleNamespace(type=tipo, value=valor, mouse_x=x, mouse_y=y, mouse_region_x=x,
                                mouse_region_y=y, shift=shift, ctrl=ctrl, alt=alt)


class _ModalFalso:
    """`self` falso para o modal real: os métodos de `BTM_OT_ArmarioV2WindowModal` são ligados aqui e o `report`
    é capturado em vez de ir para a interface."""

    def __init__(self):
        self._timer = None
        self._tab_pronta = False
        self._drag = None
        self._pan = None
        self.relatorios = []

    def report(self, tipo, mensagem):
        self.relatorios.append((set(tipo), mensagem))


def modal_falso():
    """Modal real com `self` falso: `invoke` não roda (precisaria de janela e timer de verdade); o resto é o
    `modal()` de produção, com o estado por execução zerado como o `invoke` faria."""
    falso = _ModalFalso()
    classe = ops_window.BTM_OT_ArmarioV2WindowModal
    for nome in ('modal', '_end', '_avisar', '_delta_do_arraste'):
        setattr(falso, nome, types.MethodType(getattr(classe, nome), falso))
    falso.TECLAS_NUMERICAS = classe.TECLAS_NUMERICAS
    return falso


class _RegiaoFalsa:
    x = 0
    y = 0
    width = 1200
    height = 800
    type = 'WINDOW'


class _AreaFalsa:
    type = 'IMAGE_EDITOR'
    regions = []

    def tag_redraw(self):
        return None


class _JanelaFalsa:
    width = 1200
    height = 800


_AREA_REAL = [None]
_AREA_FALSA = _AreaFalsa()
_REGIAO_FALSA = _RegiaoFalsa()
_JANELA_FALSA = _JanelaFalsa()


def instalar_area_falsa():
    """A janela do editor não existe headless: a área falsa responde pela `editor_area` do modal e da sessão."""
    _AREA_REAL[0] = canvas_window.editor_area
    canvas_window.editor_area = lambda context, s: (_JANELA_FALSA, _AREA_FALSA, _REGIAO_FALSA)


def restaurar_area():
    if _AREA_REAL[0] is not None:
        canvas_window.editor_area = _AREA_REAL[0]
        _AREA_REAL[0] = None


# Montagem e hits espelhados ---------------------------------------------------------------------------------------

def montar_armario(largura=600.0, altura=800.0, profundidade=150.0, divisoes=()):
    """Armário gerado nas medidas pedidas, com sessão da janela aberta nele (linha de base da sincronização, como
    `open_editor` faz) e a cena visual pronta para os frames."""
    registrar_propriedades()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    cena = bpy.context.scene
    cena.btm_component_select = True
    raiz = build.criar_raiz(cena)
    armario = raiz.btm_armario
    armario.largura = largura
    armario.altura = altura
    armario.profundidade = profundidade
    armario.lateral_esq_ativa = True
    armario.lateral_dir_ativa = True
    armario.base_inf_ativa = True
    armario.base_sup_ativa = True
    armario.corredica_comprimento = 100.0     # a corrediça de 300 mm não cabe em 150 mm de profundidade (RN02)
    ops.semear_contrato(cena, forcar=True)
    ops.gravar_divisoes(armario, list(divisoes))
    gerou, avisos = ops.gerar_armario(raiz, bpy.context)
    check('armário gerado', gerou, '; '.join(avisos))
    bpy.context.view_layer.objects.active = raiz
    raiz.select_set(True)
    sessao = window.JanelaSessao()
    sessao.armario_root = raiz
    sessao.snapshot = ops.snapshot_de(raiz)
    sessao.aberto = True
    window.iniciar_sessao(sessao)
    window.sincronizar(sessao, forcar=True)
    preparar_cena_visual()
    atualizar_hits(sessao, raiz)
    return raiz, sessao


def abrir_editor(largura=600.0, altura=800.0, profundidade=150.0, divisoes=()):
    """(raiz, sessão, modal) de um ensaio: o modal falso pronto para receber os eventos."""
    raiz, sessao = montar_armario(largura, altura, profundidade, divisoes)
    return raiz, sessao, modal_falso()


def atualizar_hits(sessao, raiz):
    """Hits como o preview os desenharia na frontal (escala 1 px/mm, sem pan/zoom), lidos de
    `preview.estado_da_raiz` — a caixa real da cena, com a cópia feita fora e sem a peça apagada em lote."""
    sessao.hits = [{'nome': p['nome'], 'papel': p['papel'], 'vista': 'FRONTAL',
                    'componente': p.get('componente', ''),
                    'rect': (p['box'][0][0], p['box'][0][2], p['box'][1][0], p['box'][1][2]),
                    'origem_uid': p.get('origem_uid', '')}
                   for p in preview_mod.estado_da_raiz(raiz)[1]
                   if p.get('papel') != 'FUNDO']          # o FUNDO não entra no clique frontal (preview)
    sessao.escala_frontal = 1.0
    sessao.escala_lateral = 1.0


def objeto_por_origem(raiz, uid):
    """Objeto da cena cuja `origem` é o uid da divisão."""
    for filho in raiz.children:
        parte = getattr(filho, 'btm_armario_parte', None)
        if parte is not None and getattr(parte, 'origem', '') == uid:
            return filho
    return None


def peca_no_preview(raiz, uid):
    """Peça do preview (`estado_da_raiz`) com esta origem_uid, ou None."""
    _spec, pecas = preview_mod.estado_da_raiz(raiz)
    return next((p for p in pecas if p.get('origem_uid') == uid), None)


# Captura visual -----------------------------------------------------------------------------------------------------

def preparar_cena_visual():
    """Câmera ortográfica frontal + sol + Cycles CPU: o `render.opengl` não existe em `--background` e o
    Workbench precisa de `libEGL.so.1` (ausente); o Cycles mostra a mesma cena 3D, com as cores dos materiais."""
    cena = bpy.context.scene
    for nome in ('CameraSimulacao', 'SolSimulacao'):
        antigo = bpy.data.objects.get(nome)
        if antigo is not None:
            bpy.data.objects.remove(antigo, do_unlink=True)
    dados = bpy.data.cameras.new('CameraSimulacao')
    dados.type = 'ORTHO'
    dados.ortho_scale = 1.3
    dados.clip_end = 10.0
    camera = bpy.data.objects.new('CameraSimulacao', dados)
    cena.collection.objects.link(camera)
    camera.location = (0.0, -2.5, 0.4)
    camera.rotation_euler = (math.pi / 2.0, 0.0, 0.0)
    cena.camera = camera
    sol_dados = bpy.data.lights.new('SolSimulacao', type='SUN')
    sol_dados.energy = 3.0
    sol = bpy.data.objects.new('SolSimulacao', sol_dados)
    cena.collection.objects.link(sol)
    sol.rotation_euler = (math.radians(50.0), 0.0, math.radians(30.0))
    mundo = bpy.data.worlds.get('World')
    if mundo is None:
        mundo = bpy.data.worlds.new('World')
        cena.world = mundo
    mundo.use_nodes = True
    fundo = mundo.node_tree.nodes.get('Background')
    if fundo is not None:
        fundo.inputs['Color'].default_value = (0.85, 0.85, 0.85, 1.0)
        fundo.inputs['Strength'].default_value = 1.0
    cena.render.engine = 'CYCLES'
    cena.cycles.device = 'CPU'
    cena.cycles.samples = 8
    cena.cycles.use_denoising = False
    cena.render.resolution_x = 640
    cena.render.resolution_y = 480
    cena.render.resolution_percentage = 100
    cena.render.image_settings.file_format = 'PNG'


def _material_destaque():
    """Material laranja do destaque (só para o frame): a peça da vez salta aos olhos no vídeo."""
    material = bpy.data.materials.get('MaterialDestaqueSimulacao')
    if material is None:
        material = bpy.data.materials.new('MaterialDestaqueSimulacao')
        material.use_nodes = True
        bsdf = material.node_tree.nodes['Principled BSDF']
        bsdf.inputs['Base Color'].default_value = (1.0, 0.45, 0.0, 1.0)
        bsdf.inputs['Emission Color'].default_value = (1.0, 0.45, 0.0, 1.0)
        bsdf.inputs['Emission Strength'].default_value = 0.6
    return material


def fotografar(passo, descricao, raiz, destaque_uid=None):
    """Renderiza a cena 3D neste passo e registra o frame no manifesto; a peça em destaque (por origem_uid) leva
    o material laranja só durante o render e volta ao material dela em seguida."""
    _CONTADOR[0] += 1
    nome = f"{_CONTADOR[0]:03d}_{passo}.png"
    caminho = PASTA_FRAMES / nome
    destaque = objeto_por_origem(raiz, destaque_uid) if destaque_uid else None
    original = None
    if (destaque is not None and destaque.type == 'MESH' and len(destaque.data.materials)
            and destaque.data.users == 1):
        original = destaque.data.materials[0]
        destaque.data.materials[0] = _material_destaque()
    try:
        bpy.context.view_layer.update()
        bpy.context.scene.render.filepath = str(caminho)
        bpy.ops.render.render(write_still=True)
    finally:
        if destaque is not None and original is not None:
            destaque.data.materials[0] = original
    PASSOS.append({'n': _CONTADOR[0], 'arquivo': nome, 'passo': passo, 'descricao': descricao})
    print(f'FRAME {_CONTADOR[0]:03d} {passo}', flush=True)


# Gestos pelo modal --------------------------------------------------------------------------------------------------

def alimentar_timer(modal, vezes=1):
    """Alimenta `vezes` eventos TIMER no modal (o tique de 0,1 s: fila, foco da aba, sincronização)."""
    for _vez in range(vezes):
        modal.modal(bpy.context, evento('TIMER', 'NOTHING'))


def clicar_modal(modal, x, y):
    """Clique simples pelo modal: PRESS seleciona (e arma o arraste) e RELEASE sem movimento só confirma."""
    modal.modal(bpy.context, evento('LEFTMOUSE', 'PRESS', x, y))
    modal.modal(bpy.context, evento('LEFTMOUSE', 'RELEASE', x, y))


def arrastar_modal(modal, x0, y0, x1, y1, passos=5):
    """Arraste pelo modal: PRESS, MOUSEMOVEs interpolados e RELEASE — o caminho do usuário arrastando a peça."""
    modal.modal(bpy.context, evento('LEFTMOUSE', 'PRESS', x0, y0))
    for indice in range(1, passos + 1):
        fracao = indice / passos
        modal.modal(bpy.context, evento('MOUSEMOVE', 'NOTHING',
                                        round(x0 + (x1 - x0) * fracao), round(y0 + (y1 - y0) * fracao)))
    modal.modal(bpy.context, evento('LEFTMOUSE', 'RELEASE', x1, y1))


def botao_direito(modal, x, y):
    """Botão direito pelo modal com o menu desregistrado: a seleção do modal roda de verdade e o `call_menu`
    levanta `RuntimeError` limpo (com o menu registrado ele TRAVA o Blender headless — segfault provado na
    sonda). Devolve o erro, ou None se o popup não levantou nada."""
    bpy.utils.unregister_class(ops_window.BTM_MT_ArmarioV2WindowContext)
    try:
        modal.modal(bpy.context, evento('RIGHTMOUSE', 'PRESS', x, y))
        return None
    except RuntimeError as erro:
        return erro
    finally:
        bpy.utils.register_class(ops_window.BTM_MT_ArmarioV2WindowContext)


class _LayoutFalso:
    """Layout falso que só registra os operadores do menu, sem desenhar nada (o draw real não roda sem janela)."""
    def __init__(self):
        self.operadores = []

    def operator(self, idname, text='', icon=''):
        self.operadores.append(idname)
        return _OperadorFalso()

    def label(self, text=''):
        return None

    def separator(self):
        return None


class _OperadorFalso:
    """Propriedades do operador falso: o menu atribui `.acao` nos itens de lote."""


class _MenuFalso:
    def __init__(self, layout):
        self.layout = layout


def desenhar_menu(sessao):
    """Idnames do menu preto (`BTM_MT_ArmarioV2WindowContext`) para a seleção atual, num layout falso."""
    falso = _LayoutFalso()
    ops_window.BTM_MT_ArmarioV2WindowContext.draw(_MenuFalso(falso), bpy.context)
    return falso.operadores


def porta_na_cena(raiz):
    """Objeto PORTA/FOLHA do armário, ou None."""
    return next((o for o in raiz.children if getattr(o, 'btm_armario_parte', None) is not None
                 and o.btm_armario_parte.papel in preview_mod.PAPEIS_PORTA), None)


# Ensaios ----------------------------------------------------------------------------------------------------------------

def ensaio_fluxo_ponta_a_ponta():
    """O fluxo do vídeo, do começo ao fim, só com eventos do modal e os operadores do menu/painel."""
    divisoes = [vaos.Divisao('prat-1', vaos.HORIZONTAL, 's0', 250.0, vaos.MOVEL, 15.0),
                vaos.Divisao('prat-2', vaos.HORIZONTAL, 's0', 500.0, vaos.MOVEL, 15.0)]
    raiz, sessao, modal = abrir_editor(divisoes=divisoes)
    fotografar('abrir-editor', 'Editor aberto no armário 600 x 800 x 150 com 2 prateleiras', raiz)
    resultado = modal.modal(bpy.context, evento('TIMER', 'NOTHING'))
    check('o modal vivo responde ao timer', resultado == {'PASS_THROUGH'}, str(resultado))

    clicar_modal(modal, 0, 522)      # prateleira de cima (prat-2, z 515..530)
    check('o clique na prateleira de cima escolhe SÓ ela',
          len(sessao.selecionados) == 1 and window.uid_selecionado(sessao) == 'prat-2',
          f"{len(sessao.selecionados)} {window.uid_selecionado(sessao)}")
    check('o rótulo diz 1 peça, não 6', selecao.rotulo_conjunto(sessao.selecionados) == 'Prateleira',
          selecao.rotulo_conjunto(sessao.selecionados))
    fotografar('clique-prateleira-cima', 'Clique na prateleira de cima (prat-2): só ela fica selecionada',
               raiz, 'prat-2')

    arrastar_modal(modal, 0, 522, 0, 572)      # +50 mm em Z
    prat2 = objeto_por_origem(raiz, 'prat-2')
    check('o arraste move a peça clicada 50 mm para cima', prat2 is not None
          and abs(prat2.location.z - 0.05) < 1e-6, f'{getattr(prat2, "location", None)}')
    ajuste = next((a for a in raiz.btm_armario.ajustes if a.nome == prat2.name), None)
    check('o soltar grava o ajuste de 0,05 m em Z', ajuste is not None and abs(ajuste.dz - 0.05) < 1e-6,
          f'{getattr(ajuste, "dz", None)}')
    check('a sessão ficou suja depois do arraste', sessao.suja)
    atualizar_hits(sessao, raiz)
    fotografar('arrastar-prateleira-50mm', 'Arraste: a prateleira sobe 50 mm (em laranja)', raiz, 'prat-2')

    erro = botao_direito(modal, 0, 572)        # prat-2 agora em z 565..580
    check('o botão direito seleciona a peça sob o cursor', window.uid_selecionado(sessao) == 'prat-2',
          window.uid_selecionado(sessao))
    check('o popup do menu não abre headless (RuntimeError limpo, sem travar)',
          erro is not None and 'not found' in str(erro), repr(erro))
    itens = desenhar_menu(sessao)
    check('o menu preto traz Girar + 10 opções', len(itens) == 11
          and 'caffmob.armario_v2_window_girar' in itens, str(itens))
    fotografar('botao-direito-menu-preto', 'Botão direito: o menu preto traz Girar, Duplicar, Medida, Mover...',
               raiz, 'prat-2')

    zoom_antes = sessao.zoom_frontal
    modal.modal(bpy.context, evento('WHEELUPMOUSE', 'NOTHING', 0, 572))
    check('a roda do mouse dá zoom só na vista', sessao.zoom_frontal > zoom_antes,
          f'{zoom_antes} -> {sessao.zoom_frontal}')
    pan_antes = sessao.pan_frontal
    modal.modal(bpy.context, evento('MIDDLEMOUSE', 'PRESS', 100, 400))
    modal.modal(bpy.context, evento('MOUSEMOVE', 'NOTHING', 120, 420))
    modal.modal(bpy.context, evento('MIDDLEMOUSE', 'RELEASE', 120, 420))
    check('o botão central desloca a vista sem mover peça',
          sessao.pan_frontal != pan_antes and abs(prat2.location.z - 0.05) < 1e-6,
          f'{pan_antes} -> {sessao.pan_frontal}')

    resultado = bpy.ops.caffmob.armario_v2_window_duplicar()
    check('Duplicar abre a edição na cópia', resultado == {'FINISHED'}
          and (sessao.edicao or {}).get('modo') == 'DUPLICAR', str(resultado))
    for y in (600, 650, 700):              # só MOUSEMOVE: o PRESS confirma a edição; o arraste total é 150 mm
        modal.modal(bpy.context, evento('MOUSEMOVE', 'NOTHING', 0, y))
    fotografar('duplicar-arrastar-copia', 'Duplicar + arraste: a cópia afasta 150 mm da original', raiz)
    modal.modal(bpy.context, evento('LEFTMOUSE', 'PRESS', 0, 700))
    check('o clique confirma a duplicação', sessao.edicao is None, str(sessao.edicao))
    divisoes = ops.divisoes_do_armario(raiz.btm_armario)
    copia = next((d for d in divisoes if d.uid not in ('prat-1', 'prat-2')), None)
    check('a duplicata virou a terceira divisão, a 665 mm',
          len(divisoes) == 3 and copia is not None and abs(copia.posicao - 665.0) < 1e-6,
          str([(d.uid, d.posicao) for d in divisoes]))
    atualizar_hits(sessao, raiz)
    fotografar('duplicata-confirmada', 'A cópia confirmada virou a terceira prateleira (665 mm)', raiz,
               copia.uid if copia is not None else None)

    clicar_modal(modal, 0, 687)                 # a cópia (pos 665, caixa z 680..695)
    check('o clique escolhe a cópia', window.uid_selecionado(sessao) == (copia.uid if copia else ''),
          window.uid_selecionado(sessao))
    resultado = bpy.ops.caffmob.armario_v2_window_mover()
    check('Mover começa a edição na cópia', resultado == {'FINISHED'}
          and (sessao.edicao or {}).get('modo') == 'MOVER', str(resultado))
    for tecla in ('ONE', 'ZERO', 'ZERO'):       # digita 100 mm
        modal.modal(bpy.context, evento(tecla, 'PRESS', 0, 672))
    check('o campo inline acumulou "100"', (sessao.edicao or {}).get('campo') == '100',
          str((sessao.edicao or {}).get('campo')))
    modal.modal(bpy.context, evento('RET', 'PRESS', 0, 672))
    check('Enter confirma o valor digitado', sessao.edicao is None, str(sessao.edicao))
    # 100 mm da vizinha de baixo: 665 - (665 - 515) + 100 = 615 mm.
    pos = next(d.posicao for d in ops.divisoes_do_armario(raiz.btm_armario) if d.uid == copia.uid)
    check('a cópia foi para 615 mm (100 mm da vizinha de baixo)', abs(pos - 615.0) < 1e-6, f'{pos}')
    atualizar_hits(sessao, raiz)
    fotografar('mover-digitando-100mm', 'Mover digitando 100 + Enter: a cópia fica a 100 mm da vizinha', raiz,
               copia.uid)

    clicar_modal(modal, 0, 637)                 # a cópia agora em pos 615, caixa z 630..645
    check('o clique antes de apagar é na cópia', window.uid_selecionado(sessao) == copia.uid,
          window.uid_selecionado(sessao))
    resultado = bpy.ops.caffmob.armario_v2_window_lote(acao='APAGAR')
    check('Apagar remove a cópia da cena', resultado == {'FINISHED'}
          and objeto_por_origem(raiz, copia.uid) is None, str(resultado))
    check('a prateleira original continua', objeto_por_origem(raiz, 'prat-2') is not None)
    check('o preview não lista mais a peça apagada (047)',
          peca_no_preview(raiz, copia.uid) is None)
    fotografar('apagar-copia', 'Apagar: a cópia some da cena e do preview; as originais ficam', raiz)

    armario = raiz.btm_armario
    armario.porta_ativa = True
    gerou, avisos = ops.gerar_armario(raiz, bpy.context)
    check('o armário com porta gera', gerou, '; '.join(avisos))
    porta = porta_na_cena(raiz)
    check('a porta existe na cena', porta is not None)
    resultado = bpy.ops.caffmob.armario_v2_window_toggle(alvo='PORTAS')
    check('o toggle desliga o mostrar', resultado == {'FINISHED'} and not sessao.mostrar_portas, str(resultado))
    check('a porta continua na cena com Off', porta_na_cena(raiz) is not None)
    _spec, todas = preview_mod.estado_da_raiz(raiz)
    desenhadas = [d for d in todas if sessao.mostrar_portas or d['papel'] not in preview_mod.PAPEIS_PORTA]
    check('o preview esconde a porta com Off',
          all(d['papel'] not in preview_mod.PAPEIS_PORTA for d in desenhadas))
    fotografar('portas-off', 'Portas: Off — a porta some só do preview do editor, não da cena 3D', raiz)
    resultado = bpy.ops.caffmob.armario_v2_window_toggle(alvo='PORTAS')
    check('o toggle religa', resultado == {'FINISHED'} and sessao.mostrar_portas, str(resultado))
    fotografar('portas-on', 'Portas: On — a porta volta ao preview', raiz)

    bpy.context.view_layer.objects.active = raiz
    resultado = bpy.ops.caffmob.armario_v2_gerar()
    check('Gerar pelo botão do editor', resultado == {'FINISHED'}, str(resultado))
    fotografar('gerar', 'Gerar: o armário é refeito do spec com os ajustes', raiz)

    resultado = bpy.ops.caffmob.armario_v2_window_cancelar()
    check('Cancelar restaura o estado da abertura', resultado == {'FINISHED'}, str(resultado))
    check('o Cancelar volta as 2 prateleiras',
          len(ops.divisoes_do_armario(raiz.btm_armario)) == 2)
    check('o Cancelar tira a porta (não existia na abertura)', porta_na_cena(raiz) is None)
    prat2 = objeto_por_origem(raiz, 'prat-2')
    check('a prateleira volta ao lugar (sem o arraste de 50 mm)',
          prat2 is not None and abs(prat2.location.z) < 1e-6, f'{getattr(prat2, "location", None)}')
    fotografar('cancelar', 'Cancelar: o armário volta ao estado da abertura (2 prateleiras, sem porta)', raiz)
    window.encerrar_sessao()


def ensaio_esc_descarta_e_regenera():
    """ESC com edição suja descarta E regenera (047): antes, o spec voltava mas a cena ficava com a peça
    arrastada — e reabrir o editor adotava o movimento descartado como edição externa."""
    divisoes = [vaos.Divisao('prat-1', vaos.HORIZONTAL, 's0', 250.0, vaos.MOVEL, 15.0),
                vaos.Divisao('prat-2', vaos.HORIZONTAL, 's0', 500.0, vaos.MOVEL, 15.0)]
    raiz, sessao, modal = abrir_editor(divisoes=divisoes)
    arrastar_modal(modal, 0, 522, 0, 572)
    prat2 = objeto_por_origem(raiz, 'prat-2')
    check('o arraste antes do ESC moveu a peça', prat2 is not None and abs(prat2.location.z - 0.05) < 1e-6)
    fotografar('antes-do-esc', 'Prateleira arrastada 50 mm para cima, antes do ESC', raiz, 'prat-2')
    resultado = modal.modal(bpy.context, evento('ESC', 'PRESS', 0, 572))
    check('ESC descarta e fecha', resultado == {'CANCELLED'} and window.sessao() is None, str(resultado))
    check('ESC avisa que descartou', any('descartadas' in m for _t, m in modal.relatorios),
          str(modal.relatorios))
    prat2 = objeto_por_origem(raiz, 'prat-2')
    check('o ESC regenera: a peça volta ao lugar', prat2 is not None and abs(prat2.location.z) < 1e-6,
          f'{getattr(prat2, "location", None)}')
    check('o ESC limpa os ajustes do gesto', len(raiz.btm_armario.ajustes) == 0,
          str([(a.nome, a.dz) for a in raiz.btm_armario.ajustes]))
    fotografar('depois-do-esc', 'ESC: o armário volta ao estado da abertura, regenerado', raiz)
    nova = window.JanelaSessao()
    nova.armario_root = raiz
    window.iniciar_sessao(nova)
    _mudou, info = window.sincronizar(nova, forcar=True)
    check('reabrir não adota o movimento descartado', info.get('posicoes_adotadas') in (0, None)
          and len(raiz.btm_armario.ajustes) == 0, str(info))
    fotografar('reabrir-sem-fantasma', 'Reabrir: nenhum movimento fantasma adotado', raiz)
    window.encerrar_sessao()


def ensaio_limites_sincronizacao():
    """Re-cheque honesto de cada limitação conhecida da sincronização (046)."""
    divisoes = [vaos.Divisao('prat-1', vaos.HORIZONTAL, 's0', 250.0, vaos.MOVEL, 15.0),
                vaos.Divisao('prat-2', vaos.HORIZONTAL, 's0', 500.0, vaos.MOVEL, 15.0)]

    # 1. Edição de propriedade sem callback: o depsgraph não a vê, mas o check por tique (0,1 s) sim.
    raiz, sessao, modal = abrir_editor(divisoes=divisoes)
    window.ativar_sincronizacao()
    bpy.context.view_layer.update()          # drena as atualizações pendentes da montagem...
    sessao.precisa_sincronizar = False       # ...para a bandeira começar limpa
    raiz.btm_armario.largura = 900.0         # sem callback de update: não marca o depsgraph
    check('a edição de propriedade não levanta a bandeira do handler', not sessao.precisa_sincronizar)
    alimentar_timer(modal, 1)
    check('no 1º tique (0,1 s), o check por tique vê a medida nova',
          '900' in sessao.assinatura.get('spec', '') and ops.spec_do_armario(raiz).largura == 900.0)
    fotografar('propriedade-fora-900mm', 'Largura 900 mm editada fora: o editor vê no 1º tique (0,1 s)', raiz)
    window.desativar_sincronizacao()
    window.encerrar_sessao()

    # 2. Movimento que não cabe no vão: o Gerar devolve a peça para dentro E corrige o ajuste (o spec passa
    # a dizer a verdade sobre onde a peça está — antes o ajuste ficava em 0,3 m e o próximo Gerar empurrava
    # a peça para fora de novo).
    raiz, sessao, modal = abrir_editor(divisoes=divisoes)
    arrastar_modal(modal, 0, 272, 300, 272)     # prat-1 +300 mm em X
    prat1 = objeto_por_origem(raiz, 'prat-1')
    check('o arraste para fora move a peça 300 mm em X', prat1 is not None
          and abs(prat1.location.x - 0.3) < 1e-6, f'{getattr(prat1, "location", None)}')
    fotografar('mover-para-fora-do-vao', 'Prateleira arrastada 300 mm para a direita: fora do vão', raiz, 'prat-1')
    bpy.context.view_layer.objects.active = raiz
    resultado = bpy.ops.caffmob.armario_v2_gerar()
    prat1 = objeto_por_origem(raiz, 'prat-1')        # o Gerar refaz as peças: a referência antiga morreu
    check('o Gerar devolve a peça para dentro', resultado == {'FINISHED'}
          and prat1 is not None and abs(prat1.location.x) < 1e-6, f'{getattr(prat1, "location", None)}')
    ajuste = next((a for a in raiz.btm_armario.ajustes if a.nome == prat1.name), None) if prat1 else None
    check('o Gerar corrige o ajuste para o valor clampado (objeto e spec concordam)',
          ajuste is not None and abs(ajuste.dx) < 1e-6, f'{getattr(ajuste, "dx", None)}')
    fotografar('gerar-devolve-para-dentro', 'Gerar: a peça volta para dentro do vão', raiz, 'prat-1')
    _mudou, info = window.sincronizar(sessao, forcar=True)
    prat1 = objeto_por_origem(raiz, 'prat-1')
    ajuste = next((a for a in raiz.btm_armario.ajustes if a.nome == prat1.name), None) if prat1 else None
    check('a sincronização seguinte não ressuscita o ajuste velho',
          ajuste is not None and abs(ajuste.dx) < 1e-6, f'{getattr(ajuste, "dx", None)}')
    resultado = bpy.ops.caffmob.armario_v2_gerar()
    prat1 = objeto_por_origem(raiz, 'prat-1')
    ajuste = next((a for a in raiz.btm_armario.ajustes if a.nome == prat1.name), None) if prat1 else None
    check('o 2º Gerar mantém objeto e ajuste concordando dentro do vão', resultado == {'FINISHED'}
          and prat1 is not None and abs(prat1.location.x) < 1e-6
          and ajuste is not None and abs(ajuste.dx) < 1e-6,
          f'{getattr(prat1, "location", None)} / {getattr(ajuste, "dx", None)}')
    window.encerrar_sessao()

    # 3. Duplicata sem espaço: aparece no preview, mas não é adotada — e o Gerar não a recria. As
    # prateleiras a cada 100 mm (50/150/250) não deixam 95 mm livres de nenhum lado da original
    # (VAO_LIVRE_MINIMO 80 + 15 de espessura), então a cópia no lugar não tem onde nascer junto a ela
    # (item 3: com espaço, a cópia nasce junto à original; sem espaço, recusa com aviso).
    raiz, sessao, modal = abrir_editor(
        largura=600.0, altura=400.0, profundidade=150.0,
        divisoes=[vaos.Divisao('prat-1', vaos.HORIZONTAL, 's0', 50.0, vaos.MOVEL, 15.0),
                  vaos.Divisao('prat-2', vaos.HORIZONTAL, 's0', 150.0, vaos.MOVEL, 15.0),
                  vaos.Divisao('prat-3', vaos.HORIZONTAL, 's0', 250.0, vaos.MOVEL, 15.0)])
    prat1 = objeto_por_origem(raiz, 'prat-1')
    copia = prat1.copy()
    copia.data = prat1.data.copy()
    bpy.context.scene.collection.objects.link(copia)
    copia.parent = raiz
    copia.name = 'Prateleira (cópia sem espaço)'
    copia.location.x += 0.200                   # ao lado, visível; o delta no eixo da peça continua 0
    bpy.context.view_layer.update()
    _mudou, info = window.sincronizar(sessao, forcar=True)
    check('a duplicata sem espaço não é adotada', info.get('duplicatas_adotadas') in (0, None)
          and len(ops.divisoes_do_armario(raiz.btm_armario)) == 3, str(info))
    check('a cópia sem lugar continua visível no preview',
          any(p.get('nome') == 'Prateleira (cópia sem espaço)'
              for p in preview_mod.estado_da_raiz(raiz)[1]))
    fotografar('duplicata-sem-espaco', 'Cópia fora sem vão livre: aparece no preview, mas não vira divisão', raiz)
    bpy.context.view_layer.objects.active = raiz
    resultado = bpy.ops.caffmob.armario_v2_gerar()
    check('o Gerar seguinte não recria a cópia sem lugar', resultado == {'FINISHED'}
          and 'Prateleira (cópia sem espaço)' not in bpy.data.objects)
    fotografar('gerar-remove-duplicata', 'Gerar: a cópia sem lugar some (não foi adotada)', raiz)
    window.encerrar_sessao()

    # 4. Peça apagada fora do editor: a sincronização adota a remoção — o preview já não a mostra e o Gerar
    # não a recria (a divisão sai do spec).
    raiz, sessao, modal = abrir_editor(divisoes=divisoes)
    prat1 = objeto_por_origem(raiz, 'prat-1')
    bpy.data.objects.remove(prat1, do_unlink=True)
    bpy.context.view_layer.update()
    _mudou, info = window.sincronizar(sessao, forcar=True)
    check('a sincronização adota a remoção da peça apagada fora',
          info.get('remocoes_adotadas') == 1, str(info))
    check('a remoção tira a divisão do spec',
          [d.uid for d in ops.divisoes_do_armario(raiz.btm_armario)] == ['prat-2'],
          str([d.uid for d in ops.divisoes_do_armario(raiz.btm_armario)]))
    check('o preview já não mostra a peça apagada fora',
          peca_no_preview(raiz, 'prat-1') is None, str(info))
    fotografar('peca-apagada-fora', 'Prateleira apagada fora: o preview já não a mostra (remoção adotada)', raiz)
    bpy.context.view_layer.objects.active = raiz
    resultado = bpy.ops.caffmob.armario_v2_gerar()
    check('o Gerar não recria a peça apagada fora', resultado == {'FINISHED'}
          and objeto_por_origem(raiz, 'prat-1') is None, str(resultado))
    fotografar('gerar-nao-recria-peca', 'Gerar: a peça apagada fora não volta', raiz, 'prat-1')
    window.encerrar_sessao()

    # 5. Cancelar reverte a edição externa ao estado da abertura (só adoção de posição/duplicata/remoção entra no snapshot).
    raiz, sessao, modal = abrir_editor(divisoes=divisoes)
    raiz.btm_armario.largura = 900.0
    bpy.context.view_layer.update()
    window.sincronizar(sessao, forcar=True)
    check('a medida externa aparece no editor', ops.spec_do_armario(raiz).largura == 900.0)
    fotografar('largura-externa-900', 'Largura 900 mm editada fora, vista no editor', raiz)
    resultado = bpy.ops.caffmob.armario_v2_window_cancelar()
    check('Cancelar reverte a edição externa ao estado da abertura', resultado == {'FINISHED'}
          and raiz.btm_armario.largura == 600.0, str(resultado))
    fotografar('cancelar-reverte-largura', 'Cancelar: a largura volta a 600 mm (estado da abertura)', raiz)
    window.encerrar_sessao()

    # 6. O preview ignora ajustes `removida` — corrigido (047): a peça apagada em lote some do preview.
    raiz, sessao, modal = abrir_editor(divisoes=divisoes)
    window.definir_selecao(sessao, [{'nome': 'Prateleira', 'papel': 'PRATELEIRA', 'vista': 'FRONTAL',
                                     'origem_uid': 'prat-2'}])
    quantas = window.aplicar_lote(raiz, sessao, 'APAGAR')
    check('o lote APAGAR tira a peça da cena', quantas == 1
          and objeto_por_origem(raiz, 'prat-2') is None)
    check('o preview não lista a peça apagada em lote (047)', peca_no_preview(raiz, 'prat-2') is None)
    fotografar('apagar-lote-preview', 'Apagar em lote: a peça some da cena e do preview', raiz)
    window.encerrar_sessao()

    # 7. "Adicionar gaveta" adiciona UMA gaveta avulsa (não um bloco).
    raiz, sessao, modal = abrir_editor(divisoes=divisoes)
    window.definir_selecao(sessao, [])
    itens = desenhar_menu(sessao)
    check("'Adicionar gaveta' do menu do vazio é o operador de gaveta avulsa",
          'caffmob.armario_v2_inserir_gaveta' in itens, str(itens))
    check('o bloco antigo não é mais acionado pelo menu do vazio',
          'caffmob.armario_v2_criar_bloco_gavetas' not in itens, str(itens))
    # O menu da peça também aponta para a avulsa, não para o bloco.
    window.definir_selecao(sessao, [{'nome': 'Prateleira', 'papel': 'PRATELEIRA', 'vista': 'FRONTAL',
                                     'origem_uid': 'prat-1'}])
    itens_peca = desenhar_menu(sessao)
    check("'Adicionar gaveta' do menu da peça é a avulsa",
          'caffmob.armario_v2_inserir_gaveta' in itens_peca, str(itens_peca))
    check('o bloco antigo não é mais acionado pelo menu da peça',
          'caffmob.armario_v2_criar_bloco_gavetas' not in itens_peca, str(itens_peca))
    window.encerrar_sessao()
    # Os cliques rodam num armário sem prateleiras: o vão 's0' tem ~770 mm e duas gavetas de 200 mm cabem;
    # no vão de 250 mm entre as prateleiras, a 2ª gaveta seria recusada com razão (não cabe no vão livre).
    raiz, sessao, modal = abrir_editor()
    antes = len(ops.gavetas_do_armario(raiz.btm_armario))
    bpy.context.view_layer.objects.active = raiz
    resultado = bpy.ops.caffmob.armario_v2_inserir_gaveta()
    depois = ops.gavetas_do_armario(raiz.btm_armario)
    check('1 clique em Adicionar gaveta cria exatamente 1 gaveta',
          resultado == {'FINISHED'} and len(depois) - antes == 1, f'{resultado} {len(depois) - antes}')
    check('a gaveta avulsa tem a altura do painel (vão de 200 mm, caixa de 194 mm)',
          len(depois) == 1 and depois[0].altura == 194.0, str([g.altura for g in depois]))
    frentes = [o for o in raiz.children if getattr(o, 'btm_armario_parte', None) is not None
               and o.btm_armario_parte.papel == 'FRENTE_GAVETA']
    check('1 clique gera 1 frente na cena', len(frentes) == 1, f'{len(frentes)}')
    # O despacho do operador limpa o ativo headless (igual no operador de bloco antigo): o ensaio reativa
    # a raiz antes de cada chamada, como as outras seções fazem.
    bpy.context.view_layer.objects.active = raiz
    resultado = bpy.ops.caffmob.armario_v2_inserir_gaveta()
    depois2 = ops.gavetas_do_armario(raiz.btm_armario)
    check('2 cliques criam 2 gavetas, empilhadas no vão',
          resultado == {'FINISHED'} and len(depois2) == 2, f'{resultado} {len(depois2)}')
    frentes2 = [o for o in raiz.children if getattr(o, 'btm_armario_parte', None) is not None
                and o.btm_armario_parte.papel == 'FRENTE_GAVETA']
    check('2 cliques geram 2 frentes na cena', len(frentes2) == 2, f'{len(frentes2)}')
    # Gaveta que não cabe no vão livre é recusada com aviso, sem criar nada.
    raiz.btm_armario.gaveta_altura = 5000.0
    bpy.context.view_layer.objects.active = raiz
    resultado = bpy.ops.caffmob.armario_v2_inserir_gaveta()
    check('gaveta maior que o vão livre é recusada',
          resultado == {'CANCELLED'}
          and len(ops.gavetas_do_armario(raiz.btm_armario)) == 2, str(resultado))
    fotografar('adicionar-gaveta-avulsa', 'Adicionar gaveta: nasce 1 gaveta avulsa, não um bloco', raiz)
    window.encerrar_sessao()

    # 8. Menu preto sem Girar: a seleção obsoleta tem uid vazio (047) — e não resolve para outra prateleira.
    raiz, sessao, modal = abrir_editor(divisoes=divisoes)
    clicar_modal(modal, 0, 522)                 # prat-2
    check('a seleção é a prat-2', window.uid_selecionado(sessao) == 'prat-2',
          window.uid_selecionado(sessao))
    check('com a peça válida, o menu preto traz Girar',
          'caffmob.armario_v2_window_girar' in desenhar_menu(sessao))
    ops.gravar_divisoes(raiz.btm_armario,
                        [d for d in ops.divisoes_do_armario(raiz.btm_armario) if d.uid != 'prat-2'])
    check('a origem obsoleta não resolve para outra prateleira (047)',
          window.uid_selecionado(sessao) == '', window.uid_selecionado(sessao))
    check('com a seleção obsoleta, o menu preto fica sem Girar',
          'caffmob.armario_v2_window_girar' not in desenhar_menu(sessao))
    fotografar('menu-sem-girar', 'Seleção obsoleta: o menu preto perde o Girar (uid vazio)', raiz)
    _mudou, info = window.sincronizar(sessao, forcar=True)
    check('a sincronização poda a seleção obsoleta', info.get('selecao_podada') == 1
          and not sessao.selecionados, str(info))
    window.encerrar_sessao()

    # 9. Sem toque longo: o menu branco foi removido (043) e o modal não espera nada — o PRESS arma o arraste.
    check('o toque longo não existe no modal nem na janela',
          not hasattr(ops_window.BTM_OT_ArmarioV2WindowModal, 'TOQUE_LONGO')
          and not hasattr(window, 'iniciar_toque')
          and not hasattr(menu_mod, 'ITENS_LONGO'))
    raiz, sessao, modal = abrir_editor(divisoes=divisoes)
    modal.modal(bpy.context, evento('LEFTMOUSE', 'PRESS', 0, 522))
    check('o PRESS arma o arraste na hora, sem espera', modal._drag is not None
          and modal._drag['obj'].name == 'Prateleira.001', str(modal._drag))
    modal.modal(bpy.context, evento('LEFTMOUSE', 'RELEASE', 0, 522))
    window.encerrar_sessao()


def main():
    try:
        PASTA_FRAMES.mkdir(parents=True, exist_ok=True)
        instalar_area_falsa()
        ensaio_fluxo_ponta_a_ponta()
        ensaio_esc_descarta_e_regenera()
        ensaio_limites_sincronizacao()
    except Exception:
        traceback.print_exc()
        FALHAS.append('exceção não tratada no ensaio')
    finally:
        try:
            (PASTA_FRAMES / 'frames.json').write_text(
                json.dumps(PASSOS, ensure_ascii=False, indent=2), encoding='utf-8')
        except Exception:
            traceback.print_exc()
            FALHAS.append('não consegui gravar o manifesto dos frames')
        restaurar_area()
        try:
            window.encerrar_sessao()
        except Exception:
            pass
        try:
            ops_window.unregister()
        except Exception:
            pass
        try:
            ops.unregister()
        except Exception:
            pass
        try:
            component_props.unregister()
        except Exception:
            pass
        try:
            props_mod.unregister()
        except Exception:
            pass
    if FALHAS:
        print(f'\nFALHOU: {len(FALHAS)} falha(s)', flush=True)
        sys.exit(1)
    print(f'\nOK: todos os ensaios 047 passaram ({len(PASSOS)} frames em {PASTA_FRAMES})', flush=True)


main()
