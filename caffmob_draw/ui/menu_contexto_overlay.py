"""Menu de opções persistente na viewport, no design da Biblioteca CAFF MOBI (129).

Pedido do Leonardo (2026-12-11): o menu de opções deve ter o mesmo design da Biblioteca e ficar
sempre na tela — minimizado num só canto ou aumentado quando o usuário apertar maximizar.

Mecanismo: desenho `POST_PIXEL` + clique por keymap, o mesmo caminho da Biblioteca. Um popup
(`invoke_props_dialog`) não fica na tela, não tem design próprio e some no Esc/clique fora; a
casca desenhada fica. Minimizado é uma barra no canto superior direito; maximizado cresce do
mesmo canto, com cabeçalho creme, abas em pílula e cartões — os tokens de
`library_panel/style.py`, sem inventar outro padrão.

O conteúdo é o de sempre: Estrutura (campos do L/armário/componente/importado/peça e ações),
Textura (busca, grade, domínios/escopo e aplicar) e Veio (peças, girar e definir). Campo
numérico clica e digita (Enter confirma, Esc cancela) e tem −/+; o corpo rola com a roda.
"""

import bpy  # type: ignore
import gpu  # type: ignore

from ..data.i18n import N_, tr
from ..hb_gpu_draw import get_visible_window_bounds
from ..library_panel import draw_kit as kit
from ..library_panel import style
from . import menu_contexto_core as core

ABAS = (('ESTRUTURA', N_("Estrutura")), ('TEXTURA', N_("Textura")), ('VEIO', N_("Veio")))
_handle = [None]
_keymaps = []
_mouse = {'pos': (-1, -1), 'region': 0, 'dentro': False}


class BTM_PG_MenuContextoOverlay(bpy.types.PropertyGroup):
    """Estado de sessão da casca do menu (aba, rolagem e campo em edição)."""

    aba: bpy.props.EnumProperty(name=N_("Aba"), items=tuple(
        (chave, rotulo, "") for chave, rotulo in ABAS), default='ESTRUTURA')  # type: ignore
    rolagem: bpy.props.FloatProperty(default=0.0, min=0.0)  # type: ignore
    editando: bpy.props.StringProperty(default="")  # type: ignore
    texto: bpy.props.StringProperty(default="")  # type: ignore


def _menu():
    from . import menu_contexto

    return menu_contexto


def _estado(context):
    return getattr(context.window_manager, 'btm_menu_contexto_overlay', None)


def _escala(context):
    try:
        return context.preferences.system.ui_scale or 1.0
    except AttributeError:
        return 1.0


def _limites(context):
    return get_visible_window_bounds(context.area)


def _fmt(valor, casas=1):
    texto = "{:.{}f}".format(float(valor or 0.0), casas)
    if "." in texto:
        texto = texto.rstrip("0").rstrip(".")
    return texto.replace(".", ",")


def _linha(tipo, chave, rotulo, valor="", altura=34.0, **extra):
    linha = {'tipo': tipo, 'chave': chave, 'rotulo': rotulo, 'valor': valor, 'altura': altura}
    linha.update(extra)
    return linha


def _campo(chave, rotulo, valor, unidade="mm"):
    return _linha('campo', chave, rotulo, "{} {}".format(_fmt(valor), unidade) if unidade else _fmt(valor))


def _botoes(chave, itens, altura=34.0):
    return _linha('botoes', chave, "", altura=altura, itens=itens)


