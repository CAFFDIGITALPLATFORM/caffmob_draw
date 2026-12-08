"""Editor sem peças fantasma: o preview só mostra peças que existem na cena (097).

Relato do Leonardo (2026-12-08, vídeo): ao editar um armário, o editor mostrava peças que não estão
no outliner nem no viewport — parecia guardar uma cópia desativada do armário. Causa provada: não há
cópia desativada nenhuma (o instantâneo é texto JSON, e não há objeto escondido); o preview desenhava as
peças do spec mesmo sem objeto na cena, e a sincronização nunca adotava a remoção da peça apagada antes
de abrir — na primeira sincronização `vistos` é vazio e a assinatura gravada já não tem a peça, então o
fantasma ficava no spec para sempre. Antes da correção: abrir o editor num armário com 4 divisões no spec
e 1 prateleira na cena mostrava 4 prateleiras no preview, com 0 remoções adotadas em 2 syncs.

Roda em Blender 5.2 e 5.3, de dentro de tests/:
    blender --background --factory-startup --python-exit-code 1 --python tests/blender_097_editor_sem_fantasma.py
"""

import sys
import traceback
from pathlib import Path

import bpy  # type: ignore

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import _blender_env as env  # noqa: E402, F401

from caffmob_draw.armario_v2 import build, ops, preview as preview_mod, vaos, window  # noqa: E402
from caffmob_draw.armario_v2 import props as props_mod  # noqa: E402
from caffmob_draw.selection import component_props  # noqa: E402

FALHAS = []


def registrar_propriedades():
    if not hasattr(bpy.types.Object, "btm_armario"):
        props_mod.register()
    if not hasattr(bpy.types.Scene, "btm_component_select"):
        component_props.register()


def check(nome, ok, detalhe=''):
    print(('OK   ' if ok else 'FALHA') + f' {nome}' + (f' — {detalhe}' if detalhe and not ok else ''), flush=True)
    if not ok:
        FALHAS.append(nome)


def montar_armario(n_prateleiras):
    """Aéreo 600 x 800 x 150 com porta de giro e N prateleiras, gerado."""
    registrar_propriedades()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    cena = bpy.context.scene
    cena.btm_component_select = True
    raiz = build.criar_raiz(cena)
    armario = raiz.btm_armario
    armario.largura = 600.0
    armario.altura = 800.0
    armario.profundidade = 150.0
    armario.lateral_esq_ativa = True
    armario.lateral_dir_ativa = True
    armario.base_inf_ativa = True
    armario.base_sup_ativa = True
    armario.fundo_ativo = True
    armario.porta_ativa = True
    armario.porta_folhas = 1
    armario.corredica_comprimento = 100.0
    divisoes = [vaos.Divisao(f"div-{i}", vaos.HORIZONTAL, 's0', 150.0 * (i + 1),
                             vaos.MOVEL, 15.0) for i in range(n_prateleiras)]
    ops.gravar_divisoes(armario, divisoes)
    ops.semear_contrato(cena, forcar=True)
    gerou, avisos = ops.gerar_armario(raiz, bpy.context)
    check('armário gerado', gerou, '; '.join(avisos))
    return raiz


def abrir_sessao(raiz):
    sessao = window.JanelaSessao()
    sessao.armario_root = raiz
    window.iniciar_sessao(sessao)
    sessao.snapshot = ops.snapshot_de(raiz)
    return sessao


def prateleiras_na_cena(raiz, papel='PRATELEIRA'):
    return [o for o in raiz.children
            if getattr(o, 'btm_armario_parte', None) is not None
            and o.btm_armario_parte.papel == papel]


def contar(raiz, sessao):
    """(prateleiras no preview, prateleiras na cena, divisões no spec, peças no preview)."""
    identidades = sessao.identidades_abertura if sessao is not None else None
    _spec, pecas = preview_mod.estado_da_raiz(raiz, identidades)
    prats = [p for p in pecas if p['papel'] == 'PRATELEIRA']
    return len(prats), len(prateleiras_na_cena(raiz)), len(ops.divisoes_do_armario(raiz.btm_armario)), len(pecas)


def escondidos(raiz):
    return [o.name for o in raiz.children if o.hide_get() or o.hide_viewport or o.hide_render]


