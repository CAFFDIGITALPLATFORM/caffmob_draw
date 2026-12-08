"""Adaptador do armário v2 (feature 017) para a inspeção "Abrir Portas e Gavetas" (T076).

As peças do construtor v2 já trazem o movimento pronto em `armario_v2/anim.py` (curso em `btm_armario_parte.curso_mm`
e `eixo`: gaveta corre em Y, folha deslizante em X, porta gira em torno da dobradiça). O que faltava era a ponte com a
inspeção: sem adaptador, `fronts.front_for_object` não achava nenhuma frente do v2 e clicar na gaveta ou na porta não
fazia nada (bug de 2026-12-04).

045: o `apply` antigo passava graus para `anim.definir` como se fossem fração (`1.0 if value >= 0.5`), então
qualquer valor acima de 0,5° já contava como "abrir" — no meio de um tween de fechar, cada quadro mandava
abrir de novo e a porta só acumulava abertura a cada toque. Agora `apply` é só a pose (`anim.aplicar`,
absoluta a partir do repouso, no progresso 0..1) e `commit` é a pose final + estado (`anim.confirmar`); o
teto da porta é o curso configurado (`curso_mm` em graus), não os 90° fixos da base.
"""

from mathutils import Vector  # type: ignore

from ...armario_v2 import anim, build
from .. import fronts, pivot_math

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

    @property
    def max_value(self):
        """Teto da frente: o ângulo configurado da dobradiça (`curso_mm` em graus) ou o curso total (045)."""
        if self.hinged:
            curso = float(_parte(self.obj).curso_mm)
            return curso if curso > 0.0 else pivot_math.MAX_ANGLE
        return 1.0

    def open_value(self, degrees=None):
        if self.hinged:
            return self.max_value if degrees is None else self.clamp(degrees)
        return 1.0

    def get(self):
        """Progresso atual na unidade da frente: graus nas portas, fração nas gavetas (045)."""
        progresso = anim.progresso(self.obj)
        return progresso * self.max_value if self.hinged else progresso

    def apply(self, value):
        """Só a pose, absoluta a partir do repouso (`anim.aplicar`): o tween já interpola (045)."""
        anim.aplicar(self.obj, self.to_fraction(value))

    def commit(self, value):
        """Pose final + estado gravado + passo de desfazer (`anim.confirmar`, RF-16)."""
        anim.confirmar(self.obj, self.to_fraction(value))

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
    """Frente dona do objeto clicado: a própria peça animável, um pai dela ou a frente da mesma gaveta.

    A dobradiça é parte da porta (106: qualquer parte da porta abre a porta): ela é irmã da folha, não
    filha, então o passeio pelos pais não a acha — a folha dona dela vem de `direcao.folha_da_porta`.
    """
    atual = obj
    while atual is not None:
        if _animavel(atual):
            return ArmarioV2Front(atual)
        atual = atual.parent
    from ...armario_v2 import direcao as direcao_mod
    folha = direcao_mod.folha_da_porta(obj)
    if folha is not None and _animavel(folha):
        return ArmarioV2Front(folha)
    # Clique numa peça da caixa (fundo, separador, corrediça): a frente é a irmã com o mesmo sufixo " da gaveta N".
    sufixo = anim._sufixo_da_gaveta(obj) if obj is not None else None
    if sufixo and obj.parent is not None:
        for irmao in obj.parent.children:
            parte = _parte(irmao)
            if parte is not None and parte.papel == GAVETA and anim.animavel(irmao) \
                    and anim._sufixo_da_gaveta(irmao) == sufixo:
                return ArmarioV2Front(irmao)
    return None