def _linhas_estrutura(context, info):
    if info is None:
        return [
            _linha('secao', 'secao-vazia', tr("Nenhum objeto com opções"), altura=30.0),
            _linha('info', 'info-vazia', tr("Selecione um armário ou um componente"),
                   altura=30.0),
            _linha('info', 'info-vazia-2', tr("O menu fica aqui, minimizado ou aumentado."),
                   altura=30.0),
        ]
    linhas = []
    if info['tipo'] == 'L':
        raiz = info['raiz']
        grupo = raiz.caff_l_cabinet
        armario = raiz.btm_armario
        linhas += [
            _linha('secao', 'secao-cotas', tr("Cotas"), altura=30.0),
            _campo('campo:grupo:afastamento_parede', tr("Afastamento"), grupo.afastamento_parede),
            _campo('campo:grupo:cota_inferior', tr("Cota inferior"), grupo.cota_inferior),
            _campo('campo:grupo:cota_superior', tr("Cota superior"), grupo.cota_superior),
            _linha('secao', 'secao-dimensoes', tr("Dimensões"), altura=30.0),
            _campo('campo:grupo:largura', tr("Largura"), grupo.largura),
            _campo('campo:grupo:altura', tr("Altura"), grupo.altura),
            _campo('campo:grupo:profundidade', tr("Profundidade"), grupo.profundidade),
            _campo('campo:grupo:medida_a', tr("Medida A"), grupo.medida_a),
            _campo('campo:grupo:medida_b', tr("Medida B"), grupo.medida_b),
            _linha('secao', 'secao-portas', tr("Portas"), altura=30.0),
            _linha('alternar', 'alternar:grupo:mostrar_portas', tr("Mostrar portas"),
                   tr("Ligado") if grupo.mostrar_portas else tr("Desligado"), ativo=bool(grupo.mostrar_portas)),
            _campo('campo:grupo:abertura_portas', tr("Abertura"), grupo.abertura_portas, "°"),
            _linha('secao', 'secao-origem', tr("Origem"), altura=30.0),
            _botoes('origem', [
                ('origem:CLIQUE', tr("Clicar na viewport"), False, True),
                ('origem:QUINA_INTERNA', tr("Quina interna"), False, True),
            ]),
            _botoes('origem-2', [
                ('origem:CANTO_PAREDE', tr("Canto da parede"), False, True),
                ('origem:CURSOR_3D', tr("Cursor 3D"), False, True),
                ('origem:CENTRO', tr("Redefinir"), False, True),
            ]),
        ]
        if grupo.aviso:
            linhas.append(_linha('info', 'aviso-l', str(grupo.aviso), altura=30.0))
        from ..armario_v2 import live as live_mod

        erro = live_mod.erro_regeneracao(raiz)
        if erro:
            linhas.append(_linha('info', 'erro-l', tr("Não consegui gerar: {}").format(erro), altura=34.0))
        linhas.append(_linha('alternar', 'alternar:grupo:mostrar_avancado', tr("Avançado"),
                             tr("Aberto") if grupo.mostrar_avancado else tr("Fechado"),
                             ativo=bool(grupo.mostrar_avancado)))
        if grupo.mostrar_avancado:
            linhas += [
                _campo('campo:grupo:espessura_chapa', tr("Espessura"), grupo.espessura_chapa),
                _botoes('montagem', [('montagem:tipo', tr("Montagem: {}").format(armario.tipo_montagem),
                                      False, True)]),
                _botoes('avancado-acoes', [
                    ('operador:caffmob_draw.l_cabinet_export_json', tr("Exportar JSON"), False, True),
                    ('operador:caffmob.opcut_generate', tr("Plano de Corte"), False, True),
                ]),
            ]
    elif info['tipo'] == 'ARMARIO':
        armario = info['raiz'].btm_armario
        linhas += [
            _linha('secao', 'secao-cotas', tr("Cotas"), altura=30.0),
            _campo('campo:armario:afastamento_mm', tr("Afastamento"), armario.afastamento_mm),
            _campo('campo:armario:cota_inferior_mm', tr("Cota inferior"), armario.cota_inferior_mm),
            _campo('campo:armario:cota_superior_mm', tr("Cota superior"), armario.cota_superior_mm),
            _linha('secao', 'secao-dimensoes', tr("Dimensões"), altura=30.0),
            _campo('campo:armario:largura', tr("Largura"), armario.largura),
            _campo('campo:armario:altura', tr("Altura"), armario.altura),
            _campo('campo:armario:profundidade', tr("Profundidade"), armario.profundidade),
        ]
    elif info['tipo'] == 'IMPORTADO':
        from ..aggregates.ops_authored_leaf import folhas_de
        from ..object_library import item_io

        obj = info['objeto']
        lo, hi = item_io.world_box([obj] + list(obj.children_recursive))
        linhas += [
            _linha('secao', 'secao-importado', tr("Armário importado"), altura=30.0),
            _linha('info', 'item-importado', tr("Item: {}").format(obj.get('btm_promob_item') or '')),
            _linha('info', 'medidas-importado', tr("{} × {} × {} mm").format(
                _fmt((hi[0] - lo[0]) * 1000.0), _fmt((hi[1] - lo[1]) * 1000.0),
                _fmt((hi[2] - lo[2]) * 1000.0))),
        ]
        folhas = folhas_de(obj)
        if folhas:
            linhas.append(_linha('info', 'portas-importado', tr("{} porta(s)").format(len(folhas))))
    elif info['tipo'] == 'PECA':
        parte = getattr(info['objeto'], 'btm_armario_parte', None)
        papel = str(getattr(parte, 'papel', '') or '') if parte is not None else ''
        linhas += [
            _linha('secao', 'secao-peca', tr("Peça do armário"), altura=30.0),
            _linha('info', 'peca', tr("Peça: {} ({})").format(info['objeto'].name, papel or tr("sem papel"))),
            _linha('info', 'peca-veio', tr("Use a aba Veio para girar o veio desta peça.")),
        ]
    else:
        cena = getattr(context, 'scene', None)
        if cena is not None and not getattr(cena, 'btm_component_select', False):
            linhas.append(_linha('alternar', 'alternar:cena:btm_component_select',
                                 tr("Seleção por componente"), tr("Desligado"), ativo=False))
        from ..selection import medidas as medidas_mod

        alvo = medidas_mod.alvo(context)
        valores = medidas_mod.medidas(alvo) if alvo is not None else None
        linhas.append(_linha('secao', 'secao-medidas', tr("Medidas do componente"), altura=30.0))
        if valores is None:
            linhas.append(_linha('info', 'sem-geometria', tr("Esta peça não tem geometria para medir")))
        else:
            campos = getattr(context.scene, 'btm_medida_componente', None)
            linhas += [
                _linha('info', 'medidas', tr("{} x {} x {} mm").format(
                    _fmt(valores[0]), _fmt(valores[1]), _fmt(valores[2]))),
                _campo('campo:componente:largura', tr("Largura"), valores[0]),
                _campo('campo:componente:altura', tr("Altura"), valores[1]),
                _campo('campo:componente:profundidade', tr("Profundidade"), valores[2]),
            ]
            if campos is not None:
                linhas.append(_linha(
                    'alternar', 'alternar:componente:travar_proporcao', tr("Travar proporção"),
                    tr("Ligado") if campos.travar_proporcao else tr("Desligado"),
                    ativo=bool(campos.travar_proporcao)))
            linhas.append(_botoes('aplicar-selecao', [
                ('operador:caffmob.medida_componente_aplicar', tr("Aplicar na seleção"), False, True)]))
            linhas.append(_linha('info', 'dica-componente',
                                 tr("Editar aqui redimensiona a peça; Alt + clique escolhe só uma parte"),
                                 altura=38.0))
    if info['acoes']:
        linhas.append(_linha('secao', 'secao-acoes', tr("Ações"), altura=30.0))
        itens = [('acao:' + idname, rotulo, False, True) for _chave, idname, rotulo, _icone in info['acoes']]
        for i in range(0, len(itens), 2):
            linhas.append(_botoes('acoes-{}'.format(i), itens[i:i + 2], altura=36.0))
    return linhas


