"""Janela própria do construtor de armário v2 (feature 023, T001/T005/T019/T021; RN-01, RN-02, RN-06, RN-07, D-01).

Abre uma **nova janela do sistema** pelo mesmo caminho do Editor de Paredes (`canvas2d.window.open_window`: duplica a
área 3D com `screen.area_dupli` e troca o tipo da nova área para Image Editor sem imagem), e não converte a Vista 3D
do usuário.

A sessão guarda ponteiros, o instantâneo do armário para o Cancelar, o desenho do preview dividido (frontal + corte
lateral) e o estado de interface da janela: os hits do último desenho, a **seleção** (uma ou várias peças), a aba ativa
e as opções Cotas / Mostrar Portas.

Desde a Fase 7:

- os botões do painel **enfileiram** pedidos (`enfileirar`); o modal executa a fila e é quem escreve na cena (RN-02);
- o clique com Shift/Ctrl acumula peças e as ações em lote (mover, espelhar, apagar) valem para o conjunto (RN-06);
- a aba e o tamanho da janela ficam gravados **por cena**; ao abrir, a aba volta, e o tamanho é registrado para
  inspeção, porque o Blender expõe `Window.width/height` só como leitura (RN-07).
"""

import time

import bpy  # type: ignore

from ..canvas2d import window as canvas_window
from ..selection import component_select
from . import fila as fila_mod
from . import interacao
from . import preview as preview_mod
from . import selecao
from . import vaos as vaos_mod

MEMORIA_CHAVE = "caffmob_armario_v2_janela"
ABAS = ('ESTRUTURA', 'DIVISOES', 'GAVETAS', 'INTERNOS', 'PORTAS', 'DESLIZANTES', 'FUNDOS')
ABA_PADRAO = 'ESTRUTURA'
VISTAS = ('SPLIT', 'FRONTAL', 'LATERAL')
TEMAS = ('LIGHT', 'DARK')
DELTA_LOTE = 10.0           # mm por toque nas ações de mover
ARRASTE_MIN_PX = 3.0        # abaixo disso o clique continua sendo clique
TOQUE_LONGO = 4.0           # segundos com o botão pressionado até o menu abrir (RN-04)
PAPEIS_DIVISAO = ('DIVISORIA', 'PRATELEIRA')
MODOS_EDICAO = ('MOVER', 'REDIMENSIONAR', 'DUPLICAR')


def _menu_vazio():
    """Estado do menu fechado; dicionário novo por sessão (nada em atributo de classe, 028 item 2)."""
    return {'aberto': False, 'ancora': (0.0, 0.0), 'dono': '', 'acao': '', 'solta_ignorada': False,
            'pressionado': None, 'rects': (), 'disponiveis': ()}


class JanelaSessao:
    """Estado da janela própria do construtor."""

    def __init__(self):
        self.window_ptr = 0
        self.area_ptr = 0
        self.region_ptr = 0
        self.restore_area_type = None
        self._armario = None        # raiz viva; o desfazer do Blender invalida a referência
        self._armario_nome = ''
        self.snapshot = None
        self.aberto = False
        self.suja = False
        self.draw_handler = None
        self.fila = []
        self.hits = []              # retângulos das peças desenhados no preview, em pixels da região
        self.selecionado = None     # último item escolhido (compatibilidade com a barra de uma peça)
        self.selecionados = []      # itens escolhidos, na ordem do clique (RN-06)
        self.aba = ABA_PADRAO       # aba ativa da janela (persistida por cena, RN-07)
        self.mostrar_cotas = True
        self.mostrar_portas = True
        self.vista = 'SPLIT'        # SPLIT, FRONTAL ou LATERAL (toolbar do mockup)
        self.tema = 'LIGHT'         # LIGHT/DARK do preview (o chrome nativo segue o tema do Blender)
        self.apenas_laterais = False
        self.escala_frontal = 1.0
        self.escala_lateral = 1.0
        self.deslocamento_frontal = 0.0
        # Zoom e pan independentes por vista, do mockup (RF-PY-01..03): a escala calculada continua sendo a base de
        # encaixe; o zoom do usuário multiplica por cima e o pan desloca em pixels.
        self.zoom_frontal = 1.0
        self.zoom_lateral = 1.0
        self.pan_frontal = (0.0, 0.0)
        self.pan_lateral = (0.0, 0.0)
        # (029) Vistas de corte: a frontal sempre existe; planta, direita e esquerda entram e saem (RN-13).
        self.vistas_ativas = (interacao.VISTAS_OBRIGATORIA,)
        self.zoom_por_vista = {}
        self.pan_por_vista = {}
        self.vistas_rects = []      # [(vista, (x0, y0, x1, y1))] do último desenho, para o ponteiro
        self.menu = _menu_vazio()   # menu de toque longo (RF-02)
        self.edicao = None          # MOVER/REDIMENSIONAR/DUPLICAR em andamento (RF-03..RF-07)

    @property
    def armario_root(self):
        """Raiz do armário, resolvida de novo quando o desfazer do Blender derrubou a referência.

        Um Ctrl+Z (do Blender ou do botão da janela) reescreve os blocos de dados e invalida todo ponteiro `Object`
        guardado em Python: a janela inteira passava a levantar `ReferenceError: StructRNA of type Object has been
        removed` no desenho e nos operadores (achado da sessão gráfica de 2026-12-02). Guardar o nome e re-resolver
        pelo `bpy.data` mantém a sessão viva depois de desfazer e refazer.
        """
        objeto = self._armario
        if objeto is not None:
            try:
                objeto.name
                return objeto
            except ReferenceError:
                self._armario = None
        if self._armario_nome:
            self._armario = bpy.data.objects.get(self._armario_nome)
        return self._armario

    @armario_root.setter
    def armario_root(self, objeto):
        self._armario = objeto
        self._armario_nome = objeto.name if objeto is not None else ''


