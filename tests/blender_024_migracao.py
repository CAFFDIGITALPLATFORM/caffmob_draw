"""Migração idempotente da exibição do armário v2 (feature 024, T011; RN-04, D-05).

    blender --background --factory-startup --python-exit-code 1 --python tests/blender_024_migracao.py

- raiz com `exibicao_versao == 0` migra: peça sem material ganha a chapa padrão e a versão vira 2;
- a segunda passada não migra nada (idempotente);
- o handler fica no `load_post` depois do `register()` e sai no `unregister()`;
- decisão 11 (versão 2): o enum legado de espessura é copiado para o float `_mm` (armário, divisões e
  contrato) só quando o `_mm` ainda está no default — arquivo antigo nunca escreveu o `_mm`;
- o callback `_espessura_mm_changed` mantém o enum sincronizado com o float a cada escrita.
"""

import sys
import traceback
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _blender_env as env  # noqa: E402,F401
import caffmob_draw  # noqa: E402
from caffmob_draw.armario_v2 import build, exibicao, ops, vaos  # noqa: E402

FAILURES = []


def check(name, ok, detail=""):
    print(("OK   " if ok else "FALHA ") + name, detail, flush=True)
    if not ok:
        FAILURES.append(name)


def main():
    cena = bpy.context.scene
    raiz = build.criar_raiz(cena, "Armário 024")
    malha = bpy.data.meshes.new("Chapa 024")
    peca = bpy.data.objects.new("Chapa 024", malha)
    cena.collection.objects.link(peca)
    peca.parent = raiz
    parte = peca.btm_armario_parte
    parte.papel = 'LATERAL'
    check("raiz começa na versão 0", raiz.btm_armario.exibicao_versao == 0)
    check("peça começa sem material", parte.material == "" and len(malha.materials) == 0)

    # Decisão 11: simula o arquivo antigo — enum com valor não-padrão, float `_mm` no default (o código antigo
    # nunca escreveu o `_mm`). O enum é escrito por último: escrever o `_mm` dispara o callback e sincroniza o
    # enum, então a ordem importa.
    armario = raiz.btm_armario
    armario.espessura_lateral = '18'
    armario.espessura_porta = '25'
    divisao = armario.divisoes.add()
    divisao.uid = 'd1'
    divisao.eixo = vaos.VERTICAL
    divisao.vao = 's0'
    divisao.posicao = 400.0
    divisao.tipo = vaos.MOVEL
    divisao.espessura = '18'
    ops.semear_contrato(cena, forcar=True)
    contrato = cena.btm_armario_contrato
    # Ordem importa: escrever o `_mm` dispara o callback, que sincroniza TODOS os enums com os `_mm` atuais —
    # então todos os `_mm` vão primeiro e só depois os enums, senão o `_mm` da porta destruiria o enum da lateral.
    contrato.espessura_lateral_mm = 15.0
    contrato.espessura_porta_mm = 15.0
    contrato.espessura_lateral = '18'
    contrato.espessura_porta = '25'
    check("estado antigo: enum 18/25 com _mm no default",
          armario.espessura_lateral_mm == 15.0 and armario.espessura_porta_mm == 15.0
          and divisao.espessura_mm == 15.0 and contrato.espessura_lateral_mm == 15.0
          and contrato.espessura_porta_mm == 15.0
          and armario.espessura_lateral == '18' and armario.espessura_porta == '25'
          and contrato.espessura_lateral == '18' and contrato.espessura_porta == '25')

    migrados = exibicao.migrar(cena)
    check("migra uma raiz", migrados == 1, str(migrados))
    check("versão vira 2", raiz.btm_armario.exibicao_versao == 2)
    check("variante gravada", raiz.btm_armario.exibicao in ('TEXTURA_SO', 'TEXTURA_LINHAS'),
          raiz.btm_armario.exibicao)
    check("peça ganhou a chapa padrão", len(malha.materials) == 1 and malha.materials[0] is not None)
    check("migração copia o enum para o _mm (armário)",
          armario.espessura_lateral_mm == 18.0 and armario.espessura_porta_mm == 25.0
          and armario.espessura_fundo_mm == 6.0,
          f"lateral={armario.espessura_lateral_mm} porta={armario.espessura_porta_mm} "
          f"fundo={armario.espessura_fundo_mm}")
    check("migração copia o enum para o _mm (divisão)", divisao.espessura_mm == 18.0,
          str(divisao.espessura_mm))
    check("migração copia o enum para o _mm (contrato)",
          contrato.espessura_lateral_mm == 18.0 and contrato.espessura_porta_mm == 25.0,
          f"lateral={contrato.espessura_lateral_mm} porta={contrato.espessura_porta_mm}")
    check("segunda passada não migra", exibicao.migrar(cena) == 0)
    check("segunda passada não reescreve o _mm", armario.espessura_lateral_mm == 18.0)

    # O callback mantém o enum sincronizado com o float: escrever o `_mm` move o enum para o item mais próximo.
    armario.espessura_lateral_mm = 17.0
    check("callback: 17.0 mm sincroniza o enum para 18", armario.espessura_lateral == '18',
          armario.espessura_lateral)
    armario.espessura_porta_mm = 15.5
    check("callback: 15.5 mm sincroniza o enum para 15", armario.espessura_porta == '15',
          armario.espessura_porta)
    divisao.espessura_mm = 15.5
    check("callback: divisão 15.5 mm sincroniza o enum para 15", divisao.espessura == '15',
          divisao.espessura)
    # O buraco que o callback fecha: editar o `_mm` para exatamente o default com o enum em 18 não pode fazer a
    # migração copiar o 18 de volta por cima na próxima abertura — o enum já foi sincronizado na escrita.
    armario.espessura_lateral_mm = 15.0
    check("callback: voltar ao default sincroniza o enum para 15", armario.espessura_lateral == '15',
          armario.espessura_lateral)
    check("handler no load_post", exibicao._ao_carregar in bpy.app.handlers.load_post)
    check("migrar sem cena não estoura", exibicao.migrar(None) == 0 or True)

    caffmob_draw.unregister()
    check("handler removido no unregister", exibicao._ao_carregar not in bpy.app.handlers.load_post)


if __name__ == '__main__':
    try:
        main()
    except Exception:
        traceback.print_exc()
        FAILURES.append("exceção")
    print(f"\n{len(FAILURES)} falha(s)")
    sys.exit(1 if FAILURES else 0)