def _linhas_textura(context, info):
    menu = _menu()
    wm = context.window_manager
    escolha = wm.btm_menu_textura
    rascunho = wm.btm_finish_draft
    linhas = [
        _linha('secao', 'secao-textura', tr("Textura"), altura=30.0),
        _linha('busca', 'busca-textura', tr("Buscar textura"), escolha.busca or tr("Buscar…")),
    ]
    entradas = menu._texturas(escolha.busca, limite=12)
    if entradas:
        itens = [('textura:' + str(entrada.get('id', '')), menu._nome_curto(entrada),
                  str(entrada.get('id', '')) == escolha.item_id, True) for entrada in entradas]
        for i in range(0, len(itens), 3):
            linhas.append(_botoes('texturas-{}'.format(i), itens[i:i + 3], altura=38.0))
    else:
        linhas.append(_linha('info', 'sem-texturas', tr("Nenhuma textura com essa busca.")))
    if escolha.item_id:
        from ..texture_library import catalog as catalog_mod

        linhas.append(_linha('info', 'textura-selecionada',
                             tr("Selecionada: {}").format(catalog_mod.nome_de(escolha.item_id))))
    alvo = menu._ativo(context)
    from ..customize import finish, finish_core as fc

    dono = finish.owner_of(alvo) if alvo is not None else None
    if dono is not None and finish.tem_estrutura_papeis(dono):
        dominios = set(rascunho.domain or ())
        linhas += [
            _linha('secao', 'secao-aplicar-em', tr("Aplicar em"), altura=30.0),
            _botoes('dominios', [
                ('dominio:' + fc.INTERNAL, tr("Interno"), fc.INTERNAL in dominios, True),
                ('dominio:' + fc.EXTERNAL, tr("Externo"), fc.EXTERNAL in dominios, True),
                ('dominio:' + fc.FRONTS, tr("Frentes"), fc.FRONTS in dominios, True),
                ('dominio:' + fc.EDGE, tr("Fita"), fc.EDGE in dominios, True),
            ]),
            _botoes('dominios-atalho', [
                ('dominios:TODA', tr("Toda a peça"), False, True),
                ('dominios:FACE', tr("Somente a face"), False, True),
            ]),
            _linha('secao', 'secao-escopo', tr("Escopo"), altura=30.0),
            _botoes('escopo', [
                ('escopo:PART', tr("Peça selecionada"), rascunho.scope == 'PART', True),
                ('escopo:COMPONENT', tr("Componente"), rascunho.scope == 'COMPONENT', True),
            ]),
            _botoes('aplicar-textura', [
                ('operador:caffmob.finish_apply_draft', tr("Aplicar textura"), True,
                 rascunho.material is not None)], altura=38.0),
        ]
    else:
        linhas += [
            _linha('info', 'peca-selecionada', tr("Peça selecionada")),
            _botoes('aplicar-peca', [
                ('aplicar-peca-selecionada', tr("Aplicar na peça selecionada"), True,
                 rascunho.material is not None and alvo is not None)], altura=38.0),
        ]
    return linhas


def _linhas_veio(context, info):
    menu = _menu()
    from ..texture_library import ops_grain as ops_grain_mod

    obj = menu._ativo(context)
    pecas = menu._pecas_do_veio(info)
    linhas = [_linha('secao', 'secao-veio', tr("Veio da textura"), altura=30.0)]
    if not pecas:
        linhas.append(_linha('info', 'sem-veio', tr("Nenhuma peça com veio aqui")))
        return linhas
    for peca in pecas:
        papel = ops_grain_mod._papel(peca)
        veio = ops_grain_mod._veio_atual(peca)
        rotulo = peca.name + (" ({})".format(papel) if papel else "")
        linhas.append(_linha('veio-peca', 'veio-peca:' + peca.name, rotulo,
                             menu._rotulo_veio(veio), altura=34.0, objeto=peca.name,
                             pode_girar=veio != 'NONE'))
    parte = getattr(obj, 'btm_armario_parte', None)
    if parte is not None and hasattr(parte, 'grain_angle'):
        linhas.append(_campo('campo:parte:grain_angle', tr("Veio (graus)"), parte.grain_angle, "°"))
    linhas.append(_botoes('veio-definir', [
        ('veio:VERTICAL', tr("Vertical"), False, obj is not None),
        ('veio:HORIZONTAL', tr("Horizontal"), False, obj is not None),
        ('veio:NONE', tr("Sem veio"), False, obj is not None),
    ], altura=36.0))
    return linhas


def _linhas(context, info, aba):
    if aba == 'TEXTURA':
        return _linhas_textura(context, info)
    if aba == 'VEIO':
        return _linhas_veio(context, info)
    return _linhas_estrutura(context, info)


def modelo(context, limites=None, escala=None):
    """Modelo desenhável/clicável do menu: painel, partes e elementos com retângulos.

    O desenho e o clique leem o mesmo modelo, então o que aparece é o que clica. Os elementos do
    corpo já vêm deslocados pela rolagem; `altura_conteudo` alimenta a barra e a roda.
    """
    menu = _menu()
    estado = _estado(context)
    s = float(escala or _escala(context))
    limites = limites or _limites(context)
    minimizado = menu._ler_minimizado(context)
    obj = menu._ativo(context)
    info = menu.conteudo_menu(obj)
    aba = estado.aba if estado is not None else 'ESTRUTURA'
    linhas = [] if minimizado else _linhas(context, info, aba)
    altura_conteudo = sum(linha['altura'] for linha in linhas) * s + 16.0 * s
    altura_desejada = None
    if not minimizado:
        altura_desejada = (core.ALTURA_CABECALHO + core.ALTURA_ABAS + core.ALTURA_RODAPE) * s + altura_conteudo
    painel = core.retangulo_painel(limites, s, minimizado, altura_desejada)
    partes = core.partes_painel(painel, s, minimizado)
    elementos = []
    if minimizado:
        elementos.append({'tipo': 'maximizar', 'chave': 'maximizar', 'retangulo': painel,
                          'rotulo': tr("Menu do objeto"), 'valor': info['titulo'] if info else tr("Sem seleção")})
        return {'painel': painel, 'partes': partes, 'elementos': elementos, 'minimizado': True,
                'info': info, 'aba': aba, 'altura_conteudo': painel[3], 'escala': s}
    cab = partes['cabecalho']
    elementos.append({'tipo': 'minimizar', 'chave': 'minimizar',
                      'retangulo': (cab[0] + cab[2] - 42.0 * s, cab[1] + (cab[3] - 30.0 * s) / 2.0,
                                    30.0 * s, 30.0 * s),
                      'rotulo': tr("Minimizar"), 'valor': ""})
    for chave, retangulo in core.retangulos_abas(partes['abas'], [chave for chave, _r in ABAS], s):
        elementos.append({'tipo': 'aba', 'chave': 'aba:' + chave, 'retangulo': retangulo,
                          'rotulo': tr(dict(ABAS)[chave]), 'valor': "", 'ativo': aba == chave})
    corpo = partes['corpo']
    pad = 12.0 * s
    largura = max(0.0, corpo[2] - 2.0 * pad)
    rolagem = core.limitar_rolagem(estado.rolagem if estado is not None else 0.0,
                                   altura_conteudo, corpo[3])
    y = corpo[1] + corpo[3] - 8.0 * s + rolagem
    for linha in linhas:
        altura = linha['altura'] * s
        y -= altura
        elemento = dict(linha)
        elemento['retangulo'] = (corpo[0] + pad, y, largura, altura)
        elementos.append(elemento)
    rodape = partes['rodape']
    cena = getattr(context, 'scene', None)
    automatico = bool(getattr(cena, 'btm_menu_contexto_auto', True)) if cena is not None else True
    elementos.append({'tipo': 'alternar', 'chave': 'alternar:cena:btm_menu_contexto_auto',
                      'retangulo': (rodape[0] + pad, rodape[1] + 6.0 * s, largura, rodape[3] - 12.0 * s),
                      'rotulo': tr("Mostrar ao clicar num objeto"),
                      'valor': tr("Ligado") if automatico else tr("Desligado"), 'ativo': automatico,
                      'rodape': True})
    return {'painel': painel, 'partes': partes, 'elementos': elementos, 'minimizado': False,
            'info': info, 'aba': aba, 'altura_conteudo': altura_conteudo, 'rolagem': rolagem,
            'escala': s}


