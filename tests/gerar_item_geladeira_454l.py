"""Reconstrói o item geladeira-bottom-freezer como embutido 454 L (teste 127, 2026-12-10).

Run: blender --background --factory-startup --python-exit-code 1 --python tests/gerar_item_geladeira_454l.py
(para a miniatura, rode com as variáveis EGL de ~/workspace/verificacao-editor-2d-120/COMO-RODAR.md)

O item da #99 tinha o envelope 700×745×1850 porque as portas (loc y=355) e os puxadores (loc y=380)
ficavam salientes à frente do corpo — e as portas estavam trocadas (o freezer em cima, o refrigerador
embaixo). A classe 454 L é 700×700×1850 (o arquivo não tem objeto de geladeira nomeado; a medida vem
da classe, não do arquivo): o corpo já era 700×700×1850 e continua; as portas passam a rentes
(frente em y=350, 30 mm de espessura) com o freezer embaixo e o refrigerador em cima; os puxadores
passam a barras planas na face da porta, sem saliência (a frente deles é y=350, como a da porta).
Os materiais (Inox, Preto) são os do arquivo original. O .json passa a [700, 700, 1850] e a .png é
regenerada com `library_common.thumbnail`.

CORREÇÃO 127 (render de prova 2026-12-10 21:00): a versão "rente" era invisível — porta e puxador
com a frente exatamente em y=350 ficam coplanares com a frente do corpo e somem no render
(z-fighting: só se vê a caixa cinza). A geladeira real tem degraus: o corpo recua para 640 mm
(frente em y=290), as portas ficam salientes 30 mm (frente em y=320) e os puxadores são barras
30×30 salientes até y=350 — a frente do envelope continua em y=350, então o envelope segue
exatamente 700×700×1850 e as portas e os puxadores pretos aparecem.
"""

import json
import sys
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _blender_env as env  # noqa: E402,F401

ROOT = Path(__file__).resolve().parents[1]
ITEM = ROOT / "caffmob_draw" / "object_library" / "items" / "COOKTOPS" / "geladeira-bottom-freezer"
RAIZ = "Geladeira bottom freezer"

# (nome, centro em metros, tamanho em metros, material) — frente em +Y, piso em z=0.
# Degraus visíveis (ver o docstring): corpo 640 (frente y=290), portas 30 (frente y=320),
# puxadores 30×30 (frente y=350 = a frente do envelope de 700 mm).
PECAS = [
    ("Corpo", (0.0, -0.030, 0.925), (0.700, 0.640, 1.850), "Inox"),
    ("Porta freezer", (0.0, 0.305, 0.300), (0.680, 0.030, 0.560), "Inox"),
    ("Porta refrigerador", (0.0, 0.305, 1.220), (0.680, 0.030, 1.240), "Inox"),
    ("Puxador freezer", (0.280, 0.335, 0.300), (0.030, 0.030, 0.450), "Preto"),
    ("Puxador refrigerador", (0.280, 0.335, 1.220), (0.030, 0.030, 1.000), "Preto"),
]


def _caixa(nome, centro, tamanho, material):
    """Malha de caixa centrada na origem do objeto, com o material do arquivo."""
    malha = bpy.data.meshes.new(nome)
    x, y, z = (t / 2.0 for t in tamanho)
    malha.from_pydata(
        [(-x, -y, -z), (x, -y, -z), (x, y, -z), (-x, y, -z),
         (-x, -y, z), (x, -y, z), (x, y, z), (-x, y, z)],
        [],
        [(0, 1, 2, 3), (4, 7, 6, 5), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)])
    malha.update()
    obj = bpy.data.objects.new(nome, malha)
    obj.location = centro
    if material is not None:
        malha.materials.append(material)
    return obj


def main():
    bpy.ops.wm.open_mainfile(filepath=str(ITEM.with_suffix(".blend")))
    materiais = {m.name: m for m in bpy.data.materials}
    raiz = bpy.data.objects.get(RAIZ)
    if raiz is None:
        raise RuntimeError(f"raiz {RAIZ!r} não encontrada no item")
    # Remove as malhas antigas (o corpo, as portas e os puxadores) e recria com as medidas certas.
    for nome, _centro, _tamanho, _material in PECAS:
        velho = bpy.data.objects.get(nome)
        if velho is not None and velho is not raiz:
            malha = velho.data if velho.type == 'MESH' else None
            bpy.data.objects.remove(velho, do_unlink=True)
            if malha is not None and malha.users == 0:
                bpy.data.meshes.remove(malha)
    for nome, centro, tamanho, material in PECAS:
        obj = _caixa(nome, centro, tamanho, materiais.get(material))
        obj.parent = raiz
        obj.use_fake_user = False
        bpy.context.scene.collection.objects.link(obj)
    raiz.use_fake_user = False
    if raiz.name not in bpy.context.scene.collection.objects:
        bpy.context.scene.collection.objects.link(raiz)
    bpy.context.view_layer.update()
    # Envelope medido na matriz de mundo (agora avaliado, porque os objetos estão na coleção).
    cantos = [o.matrix_world @ Vector(c) for o in bpy.data.objects if o.type == 'MESH'
              for c in o.bound_box]
    minimo = Vector((min(c.x for c in cantos), min(c.y for c in cantos), min(c.z for c in cantos)))
    maximo = Vector((max(c.x for c in cantos), max(c.y for c in cantos), max(c.z for c in cantos)))
    envelope = tuple(round(v * 1000.0) for v in (maximo - minimo))
    print(f"ENVELOPE mm: {envelope} (esperado (700, 700, 1850))", flush=True)
    assert envelope == (700, 700, 1850), f"envelope errado: {envelope}"
    bpy.ops.wm.save_as_mainfile(filepath=str(ITEM.with_suffix(".blend")))
    dados = json.loads((ITEM.with_suffix(".json")).read_text(encoding="utf-8"))
    dados["size_mm"] = [700.0, 700.0, 1850.0]
    (ITEM.with_suffix(".json")).write_text(json.dumps(dados, ensure_ascii=False, indent=1) + "\n",
                                           encoding="utf-8")
    print("JSON size_mm: [700.0, 700.0, 1850.0]", flush=True)
    from caffmob_draw.library_common import thumbnail

    objetos = [o for o in bpy.data.objects if o.type == 'MESH']
    ok = thumbnail(bpy.context, objetos, str(ITEM.with_suffix(".png")))
    print(f"MINIATURA: {'ok' if ok else 'FALHOU'}", flush=True)
    assert ok, "a miniatura não foi gerada (falta o EGL — ver COMO-RODAR.md)"
    print("GELADEIRA 454 L RECONSTRUÍDA", flush=True)


main()
