"""Teste da galeria integral (032, Pacote E), sem janela.

    blender --background --factory-startup --python tests/blender_042_galeria_catalogo.py

O catálogo com 85 armários e as 9 abas (113 itens, 92 implementados); o preset traduz o modelo
(altura por modelo, deslizante, canto, misto, bifold, basculante, dupla-face, nicho vazado); cada
entrada nova monta um módulo válido no construtor v2, com a geometria certa (vão cego, perna em L,
porta diagonal, folhas deslizantes/bifold/basculante, portas traseiras, LED do vazado); os tampos e
componentes entram como peças avulsas fora de armário; a gola vertical e a borda de alumínio passam
pelas props até o BOM.
"""

import os
import sys
import traceback
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _blender_env as env  # noqa: E402
from caffmob_draw.armario_v2 import bom as bom_mod  # noqa: E402
from caffmob_draw.armario_v2 import catalogo_galeria  # noqa: E402
from caffmob_draw.armario_v2 import galeria_v2, ops  # noqa: E402
from caffmob_draw.armario_v2 import led as led_mod  # noqa: E402
from caffmob_draw.armario_v2 import puxadores as puxadores_mod  # noqa: E402

FAILURES = []


def check(name, ok, detail=""):
    print(("OK   " if ok else "FALHA ") + name, detail, flush=True)
    if not ok:
        FAILURES.append(name)


def pecas(root):
    return [filho for filho in root.children if getattr(filho, 'btm_armario_parte', None) is not None]


def papeis(root):
    return sorted(item.btm_armario_parte.papel for item in pecas(root))


def por_papel(root, papel):
    return [item for item in pecas(root) if item.btm_armario_parte.papel == papel]


def por_nome(root, texto):
    return [item for item in pecas(root) if texto in item.name]


def caixa(obj):
    """(mínimo, máximo) da malha em metros no referencial do armário (o objeto nasce na origem)."""
    xs = [canto[0] for canto in obj.bound_box]
    ys = [canto[1] for canto in obj.bound_box]
    zs = [canto[2] for canto in obj.bound_box]
    return (min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs))


def caixa_mundo(obj):
    """(mínimo, máximo) da malha em metros no referencial do mundo.

    A ferragem importada (dobradiça) não tem os vértices assados: a malha fica na origem local e o
    objeto carrega a posição no `location` — o `bound_box` sozinho diria sempre (0, 0, 0).
    """
    from mathutils import Vector
    cantos = [obj.matrix_world @ Vector(canto) for canto in obj.bound_box]
    xs = [canto.x for canto in cantos]
    ys = [canto.y for canto in cantos]
    zs = [canto.z for canto in cantos]
    return (min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs))


def armarios(context):
    return [obj for obj in context.scene.objects if obj.get('btm_armario_v2_root')]