_sessao = [None]


def sessao():
    """Devolve a sessão ativa, ou None."""
    return _sessao[0]


def iniciar_sessao(s=None):
    """Define a sessão ativa. Se `s` for fornecido, usa esse objeto; caso contrário, cria um novo."""
    if s is not None:
        _sessao[0] = s
    else:
        _sessao[0] = JanelaSessao()
        _restaurar_estado(_sessao[0])


def persistir_estado(s):
    """Guarda no `WindowManager` as vistas ativas (T038); nada vai para o `.blend`."""
    if s is None:
        return
    wm = getattr(bpy.context, 'window_manager', None)
    grupo = getattr(wm, 'btm_armario_sessao', None) if wm is not None else None
    if grupo is not None:
        grupo.vistas_ativas = ','.join(interacao.vistas_ativas(s))


def _restaurar_estado(s):
    wm = getattr(bpy.context, 'window_manager', None)
    grupo = getattr(wm, 'btm_armario_sessao', None) if wm is not None else None
    if grupo is not None and grupo.vistas_ativas:
        interacao.definir_vistas(s, tuple(grupo.vistas_ativas.split(',')))


def encerrar_sessao():
    _sessao[0] = None


def janela_existe(context=None):
    """True quando uma janela própria do construtor está aberta **de verdade**.

    O ponteiro da área não basta: quando o usuário fecha a janela pelo botão do sistema, o Blender não devolve evento
    ao modal e a sessão fica pendurada com `area_ptr` preenchido. Enquanto isso, o `poll` de abrir recusava para
    sempre — era o estado bugado de "abrir, fechar, clicar de novo e nada acontecer" (028, item 2). Aqui a área é
    conferida na cena, então sessão órfã conta como janela fechada.
    """
    s = _sessao[0]
    if s is None or s.area_ptr == 0:
        return False
    return canvas_window.window_alive(context if context is not None else bpy.context, s)


def descartar_sessao_morta(context=None):
    """Esquece a sessão cuja janela não existe mais; devolve True quando havia uma órfã."""
    s = _sessao[0]
    if s is None or janela_existe(context):
        return False
    _sessao[0] = None
    return True


def _area_da_sessao():
    """(janela, área, região) da sessão, ou (None, None, None)."""
    return canvas_window.editor_area(bpy.context, _sessao[0])


def _desenhar_preview():
    """Callback do draw handler: desenha o preview quando a área existe."""
    s = _sessao[0]
    if s is None or s.area_ptr == 0:
        return
    _janela, area, region = _area_da_sessao()
    if area is None or region is None:
        return
    preview_mod.desenhar_preview(region, s.armario_root, area, s)
    from . import menu as menu_mod

    menu_mod.desenhar_sobreposicoes(region, s)


def open_editor(context, s):
    """Abre a janela própria do construtor. Devolve (janela, área, região) ou levanta RuntimeError."""
    alvo = "O Construtor de Armários precisa de uma janela do Blender aberta."
    janela, area, region = canvas_window.open_window(context, s, alvo)
    space = area.spaces.active
    try:
        s.draw_handler = space.draw_handler_add(_desenhar_preview, (), 'WINDOW', 'POST_PIXEL')
    except (RuntimeError, AttributeError):
        s.draw_handler = None
    aplicar_memoria(context.scene, s)
    focar_categoria(context, s)
    gravar_memoria(context.scene, s, janela)
    return janela, area, region


