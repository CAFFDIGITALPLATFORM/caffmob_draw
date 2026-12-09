"""Sessão do Editor de AREA (em memória, uma por vez; item 1, V1)."""

import bpy  # type: ignore


_sessao = [None]


class Sessao:
    """Editor aberto: parede, região em edição, vista 2D e estado de interação."""

    def __init__(self, parede_nome, regiao):
        self.parede_nome = parede_nome
        self.regiao = regiao
        self.view = None
        self.window_ptr = 0
        self.area_ptr = 0
        self.restore_area_type = None
        self.aresta_selecionada = 0
        self.vertice_selecionado = None
        self.arraste = None             # ('vertice', k) | ('aresta', i) — ponto inicial em mm
        self.request = None             # 'ok' | 'cancel'
        self.tab_ready = False
        self.erro = ""
        self.assinatura = regiao.assinatura()

    def parede(self):
        return bpy.data.objects.get(self.parede_nome)

    def suja(self):
        return self.regiao.assinatura() != self.assinatura

    def redraw(self):
        for window in bpy.context.window_manager.windows:
            for area in window.screen.areas:
                if area.as_pointer() == self.area_ptr:
                    area.tag_redraw()


def session():
    return _sessao[0]


def start(sessao):
    _sessao[0] = sessao
    return sessao


def end():
    _sessao[0] = None