def _sub_retangulos(elemento, escala):
    """Botões dentro de uma linha de botões/campo/veio: [(chave, retângulo, rótulo, ativo, ligado)]."""
    s = escala
    x, y, w, h = elemento['retangulo']
    if elemento['tipo'] == 'botoes':
        itens = elemento.get('itens') or []
        if not itens:
            return []
        gap = 6.0 * s
        largura = (w - gap * (len(itens) - 1)) / len(itens)
        return [(chave, (x + i * (largura + gap), y + 3.0 * s, largura, h - 6.0 * s), rotulo, ativo, ligado)
                for i, (chave, rotulo, ativo, ligado) in enumerate(itens)]
    if elemento['tipo'] == 'campo':
        valor_w = min(132.0 * s, w * 0.46)
        passo_w = 28.0 * s
        valor_x = x + w - valor_w - 2.0 * passo_w - 8.0 * s
        return [
            (elemento['chave'] + ':menos', (valor_x, y + 4.0 * s, passo_w, h - 8.0 * s), "−", False, True),
            (elemento['chave'], (valor_x + passo_w + 4.0 * s, y + 4.0 * s, valor_w, h - 8.0 * s),
             elemento['valor'], False, True),
            (elemento['chave'] + ':mais',
             (valor_x + passo_w + valor_w + 8.0 * s, y + 4.0 * s, passo_w, h - 8.0 * s), "+", False, True),
        ]
    if elemento['tipo'] == 'veio-peca':
        return [(elemento['chave'] + ':girar', (x + w - 82.0 * s, y + 4.0 * s, 82.0 * s, h - 8.0 * s),
                 tr("Girar 90°"), False, bool(elemento.get('pode_girar')))]
    return []


def elemento_em(modelo_menu, px, py):
    """(elemento, subchave ou None) sob o ponto; None fora do painel."""
    if not core.dentro(px, py, modelo_menu['painel']):
        return None
    s = modelo_menu['escala']
    corpo = modelo_menu['partes'].get('corpo')
    for elemento in reversed(modelo_menu['elementos']):
        if elemento.get('rodape') or elemento['tipo'] in ('aba', 'minimizar', 'maximizar'):
            if core.dentro(px, py, elemento['retangulo']):
                return elemento, None
            continue
        if corpo is not None and not core.dentro(px, py, corpo):
            continue
        for chave, retangulo, _rotulo, _ativo, ligado in _sub_retangulos(elemento, s):
            if ligado and core.dentro(px, py, retangulo):
                return elemento, chave
        if core.dentro(px, py, elemento['retangulo']):
            return elemento, None
    return {'tipo': 'painel', 'chave': 'painel', 'retangulo': modelo_menu['painel']}, None


def _desenhar_botao(retangulo, rotulo, viewport, s, ativo=False, ligado=True, principal=False, hover=False):
    x, y, w, h = retangulo
    if principal or ativo:
        fundo = style.ACCENT if principal else style.ACCENT_TINT
    elif hover:
        fundo = style.SURFACE_HOVER
    else:
        fundo = style.SURFACE_RAISED
    kit.rect(x, y, w, h, fundo, style.RADIUS_CONTROL * s)
    if not principal:
        kit.outline(x, y, w, h, style.ACCENT if ativo else style.BORDER, viewport,
                    style.RADIUS_CONTROL * s)
    cor = style.ACCENT_INK if principal else (style.TEXT if ligado else style.TEXT_SUBTLE)
    largura = kit.width_of(rotulo, style.FONT_LABEL * s)
    kit.text_centered_y(rotulo, retangulo, x + max(5.0 * s, (w - largura) / 2.0),
                        style.FONT_LABEL * s, cor, max_w=w - 10.0 * s)