def focar_categoria(context, s):
    """Põe a região lateral na aba do construtor; só funciona depois do primeiro desenho (por isso o retry no timer)."""
    from . import panel_window

    _janela, area, _region = canvas_window.editor_area(context, s)
    if area is None:
        return False
    return canvas_window.focus_tab(area, panel_window.CATEGORIA)


# Memória por cena (RN-07, T021) -----------------------------------------------------------------------------------

def _memoria(scene):
    """Dicionário gravado na cena (ou vazio); só aceita os campos conhecidos."""
    dados = scene.get(MEMORIA_CHAVE) if scene is not None else None
    if dados is None:
        return {}
    try:                                     # o IDProperty da cena não é `dict`, mas tem as mesmas chaves
        return {chave: dados[chave] for chave in dados.keys()}
    except (AttributeError, TypeError, KeyError):
        return {}


def ler_memoria(scene):
    """{'aba', 'largura', 'altura'} gravados na cena; campos ausentes não aparecem."""
    dados = _memoria(scene)
    memoria = {}
    if dados.get('aba') in ABAS:
        memoria['aba'] = dados['aba']
    for campo in ('largura', 'altura'):
        valor = dados.get(campo)
        if isinstance(valor, int) and valor > 0:
            memoria[campo] = valor
    return memoria


def gravar_memoria(scene, s, janela=None):
    """Grava a aba ativa e, quando há janela, o tamanho atual — por cena."""
    if scene is None or s is None:
        return {}
    dados = {'aba': s.aba if s.aba in ABAS else ABA_PADRAO}
    janela = janela if janela is not None else _janela_da_area(s)
    if janela is not None:
        try:
            dados['largura'] = int(janela.width)
            dados['altura'] = int(janela.height)
        except (AttributeError, TypeError, ValueError):
            pass
    scene[MEMORIA_CHAVE] = dados
    return dados


def _janela_da_area(s):
    janela, _area, _region = canvas_window.editor_area(bpy.context, s)
    return janela


def aplicar_memoria(scene, s):
    """Devolve a aba gravada na cena (Estrutura quando não há histórico)."""
    if s is None:
        return ABA_PADRAO
    s.aba = ler_memoria(scene).get('aba', ABA_PADRAO)
    return s.aba


def definir_aba(context, s, aba):
    """Troca a aba ativa, redesenha e grava a escolha na cena."""
    if s is None or aba not in ABAS:
        return False
    s.aba = aba
    gravar_memoria(context.scene, s)
    _janela, area, _region = _area_da_sessao()
    if area is not None:
        area.tag_redraw()
    return True


# Seleção (RN-06, T020) ---------------------------------------------------------------------------------------------

def selecionar_no_ponto(context, s, mouse_x, mouse_y, acumular=False, componente=None):
    """Atualiza a seleção com o clique; devolve o item escolhido ou None (fora do desenho / sobre o painel).

    Com a seleção por componente ligada, o clique inscreve os descendentes do componente na sessão e destaca todos
    (RN-12); o item clicado continua sendo o ativo. Alt+clique passa `componente=False` e isenta a peça.
    """
    _janela, area, region = canvas_window.editor_area(context, s)
    if area is None or region is None:
        return None
    if not (region.x <= mouse_x < region.x + region.width and region.y <= mouse_y < region.y + region.height):
        return None
    if canvas_window.over_side_panel(area, mouse_x, mouse_y):
        return None
    itens = selecao.aplicar_clique(s.hits, mouse_x - region.x, mouse_y - region.y, s.selecionados,
                                   acumular=acumular)
    escolhido = itens[-1] if itens else None
    if componente is None:
        componente = bool(getattr(getattr(context, 'scene', None), 'btm_component_select', False))
    if escolhido is not None and componente and not acumular:
        itens = component_select.expandir_componente(s.hits, escolhido)
    s.selecionados = itens
    s.selecionado = escolhido if escolhido in itens else (itens[-1] if itens else None)
    # RF-PY-04: a peça escolhida leva para a aba coerente com o tipo dela (divisória -> Divisões, porta -> Portas).
    if s.selecionado is not None:
        aba = interacao.aba_do_papel(s.selecionado.get('papel'))
        if aba is not None:
            s.aba = aba
    area.tag_redraw()
    return s.selecionado


def vistas_da_sessao(s):
    """Vistas ligadas na sessão, sempre com a frontal (RN-13)."""
    return interacao.vistas_ativas(s) if s is not None else (interacao.VISTAS_OBRIGATORIA,)


def definir_atalho_de_vista(s, atalho):
    """Atalho da toolbar (SPLIT/FRONTAL/LATERAL) para o conjunto de vistas (data-delta §3)."""
    if s is None:
        return (interacao.VISTAS_OBRIGATORIA,)
    s.vista = atalho if atalho in VISTAS else 'SPLIT'
    ativas = interacao.atalho_de_vista(s, s.vista)
    persistir_estado(s)
    return ativas


