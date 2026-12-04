"""Adaptador do armário v2 (feature 017) para a inspeção "Abrir Portas e Gavetas" (T076).

As peças do construtor v2 já trazem o movimento pronto em `armario_v2/anim.py` (curso em `btm_armario_parte.curso_mm`
e `eixo`: gaveta corre em Y, folha deslizante em X, porta gira em torno da dobradiça). O que faltava era a ponte com a
inspeção: sem adaptador, `fronts.front_for_object` não achava nenhuma frente do v2 e clicar na gaveta ou na porta não
fazia nada (bug de 2026-12-04).
"""

from mathutils import Vector  # type: ignore

from ...armario_v2 import anim, build
from .. import fronts

GAVETA, FOLHA, PORTA = 'FRENTE_GAVETA', 'FOLHA', 'PORTA'


def _parte(obj):
    return getattr(obj, 'btm_armario_parte', None)


def _animavel(obj):
    """Só frente de gaveta, folha deslizante ou porta — as peças da caixa andam **com** a frente, não são frentes."""
    parte = _parte(obj) if obj is not None else None
    return (obj is not None and obj.type == 'MESH' and parte is not None
            and parte.papel in (GAVETA, FOLHA, PORTA) and anim.animavel(obj))


def _tipo(obj):
    papel = _parte(obj).papel
    if papel == GAVETA:
        return fronts.DRAWER
    if papel == FOLHA:
        return fronts.SLIDING
    return fronts.DOOR


class ArmarioV2Front(fronts.Front):
    """Frente do armário v2: valor 0 (fechada) a 1 (aberta), animado por `armario_v2.anim`."""

    library = 'V2'

    def __init__(self, obj):
        super().__init__(_tipo(obj), build.raiz_de(obj) or obj.parent, obj, f"V2:{obj.name}")

    def get(self):
        return 1.0 if anim.estado(self.obj) else 0.0

    def apply(self, value):
        anim.definir(self.obj, 1.0 if float(value) >= 0.5 else 0.0)

    def commit(self, value):
        self.apply(value)

    def travel(self):
        return float(_parte(self.obj).curso_mm) / 1000.0

    def hinge_frame(self):
        """(origem, eixo, direção de referência) para o controle no 3D, na pose de agora."""
        mundo = self.obj.matrix_world
        centro = mundo @ (sum((Vector(c) for c in self.obj.bound_box), Vector()) / 8.0)
        rot = mundo.to_3x3()
        if self.kind in (fronts.DRAWER, fronts.SLIDING):
            return centro, (rot @ Vector((0.0, 0.0, 1.0))).normalized(), (rot @ Vector((0.0, 1.0, 0.0))).normalized()
        return centro, (rot @ Vector((0.0, 0.0, 1.0))).normalized(), (rot @ Vector((1.0, 0.0, 0.0))).normalized()

    def objects(self):
        """A frente e o que anda com ela (caixa da gaveta, corrediças, dobradiças da folha)."""
        return list(anim._grupo(self.obj))


def find_fronts(scene):
    return [ArmarioV2Front(obj) for obj in scene.objects if _animavel(obj)]


def front_for_object(obj, scene):
    """Frente dona do objeto clicado: a própria peça animável, um pai dela ou a frente da mesma gaveta."""
    atual = obj
    while atual is not None:
        if _animavel(atual):
            return ArmarioV2Front(atual)
        atual = atual.parent
    # Clique numa peça da caixa (fundo, separador, corrediça): a frente é a irmã com o mesmo sufixo " da gaveta N".
    sufixo = anim._sufixo_da_gaveta(obj) if obj is not None else None
    if sufixo and obj.parent is not None:
        for irmao in obj.parent.children:
            parte = _parte(irmao)
            if parte is not None and parte.papel == GAVETA and anim.animavel(irmao) \
                    and anim._sufixo_da_gaveta(irmao) == sufixo:
                return ArmarioV2Front(irmao)
    return None