def _desenhar_elemento(context, elemento, modelo_menu, mouse, viewport):
    s = modelo_menu['escala']
    estado = _estado(context)
    x, y, w, h = elemento['retangulo']
    hover = core.dentro(mouse[0], mouse[1], elemento['retangulo'])
    tipo = elemento['tipo']
    if tipo == 'secao':
        kit.text_centered_y(elemento['rotulo'].upper(), elemento['retangulo'], x,
                            style.FONT_SMALL * s, style.TEXT_SUBTLE, max_w=w)
        kit.polyline([(x, y + 2.0 * s), (x + w, y + 2.0 * s)], style.BORDER, 1.0, viewport)
        return
    if tipo == 'info':
        kit.rect(x, y + 3.0 * s, w, h - 6.0 * s, style.SURFACE_SUNKEN, style.RADIUS_CONTROL * s)
        kit.text_centered_y(elemento['rotulo'], elemento['retangulo'], x + 10.0 * s,
                            style.FONT_LABEL * s, style.TEXT_MUTED, max_w=w - 20.0 * s)
        return
    if tipo == 'busca':
        editando = estado is not None and estado.editando == 'busca-textura'
        kit.rect(x, y + 4.0 * s, w, h - 8.0 * s, style.SURFACE_SUNKEN, style.RADIUS_CONTROL * s)
        kit.outline(x, y + 4.0 * s, w, h - 8.0 * s, style.ACCENT if editando else style.BORDER,
                    viewport, style.RADIUS_CONTROL * s)
        texto = (estado.texto + "|") if editando else elemento['valor']
        kit.icon('SEARCH', x + 8.0 * s, y + (h - 13.0 * s) / 2.0, 13.0 * s, style.TEXT_SUBTLE, viewport)
        kit.text_centered_y(texto, elemento['retangulo'], x + 28.0 * s, style.FONT_LABEL * s,
                            style.TEXT if editando or elemento['valor'] != tr("Buscar…") else style.TEXT_SUBTLE,
                            max_w=w - 38.0 * s)
        return
    if tipo == 'alternar':
        kit.rect(x, y + 3.0 * s, w, h - 6.0 * s, style.SURFACE_HOVER if hover else style.SURFACE_RAISED,
                 style.RADIUS_CONTROL * s)
        kit.outline(x, y + 3.0 * s, w, h - 6.0 * s, style.BORDER, viewport, style.RADIUS_CONTROL * s)
        kit.text_centered_y(elemento['rotulo'], elemento['retangulo'], x + 10.0 * s,
                            style.FONT_LABEL * s, style.TEXT, max_w=w - 96.0 * s)
        pill = (x + w - 76.0 * s, y + (h - 20.0 * s) / 2.0, 66.0 * s, 20.0 * s)
        kit.rect(pill[0], pill[1], pill[2], pill[3],
                 style.ACCENT_TINT if elemento.get('ativo') else style.SURFACE_SUNKEN, pill[3] / 2.0)
        kit.circle(pill[0] + 11.0 * s, pill[1] + pill[3] / 2.0, 3.5 * s,
                   style.SUCCESS if elemento.get('ativo') else style.TEXT_SUBTLE)
        kit.text_centered_y(elemento['valor'], pill, pill[0] + 20.0 * s, style.FONT_SMALL * s,
                            style.SUCCESS if elemento.get('ativo') else style.TEXT_MUTED,
                            max_w=pill[2] - 24.0 * s)
        return
    if tipo == 'campo':
        kit.text_centered_y(elemento['rotulo'], elemento['retangulo'], x + 2.0 * s,
                            style.FONT_LABEL * s, style.TEXT_MUTED, max_w=w * 0.42)
        for chave, retangulo, rotulo, _ativo, ligado in _sub_retangulos(elemento, s):
            editando = estado is not None and estado.editando == chave
            texto = (estado.texto + "|") if editando else rotulo
            _desenhar_botao(retangulo, texto, viewport, s, ativo=editando, ligado=ligado,
                            hover=core.dentro(mouse[0], mouse[1], retangulo))
        return
    if tipo == 'veio-peca':
        kit.text_centered_y(elemento['rotulo'], elemento['retangulo'], x + 2.0 * s,
                            style.FONT_LABEL * s, style.TEXT, max_w=w - 190.0 * s)
        kit.text_centered_y(elemento['valor'], elemento['retangulo'], x + w - 176.0 * s,
                            style.FONT_LABEL * s, style.TEXT_MUTED, max_w=84.0 * s)
        for chave, retangulo, rotulo, _ativo, ligado in _sub_retangulos(elemento, s):
            _desenhar_botao(retangulo, rotulo, viewport, s, ligado=ligado,
                            hover=core.dentro(mouse[0], mouse[1], retangulo))
        return
    if tipo == 'botoes':
        for chave, retangulo, rotulo, ativo, ligado in _sub_retangulos(elemento, s):
            principal = chave.startswith('operador:caffmob.finish_apply') or chave == 'aplicar-peca-selecionada'
            _desenhar_botao(retangulo, rotulo, viewport, s, ativo=ativo, ligado=ligado,
                            principal=principal and ligado,
                            hover=core.dentro(mouse[0], mouse[1], retangulo))