def alternar_vista(s, vista):
    """Liga/desliga planta baixa, corte direito e corte esquerdo; a frontal não sai (RN-13)."""
    if s is None:
        return (interacao.VISTAS_OBRIGATORIA,)
    ativas = interacao.alternar_vista(s, vista)
    persistir_estado(s)
    return ativas


def vista_do_ponteiro(s, mouse_x, mouse_y=None):
    """Vista sob o ponteiro, lida dos retângulos do último desenho; sem desenho, a frontal."""
    if s is None:
        return interacao.VISTAS_OBRIGATORIA
    rects = getattr(s, 'vistas_rects', ()) or ()
    return interacao.vista_no_ponto(rects, mouse_x, mouse_y) or interacao.VISTAS_OBRIGATORIA


def _coordenada_do_mouse(event):
    """(x, y) do evento em coordenadas da região da janela."""
    _janela, _area, region = _area_da_sessao()
    if region is None:
        return float(event.mouse_x), float(event.mouse_y)
    return float(event.mouse_x - region.x), float(event.mouse_y - region.y)


def aplicar_zoom(s, mouse_x, mouse_y, passos):
    """Roda do mouse: muda o zoom **só** da vista sob o ponteiro (RF-PY-01) e devolve o zoom novo."""
    if s is None:
        return 0.0
    vista = vista_do_ponteiro(s, mouse_x, mouse_y)
    valor = interacao.definir_zoom(s, vista, interacao.zoom_atual(interacao.zoom_da_vista(s, vista), passos))
    _janela, area, _region = _area_da_sessao()
    if area is not None:
        area.tag_redraw()
    return valor


def aplicar_pan(s, x0, y0, x1, y1, mouse_y=None):
    """Arraste com o botão central: desloca a cena da vista sob o ponteiro, sem tocar nas peças (RF-PY-02)."""
    if s is None:
        return
    vista = vista_do_ponteiro(s, x1, y1 if mouse_y is None else mouse_y)
    px, py = interacao.pan_da_vista(s, vista)
    interacao.definir_pan(s, vista, (interacao.pan_atual(px, x1 - x0), interacao.pan_atual(py, y1 - y0)))
    _janela, area, _region = _area_da_sessao()
    if area is not None:
        area.tag_redraw()


def _mapa_da_estrutura(root):
    """({nome: uid da divisória/prateleira}, motivo) das chapas do armário (RN-11, D-01)."""
    if root is None or getattr(root, 'btm_armario', None) is None:
        return {}, ''
    from . import ops

    return vaos_mod.resolver_por_origem(ops.descritores_das_pecas(root), ops.divisoes_do_armario(root.btm_armario))


def uid_selecionado(s):
    """uid da divisória/prateleira do armário correspondente à peça escolhida no preview, ou ''.

    O `uid` da chapa na cena é estrutural (`raiz/PAPEL/índice`) e nunca casou com o `uid` da linha do armário — foi
    o defeito que fazia a cota responder "Selecione uma divisória" com a peça escolhida. A ligação é o campo `origem`
    (RN-11); armário antigo, sem ele, cai na ordem das chapas do mesmo papel. A peça ativa do clique é tentada
    primeiro, para a ação do conjunto valer uma vez pela peça escolhida.
    """
    if s is None or s.armario_root is None:
        return ''
    mapa, _motivo = _mapa_da_estrutura(s.armario_root)
    nomes = [item.get('nome') for item in (s.selecionados or ()) if item.get('nome')]
    ativo = (s.selecionado or {}).get('nome')
    if ativo in nomes:
        nomes.remove(ativo)
        nomes.insert(0, ativo)
    for nome in nomes:
        if nome in mapa:
            return mapa[nome]
    return ''


def recusa_da_selecao(root, s):
    """Mensagem específica quando a peça escolhida não tem mais linha na estrutura (RN-11); '' quando há."""
    if root is None or s is None:
        return ''
    nomes = {item.get('nome') for item in (s.selecionados or ()) if item.get('nome')}
    if not nomes:
        return ''
    mapa, motivo = _mapa_da_estrutura(root)
    if nomes & set(mapa):
        return ''
    from ..data.i18n import tr

    return motivo or tr("Seleção desatualizada: nenhuma peça da seleção corresponde à estrutura do armário")


def definir_selecao(s, itens):
    """Define a seleção direto pelos itens (usado pelos testes e pelo operador de seleção)."""
    s.selecionados = [item for item in itens or () if item]
    s.selecionado = s.selecionados[-1] if s.selecionados else None
    return s.selecionados


