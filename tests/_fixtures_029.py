"""Fixtures da feature 029, reutilizáveis pelas duas ondas (T001).

- `spec_armario(**campos)`: armário de 1000 × 2000 × 560 mm com as quatro chapas da caixa ligadas — o vão interno é de
  970 × 1970 mm, o mesmo de `tests/test_017_vaos.py`.
- `divisao(uid, eixo, vao, posicao, ...)`: fábrica de `vaos.Divisao` por papel, com a espessura do papel quando ela
  não é dita (`espessura_divisoria` na divisória, `espessura_prateleira` na prateleira).
- `armario_de_tres_niveis()`: um vão único repartido por duas prateleiras em três níveis, todos na grade de 5 mm.
- `na_grade(valor)` / `assert_na_grade(caso, valor)`: comparador da grade de 5 mm da RN-03.
"""

from caffmob_draw.armario_v2 import spec as spec_mod
from caffmob_draw.armario_v2 import vaos

GRADE = 5.0


def spec_armario(**campos):
    """Armário de 1000 × 2000 × 560 mm com caixa completa; os campos passados sobrescrevem."""
    base = dict(largura=1000.0, altura=2000.0, profundidade=560.0,
                lateral_esq_ativa=True, lateral_dir_ativa=True,
                base_inf_ativa=True, base_sup_ativa=True)
    base.update(campos)
    return spec_mod.Spec(**base)


def divisao(uid, eixo, vao, posicao, espessura=None, tipo=vaos.MOVEL):
    """`vaos.Divisao` do papel: espessura do papel quando `espessura` não é dada."""
    if espessura is None:
        espessura = 15.0
    return vaos.Divisao(uid=uid, eixo=eixo, vao=vao, posicao=float(posicao), tipo=tipo,
                        espessura=float(espessura))


def prateleira(uid, posicao, vao='s0', espessura=None):
    return divisao(uid, vaos.HORIZONTAL, vao, posicao, espessura)


def divisoria(uid, posicao, vao='s0', espessura=None):
    return divisao(uid, vaos.VERTICAL, vao, posicao, espessura)


def armario_de_tres_niveis():
    """(spec, divisões) de um vão único com duas prateleiras: níveis de 650, 635 e 655 mm."""
    return spec_armario(), [prateleira('nivel-1', 650.0), prateleira('nivel-2', 1300.0)]


def na_grade(valor, passo=GRADE):
    """True quando `valor` é múltiplo da grade (tolerância de 1e-6)."""
    quociente = float(valor) / float(passo)
    return abs(quociente - round(quociente)) < 1e-6


def assert_na_grade(caso, valor, passo=GRADE, rotulo=''):
    caso.assertTrue(na_grade(valor, passo), f"{rotulo or 'valor'} {valor:g} fora da grade de {passo:g} mm")
