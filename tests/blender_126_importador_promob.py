"""126: importador .promob — ferragens ocultas no lugar, texturas associadas, Biblioteca (2026-12-10).

Run: blender --background --factory-startup --python-exit-code 1 --python tests/blender_126_importador_promob.py

- A: a ferragem oculta dentro do balcão (dobradiça) chega com a matriz de mundo no lugar certo,
  não na origem (ELEDE: 72/72 na origem); o operador de reparo conserta um arquivo já importado
  (a prova é salvar, reabrir e medir — os importados escondem com `hide_set`, que mantém o objeto
  no grafo e a matriz gravada certa; `hide_viewport` grava a identidade).
- B: os materiais sem textura aparecem em `materiais_nao_resolvidos` com sugestão do mapa;
  o resolver aplica o branco 100% ao material de parede sem resolução (D3).
- C: o balcão importado salva na Biblioteca (categoria Armários) com .blend e .json.
- D1: o tipo de porta troca (giro → basculante 102° → correr → vidro → sem porta).
- D2: `dados_diagrama` devolve o ângulo ao vivo da fração de abertura.
- D6: a corrediça importada ganha o tipo do catálogo de ferragens e o comprimento do nome.

A miniatura do salvar-na-Biblioteca é pulada aqui (o render headless sem EGL aborta o processo,
`libEGL.so.1` ausente); as 9 miniaturas dos itens novos foram geradas com EGL e conferidas.
"""
import os
import sys
import tempfile
import traceback
from math import isclose
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _blender_env as env  # noqa: E402,F401
import _promob_sintetico as ps  # noqa: E402
from caffmob_draw.aggregates import leaf as leaf_mod  # noqa: E402
from caffmob_draw.object_library import item_io  # noqa: E402
from caffmob_draw.promob import ops  # noqa: E402
from caffmob_draw.ui import diagrama_abertura  # noqa: E402

FAILURES = []
PASTA = tempfile.mkdtemp(prefix='caffmob_126_')


def check(ok, label, detail=""):
    print(("OK   " if ok else "FALHA ") + label + (f" ({detail})" if detail and not ok else ""), flush=True)
    if not ok:
        FAILURES.append(label)


def importar(dados, nome='Cozinha 126.promob', indice=None):
    caminho = ps.gravar(os.path.join(PASTA, nome), dados)
    erro = ops.importar(caminho, indice)
    if erro is None:
        if bpy.app.timers.is_registered(ops._montar):
            bpy.app.timers.unregister(ops._montar)
        ops._montar()
    return erro, caminho


def colecao():
    return next(c for c in bpy.data.collections if c.name.startswith('Importado · '))


def obj(nome):
    return next(o for o in colecao().all_objects if o.name == nome or o.name.startswith(nome + '.'))


def perto(a, b, tol=0.001):
    return all(isclose(x, y, abs_tol=tol) for x, y in zip(a, b))


def sintese_com_dobradica_oculta():
    """O sintético com a dobradiça oculta dentro do balcão e a corrediça telescópica 500 mm."""
    dobradica = ps._item('MODULO', 'dobr_1', base=(520, 1150, 400), dim=(40, 30, 100), nome='Dobradiça',
                         visivel=False)   # caixa 1050..1150 em Y, dentro do balcão (620..1200); origem 1050
    corredica = ps._item('MODULO', 'corr_500', base=(500, 1200, 100), dim=(500, 35, 45),
                         nome='Corrediça Telescópica Simples Eco BHS 35x 500mm')
    principal = ps.ambiente_principal(filhos_balcao=[dobradica, corredica])
    return ps.zip_de(ps.entradas(principal=principal))