def desenhar():
    """Desenha a casca do menu na viewport (sempre: minimizada no canto ou aumentada)."""
    context = bpy.context
    area, region = context.area, context.region
    if area is None or area.type != 'VIEW_3D' or region is None or region.type != 'WINDOW':
        return
    if _estado(context) is None:
        return
    biblioteca = getattr(context.window_manager, 'btm_library', None)
    style.aplicar_tema(getattr(biblioteca, 'theme', 'LIGHT') if biblioteca is not None else 'LIGHT')
    modelo_menu = modelo(context)
    s = modelo_menu['escala']
    painel = modelo_menu['painel']
    x, y, w, h = painel
    mouse = _mouse['pos'] if _mouse['region'] == region.as_pointer() else (-1, -1)
    viewport = (region.width, region.height)
    try:
        kit.shadow(x, y, w, h, style.RADIUS_PANEL * s, s)
        kit.rect(x, y, w, h, style.SURFACE, style.RADIUS_PANEL * s)
        kit.outline(x, y, w, h, style.BORDER_STRONG, viewport, style.RADIUS_PANEL * s)
        cab = modelo_menu['partes']['cabecalho']
        kit.rect(cab[0] + 1.0, cab[1], cab[2] - 2.0, cab[3] - 1.0, style.SURFACE_RAISED,
                 (style.RADIUS_PANEL - 2) * s)
        kit.polyline([(cab[0], cab[1]), (cab[0] + cab[2], cab[1])], style.BORDER, 1.0, viewport)
        logo = (cab[0] + 12.0 * s, cab[1] + (cab[3] - 24.0 * s) / 2.0, 24.0 * s, 24.0 * s)
        kit.rect(logo[0], logo[1], logo[2], logo[3], style.ACCENT, 6.0 * s)
        kit.text_centered_y("M", logo, logo[0] + 7.0 * s, style.FONT_BODY * s, style.ACCENT_INK)
        info = modelo_menu['info']
        subtitulo = info['titulo'] if info else tr("Selecione um objeto")
        if info is not None and info.get('objeto') is not None:
            subtitulo = "{} · {}".format(info['titulo'], info['objeto'].name)
        kit.text(tr("Menu do objeto"), cab[0] + 46.0 * s, cab[1] + cab[3] - 20.0 * s,
                 style.FONT_TITLE * s, style.TEXT, max_w=cab[2] - 96.0 * s)
        kit.text(subtitulo, cab[0] + 46.0 * s, cab[1] + 10.0 * s, style.FONT_SMALL * s,
                 style.TEXT_MUTED, max_w=cab[2] - 96.0 * s)
        if modelo_menu['minimizado']:
            botao = (x + w - 42.0 * s, y + (h - 30.0 * s) / 2.0, 30.0 * s, 30.0 * s)
            _desenhar_botao(botao, "▢", viewport, s, hover=core.dentro(mouse[0], mouse[1], painel))
            return
        for elemento in modelo_menu['elementos']:
            if elemento['tipo'] == 'minimizar':
                _desenhar_botao(elemento['retangulo'], "−", viewport, s,
                                hover=core.dentro(mouse[0], mouse[1], elemento['retangulo']))
            elif elemento['tipo'] == 'aba':
                _desenhar_botao(elemento['retangulo'], elemento['rotulo'], viewport, s,
                                ativo=bool(elemento.get('ativo')),
                                hover=core.dentro(mouse[0], mouse[1], elemento['retangulo']))
        corpo = modelo_menu['partes']['corpo']
        anterior = gpu.state.scissor_get()
        gpu.state.scissor_test_set(True)
        gpu.state.scissor_set(int(corpo[0]), int(corpo[1]), int(max(0, corpo[2])), int(max(0, corpo[3])))
        try:
            for elemento in modelo_menu['elementos']:
                if elemento.get('rodape') or elemento['tipo'] in ('aba', 'minimizar'):
                    continue
                _desenhar_elemento(context, elemento, modelo_menu, mouse, viewport)
        finally:
            gpu.state.scissor_set(*anterior)
        if modelo_menu['altura_conteudo'] > corpo[3]:
            trilho = (corpo[0] + corpo[2] - 5.0 * s, corpo[1] + 4.0 * s, 3.0 * s, corpo[3] - 8.0 * s)
            kit.rect(trilho[0], trilho[1], trilho[2], trilho[3], style.BORDER, trilho[2] / 2.0)
            proporcao = corpo[3] / modelo_menu['altura_conteudo']
            polegar_h = max(28.0 * s, trilho[3] * proporcao)
            maximo = max(1.0, modelo_menu['altura_conteudo'] - corpo[3])
            polegar_y = trilho[1] + (trilho[3] - polegar_h) * (1.0 - modelo_menu['rolagem'] / maximo)
            kit.rect(trilho[0], polegar_y, trilho[2], polegar_h, style.ACCENT, trilho[2] / 2.0)
        rodape = modelo_menu['partes']['rodape']
        kit.polyline([(rodape[0], rodape[1] + rodape[3]), (rodape[0] + rodape[2], rodape[1] + rodape[3])],
                     style.BORDER, 1.0, viewport)
        for elemento in modelo_menu['elementos']:
            if elemento.get('rodape'):
                _desenhar_elemento(context, elemento, modelo_menu, mouse, viewport)
    finally:
        gpu.state.blend_set('NONE')


def redesenhar(context):
    for window in context.window_manager.windows:
        for area in window.screen.areas:
            if area.type == 'VIEW_3D':
                area.tag_redraw()


def _executar(idname, **props):
    namespace, nome = idname.split('.', 1)
    operador = getattr(getattr(bpy.ops, namespace, None), nome, None)
    if operador is None:
        return False
    try:
        if not operador.poll():
            return False
        operador('INVOKE_DEFAULT', **props)
        return True
    except (RuntimeError, AttributeError, TypeError):
        return False


def _alvo_campo(context, chave):
    """(objeto, atributo, fator de exibição, passo) de um campo do menu, ou None."""
    menu = _menu()
    info = menu.conteudo_menu(menu._ativo(context))
    partes = chave.split(':')
    if len(partes) != 3 or partes[0] != 'campo':
        return None
    _tipo, dono, atributo = partes
    if dono == 'grupo' and info is not None and info.get('raiz') is not None:
        return info['raiz'].caff_l_cabinet, atributo, 1.0, 1.0 if atributo == 'abertura_portas' else 10.0
    if dono == 'armario' and info is not None and info.get('raiz') is not None:
        return info['raiz'].btm_armario, atributo, 1.0, 10.0
    if dono == 'componente':
        campos = getattr(context.scene, 'btm_medida_componente', None)
        return (campos, atributo, 1000.0, 10.0) if campos is not None else None
    if dono == 'parte':
        obj = menu._ativo(context)
        parte = getattr(obj, 'btm_armario_parte', None) if obj is not None else None
        return (parte, atributo, 1.0, 5.0) if parte is not None else None
    return None


def valor_campo(context, chave):
    alvo = _alvo_campo(context, chave)
    if alvo is None:
        return None
    objeto, atributo, fator, _passo = alvo
    return float(getattr(objeto, atributo)) * fator


def definir_campo(context, chave, valor_exibido):
    alvo = _alvo_campo(context, chave)
    if alvo is None:
        return False
    objeto, atributo, fator, _passo = alvo
    try:
        setattr(objeto, atributo, float(valor_exibido) / fator)
    except (AttributeError, RuntimeError, TypeError, ValueError):
        return False
    redesenhar(context)
    return True


def _alternar(context, chave):
    menu = _menu()
    info = menu.conteudo_menu(menu._ativo(context))
    partes = chave.split(':')
    if len(partes) != 3:
        return False
    _tipo, dono, atributo = partes
    objeto = None
    if dono == 'grupo' and info is not None and info.get('raiz') is not None:
        objeto = info['raiz'].caff_l_cabinet
    elif dono == 'componente':
        objeto = getattr(context.scene, 'btm_medida_componente', None)
    elif dono == 'cena':
        objeto = context.scene
    if objeto is None or not hasattr(objeto, atributo):
        return False
    setattr(objeto, atributo, not bool(getattr(objeto, atributo)))
    return True