def objetos_da_selecao(root, s):
    """Objetos das peças da seleção; divisória/prateleira sem linha correspondente fica de fora (RN-11).

    A linha é resolvida por `parte.origem` (com o fallback de ordem de `vaos.resolver_por_origem`), não pelo nome
    nem pelo índice da chapa, que erravam quando a ordem das peças mudava.
    """
    if root is None or s is None:
        return []
    nomes = {item.get('nome') for item in s.selecionados if item.get('nome')}
    if not nomes:
        # Sem clique na previa, vale a selecao da cena: e o que o botao direito do viewport enxerga
        # (o menu de contexto nao passa pelo clique da previa).
        import bpy as _bpy
        nomes = {obj.name for obj in (getattr(_bpy.context, "selected_objects", None) or ())
                 if getattr(obj, "parent", None) is root}
    mapa, _motivo = _mapa_da_estrutura(root)
    alvos = []
    for filho in root.children:
        parte = getattr(filho, 'btm_armario_parte', None)
        if parte is None or filho.name not in nomes:
            continue
        if parte.papel in PAPEIS_DIVISAO and filho.name not in mapa:
            continue
        alvos.append(filho)
    return alvos


def _ajuste_de(root, obj):
    """Ajuste gravado no armário para a peça, criando-o na primeira edição (chave uid + papel + nome)."""
    armario = getattr(root, 'btm_armario', None)
    if armario is None:
        return None
    parte = obj.btm_armario_parte
    for ajuste in armario.ajustes:
        if ajuste.uid == parte.uid and ajuste.papel == parte.papel and ajuste.nome == obj.name:
            return ajuste
    ajuste = armario.ajustes.add()
    ajuste.uid, ajuste.nome, ajuste.papel = parte.uid, obj.name, parte.papel
    return ajuste


def deslocamento_da_copia(root, obj, folga_mm=20.0):
    """Deslocamento em X (metros) que deixa a cópia **ao lado** da peça, sem encostar; `None` quando não cabe.

    BUG-20261204-CHOC: a cópia nascia com 20 mm fixos em X, ou seja, praticamente **sobre** a peça original (duas
    prateleiras na mesma posição), e podia sair do vão. Agora ela anda a própria largura mais a folga, para o lado
    direito ou, se não couber, para o esquerdo; sem lugar dos dois lados, o Duplicar recusa.
    """
    from mathutils import Vector  # type: ignore
    from .spec import largura_interna
    from . import ops
    if root is None or obj is None or getattr(obj, 'type', '') != 'MESH':
        return None
    spec = ops.spec_do_armario(root)
    try:
        matriz = root.matrix_world.inverted() @ obj.matrix_world
    except (ValueError, ReferenceError):
        return None
    cantos = [(matriz @ Vector(canto)) * 1000.0 for canto in obj.bound_box]      # mm, no referencial do armário
    esquerda, direita = min(c.x for c in cantos), max(c.x for c in cantos)
    largura = direita - esquerda
    meia = largura_interna(spec) / 2.0
    passo = largura + float(folga_mm)
    if direita + passo <= meia + 1e-6:                 # cabe à direita
        return passo / 1000.0
    if esquerda - passo >= -meia - 1e-6:               # cabe à esquerda
        return -passo / 1000.0
    return None


def pode_duplicar(root, obj, folga_mm=20.0):
    """Cabe uma segunda peça inteira ao lado desta, dentro do vão interno?"""
    return deslocamento_da_copia(root, obj, folga_mm) is not None


def registrar_movimento(root, obj, dx_mm, dz_mm, dy_mm=0.0):
    """Grava no armário o deslocamento já aplicado ao objeto (arraste), para o Gerar reaplicar.

    O arraste chega em **milímetros** (a escala da prévia é mm por pixel) e o ajuste é um campo de distância do
    Blender, que guarda **metros** — o mesmo referencial da `location` das peças. Gravar milímetro no campo de
    distância punha a peça a 21 m de distância no Gerar seguinte (BUG-20261204-AJST: prateleira a 157 m de altura).
    """
    if root is None or obj is None:
        return False
    ajuste = _ajuste_de(root, obj)
    if ajuste is None:
        return False
    ajuste.removida = False
    ajuste.dx += float(dx_mm) * 0.001
    ajuste.dy += float(dy_mm) * 0.001
    ajuste.dz += float(dz_mm) * 0.001
    return True


def registrar_duplicata(root, obj):
    """Marca a peça duplicada para o Gerar recriar a cópia depois de regenerar o spec."""
    if root is None or obj is None:
        return False
    ajuste = _ajuste_de(root, obj)
    if ajuste is None:
        return False
    ajuste.duplicada = True
    return True


