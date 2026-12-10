"""Auditoria dos 94 presets contra o nome que carregam (fix 2026-12-09, teste 114; 127 soma os 2 curvos).

Rodar de tests/:
    blender --background --factory-startup --python-exit-code 1 --python tests/blender_114_auditoria_92_preset.py

Cada modelo do `library_models.json` é gerado via `galeria_v2.inserir()` e medido nas peças
geradas (papel `btm_armario_parte`):
- todo modelo gera, com peças de bbox não degenerada;
- gaveteiro tem frentes de gaveta (tantas quantas o `drawers` do catálogo);
- balcão 3 portas tem 3 portas (o catálogo dizia DOUBLE e gerava 2 — corrigido com `folhas: 3`);
- canto CR 2 portas tem 2 portas de abrir + 1 porta cega fixa no canto morto;
- canto oblíquo 2 portas tem 2 portas na frente + 1 porta diagonal no chanfro (móvel, 95°);
  o 1 porta tem 1 na frente + a diagonal;
- aéreo de correr 2 portas tem 2 folhas deslizantes (`FOLHA`, não `PORTA`);
- L 1P e 2P têm as mesmas 2 portas por decisão do mockup (confirmado por Leonardo 2026-12-04):
  o L sempre tem 2 portas, uma por braço — o PNG igual é desenho, não bug;
- aéreo basculante tem 1 porta basculante; nicho tem prateleira.
"""

import json
import sys
import traceback
from collections import Counter
from pathlib import Path

import bpy

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
import _blender_env as env  # noqa: E402,F401
from caffmob_draw.armario_v2 import galeria_v2, ops  # noqa: E402

FAILURES = []


def check(name, ok, detail=""):
    print(("OK   " if ok else "FALHA ") + name, detail, flush=True)
    if not ok:
        FAILURES.append(name)


def _papeis(raiz):
    cont = Counter()
    nomes = {}
    for obj in raiz.children_recursive:
        if obj.type != 'MESH':
            continue
        parte = getattr(obj, 'btm_armario_parte', None)
        papel = getattr(parte, 'papel', None) if parte is not None else None
        cont[papel or '?'] += 1
        nomes.setdefault(papel or '?', []).append(obj.name)
    return cont, nomes


def _bbox_valida(obj):
    try:
        return all(d > 0.001 for d in obj.dimensions)
    except (AttributeError, ReferenceError):
        return False


def script():
    dados = json.loads((ROOT / "caffmob_draw" / "data" / "library_models.json").read_text(encoding="utf-8"))
    modelos = [m for m in dados["models"] + dados["presets"] if not m.get("invisivel")]
    check("o catálogo tem 94 modelos", len(modelos) == 94, f"{len(modelos)}")
    sem_pecas, nao_gerou = [], []
    for modelo in modelos:
        env.clean_scene()
        raiz, gerou, _avisos = galeria_v2.inserir(bpy.context, modelo["id"])
        if not gerou or raiz is None:
            nao_gerou.append(modelo["id"])
            continue
        pecas = [o for o in raiz.children_recursive if o.type == 'MESH']
        if not pecas or not any(_bbox_valida(p) for p in pecas):
            sem_pecas.append(modelo["id"])
            continue
        cont, nomes = _papeis(raiz)
        mid, nome = modelo["id"], (modelo["id"] + " " + modelo.get("label", "")).lower()
        portas = cont.get("PORTA", 0)
        frentes = cont.get("FRENTE_GAVETA", 0) + cont.get("GAVETA", 0)
        if "gaveteiro" in nome or "gavet" in nome:
            esperado = int(modelo.get("drawers") or 0)
            check(f"{mid} tem as {esperado} gavetas do nome", frentes >= esperado,
                  f"frentes+gavetas={frentes}")
        if mid == "balcao_3p":
            check("balcão 3 portas tem 3 portas", portas == 3, f"portas={portas}")
        if "canto_cr_2p" in mid:
            cegas = [n for n in nomes.get("PORTA", []) if "cega" in n.lower()]
            check(f"{mid} tem 2 portas de abrir + 1 cega fixa", portas == 3 and len(cegas) == 1,
                  f"portas={portas}, cegas={len(cegas)}")
        if "obliquo_2p" in mid:
            diagonais = [n for n in nomes.get("PORTA", []) if "diagonal" in n.lower()]
            check(f"{mid} tem 2 portas na frente + 1 diagonal", portas == 3 and len(diagonais) == 1,
                  f"portas={portas}, diagonais={len(diagonais)}")
        if "obliquo_1p" in mid:
            diagonais = [n for n in nomes.get("PORTA", []) if "diagonal" in n.lower()]
            check(f"{mid} tem 1 porta na frente + 1 diagonal", portas == 2 and len(diagonais) == 1,
                  f"portas={portas}, diagonais={len(diagonais)}")
        if "correr_2p" in mid:
            check(f"{mid} tem 2 folhas deslizantes", cont.get("FOLHA", 0) == 2,
                  f"folhas={cont.get('FOLHA', 0)}")
        if "basculante" in mid and "gav" not in nome:
            spec = ops.spec_do_armario(raiz)
            check(f"{mid} tem 1 porta basculante", portas == 1 and bool(getattr(spec, 'basculante', False)),
                  f"portas={portas}, basculante={getattr(spec, 'basculante', None)}")
        if mid.startswith("nicho"):
            check(f"{mid} tem prateleira", cont.get("PRATELEIRA", 0) >= 1,
                  f"prateleiras={cont.get('PRATELEIRA', 0)}")
    check("todos os 94 geram", not nao_gerou, str(nao_gerou))
    check("nenhum modelo fica sem peças de bbox não degenerada", not sem_pecas, str(sem_pecas))

    # L 1P = 2P por decisão do mockup (documentado com prova): os dois presets entregam as
    # mesmas duas portas — o PNG igual é desenho, não bug.
    for lado in ("esq", "dir"):
        env.clean_scene()
        raiz1, _g1, _a1 = galeria_v2.inserir(bpy.context, f"canto_l_{lado}_950")
        portas1 = [o for o in raiz1.children_recursive if o.type == 'MESH'
                   and getattr(getattr(o, 'btm_armario_parte', None), 'papel', None) == 'PORTA']
        env.clean_scene()
        raiz2, _g2, _a2 = galeria_v2.inserir(bpy.context, f"canto_l_2p_{lado}_950")
        portas2 = [o for o in raiz2.children_recursive if o.type == 'MESH'
                   and getattr(getattr(o, 'btm_armario_parte', None), 'papel', None) == 'PORTA']
        check(f"L 1P e 2P ({lado}) têm as mesmas 2 portas por decisão do mockup",
              len(portas1) == 2 and len(portas2) == 2, f"1P={len(portas1)}, 2P={len(portas2)}")


if __name__ == "__main__":
    try:
        script()
    except Exception:
        traceback.print_exc()
        FAILURES.append("exceção")
    print(("FALHAS: " + ", ".join(FAILURES)) if FAILURES else "TESTE 114 OK")
    raise SystemExit(1 if FAILURES else 0)
