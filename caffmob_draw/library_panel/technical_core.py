"""Itens técnicos da Biblioteca CAFFMob (galeria, categoria "Técnico"). Python puro.

Os 36 tipos são os mesmos de `hb_props_obstacles` (WALL, FLOOR, CEILING, MISC), com o nome em português que a
grade mostra. A inserção não cria nada aqui: a entrada só define `scene.hb_obstacles.obstacle_type` (o que já
ajusta as medidas do tipo) e chama o `place_obstacle` modal de sempre (`ops_detail.inserir_tecnico`).
"""

from ..data.i18n import N_, tr

# (tipo, nome em português), na ordem das listas de `hb_props_obstacles`.
TECHNICAL_ITEMS = (
    ('OUTLET_STANDARD', N_("Tomada simples")),
    ('OUTLET_DOUBLE', N_("Tomada dupla")),
    ('OUTLET_GFCI', N_("Tomada GFCI")),
    ('SWITCH_SINGLE', N_("Interruptor simples")),
    ('SWITCH_DOUBLE', N_("Interruptor duplo")),
    ('SWITCH_DIMMER', N_("Interruptor dimmer")),
    ('THERMOSTAT', N_("Termostato")),
    ('VENT_WALL', N_("Grelha de parede")),
    ('VENT_WALL_LARGE', N_("Grelha de parede grande")),
    ('VENT_RETURN', N_("Grelha de retorno")),
    ('ACCESS_PANEL', N_("Painel de acesso")),
    ('ACCESS_PANEL_LARGE', N_("Painel de acesso grande")),
    ('CABLE_OUTLET', N_("Tomada de cabo/dados")),
    ('INTERCOM', N_("Interfone")),
    ('FIRE_ALARM', N_("Acionador de alarme")),
    ('VENT_FLOOR', N_("Grelha de piso")),
    ('VENT_FLOOR_LARGE', N_("Grelha de piso grande")),
    ('FLOOR_DRAIN', N_("Ralo de piso")),
    ('FLOOR_OUTLET', N_("Tomada de piso")),
    ('FLOOR_BOX', N_("Caixa de piso")),
    ('LIGHT_RECESSED', N_("Luminária embutida")),
    ('LIGHT_RECESSED_SMALL', N_("Luminária embutida pequena")),
    ('LIGHT_SURFACE', N_("Luminária de sobrepor")),
    ('CEILING_FAN', N_("Ventilador de teto")),
    ('CEILING_FAN_SMALL', N_("Ventilador de teto pequeno")),
    ('VENT_CEILING', N_("Grelha de teto")),
    ('SMOKE_DETECTOR', N_("Detector de fumaça")),
    ('CO_DETECTOR', N_("Detector de CO")),
    ('SPRINKLER', N_("Sprinkler")),
    ('EXHAUST_FAN', N_("Exaustor")),
    ('CUSTOM_RECT', N_("Retângulo personalizado")),
    ('CUSTOM_CIRCLE', N_("Círculo personalizado")),
    ('PIPE_VERTICAL', N_("Tubo vertical")),
    ('PIPE_HORIZONTAL', N_("Tubo horizontal")),
    ('COLUMN', N_("Coluna")),
    ('BEAM', N_("Viga")),
)


def types():
    """Os 36 tipos de obstáculo, na ordem das listas de `hb_props_obstacles`."""
    return [tipo for tipo, _nome in TECHNICAL_ITEMS]


def entries():
    """Entradas da grade da categoria "Técnico": kind='TECHNICAL', id "BLK:TECHNICAL:<TIPO>"."""
    return [{"id": "BLK:TECHNICAL:" + tipo, "name": tr(nome), "kind": 'TECHNICAL', "obstacle_type": tipo,
             "thumb_file": ""} for tipo, nome in TECHNICAL_ITEMS]