def script():
    ctx = bpy.context
    env.clean_scene()
    ctx.scene.cursor.location = (0.0, 0.0, 0.0)

    # Catálogo e índice das 9 abas.
    todos = galeria_v2.modelos('')
    check("catálogo tem 85 armários", len(todos) == 85, f"{len(todos)} modelos")
    grupos = galeria_v2.catalogo(ctx)
    total_coz = sum(len(itens) for itens in grupos.values())
    check("linha COZ tem 78 modelos (15 antigos + 63 novos)", total_coz == 78, f"{total_coz} modelos")
    check("índice das 9 abas: 113 itens, 92 implementados",
          catalogo_galeria.total_itens() == 113 and catalogo_galeria.total_implementados() == 92,
          f"{catalogo_galeria.total_itens()}/{catalogo_galeria.total_implementados()}")
    rotulos = {modelo.id: modelo.label for modelo in todos}
    check("rótulos sem abreviações (CR/Ct/Sup por extenso)",
          rotulos.get('gaveteiro_ct_4g_950') == 'Gaveteiro de Canto 4 gavetas 950'
          and rotulos.get('sup_baixo_cr_esq_800') == 'Superior Baixo Canto Reto esquerdo 800'
          and rotulos.get('sup_baixo_obliquo_1p_400') == 'Superior Baixo oblíquo 1 porta 400',
          f"{rotulos.get('gaveteiro_ct_4g_950')} / {rotulos.get('sup_baixo_cr_esq_800')}")

    # P0 — só dados: altos 1P 300/400/600 e gaveteiro Ct 950.
    for modelo_id, largura in (('aereo_1p_300', 300.0), ('aereo_1p_400', 400.0),
                               ('aereo_1p_600', 600.0)):
        dados = galeria_v2.preset(ctx, galeria_v2.modelo_por_id(modelo_id))
        check(f"alto {modelo_id} tem a largura do JSON", abs(dados['largura'] - largura) < 0.5,
              str(dados['largura']))
    painel = galeria_v2.preset(ctx, galeria_v2.modelo_por_id('gaveteiro_ct_4g_950'))
    check("gaveteiro Ct 4G 950 tem 4 gavetas e layout de 4 iguais",
          painel['gavetas'] == 4 and painel['layout'] == 'GAVETAS_4', painel['layout'])
    ct, gerou, _avisos = galeria_v2.inserir(ctx, 'gaveteiro_ct_4g_950')
    check("gaveteiro Ct 4G 950 monta com 4 gavetas",
          ct is not None and gerou and len(ct.btm_armario.gavetas) == 4,
          str(len(ct.btm_armario.gavetas) if ct else '?'))
    ilha, gerou, _avisos = galeria_v2.inserir(ctx, 'ilha_2p_800')
    check("ilha 2P 800 monta como balcão de 800 com 2 portas",
          ilha is not None and gerou and abs(ilha.btm_armario.largura - 800.0) < 0.5
          and ilha.btm_armario.porta_folhas == 2, str(ilha.btm_armario.largura if ilha else '?'))

    # P1 — altura por modelo (Sup Baixos 400, Sup Altos 1050).
    baixo = galeria_v2.preset(ctx, galeria_v2.modelo_por_id('sup_baixo_l_esq_800'))
    alto = galeria_v2.preset(ctx, galeria_v2.modelo_por_id('sup_alto_cr_esq_800'))
    check("altura por modelo: Sup Baixo 400 e Sup Alto 1050",
          abs(baixo['altura'] - 400.0) < 0.5 and abs(alto['altura'] - 1050.0) < 0.5,
          f"{baixo['altura']} / {alto['altura']}")
    sup, gerou, _avisos = galeria_v2.inserir(ctx, 'sup_baixo_l_esq_800')
    check("Sup Baixo nasce com 400 mm de altura",
          sup is not None and gerou and abs(sup.btm_armario.altura - 400.0) < 0.5,
          str(sup.btm_armario.altura if sup else '?'))

    # P1 — 2P Correr 1200: deslizante ligada, 2 folhas, nenhuma porta de abrir.
    correr = galeria_v2.preset(ctx, galeria_v2.modelo_por_id('aereo_correr_2p_1200'))
    check("preset do correr liga a deslizante", correr['deslizante'] is True
          and correr['folhas'] == 0, f"deslizante={correr['deslizante']} folhas={correr['folhas']}")
    desl, gerou, _avisos = galeria_v2.inserir(ctx, 'aereo_correr_2p_1200')
    check("correr 2P monta gerado com 2 folhas e sem porta",
          desl is not None and gerou and len(por_papel(desl, 'FOLHA')) == 2
          and not por_papel(desl, 'PORTA'), str(papeis(desl) if desl else '?'))
    check("correr tem a deslizante ativa no armário",
          desl is not None and desl.btm_armario.deslizante_ativa
          and desl.btm_armario.deslizante_folhas == 2, "")

    # P2 — CR: vão cego com painel fixo e 1 folha na zona aberta.
    cr, gerou, _avisos = galeria_v2.inserir(ctx, 'canto_cr_esq_950')
    cegas = por_nome(cr, "Porta cega") if cr is not None else []
    portas = por_papel(cr, 'PORTA') if cr is not None else []
    check("CR esquerdo monta gerado com painel cego + 1 porta",
          cr is not None and gerou and len(cegas) == 1 and len(portas) == 2,
          f"cegas={len(cegas)} portas={len(portas)}")
    if cr is not None and portas:
        (x0, _y0, _z0), (_x1, _y1, _z1) = caixa(cegas[0])
        (px0, _py0, _pz0), (_px1, _py1, _pz1) = caixa(
            next(obj for obj in portas if "cega" not in obj.name))
        check("CR: painel cego cobre a zona de 350 mm e a porta começa depois dele",
              abs(x0 + 0.46) < 0.01 and abs(px0 + 0.11) < 0.01, f"cego x0={x0:.3f} porta x0={px0:.3f}")
        check("CR usa a dobradiça de 95° (canto falso)",
              cr.btm_armario.dobradica_angulo == '95', cr.btm_armario.dobradica_angulo)

    # P2 — L: footprint com a segunda perna para trás e porta lateral.
    ele, gerou, _avisos = galeria_v2.inserir(ctx, 'canto_l_esq_950')
    laterais = por_nome(ele, "Porta lateral") if ele is not None else []
    ymax = 0.0
    if ele is not None:
        for obj in pecas(ele):
            (_a, _b, _c), (_d, y_max, _f) = caixa(obj)
            ymax = max(ymax, y_max)
    check("L esquerdo monta gerado com porta lateral e perna para trás",
          ele is not None and gerou and len(laterais) == 1 and ymax > 0.3,
          f"laterais={len(laterais)} y_max={ymax:.3f}")
    check("L esquerdo tem 1 folha na frente + porta lateral",
          ele is not None and len(por_papel(ele, 'PORTA')) == 2,
          str(len(por_papel(ele, 'PORTA')) if ele else '?'))
    ele2, gerou, _avisos = galeria_v2.inserir(ctx, 'canto_l_2p_esq_950')
    check("L 2P esquerdo tem 2 folhas na frente + porta lateral",
          ele2 is not None and gerou and len(por_papel(ele2, 'PORTA')) == 3,
          str(len(por_papel(ele2, 'PORTA')) if ele2 else '?'))

    # P2 — Oblíquo: porta diagonal e lateral encurtada no chanfro.
    obl, gerou, _avisos = galeria_v2.inserir(ctx, 'canto_obliquo_2p_900')
    diagonais = por_nome(obl, "Porta diagonal") if obl is not None else []
    check("oblíquo 2P monta gerado com porta diagonal",
          obl is not None and gerou and len(diagonais) == 1,
          f"diagonais={len(diagonais)}")
    if obl is not None:
        lateral_esq = next((obj for obj in por_papel(obl, 'LATERAL')
                            if caixa(obj)[0][0] < -0.4), None)
        (_lx0, ly0, _lz0), (_lx1, _ly1, _lz1) = caixa(lateral_esq) if lateral_esq else ((0, 0, 0), (0, 0, 0))
        esperado_y0 = -(obl.btm_armario.profundidade - 300.0) / 1000.0
        check("oblíquo: lateral do chanfro começa 300 mm depois da frente",
              lateral_esq is not None and abs(ly0 - esperado_y0) < 0.01,
              f"y0={ly0:.3f} esperado={esperado_y0:.3f}")
    ajust, gerou, _avisos = galeria_v2.inserir(ctx, 'canto_obliquo_1p_ajust_900')
    testas = por_nome(ajust, "Testa de ajuste") if ajust is not None else []
    check("oblíquo com testa monta a testa de ajuste de 30 mm",
          ajust is not None and gerou and len(testas) == 1
          and abs((caixa(testas[0])[1][0] - caixa(testas[0])[0][0]) - 0.03) < 0.001,
          f"testas={len(testas)}")
    # Oblíquo 1P 400 mm (Leonardo, 2026-12-04): largura padrão 400 mm nos três Sup.
    obl1p, gerou, _avisos = galeria_v2.inserir(ctx, 'sup_baixo_obliquo_1p_400')
    diagonais1p = por_nome(obl1p, "Porta diagonal") if obl1p is not None else []
    check("oblíquo 1P 400 monta gerado com porta diagonal e 400 mm de largura e altura",
          obl1p is not None and gerou and len(diagonais1p) == 1
          and abs(obl1p.btm_armario.largura - 400.0) < 0.5
          and abs(obl1p.btm_armario.altura - 400.0) < 0.5,
          f"diagonais={len(diagonais1p)}")

    # P2 — Bifold 2P/3P: folhas articuladas.
    bif, gerou, _avisos = galeria_v2.inserir(ctx, 'aereo_bifold_2p_800')
    check("bifold 2P monta com 2 folhas articuladas",
          bif is not None and gerou and len(por_nome(bif, "Folha bifold")) == 2,
          str(len(por_nome(bif, "Folha bifold")) if bif else '?'))
    bif3, gerou, _avisos = galeria_v2.inserir(ctx, 'aereo_bifold_3p_1000')
    check("bifold 3P monta com 3 folhas articuladas",
          bif3 is not None and gerou and len(por_nome(bif3, "Folha bifold")) == 3,
          str(len(por_nome(bif3, "Folha bifold")) if bif3 else '?'))

    # P2 — Basculante + pistão: 3 gavetas em cima, folha basculante embaixo.
    basc, gerou, _avisos = galeria_v2.inserir(ctx, 'aereo_basculante_3gav_1b_800')
    check("basculante monta com 3 frentes de gaveta e 1 folha basculante",
          basc is not None and gerou and len(por_papel(basc, 'FRENTE_GAVETA')) == 3
          and len(por_nome(basc, "Porta basculante")) == 1,
          str(papeis(basc) if basc else '?'))
    check("basculante tem o pistão ligado no armário",
          basc is not None and basc.btm_armario.pistao and basc.btm_armario.basculante, "")

    # P2 — Misto lado a lado (Leonardo, 2026-12-04): 4 gavetas na coluna da direita, 1 porta na da
    # esquerda, as duas em altura inteira, separadas por uma divisória.
    misto, gerou, _avisos = galeria_v2.inserir(ctx, 'aereo_misto_1p_4g_400')
    check("misto 1P+4G monta com 4 frentes de gaveta e 1 porta",
          misto is not None and gerou and len(por_papel(misto, 'FRENTE_GAVETA')) == 4
          and len(por_papel(misto, 'PORTA')) == 1,
          str(papeis(misto) if misto else '?'))
    if misto is not None:
        (gx0, _gy0, gz0), (gx1, _gy1, gz1) = caixa(por_papel(misto, 'FRENTE_GAVETA')[0])
        (dx0, _dy0, dz0), (dx1, _dy1, dz1) = caixa(por_papel(misto, 'PORTA')[0])
        check("misto: as gavetas ficam à direita da porta",
              gx0 > dx1, f"gaveta x0={gx0:.3f} porta x1={dx1:.3f}")
        check("misto: porta e gavetas ocupam a altura inteira (lado a lado, não empilhado)",
              gz0 < dz1 and dz0 < gz1, f"gaveta z={gz0:.3f}..{gz1:.3f} porta z={dz0:.3f}..{dz1:.3f}")
        divisorias = por_papel(misto, 'DIVISORIA')
        check("misto: uma divisória separa as colunas",
              len(divisorias) == 1, f"{len(divisorias)} divisórias")

    # P2 — Misto: o lado é uma opção (Leonardo, 2026-12-04) — as duas opções existem, o padrão é
    # gavetas à direita e a escolha sobrevive ao Gerar.
    if misto is not None:
        check("misto: o preset traz o lado padrão (gavetas à direita)",
              galeria_v2.preset(ctx, galeria_v2.modelo_por_id('aereo_misto_1p_4g_400'))['misto_lado']
              == 'DIREITA' and misto.btm_armario.misto_lado == 'DIREITA',
              str(misto.btm_armario.misto_lado))
        misto.btm_armario.misto_lado = 'ESQUERDA'
        gerou, _avisos = ops.gerar_armario(misto, ctx)
        check("misto: trocar o lado para gavetas à esquerda regenera",
              gerou, str(_avisos))
        (gx0, _gy0, gz0), (gx1, _gy1, gz1) = caixa(por_papel(misto, 'FRENTE_GAVETA')[0])
        (dx0, _dy0, dz0), (dx1, _dy1, dz1) = caixa(por_papel(misto, 'PORTA')[0])
        check("misto: com o lado trocado, as gavetas ficam à esquerda da porta",
              gx1 < dx0, f"gaveta x1={gx1:.3f} porta x0={dx0:.3f}")
        check("misto: com o lado trocado, porta e gavetas ocupam a altura inteira",
              gz0 < dz1 and dz0 < gz1, f"gaveta z={gz0:.3f}..{gz1:.3f} porta z={dz0:.3f}..{dz1:.3f}")
        divisorias = por_papel(misto, 'DIVISORIA')
        check("misto: com o lado trocado, uma divisória separa as colunas",
              len(divisorias) == 1, f"{len(divisorias)} divisórias")
        if divisorias:
            (vx0, _vy0, _vz0), (vx1, _vy1, _vz1) = caixa(divisorias[0])
            check("misto: com o lado trocado, a divisória fica entre as gavetas e a porta",
                  gx1 <= vx0 + 0.001 and vx1 <= dx0 + 0.001,
                  f"gaveta x1={gx1:.3f} div={vx0:.3f}..{vx1:.3f} porta x0={dx0:.3f}")
        check("misto: o lado escolhido fica gravado no armário",
              misto.btm_armario.misto_lado == 'ESQUERDA',
              str(misto.btm_armario.misto_lado))

    # P2 — Misto: a dobradiça da porta é uma opção (Leonardo, 2026-12-04) — o padrão segue a
    # dobradiça do armário e a escolha entre borda externa e divisória vale nos dois lados. Aqui o
    # misto está virado (gavetas à esquerda, porta à direita): no padrão a dobradiça fica na borda
    # da divisória, como hoje. A ferragem usa `caixa_mundo` (a malha importada carrega a posição no
    # `location`, não nos vértices).
    if misto is not None:
        ctx.view_layer.update()
        (dx0, _dy0, _dz0), (dx1, _dy1, _dz1) = caixa(por_papel(misto, 'PORTA')[0])
        dobs = por_nome(misto, "Dobradiça")
        check("misto: o preset traz a dobradiça padrão (segue a do armário)",
              galeria_v2.preset(ctx, galeria_v2.modelo_por_id('aereo_misto_1p_4g_400'))['misto_dobradica']
              == 'PADRAO' and misto.btm_armario.misto_dobradica == 'PADRAO',
              str(misto.btm_armario.misto_dobradica))
        check("misto: no padrão, a dobradiça fica na borda da divisória (como hoje)",
              len(dobs) >= 1 and all(abs(caixa_mundo(d)[0][0] - dx0) < 0.05 for d in dobs),
              f"{len(dobs)} dobradiças")
        misto.btm_armario.misto_dobradica = 'EXTERNA'
        gerou, _avisos = ops.gerar_armario(misto, ctx)
        ctx.view_layer.update()
        (dx0, _dy0, _dz0), (dx1, _dy1, _dz1) = caixa(por_papel(misto, 'PORTA')[0])
        dobs = por_nome(misto, "Dobradiça")
        check("misto: com a dobradiça na borda externa, ela fica na borda externa da porta",
              gerou and len(dobs) >= 1 and all(abs(caixa_mundo(d)[1][0] - dx1) < 0.05 for d in dobs),
              f"{len(dobs)} dobradiças")
        misto.btm_armario.misto_dobradica = 'DIVISORIA'
        gerou, _avisos = ops.gerar_armario(misto, ctx)
        ctx.view_layer.update()
        (dx0, _dy0, _dz0), (dx1, _dy1, _dz1) = caixa(por_papel(misto, 'PORTA')[0])
        dobs = por_nome(misto, "Dobradiça")
        check("misto: com a dobradiça junto à divisória, ela volta para a borda da divisória",
              gerou and len(dobs) >= 1 and all(abs(caixa_mundo(d)[0][0] - dx0) < 0.05 for d in dobs),
              f"{len(dobs)} dobradiças")
        misto.btm_armario.misto_dobradica = 'PADRAO'
        gerou, _avisos = ops.gerar_armario(misto, ctx)
        ctx.view_layer.update()
        (dx0, _dy0, _dz0), (dx1, _dy1, _dz1) = caixa(por_papel(misto, 'PORTA')[0])
        dobs = por_nome(misto, "Dobradiça")
        check("misto: de volta ao padrão, a dobradiça fica como hoje (dobradiça do armário)",
              gerou and len(dobs) >= 1 and all(abs(caixa_mundo(d)[0][0] - dx0) < 0.05 for d in dobs),
              f"{len(dobs)} dobradiças")

    # P2 — Ilha dupla-face 4P: 2 portas na frente e 2 atrás, sem fundo.
    dupla, gerou, _avisos = galeria_v2.inserir(ctx, 'ilha_4p_dupla_face_800')
    portas_dupla = por_papel(dupla, 'PORTA') if dupla is not None else []
    tras = [obj for obj in portas_dupla if caixa(obj)[0][1] >= -0.001] if dupla is not None else []
    frente = [obj for obj in portas_dupla if caixa(obj)[0][1] < -0.001] if dupla is not None else []
    check("dupla-face monta com 4 portas (2 na frente, 2 atrás) e sem fundo",
          dupla is not None and gerou and len(portas_dupla) == 4 and len(tras) == 2
          and len(frente) == 2 and not por_papel(dupla, 'FUNDO'),
          f"portas={len(portas_dupla)} trás={len(tras)} frente={len(frente)}")

    # P2 — Ilha vazada com LED: nicho passante, sem fundo e sem portas, com o sistema LED do Pacote D.
    vazado, gerou, _avisos = galeria_v2.inserir(ctx, 'ilha_vazado_led')
    colecao = bpy.data.collections.get(led_mod.nome_colecao(vazado)) if vazado is not None else None
    check("vazado monta como nicho com LED, sem fundo e sem portas",
          vazado is not None and gerou and vazado.btm_armario.nicho
          and vazado.btm_armario.led_ativo and not por_papel(vazado, 'FUNDO')
          and not por_papel(vazado, 'PORTA'),
          str(papeis(vazado) if vazado else '?'))
    check("vazado cria o sistema LED (perfil, difusor e luz)",
          colecao is not None and len(colecao.objects) >= 3,
          f"{len(colecao.objects) if colecao else 0} objetos")

    # P1 — Gola/Cava vertical e borda de alumínio passam pelas props até o BOM.
    balcao, gerou, _avisos = galeria_v2.inserir(ctx, 'balcao_2p')
    balcao.btm_armario.puxador = 'GOLA'
    balcao.btm_armario.puxador_orientacao = 'VERTICAL'
    balcao.btm_armario.borda_aluminio = True
    gerou2, _avisos2 = ops.gerar_armario(balcao, ctx)
    spec = ops.spec_do_armario(balcao)
    itens = puxadores_mod.itens(spec, [800.0, 800.0])
    linhas = bom_mod.acessorios(spec)
    check("gola vertical gera e vai para o BOM como perfil gola vertical",
          gerou2 and itens and 'vertical' in itens[0]['name']
          and any(linha['code'] == 'BORDA_ALUMINIO' for linha in linhas),
          f"{itens} / {[linha['code'] for linha in linhas]}")
    borda = next((linha for linha in linhas if linha['code'] == 'BORDA_ALUMINIO'), None)
    check("borda de alumínio é perfil nos 4 lados, filete 4 mm, meia-esquadria 45°",
          borda is not None and '4 lados' in borda['name'] and 'filete 4 mm' in borda['name']
          and 'meia-esquadria 45' in borda['name'], borda['name'] if borda else '?')
    # Gola Vertical 2L (Imagem 9): perfil nos DOIS lados verticais — o dobro do perfil no BOM.
    balcao.btm_armario.puxador_orientacao = 'VERTICAL_2L'
    gerou2, _avisos2 = ops.gerar_armario(balcao, ctx)
    spec = ops.spec_do_armario(balcao)
    itens = puxadores_mod.itens(spec, [800.0, 800.0])
    check("gola vertical 2L vai para o BOM com o dobro do perfil (2 lados)",
          gerou2 and itens and 'vertical nos 2 lados' in itens[0]['name']
          and abs(itens[0]['quantity'] - 3.2) < 0.01, f"{itens}")
    # Estilo da frente passa pelas props até o spec: Lisa é diferente da Reta.
    balcao.btm_armario.frente_estilo = 'LISA'
    gerou2, _avisos2 = ops.gerar_armario(balcao, ctx)
    spec = ops.spec_do_armario(balcao)
    check("estilo da frente passa pelas props até o spec (Lisa, diferente da Reta)",
          gerou2 and spec.frente_estilo == 'LISA', spec.frente_estilo)
    balcao.btm_armario.frente_estilo = 'COLONIAL_02'
    gerou2, _avisos2 = ops.gerar_armario(balcao, ctx)
    spec = ops.spec_do_armario(balcao)
    check("estilo perfilado (Colonial 02) é válido no spec — o relevo geométrico é P3",
          gerou2 and spec.frente_estilo == 'COLONIAL_02', spec.frente_estilo)
    # Pistão do basculante é Blum Aventos HK/HL (Leonardo, 2026-12-04).
    spec_basc = ops.spec_do_armario(basc)
    linhas_basc = bom_mod.acessorios(spec_basc)
    pistao = next((linha for linha in linhas_basc if linha['code'] == 'PISTAO_BASCULANTE'), None)
    check("pistão do basculante é Blum Aventos HK/HL",
          pistao is not None and 'Aventos HK/HL' in pistao['name'], pistao['name'] if pistao else '?')

    # Peças avulsas: tampo linear, componente e tampo em L (2 peças), fora de armário.
    antes = len(armarios(ctx))
    resultado = bpy.ops.caffmob.armario_v2_peca_avulsa_inserir(peca='tampo_linear')
    tampo = ctx.view_layer.objects.active
    check("tampo linear avulso nasce com 1200 × 600 × 18 mm",
          resultado == {'FINISHED'} and tampo is not None
          and abs(tampo.dimensions.x - 1.2) < 0.005 and abs(tampo.dimensions.y - 0.6) < 0.005
          and abs(tampo.dimensions.z - 0.018) < 0.002 and len(armarios(ctx)) == antes,
          f"{resultado} {tuple(round(v, 3) for v in tampo.dimensions) if tampo else '?'}")
    resultado = bpy.ops.caffmob.armario_v2_peca_avulsa_inserir(peca='componente_linear')
    comp = ctx.view_layer.objects.active
    check("componente linear avulso nasce com 2100 × 18 × 100 mm",
          resultado == {'FINISHED'} and comp is not None
          and abs(comp.dimensions.x - 2.1) < 0.005 and abs(comp.dimensions.y - 0.018) < 0.002
          and abs(comp.dimensions.z - 0.1) < 0.005,
          f"{resultado} {tuple(round(v, 3) for v in comp.dimensions) if comp else '?'}")
    nomes = {obj.name for obj in ctx.scene.objects}
    resultado = bpy.ops.caffmob.armario_v2_peca_avulsa_inserir(peca='tampo_l')
    novos = [obj for obj in ctx.scene.objects if obj.name not in nomes]
    check("tampo em L avulso nasce em 2 peças",
          resultado == {'FINISHED'} and len(novos) == 2, f"{resultado} {len(novos)} peças")
    # Tampos "Rec" / Duplo / Diag 2 / Curvo (tabelas transcritas — Imagem 7).
    nomes = {obj.name for obj in ctx.scene.objects}
    resultado = bpy.ops.caffmob.armario_v2_peca_avulsa_inserir(peca='tampos_linear_duplo')
    novos = [obj for obj in ctx.scene.objects if obj.name not in nomes]
    dims = sorted(tuple(round(v, 3) for v in obj.dimensions) for obj in novos)
    check("tampo linear duplo nasce em 2 chapas (preparo 1200×600 + refeição 1200×300)",
          resultado == {'FINISHED'} and len(novos) == 2
          and dims == [(1.2, 0.3, 0.018), (1.2, 0.6, 0.018)], f"{resultado} {dims}")
    resultado = bpy.ops.caffmob.armario_v2_peca_avulsa_inserir(peca='tampos_l_rec')
    tampo_rec = ctx.view_layer.objects.active
    check("tampo em L com recorte nasce em 1 prisma 1200×900×18 (chanfro no vértice interno)",
          resultado == {'FINISHED'} and tampo_rec is not None
          and abs(tampo_rec.dimensions.x - 1.2) < 0.005 and abs(tampo_rec.dimensions.y - 0.9) < 0.005
          and abs(tampo_rec.dimensions.z - 0.018) < 0.002,
          f"{resultado} {tuple(round(v, 3) for v in tampo_rec.dimensions) if tampo_rec else '?'}")
    resultado = bpy.ops.caffmob.armario_v2_peca_avulsa_inserir(peca='tampos_curvo_cant_esq')
    curvo = ctx.view_layer.objects.active
    check("tampo curvo canto esquerdo nasce com 1200×600×18 mm",
          resultado == {'FINISHED'} and curvo is not None
          and abs(curvo.dimensions.x - 1.2) < 0.005 and abs(curvo.dimensions.y - 0.6) < 0.005
          and abs(curvo.dimensions.z - 0.018) < 0.002,
          f"{resultado} {tuple(round(v, 3) for v in curvo.dimensions) if curvo else '?'}")
    resultado = bpy.ops.caffmob.armario_v2_peca_avulsa_inserir(peca='tampos_diag_dir_2')
    diag2 = ctx.view_layer.objects.active
    check("tampo diagonal 2 nasce com 1200×600×18 mm",
          resultado == {'FINISHED'} and diag2 is not None
          and abs(diag2.dimensions.x - 1.2) < 0.005 and abs(diag2.dimensions.y - 0.6) < 0.005
          and abs(diag2.dimensions.z - 0.018) < 0.002,
          f"{resultado} {tuple(round(v, 3) for v in diag2.dimensions) if diag2 else '?'}")
    # Componentes curvos (Imagem 8): Canto Curvo e Cant Curva são peças diferentes.
    resultado = bpy.ops.caffmob.armario_v2_peca_avulsa_inserir(peca='componentes_canto_curvo')
    canto_curvo = ctx.view_layer.objects.active
    check("componente canto curvo nasce com 600×600×100 mm",
          resultado == {'FINISHED'} and canto_curvo is not None
          and abs(canto_curvo.dimensions.x - 0.6) < 0.005
          and abs(canto_curvo.dimensions.y - 0.6) < 0.005
          and abs(canto_curvo.dimensions.z - 0.1) < 0.005,
          f"{resultado} {tuple(round(v, 3) for v in canto_curvo.dimensions) if canto_curvo else '?'}")
    resultado = bpy.ops.caffmob.armario_v2_peca_avulsa_inserir(peca='componentes_cant_curva')
    cant_curva = ctx.view_layer.objects.active
    check("componente cant curva nasce com 150×150×100 mm (peça diferente do canto curvo)",
          resultado == {'FINISHED'} and cant_curva is not None
          and abs(cant_curva.dimensions.x - 0.15) < 0.005
          and abs(cant_curva.dimensions.y - 0.15) < 0.005
          and abs(cant_curva.dimensions.z - 0.1) < 0.005,
          f"{resultado} {tuple(round(v, 3) for v in cant_curva.dimensions) if cant_curva else '?'}")
    antes = len(armarios(ctx))
    recusa = bpy.ops.caffmob.armario_v2_peca_avulsa_inserir(peca='nao_existe')
    check("peça avulsa desconhecida recusa sem criar nada",
          recusa == {'CANCELLED'} and len(armarios(ctx)) == antes, str(recusa))

    check("todas as raízes criadas estão geradas",
          all(obj.btm_armario.gerado for obj in armarios(ctx)),
          str([(obj.name, obj.btm_armario.gerado) for obj in armarios(ctx)]))


try:
    script()
except Exception:
    traceback.print_exc()
    FAILURES.append("exceção no roteiro")

print(f"blender_042_galeria_catalogo: {'OK' if not FAILURES else 'FALHAS: ' + ', '.join(FAILURES)}", flush=True)
os._exit(1 if FAILURES else 0)