def main():
    # A — o caso do vídeo: 3 prateleiras apagadas com o editor fechado.
    raiz = montar_armario(4)
    check('A gerado com 4 prateleiras na cena', len(prateleiras_na_cena(raiz)) == 4)
    check('A nenhuma cópia desativada guardada', escondidos(raiz) == [], ', '.join(escondidos(raiz)))
    for obj in prateleiras_na_cena(raiz)[:3]:
        bpy.data.objects.remove(obj, do_unlink=True)
    check('A cena ficou com 1 prateleira', len(prateleiras_na_cena(raiz)) == 1)
    sessao = abrir_sessao(raiz)
    mudou, info = window.sincronizar(sessao, forcar=True)
    check('A 1a sync adota as 3 remoções', info.get('remocoes_adotadas') == 3, str(info))
    n_prev, n_cena, n_div, n_pecas = contar(raiz, sessao)
    check('A preview mostra 1 prateleira', n_prev == 1, f'preview={n_prev}')
    check('A cena tem 1 prateleira', n_cena == 1, f'cena={n_cena}')
    check('A spec ficou com 1 divisão', n_div == 1, f'divisoes={n_div}')
    check('A editor e cena concordam (0 fantasmas)', n_prev == n_cena)
    check('A ferragens continuam no preview',
          any((p.get('ferragem') or '') == 'DOBRADICA'
              for p in preview_mod.estado_da_raiz(raiz, sessao.identidades_abertura)[1]),
          'dobradiças sumiram do preview')
    mudou, _info = window.sincronizar(sessao, forcar=True)
    check('A 2a sync não faz nada', mudou is False)
    n_prev, n_cena, n_div, _n = contar(raiz, sessao)
    check('A depois da 2a sync continua 1/1/1', (n_prev, n_cena, n_div) == (1, 1, 1),
          f'{n_prev}/{n_cena}/{n_div}')
    window.encerrar_sessao()

    # B — controle: editor aberto antes de apagar (comportamento antigo, tem que continuar).
    raiz = montar_armario(4)
    sessao = abrir_sessao(raiz)
    window.sincronizar(sessao, forcar=True)
    for obj in prateleiras_na_cena(raiz)[:3]:
        bpy.data.objects.remove(obj, do_unlink=True)
    mudou, info = window.sincronizar(sessao, forcar=True)
    check('B sync adota as 3 remoções', info.get('remocoes_adotadas') == 3, str(info))
    n_prev, n_cena, n_div, _n = contar(raiz, sessao)
    check('B editor e cena concordam', (n_prev, n_cena, n_div) == (1, 1, 1), f'{n_prev}/{n_cena}/{n_div}')
    window.encerrar_sessao()

    # C — trabalho novo na sessão não é apagado nem escondido.
    raiz = montar_armario(1)
    sessao = abrir_sessao(raiz)
    window.sincronizar(sessao, forcar=True)
    divs = ops.divisoes_do_armario(raiz.btm_armario)
    ops.gravar_divisoes(raiz.btm_armario,
                        divs + [vaos.Divisao("nova-1", vaos.HORIZONTAL, 's0', 600.0, vaos.MOVEL, 15.0)])
    n_prev, n_cena, n_div, _n = contar(raiz, sessao)
    check('C preview mostra a prateleira nova', (n_prev, n_div) == (2, 2), f'{n_prev}/{n_div}')
    mudou, info = window.sincronizar(sessao, forcar=True)
    check('C sync não adota remoção da prateleira nova', info.get('remocoes_adotadas') == 0, str(info))
    n_prev, n_cena, n_div, _n = contar(raiz, sessao)
    check('C divisão nova sobrevive ao sync', (n_prev, n_cena, n_div) == (2, 1, 2), f'{n_prev}/{n_cena}/{n_div}')
    check('C porta não foi comida pelo sync (uid posicional)',
          not any(a.papel == 'PORTA' and a.removida for a in raiz.btm_armario.ajustes),
          'a porta foi marcada removida!')
    window.encerrar_sessao()

    # D — o preview filtra o fantasma antes mesmo do sync adotar.
    raiz = montar_armario(4)
    for obj in prateleiras_na_cena(raiz)[:3]:
        bpy.data.objects.remove(obj, do_unlink=True)
    sessao = abrir_sessao(raiz)
    window._identidades_abertura(sessao)
    n_prev, n_cena, n_div, _n = contar(raiz, sessao)
    check('D preview filtra antes do sync', (n_prev, n_cena, n_div) == (1, 1, 4), f'{n_prev}/{n_cena}/{n_div}')
    window.encerrar_sessao()

    # E — fantasma que não é divisão (lateral apagada fora).
    raiz = montar_armario(1)
    lateral = next(o for o in raiz.children
                   if getattr(o, 'btm_armario_parte', None) is not None
                   and o.btm_armario_parte.papel == 'LATERAL')
    bpy.data.objects.remove(lateral, do_unlink=True)
    sessao = abrir_sessao(raiz)
    mudou, info = window.sincronizar(sessao, forcar=True)
    check('E sync adota a remoção da lateral', info.get('remocoes_adotadas') == 1, str(info))
    _spec, pecas = preview_mod.estado_da_raiz(raiz, sessao.identidades_abertura)
    laterais = [p for p in pecas if p['papel'] == 'LATERAL']
    check('E preview mostra só a lateral que existe', len(laterais) == 1, f'laterais={len(laterais)}')
    window.encerrar_sessao()

    # F — armário nunca gerado: o preview desenha tudo (é o preview do que vai ser gerado).
    registrar_propriedades()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    cena = bpy.context.scene
    raiz = build.criar_raiz(cena)
    armario = raiz.btm_armario
    armario.largura = 600.0
    armario.altura = 800.0
    armario.profundidade = 150.0
    armario.lateral_esq_ativa = True
    armario.base_inf_ativa = True
    ops.gravar_divisoes(armario, [vaos.Divisao("d0", vaos.HORIZONTAL, 's0', 400.0, vaos.MOVEL, 15.0)])
    sessao = abrir_sessao(raiz)
    _spec, pecas = preview_mod.estado_da_raiz(raiz, sessao.identidades_abertura)
    check('F armário novo desenha a prateleira sem objeto',
          len([p for p in pecas if p['papel'] == 'PRATELEIRA']) == 1)
    window.encerrar_sessao()

    print(f"097: {len(FALHAS)} falha(s)", flush=True)
    if FALHAS:
        print("blender_097_editor_sem_fantasma: FALHOU", flush=True)
        print("falhas: " + ", ".join(FALHAS), flush=True)
        sys.exit(1)
    print("blender_097_editor_sem_fantasma: OK", flush=True)


try:
    main()
except Exception:
    traceback.print_exc()
    print("blender_097_editor_sem_fantasma: FALHOU", flush=True)
    sys.exit(1)
