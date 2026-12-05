"""Espessura decimal como FloatProperty (decisão 11).

    blender --background --factory-startup --python-exit-code 1 --python tests/blender_042_espessura_float.py

- 15,5 mm na lateral gera chapa de 15,5 mm (spec, peça gerada e geometria);
- divisão de 15,5 mm via `gravar_divisoes` grava 15,5 mm e gera a peça com 15,5 mm;
- o BOM agrupa a chapa de 15,5 mm (`CHAPA_15.5`);
- o .blend antigo (`tests/fixtures/espessura_antiga.blend`, salvo pelo código do enum) reabre com os valores
  preservados (lateral 18, porta 25, fundo 6, divisão 18, contrato 18/25) e a migração carimba a versão 2.
"""

import sys
import traceback
from pathlib import Path

import bpy  # type: ignore

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _blender_env as env  # noqa: E402,F401
import caffmob_draw  # noqa: E402,F401
from caffmob_draw.armario_v2 import build, exibicao, ops, vaos  # noqa: E402
from caffmob_draw.armario_v2 import props as props_mod  # noqa: E402
from caffmob_draw.armario_v2 import ops_window  # noqa: E402
from caffmob_draw.cutting import hardware as hardware_mod  # noqa: E402

FIXTURE = Path(__file__).resolve().parent / 'fixtures' / 'espessura_antiga.blend'
FALHAS = []


def check(nome, ok, detalhe=''):
    print(('OK   ' if ok else 'FALHA ') + nome + (f' ({detalhe})' if detalhe and not ok else ''), flush=True)
    if not ok:
        FALHAS.append(nome)


def registrar_propriedades():
    """Registra os grupos de propriedades e os operadores que o ensaio usa (com --factory-startup nada está ligado)."""
    if not hasattr(bpy.types.Object, 'btm_armario'):
        props_mod.register()
    if not ops_window.BTM_OT_ArmarioV2WindowDuplicar.is_registered:
        ops_window.register()
    if not ops.BTM_OT_ArmarioV2InserirPrateleira.is_registered:
        ops.register()


def pecas_por_papel(raiz, papel):
    """Objetos gerados com o papel pedido."""
    return [filho for filho in raiz.children
            if getattr(filho, 'btm_armario_parte', None) is not None
            and filho.btm_armario_parte.papel == papel]


def peca_com_origem(raiz, uid):
    """Objeto de chapa cuja `origem` é o `uid` da divisão."""
    for filho in raiz.children:
        parte = getattr(filho, 'btm_armario_parte', None)
        if parte is not None and getattr(parte, 'origem', '') == uid:
            return filho
    return None


def menor_lado_mm(obj):
    """Menor dimensão do objeto, em mm — numa chapa, é a espessura."""
    return min(obj.dimensions) * 1000.0


def montar_armario_decimal():
    """Armário 1000 x 2000 x 560 com lateral e divisão de 15,5 mm."""
    registrar_propriedades()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    cena = bpy.context.scene
    raiz = build.criar_raiz(cena)
    armario = raiz.btm_armario
    armario.largura = 1000.0
    armario.altura = 2000.0
    armario.profundidade = 560.0
    armario.lateral_esq_ativa = True
    armario.lateral_dir_ativa = True
    armario.base_inf_ativa = True
    armario.base_sup_ativa = True
    armario.espessura_lateral_mm = 15.5
    ops.semear_contrato(cena, forcar=True)
    ops.gravar_divisoes(armario, [vaos.Divisao('div-15.5', vaos.VERTICAL, 's0', 400.0, vaos.MOVEL, 15.5)])
    gerou, avisos = ops.gerar_armario(raiz, bpy.context)
    check('armário decimal gerado', gerou, '; '.join(avisos))
    return raiz, cena