def aplicar_lote(root, s, acao, delta=DELTA_LOTE):
    """Aplica mover / espelhar / apagar à seleção e devolve quantas peças mudaram (RN-06).

    Mover desloca em X/Z, espelhar inverte o eixo X no lugar e apagar remove o objeto. Cada alteração fica gravada
    em `Armário v2.ajustes`, então o **Gerar** recria as peças e reaplica o ajuste (T020); Cancelar restaura o
    instantâneo com a coleção de ajustes junto.
    """
    alvos = objetos_da_selecao(root, s)
    if not alvos:
        raise ValueError("Nenhuma peça selecionada")
    if acao in ('MOVER_ESQ', 'MOVER_DIR', 'MOVER_CIMA', 'MOVER_BAIXO'):
        sinal = -1.0 if acao in ('MOVER_ESQ', 'MOVER_BAIXO') else 1.0
        eixo = 2 if acao in ('MOVER_CIMA', 'MOVER_BAIXO') else 0
        campo = 'dz' if eixo == 2 else 'dx'
        for obj in alvos:
            passo = sinal * abs(delta)
            obj.location[eixo] += passo
            ajuste = _ajuste_de(root, obj)
            if ajuste is not None:
                ajuste.removida = False
                setattr(ajuste, campo, getattr(ajuste, campo) + passo)
    elif acao == 'ESPELHAR':
        # Reflexo em torno do centro do módulo (x = 0), não do pivô do objeto: peças fora do centro (portas,
        # ferragens com deslocamento) precisam trocar de lado, e isso é loc.x = −loc.x com scale.x = −scale.x.
        for obj in alvos:
            obj.location.x = -obj.location.x
            obj.scale.x *= -1.0
            ajuste = _ajuste_de(root, obj)
            if ajuste is not None:
                ajuste.espelho_x = obj.scale.x < 0.0
    elif acao == 'APAGAR':
        for obj in alvos:
            ajuste = _ajuste_de(root, obj)
            if ajuste is not None:
                ajuste.removida = True
            bpy.data.objects.remove(obj, do_unlink=True)
        s.selecionados = []
        s.selecionado = None
    else:
        raise ValueError(f"Ação em lote desconhecida: {acao}")
    s.suja = True
    return len(alvos)


# Edição pelo núcleo (029, T016/T018) ------------------------------------------------------------------------------

def spec_da_sessao(s):
    """Spec do armário da sessão."""
    from . import ops

    return ops.spec_do_armario(s.armario_root)


def _divisoes_do_armario(root):
    from . import ops

    return ops.divisoes_do_armario(root.btm_armario)


def _gravar_divisoes(root, divisoes):
    from . import ops

    ops.gravar_divisoes(root.btm_armario, divisoes)


def _redesenhar():
    _janela, area, _region = _area_da_sessao()
    if area is not None:
        area.tag_redraw()


def cota_no_ponto(s, x, y):
    """Campo do spec (LARGURA/ALTURA/PROFUNDIDADE) da cota sob o ponto da previa, ou ''.

    A regua e clicavel como no mockup: clicar na cota abre o popup de medida com o eixo ja escolhido.
    """
    if s is None:
        return ''
    for item in getattr(s, 'cotas', ()) or ():
        x0, y0, x1, y1 = item.get('rect') or (0.0, 0.0, 0.0, 0.0)
        if x0 <= x <= x1 and y0 <= y <= y1:
            return item.get('campo') or ''
    return ''


def iniciar_toque(s, x, y, agora=None):
    """Marca o início da pressão; o menu abre quando `toque_expirou` disser que passaram 4 s (RN-04)."""
    if s is None:
        return
    s.menu['pressionado'] = {'x': float(x), 'y': float(y),
                             'desde': time.monotonic() if agora is None else float(agora)}
    s.menu['aberto'] = False


def toque_expirou(s, agora=None):
    """True quando a pressão atual passou de `TOQUE_LONGO` segundos e o menu ainda não abriu."""
    if s is None or s.menu.get('aberto'):
        return False
    pressionado = s.menu.get('pressionado')
    if not pressionado:
        return False
    agora = time.monotonic() if agora is None else float(agora)
    return agora - pressionado['desde'] >= TOQUE_LONGO