def ferragens_no_lugar():
    erro, _caminho = importar(sintese_com_dobradica_oculta())
    check(erro is None, "a importação do sintético 126 não dá erro", str(erro))
    balcao = obj('Balcão 600')
    dobradica = obj('Dobradiça')
    check(not dobradica.visible_get(), "a dobradiça continua oculta depois de importar")
    check(not dobradica.hide_viewport, "a dobradiça esconde com hide_set, não com hide_viewport")
    pos = tuple(dobradica.matrix_world.translation)
    check(Vector(pos).length > 0.1, "a dobradiça oculta não está na origem", str(pos))
    delta = dobradica.matrix_world.translation - balcao.matrix_world.translation
    # Origem da dobradiça (520, 1050, 400) − origem do balcão (500, 620, 0): o leitor usa o canto da caixa
    # (base − profundidade em Y), não a base — 430 mm em Y, não 50 mm.
    check(perto((delta.x, abs(delta.y), delta.z), (0.02, 0.43, 0.40)),
          "a dobradiça está 20/430/400 mm do balcão", str(tuple(round(v, 3) for v in delta)))
    # A prova do arquivo: salvar, reabrir e medir — a matriz avaliada tem que estar no .blend.
    salvo = os.path.join(PASTA, 'importado_126.blend')
    bpy.ops.wm.save_as_mainfile(filepath=salvo)
    bpy.ops.wm.open_mainfile(filepath=salvo)
    bpy.context.view_layer.update()
    dobradica = next(o for o in bpy.data.objects if o.name.startswith('Dobradiça'))
    balcao = next(o for o in bpy.data.objects if o.name.startswith('Balcão 600'))
    check(Vector(dobradica.matrix_world.translation).length > 0.1,
          "depois de salvar e reabrir, a dobradiça continua no lugar",
          str(tuple(round(v, 3) for v in dobradica.matrix_world.translation)))
    delta = dobradica.matrix_world.translation - balcao.matrix_world.translation
    check(perto((delta.x, abs(delta.y), delta.z), (0.02, 0.43, 0.40)),
          "depois de reabrir, a dobradiça está 20/430/400 mm do balcão",
          str(tuple(round(v, 3) for v in delta)))


def reparo_de_arquivo_quebrado():
    """Um arquivo salvo pelo importador antigo (hide_viewport) reabre com a dobradiça na origem;
    o reparo a devolve ao lugar e converte o esconderijo para hide_set, que grava certo."""
    erro, _caminho = importar(sintese_com_dobradica_oculta(), nome='Quebrado 126.promob')
    check(erro is None, "a importação do sintético quebrado não dá erro", str(erro))
    # Simula o arquivo antigo: a dobradiça passa para o esconderijo antigo e o arquivo é gravado —
    # o Blender grava a identidade para objetos com hide_viewport (provado com um cubo parentado).
    dobradica = obj('Dobradiça')
    dobradica.hide_set(False)
    dobradica.hide_viewport = True
    salvo = os.path.join(PASTA, 'quebrado_126.blend')
    bpy.ops.wm.save_as_mainfile(filepath=salvo)
    bpy.ops.wm.open_mainfile(filepath=salvo)
    bpy.context.view_layer.update()
    dobradica = next(o for o in bpy.data.objects if o.name.startswith('Dobradiça'))
    check(Vector(dobradica.matrix_world.translation).length < 0.001,
          "sem a correção, a dobradiça reaberta está na origem (o bug)",
          str(tuple(round(v, 3) for v in dobradica.matrix_world.translation)))
    bpy.ops.caffmob.promob_reparar_matrizes()
    balcao = next(o for o in bpy.data.objects if o.name.startswith('Balcão 600'))
    delta = dobradica.matrix_world.translation - balcao.matrix_world.translation
    check(perto((delta.x, abs(delta.y), delta.z), (0.02, 0.43, 0.40)),
          "o reparo devolve a dobradiça para 20/430/400 mm do balcão",
          str(tuple(round(v, 3) for v in delta)))
    check(not dobradica.hide_viewport and not dobradica.visible_get(),
          "o reparo converte o esconderijo para hide_set")
    # E a conversão segura: salvar de novo e reabrir mantém o lugar.
    salvo2 = os.path.join(PASTA, 'reparado_126.blend')
    bpy.ops.wm.save_as_mainfile(filepath=salvo2)
    bpy.ops.wm.open_mainfile(filepath=salvo2)
    bpy.context.view_layer.update()
    dobradica = next(o for o in bpy.data.objects if o.name.startswith('Dobradiça'))
    check(Vector(dobradica.matrix_world.translation).length > 0.1,
          "depois do reparo, salvar e reabrir mantém a dobradiça no lugar",
          str(tuple(round(v, 3) for v in dobradica.matrix_world.translation)))


