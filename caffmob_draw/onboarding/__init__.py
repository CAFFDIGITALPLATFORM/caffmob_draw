"""Tela inicial e contribuição do CAFFMob Draw (feature 030, T012–T017).

Os módulos são puros para rodar sem Blender; o registro e o desenho nativo
ficam em `__init__.py`/operadores, executados por T027.
"""

from .model import Contribuicao, contribuicao_de_dict, contribuicao_para_dict, estado_de_dict, estado_para_dict  # noqa: F401
from .state import (  # noqa: F401
    CAMINHO_BUG,
    CAMINHO_CONTRIBUICAO,
    MENSAGEM_GRATUITO,
    PLANO_GRATUITO,
    VALOR_PADRAO,
    VALORES,
    EstadoInicial,
    montar_estado,
    plano_gratuito,
    url_bug,
    url_contribuicao,
)


def register():
    from . import ops
    ops.register()


def unregister():
    from . import ops
    ops.unregister()