def testar_decimal():
    raiz, cena = montar_armario_decimal()
    armario = raiz.btm_armario
    spec = ops.spec_do_armario(raiz)
    check('spec lê a lateral decimal', spec.espessura_lateral == 15.5, str(spec.espessura_lateral))
    check('enum legado fica sincronizado (15.5 -> 15)', armario.espessura_lateral == '15',
          armario.espessura_lateral)
    divisao = armario.divisoes[0]
    check('divisão grava 15,5 mm', divisao.espessura_mm == 15.5, str(divisao.espessura_mm))
    check('divisão sincroniza o enum (15.5 -> 15)', divisao.espessura == '15', divisao.espessura)

    laterais = pecas_por_papel(raiz, 'LATERAL')
    check('duas laterais geradas', len(laterais) == 2, str(len(laterais)))
    for lateral in laterais:
        parte = lateral.btm_armario_parte
        check(f"peça lateral {lateral.name} guarda 15,5 mm", parte.espessura_mm == 15.5,
              str(parte.espessura_mm))
        check(f"geometria da lateral {lateral.name} tem 15,5 mm",
              abs(menor_lado_mm(lateral) - 15.5) < 0.05, f"{menor_lado_mm(lateral):.3f} mm")

    divisor = peca_com_origem(raiz, 'div-15.5')
    check('divisão de 15,5 mm gerou a peça', divisor is not None)
    if divisor is not None:
        check('peça da divisão guarda 15,5 mm', divisor.btm_armario_parte.espessura_mm == 15.5,
              str(divisor.btm_armario_parte.espessura_mm))
        check('geometria da divisão tem 15,5 mm', abs(menor_lado_mm(divisor) - 15.5) < 0.05,
              f"{menor_lado_mm(divisor):.3f} mm")

    linhas = hardware_mod.bom_v2_rows(cena)
    codigos = [linha['code'] for linha in linhas]
    check('BOM agrupa a chapa de 15,5 mm', 'CHAPA_15.5' in codigos, ', '.join(codigos))
    linha_155 = next((linha for linha in linhas if linha['code'] == 'CHAPA_15.5'), None)
    check('linha da chapa 15,5 mm tem área', linha_155 is not None and linha_155['quantity'] > 0.0,
          str(linha_155))


def testar_arquivo_antigo():
    """O .blend salvo pelo código do enum reabre com os valores preservados (sonda 2026-12-05)."""
    check('fixture do arquivo antigo existe', FIXTURE.exists(), str(FIXTURE))
    if not FIXTURE.exists():
        return
    bpy.ops.wm.open_mainfile(filepath=str(FIXTURE))
    cena = bpy.context.scene
    raizes = [obj for obj in bpy.data.objects if build.e_raiz(obj)]
    check('arquivo antigo abre com uma raiz', len(raizes) == 1, str(len(raizes)))
    if not raizes:
        return
    raiz = raizes[0]
    armario = raiz.btm_armario
    check('arquivo antigo: versão carimbada em 2', armario.exibicao_versao == 2,
          str(armario.exibicao_versao))
    check('arquivo antigo: lateral 18 mm preservada', armario.espessura_lateral_mm == 18.0,
          str(armario.espessura_lateral_mm))
    check('arquivo antigo: porta 25 mm preservada', armario.espessura_porta_mm == 25.0,
          str(armario.espessura_porta_mm))
    check('arquivo antigo: fundo 6 mm preservado', armario.espessura_fundo_mm == 6.0,
          str(armario.espessura_fundo_mm))
    check('arquivo antigo: base inferior 18 mm preservada', armario.espessura_base_inferior_mm == 18.0,
          str(armario.espessura_base_inferior_mm))
    check('arquivo antigo: enum da lateral segue 18', armario.espessura_lateral == '18',
          armario.espessura_lateral)
    divisoes = list(armario.divisoes)
    check('arquivo antigo: divisão preservada', len(divisoes) >= 1, str(len(divisoes)))
    if divisoes:
        check('arquivo antigo: divisão 18 mm preservada', divisoes[0].espessura_mm == 18.0,
              str(divisoes[0].espessura_mm))
    contrato = getattr(cena, 'btm_armario_contrato', None)
    check('arquivo antigo: contrato existe', contrato is not None)
    if contrato is not None:
        check('arquivo antigo: contrato lateral 18 mm', contrato.espessura_lateral_mm == 18.0,
              str(contrato.espessura_lateral_mm))
        check('arquivo antigo: contrato porta 25 mm', contrato.espessura_porta_mm == 25.0,
              str(contrato.espessura_porta_mm))
    check('arquivo antigo: segunda migração não faz nada', exibicao.migrar(cena) == 0)


def main():
    testar_decimal()
    testar_arquivo_antigo()


if __name__ == '__main__':
    try:
        main()
    except Exception:
        traceback.print_exc()
        FALHAS.append('exceção')
    print(f"\n{len(FALHAS)} falha(s)")
    sys.exit(1 if FALHAS else 0)