def texturas_e_parede():
    nao_resolvidos = ops.materiais_nao_resolvidos(bpy.context)
    nomes = [n for n, _u, _a, _c, _o in nao_resolvidos]
    check(any('não resolvido' in n for n in nomes),
          "os materiais sem textura aparecem na lista", str(nomes))
    # O material de parede sem resolução vira branco 100% (D3): cria a parede e resolve.
    mat = bpy.data.materials.new('Importado · Acabamento do modelo (não resolvido)')
    mat.use_nodes = True
    bpy.ops.mesh.primitive_cube_add(location=(5, 5, 1))
    parede = bpy.context.active_object
    parede.name = 'Parede teste'
    parede['caffmob_tipo'] = 'parede'
    parede.data.materials.append(mat)
    antes = [n for n, _u, _a, _c, _o in ops.materiais_nao_resolvidos(bpy.context)]
    check('Importado · Acabamento do modelo (não resolvido)' in antes,
          "a parede sem resolução está na lista", str(antes))
    bpy.ops.caffmob.promob_resolver_texturas()
    bsdf = next(n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    cor = tuple(round(v, 2) for v in bsdf.inputs['Base Color'].default_value[:3])
    check(perto(cor, (1.0, 1.0, 1.0), tol=0.02), "o resolver deixa a parede 100% branca", str(cor))


def salvar_na_biblioteca():
    balcao = next(o for o in bpy.data.objects if o.name.startswith('Balcão 600'))
    bpy.context.view_layer.objects.active = balcao
    balcao.select_set(True)
    miniatura = item_io.thumbnail
    item_io.thumbnail = lambda *args: False   # o render headless sem EGL aborta; a miniatura já foi provada
    try:
        resultado = bpy.ops.caffmob.promob_salvar_na_biblioteca(nome='Balcão teste 126')
    finally:
        item_io.thumbnail = miniatura
    check(resultado == {'FINISHED'}, "salvar o balcão importado na Biblioteca", str(resultado))
    pasta = item_io.user_dir()
    achados = list(Path(pasta).rglob('balcao-teste-126*.blend'))   # new_item_id acrescenta sufixo aleatório
    check(bool(achados), "o .blend do balcão está na pasta do usuário", pasta)
    achados_json = list(Path(pasta).rglob('balcao-teste-126*.json'))
    check(bool(achados_json), "o manifesto do balcão está na pasta do usuário")


def tipo_de_porta_e_diagrama():
    balcao = next(o for o in bpy.data.objects if o.name.startswith('Balcão 600'))
    porta = next(o for o in balcao.children_recursive if o.name.startswith('Porta'))
    leaf_mod.make_leaf(porta, balcao, motion='SWING', hinge='LEFT', max_angle=90.0)
    bpy.context.view_layer.objects.active = porta
    check(bpy.ops.caffmob_draw.porta_tipo(tipo='BASCULANTE') == {'FINISHED'},
          "trocar a porta para basculante")
    check(porta.btm_aggregate.hinge == 'TOP' and isclose(porta.btm_aggregate.max_angle, 102.0),
          "basculante: eixo em cima, 102°", f"{porta.btm_aggregate.hinge} {porta.btm_aggregate.max_angle}")
    check(bpy.ops.caffmob_draw.porta_tipo(tipo='CORRER') == {'FINISHED'}, "trocar a porta para correr")
    check(porta.btm_aggregate.motion == 'SLIDE', "correr: movimento SLIDE", porta.btm_aggregate.motion)
    check(bpy.ops.caffmob_draw.porta_tipo(tipo='VIDRO', cor_vidro='BRONZE') == {'FINISHED'},
          "trocar a porta para vidro bronze")
    check(porta.get('btm_vidro_cor') == 'BRONZE' and porta.get('btm_vidro_perfil_mm') == 45.0,
          "vidro: cor bronze e perfil 45 mm", str(dict(porta)))
    dados = diagrama_abertura.dados_diagrama(porta)
    check(dados['movimento'] == 'SLIDE', "o diagrama lê o movimento atual", dados['movimento'])
    leaf_mod.apply_fraction(porta, 0.5)
    bpy.context.view_layer.update()
    check(isclose(diagrama_abertura.dados_diagrama(porta)['fracao'], 0.5),
          "o diagrama acompanha a fração de abertura")
    nome_porta = porta.name
    check(bpy.ops.caffmob_draw.porta_tipo(tipo='SEM_PORTA') == {'FINISHED'}, "remover a porta")
    check(nome_porta not in bpy.data.objects, "sem porta: a porta saiu da cena")


def corredica_com_dados():
    corredica = next(o for o in bpy.data.objects if 'Corrediça' in o.name)
    check(corredica.get('btm_ferragem') == 'TELESCOPICA', "a corrediça ganha o tipo do catálogo",
          str(corredica.get('btm_ferragem')))
    check(corredica.get('btm_ferragem_comprimento_mm') == 500, "a corrediça ganha os 500 mm do nome",
          str(corredica.get('btm_ferragem_comprimento_mm')))


def main():
    try:
        ferragens_no_lugar()
        reparo_de_arquivo_quebrado()
        texturas_e_parede()
        salvar_na_biblioteca()
        tipo_de_porta_e_diagrama()
        corredica_com_dados()
    except Exception:
        traceback.print_exc()
        FAILURES.append('exceção: ' + traceback.format_exc(limit=1).strip().splitlines()[-1])
    print(f"126: {len(FAILURES)} falha(s): {FAILURES}", flush=True)
    raise SystemExit(1 if FAILURES else 0)


main()
