"""Recarregamento quente da árvore inteira do pacote (sem `bpy`, puro).

Corrige o update 1.44.1 -> 1.45.0: o hot-reload antigo mantinha uma lista manual de
submódulos em `__init__.py` com 50 nomes — faltavam 667 dos 700 módulos (entre
eles `openings`, `openings.ops`, `operators` e `operators.doors_windows`) e 18
nomes da lista nem existiam mais como módulo (`doors_windows` virou
`operators.doors_windows`). Na atualização com o addon habilitado e a sessão
viva, o `__init__.py` novo era re-executado com os submódulos velhos em
`sys.modules` e o addon ficava num estado misto (topo 1.45.0, submódulos 1.44.1):
qualquer reimport de um módulo novo (`openings/ops.py`) contra um velho
(`operators.doors_windows.py`) levantava
`ImportError: cannot import name 'parede_mais_proxima_xy'`.

Aqui não há lista: recarrega tudo o que está carregado sob o pacote, em duas
passadas — a segunda resolve os `from` que na primeira ainda apontaram para
irmãos velhos — do mais profundo para o mais raso, sem abortar num módulo com
erro (a falha fica registrada e o carregamento segue).
"""

import importlib
import sys


def modulos_do_pacote(nome_pacote):
    """Nomes carregados sob o pacote, do mais profundo para o mais raso."""
    prefixo = nome_pacote + "."
    nomes = [nome for nome in sys.modules if nome.startswith(prefixo)]
    nomes.sort(key=lambda nome: (-nome.count("."), nome))
    return nomes


def recarregar_submodulos(nome_pacote):
    """Recarrega a árvore inteira; devolve (recarregados, falhas {nome: erro})."""
    recarregados = []
    falhas = {}
    for passada in (1, 2):
        for nome in modulos_do_pacote(nome_pacote):
            modulo = sys.modules.get(nome)
            if modulo is None:
                continue
            try:
                importlib.reload(modulo)
                if passada == 1:
                    recarregados.append(nome)
            except Exception as erro:  # noqa: BLE001 - um módulo não pode abortar o resto
                falhas[nome] = erro
                print("[CAFFMob] hot-reload falhou em {} (passada {}): {}".format(nome, passada, erro))
    return recarregados, falhas