def abrir_menu(s, x=None, y=None):
    """Abre o menu de toque longo no ponto da pressão; a soltura que o abriu não ativa item (RN-04)."""
    if s is None:
        return False
    from . import menu as menu_mod

    pressionado = s.menu.get('pressionado') or {}
    ancora = (float(pressionado.get('x', 0.0) if x is None else x),
              float(pressionado.get('y', 0.0) if y is None else y))
    _janela, _area, region = _area_da_sessao()
    largura = float(region.width) if region is not None else 800.0
    altura = float(region.height) if region is not None else 600.0
    dono = uid_selecionado(s) or (s.selecionado or {}).get('nome', '')
    s.menu = _menu_vazio()
    s.menu.update({'aberto': True, 'ancora': ancora, 'dono': dono, 'solta_ignorada': True,
                   'rects': tuple(menu_mod.layout_longo(ancora, largura, altura)),
                   # Sem peça resolvida só a medida do armário vale; o resto fica desabilitado (RN-04).
                   'disponiveis': (tuple(acao for acao, _rotulo, _icone in menu_mod.ITENS_LONGO) if dono
                                   else ('MEDIDA',))})
    s.edicao = None
    _redesenhar()
    return True


def fechar_menu(s):
    """Fecha o menu sem alterar o armário."""
    if s is None:
        return
    s.menu = _menu_vazio()
    _redesenhar()


def menu_aberto(s):
    return bool(s is not None and s.menu.get('aberto'))


def iniciar_edicao(s, modo, uid=None):
    """(ok, motivo): começa MOVER/REDIMENSIONAR/DUPLICAR na peça escolhida (RN-05, RN-08, RN-10)."""
    if s is None or s.armario_root is None or modo not in MODOS_EDICAO:
        return False, ''
    uid = uid or uid_selecionado(s)
    if not uid:
        return False, ''
    root = s.armario_root
    base = _divisoes_do_armario(root)
    if modo == 'DUPLICAR':
        novas, copia, motivo = vaos_mod.duplicar(base, uid, spec_da_sessao(s), distancia=0.0)
        if copia is None:
            return False, motivo
        _gravar_divisoes(root, novas)
        s.edicao = {'modo': modo, 'uid': copia.uid, 'original': uid, 'valor': 0.0, 'campo': '',
                    'base': novas, 'antes': base, 'lado': 'dir'}
    else:
        s.edicao = {'modo': modo, 'uid': uid, 'valor': 0.0, 'campo': '', 'base': base, 'antes': base,
                    'lado': 'dir'}
        alvo = next((d for d in base if d.uid == uid), None)
        if alvo is not None:
            s.edicao['valor'] = float(alvo.espessura) if modo == 'REDIMENSIONAR' else 0.0
    s.suja = True
    _redesenhar()
    return True, ''


def _aplicar_edicao(s, novas, valor):
    """Grava as divisões do modo corrente e o valor exibido no campo inline.

    A lista de partida (`edicao['base']`) não muda: o arraste e o número digitado são sempre absolutos em relação ao
    início do gesto, e não se acumulam a cada movimento do mouse.
    """
    _gravar_divisoes(s.armario_root, novas)
    s.edicao['valor'] = round(float(valor), 3)
    s.suja = True
    _redesenhar()
    return True, ''


def editar_por_delta(s, delta_mm):
    """(ok, motivo): arraste do modo corrente — MOVER desloca, REDIMENSIONAR estica, DUPLICAR afasta (RN-03)."""
    ed = getattr(s, 'edicao', None)
    if not ed or s.armario_root is None:
        return False, ''
    espec = spec_da_sessao(s)
    if ed['modo'] == 'MOVER':
        novas, movida, motivo = vaos_mod.mover(ed['base'], espec, ed['uid'], float(delta_mm))
        if movida is None:
            return False, motivo
        if abs(float(delta_mm)) >= 1e-9:
            ed['lado'] = ('esq', 'baixo') if float(delta_mm) < 0.0 else ('dir', 'cima')
        distancias = interacao.distancias_adjacentes(novas, espec, ed['uid'])
        valor = min(distancias.values()) if distancias else 0.0
        return _aplicar_edicao(s, novas, valor)
    if ed['modo'] == 'REDIMENSIONAR':
        novas, nova, motivo = vaos_mod.redimensionar(ed['base'], espec, ed['uid'], float(delta_mm))
        if nova is None:
            return False, motivo
        return _aplicar_edicao(s, novas, nova.espessura)
    alvo = next((d for d in ed['base'] if d.uid == ed['uid']), None)
    original = next((d for d in ed['base'] if d.uid == ed.get('original')), None)
    if alvo is None or original is None:
        return False, ''
    total = max(0.0, round(float(ed['valor']) + float(delta_mm), 3))
    inicio = float(original.posicao) + float(original.espessura)
    novas, movida, motivo = vaos_mod.mover(ed['base'], espec, ed['uid'], inicio + total - float(alvo.posicao))
    if movida is None:
        return False, motivo
    return _aplicar_edicao(s, novas, movida.posicao - inicio)