def aplicar_chave(context, chave):
    """Executa a chave clicada no menu. Devolve True quando o clique foi consumido."""
    menu = _menu()
    estado = _estado(context)
    if estado is None:
        return False
    if chave == 'maximizar':
        menu._gravar_minimizado(context, False)
    elif chave == 'minimizar':
        menu._gravar_minimizado(context, True)
    elif chave.startswith('aba:'):
        estado.aba = chave[4:]
        estado.rolagem = 0.0
    elif chave == 'busca-textura':
        _executar('caffmob.menu_contexto_editar', chave=chave,
                  texto=context.window_manager.btm_menu_textura.busca)
    elif chave.startswith('campo:') and chave.endswith((':menos', ':mais')):
        base, _, direcao = chave.rpartition(':')
        alvo = _alvo_campo(context, base)
        atual = valor_campo(context, base)
        if alvo is not None and atual is not None:
            definir_campo(context, base, atual + alvo[3] * (1.0 if direcao == 'mais' else -1.0))
    elif chave.startswith('campo:'):
        atual = valor_campo(context, chave)
        if atual is not None:
            _executar('caffmob.menu_contexto_editar', chave=chave, texto=_fmt(atual))
    elif chave.startswith('alternar:'):
        _alternar(context, chave)
    elif chave.startswith('acao:'):
        _executar(chave[5:])
    elif chave.startswith('operador:'):
        _executar(chave[9:])
    elif chave.startswith('origem:'):
        _executar('caffmob.origem_definir', alvo=chave[7:])
    elif chave == 'montagem:tipo':
        info = menu.conteudo_menu(menu._ativo(context))
        if info is not None and info.get('raiz') is not None:
            armario = info['raiz'].btm_armario
            itens = [item.identifier for item in armario.bl_rna.properties['tipo_montagem'].enum_items]
            if itens:
                armario.tipo_montagem = itens[(itens.index(armario.tipo_montagem) + 1) % len(itens)]
    elif chave.startswith('textura:'):
        _executar('caffmob.menu_textura_escolher', item_id=chave[8:])
    elif chave.startswith('dominio:'):
        rascunho = context.window_manager.btm_finish_draft
        dominios = set(rascunho.domain or ())
        dominio = chave[8:]
        dominios.symmetric_difference_update({dominio})
        rascunho.domain = dominios
    elif chave.startswith('dominios:'):
        _executar('caffmob.menu_textura_dominios', modo=chave[9:])
    elif chave.startswith('escopo:'):
        context.window_manager.btm_finish_draft.scope = chave[7:]
    elif chave == 'aplicar-peca-selecionada':
        wm = context.window_manager
        rascunho = wm.btm_finish_draft
        alvo = menu._ativo(context)
        if rascunho.material is not None and alvo is not None:
            _executar('caffmob.finish_apply', domains={'EXTERNAL'}, scope='PART',
                      material=rascunho.material.name, object_name=alvo.name)
    elif chave.startswith('veio-peca:') and chave.endswith(':girar'):
        nome = chave[len('veio-peca:'):-len(':girar')]
        _executar('caffmob.veio_girar', object_name=nome, scope='PECA')
    elif chave.startswith('veio:'):
        obj = menu._ativo(context)
        if obj is not None:
            _executar('caffmob.veio_definir', veio=chave[5:], object_name=obj.name, scope='PECA')
    redesenhar(context)
    return True


def clicar(context, mx, my, limites=None, escala=None):
    """Clique no menu persistente: True consumido, False para seguir para a cena."""
    modelo_menu = modelo(context, limites, escala)
    achado = elemento_em(modelo_menu, mx, my)
    if achado is None:
        return False
    elemento, subchave = achado
    chave = subchave or elemento['chave']
    if chave == 'painel':
        return True
    return aplicar_chave(context, chave)


def rolar(context, mx, my, delta, limites=None, escala=None):
    modelo_menu = modelo(context, limites, escala)
    if modelo_menu['minimizado'] or not core.dentro(mx, my, modelo_menu['partes']['corpo']):
        return False
    estado = _estado(context)
    estado.rolagem = core.limitar_rolagem(
        estado.rolagem + float(delta), modelo_menu['altura_conteudo'],
        modelo_menu['partes']['corpo'][3])
    redesenhar(context)
    return True


def _na_viewport(context):
    return (context.area is not None and context.area.type == 'VIEW_3D'
            and context.region is not None and context.region.type == 'WINDOW'
            and _estado(context) is not None)


class BTM_OT_MenuContextoClique(bpy.types.Operator):
    """Clique no menu de opções persistente"""

    bl_idname = "caffmob.menu_contexto_clique"
    bl_label = "Menu do objeto (clique)"
    bl_options = {'INTERNAL'}

    @classmethod
    def poll(cls, context):
        return _na_viewport(context)

    def invoke(self, context, event):
        if clicar(context, event.mouse_region_x, event.mouse_region_y):
            return {'FINISHED'}
        return {'PASS_THROUGH'}


class BTM_OT_MenuContextoHover(bpy.types.Operator):
    bl_idname = "caffmob.menu_contexto_hover"
    bl_label = "Menu do objeto (hover)"
    bl_options = {'INTERNAL'}

    @classmethod
    def poll(cls, context):
        return _na_viewport(context)

    def invoke(self, context, event):
        pos = (event.mouse_region_x, event.mouse_region_y)
        modelo_menu = modelo(context)
        dentro = core.dentro(pos[0], pos[1], modelo_menu['painel'])
        mudou = dentro != _mouse['dentro'] or (dentro and pos != _mouse['pos'])
        _mouse.update(pos=pos, region=context.region.as_pointer(), dentro=dentro)
        if mudou:
            context.region.tag_redraw()
        return {'PASS_THROUGH'}


class BTM_OT_MenuContextoRolar(bpy.types.Operator):
    bl_idname = "caffmob.menu_contexto_rolar"
    bl_label = "Menu do objeto (rolar)"
    bl_options = {'INTERNAL'}

    @classmethod
    def poll(cls, context):
        return _na_viewport(context)

    def invoke(self, context, event):
        passo = 54.0 * _escala(context)
        delta = -passo if event.type == 'WHEELUPMOUSE' else passo
        if rolar(context, event.mouse_region_x, event.mouse_region_y, delta):
            return {'FINISHED'}
        return {'PASS_THROUGH'}


class BTM_OT_MenuContextoBloquear(bpy.types.Operator):
    bl_idname = "caffmob.menu_contexto_bloquear"
    bl_label = "Menu do objeto (bloqueio)"
    bl_options = {'INTERNAL'}

    @classmethod
    def poll(cls, context):
        return _na_viewport(context)

    def invoke(self, context, event):
        modelo_menu = modelo(context)
        if core.dentro(event.mouse_region_x, event.mouse_region_y, modelo_menu['painel']):
            return {'FINISHED'}
        return {'PASS_THROUGH'}