def editar_por_valor(s, valor):
    """(ok, motivo): número digitado no campo inline, absoluto no modo corrente (RN-05, RN-08, RN-10)."""
    ed = getattr(s, 'edicao', None)
    if not ed or s.armario_root is None:
        return False, ''
    valor = float(valor)
    if ed['modo'] == 'REDIMENSIONAR':
        novas, nova, motivo = vaos_mod.redimensionar(ed['base'], spec_da_sessao(s), ed['uid'], valor=valor)
        if nova is None:
            return False, motivo
        return _aplicar_edicao(s, novas, nova.espessura)
    if ed['modo'] == 'DUPLICAR':
        return editar_por_delta(s, valor - float(ed['valor']))
    alvo = next((d for d in ed['base'] if d.uid == ed['uid']), None)
    if alvo is None:
        return False, ''
    espec = spec_da_sessao(s)
    distancias = interacao.distancias_adjacentes(ed['base'], espec, ed['uid'])
    lado = ed.get('lado') or 'dir'
    if lado not in distancias:
        lado = next(iter(distancias), '')
    if not lado:
        return False, ''
    if lado in ('esq', 'baixo'):
        destino = float(alvo.posicao) - distancias[lado] + valor
    else:
        destino = float(alvo.posicao) + distancias[lado] - valor
    return editar_por_delta(s, destino - float(alvo.posicao))


def digitar_valor(s, texto):
    """Digita um caractere no campo inline do modo corrente e aplica na hora."""
    ed = getattr(s, 'edicao', None)
    if not ed or texto not in '0123456789.':
        return False
    campo = (str(ed.get('campo') or '') + texto)[:8]
    if campo in ('.',):
        return False
    ed['campo'] = campo
    try:
        numero = float(campo)
    except ValueError:
        return False
    editar_por_valor(s, numero)
    return True


def apagar_digito(s):
    """Apaga o último caractere do campo inline."""
    ed = getattr(s, 'edicao', None)
    if not ed or not ed.get('campo'):
        return False
    ed['campo'] = str(ed['campo'])[:-1]
    _redesenhar()
    return True


def encerrar_edicao(s, context=None, confirmar=True):
    """(ok, avisos): solta/Enter confirma num passo de desfazer; Esc volta ao estado de partida (RN-02)."""
    ed = getattr(s, 'edicao', None)
    if not ed or s is None or s.armario_root is None:
        return True, ()
    root = s.armario_root
    s.edicao = None
    if not confirmar:
        _gravar_divisoes(root, ed['antes'])
        s.suja = True
        _redesenhar()
        return True, ()
    avisos = ()
    if root.btm_armario.gerado:
        from . import ops

        gerou, avisos = ops.gerar_armario(root, context)
        if not gerou:
            _gravar_divisoes(root, ed['antes'])
            s.suja = True
            _redesenhar()
            return False, tuple(avisos)
    s.suja = True
    try:
        bpy.ops.ed.undo_push(message="Armário: editar peça")
    except RuntimeError:
        pass
    _redesenhar()
    return True, avisos


# Fila de pedidos (RN-02, T019) -------------------------------------------------------------------------------------

def enfileirar(s, acao):
    """Acrescenta uma ação (callable ou (idname, kwargs)) à fila da sessão."""
    if s is not None:
        fila_mod.enfileirar(s.fila, acao)
        s.suja = True
    return acao


def _executar_pedido(acao):
    """Executa um pedido da fila: callable direto ou operador `grupo.nome` do `bpy.ops`."""
    if callable(acao):
        return acao()
    idname, kwargs = acao
    grupo, nome = idname.split('.', 1)
    return getattr(getattr(bpy.ops, grupo), nome)(**(kwargs or {}))


def processar_fila(s, executar=None):
    """Executa as ações enfileiradas e devolve a lista de avisos."""
    if s is None:
        return []
    return fila_mod.processar(s.fila, executar or _executar_pedido)


def close_window(s):
    """Fecha a janela própria e restaura o tipo da área (via timer, fora do modal)."""
    if s is None or s.area_ptr == 0:
        return
    if s.draw_handler is not None:
        try:
            for window in bpy.context.window_manager.windows:
                for area in window.screen.areas:
                    if area.as_pointer() == s.area_ptr:
                        space = area.spaces.active
                        space.draw_handler_remove(s.draw_handler, 'WINDOW')
                        break
        except (RuntimeError, AttributeError):
            pass
        s.draw_handler = None
    canvas_window.close_later(s.window_ptr, s.area_ptr, s.restore_area_type)


def janela_ativa(context, s):
    """A área do editor ainda existe (o usuário pode ter fechado a janela do sistema)."""
    return canvas_window.window_alive(context, s)


def register():
    """Nenhuma classe para registrar; mantido para compatibilidade com _MODULES."""
    pass


def unregister():
    """Nenhuma classe para desregistrar; mantido para compatibilidade com _MODULES."""
    pass