class BTM_OT_MenuContextoEditar(bpy.types.Operator):
    """Digitar um campo do menu de opções (Enter confirma, Esc cancela)"""

    bl_idname = "caffmob.menu_contexto_editar"
    bl_label = "Editar campo do menu"
    bl_options = {'REGISTER', 'UNDO', 'INTERNAL'}

    chave: bpy.props.StringProperty(options={'HIDDEN'})  # type: ignore
    texto: bpy.props.StringProperty(options={'HIDDEN'})  # type: ignore

    def invoke(self, context, event):
        estado = _estado(context)
        if estado is None:
            return {'CANCELLED'}
        self.antes = self.texto
        estado.editando = self.chave
        estado.texto = self.texto
        context.window_manager.modal_handler_add(self)
        redesenhar(context)
        return {'RUNNING_MODAL'}

    def _fim(self, context, resultado):
        estado = _estado(context)
        if estado is not None:
            estado.editando = ""
            estado.texto = ""
        redesenhar(context)
        return resultado

    def _confirmar(self, context):
        estado = _estado(context)
        texto = estado.texto.strip()
        if self.chave == 'busca-textura':
            context.window_manager.btm_menu_textura.busca = texto
            return True
        try:
            valor = float(texto.replace(".", "").replace(",", ".")
                          if "," in texto and texto.count(".") else texto.replace(",", "."))
        except ValueError:
            self.report({'WARNING'}, tr("Digite um número válido"))
            return False
        return definir_campo(context, self.chave, valor)

    def modal(self, context, event):
        estado = _estado(context)
        if estado is None or estado.editando != self.chave:
            return {'CANCELLED'}
        if event.value != 'PRESS':
            return {'PASS_THROUGH'} if event.type in ('MOUSEMOVE', 'INBETWEEN_MOUSEMOVE') else {'RUNNING_MODAL'}
        if event.type in ('LEFTMOUSE', 'RIGHTMOUSE', 'MIDDLEMOUSE'):
            self._confirmar(context)
            return self._fim(context, {'FINISHED', 'PASS_THROUGH'})
        if event.type in ('WHEELUPMOUSE', 'WHEELDOWNMOUSE'):
            return {'PASS_THROUGH'}
        if event.type == 'ESC':
            if self.chave == 'busca-textura':
                context.window_manager.btm_menu_textura.busca = self.antes
            return self._fim(context, {'CANCELLED'})
        if event.type in ('RET', 'NUMPAD_ENTER'):
            if self._confirmar(context):
                return self._fim(context, {'FINISHED'})
            return {'RUNNING_MODAL'}
        if event.type == 'BACK_SPACE':
            estado.texto = "" if event.ctrl else estado.texto[:-1]
        elif event.type == 'V' and event.ctrl:
            estado.texto += context.window_manager.clipboard or ""
        elif event.unicode and event.unicode.isprintable() and not (event.ctrl or event.oskey):
            estado.texto += event.unicode
        if self.chave == 'busca-textura':
            context.window_manager.btm_menu_textura.busca = estado.texto
            estado.rolagem = 0.0
        redesenhar(context)
        return {'RUNNING_MODAL'}


classes = (BTM_PG_MenuContextoOverlay, BTM_OT_MenuContextoClique, BTM_OT_MenuContextoHover,
           BTM_OT_MenuContextoRolar, BTM_OT_MenuContextoBloquear, BTM_OT_MenuContextoEditar)
_EVENTOS = (
    (BTM_OT_MenuContextoClique.bl_idname, 'LEFTMOUSE', 'PRESS'),
    (BTM_OT_MenuContextoHover.bl_idname, 'MOUSEMOVE', 'ANY'),
    (BTM_OT_MenuContextoRolar.bl_idname, 'WHEELUPMOUSE', 'PRESS'),
    (BTM_OT_MenuContextoRolar.bl_idname, 'WHEELDOWNMOUSE', 'PRESS'),
    (BTM_OT_MenuContextoBloquear.bl_idname, 'RIGHTMOUSE', 'PRESS'),
    (BTM_OT_MenuContextoBloquear.bl_idname, 'MIDDLEMOUSE', 'PRESS'),
    (BTM_OT_MenuContextoBloquear.bl_idname, 'TRACKPADPAN', 'ANY'),
    (BTM_OT_MenuContextoBloquear.bl_idname, 'TRACKPADZOOM', 'ANY'),
)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    if not hasattr(bpy.types.WindowManager, 'btm_menu_contexto_overlay'):
        bpy.types.WindowManager.btm_menu_contexto_overlay = bpy.props.PointerProperty(  # type: ignore
            type=BTM_PG_MenuContextoOverlay)
    if _handle[0] is None:
        _handle[0] = bpy.types.SpaceView3D.draw_handler_add(desenhar, (), 'WINDOW', 'POST_PIXEL')
    wm = bpy.context.window_manager
    kc = wm.keyconfigs.addon if wm else None
    if kc is None:
        return
    from ..move_over.ops_drag import VIEW3D_MODE_KEYMAPS

    mapas = [('3D View', 'VIEW_3D')] + [(nome, 'EMPTY') for nome in VIEW3D_MODE_KEYMAPS]
    for nome, espaco in mapas:
        km = kc.keymaps.new(name=nome, space_type=espaco)
        for idname, evento, valor in _EVENTOS:
            kmi = km.keymap_items.new(idname, evento, valor,
                                      any=(evento in ('LEFTMOUSE', 'MOUSEMOVE')), head=True)
            _keymaps.append((km, kmi))


def unregister():
    for km, kmi in _keymaps:
        try:
            km.keymap_items.remove(kmi)
        except (ReferenceError, RuntimeError):
            pass
    _keymaps.clear()
    if _handle[0] is not None:
        bpy.types.SpaceView3D.draw_handler_remove(_handle[0], 'WINDOW')
        _handle[0] = None
    if hasattr(bpy.types.WindowManager, 'btm_menu_contexto_overlay'):
        delattr(bpy.types.WindowManager, 'btm_menu_contexto_overlay')
    for cls in reversed(classes):
        if cls.is_registered:
            bpy.utils.unregister_class(cls)
