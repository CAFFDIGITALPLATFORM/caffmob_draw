"""Estado de sessão do painel BIBLIOTECA CAFFMOB (feature 012, T003; feature 014, T026; data-delta §6).

`WindowManager.btm_library`: estado do painel e a última categoria aberta, com a linha dela (o Criar armário usa essa
linha como padrão). Não vai para o arquivo.

Feature 014 (RN-09, D-10): três estados em `mode` (MIN só o rótulo, OPEN a coluna de categorias, MAX o retângulo com
a grade), `pinned` (fixo, o MAX não fecha com clique fora nem Esc), `rect` do retângulo (zeros = posição inicial),
`scroll` da grade, a aba (`tab`) e os filtros da área Texturas. `open` passa a ser derivado de `mode`: ler dá
`mode != 'MIN'`; gravar True abre a coluna e False minimiza, como o clique da 012 já fazia.
"""

import bpy  # type: ignore

MODES = [('MIN', "Minimizado", "Só o rótulo BIBLIOTECA CAFFMOB"),
         ('OPEN', "Aberto", "Coluna de categorias"),
         ('MAX', "Maximizado", "Retângulo com a grade")]
OPENING_MATERIALS = [
    ('branca', "Branca", "Esquadria branca laqueada (padrão)"),
    ('madeira', "Madeira", "Esquadria em madeira"),
    ('aluminio', "Alumínio", "Esquadria em alumínio"),
    ('blindex', "Blindex", "Esquadria em vidro temperado"),
]


def _get_open(self):
    return self.mode != 'MIN'


def _set_open(self, value):
    self.mode = 'OPEN' if value else 'MIN'


class BTM_PG_LibraryState(bpy.types.PropertyGroup):
    mode: bpy.props.EnumProperty(items=MODES, default='MIN')  # type: ignore
    open: bpy.props.BoolProperty(get=_get_open, set=_set_open)  # type: ignore
    pinned: bpy.props.BoolProperty(default=False)  # type: ignore
    rect: bpy.props.FloatVectorProperty(size=4, default=(0.0, 0.0, 0.0, 0.0))  # type: ignore
    # Janela própria do MAX (029, T032/D-09). Os ponteiros são de sessão; a posição do sistema é somente leitura.
    window_ptr: bpy.props.StringProperty(default="")  # type: ignore
    area_ptr: bpy.props.StringProperty(default="")  # type: ignore
    restore_area_type: bpy.props.StringProperty(default="")  # type: ignore
    window_x: bpy.props.IntProperty(default=0)  # type: ignore
    window_y: bpy.props.IntProperty(default=0)  # type: ignore
    window_width: bpy.props.IntProperty(default=0)  # type: ignore
    window_height: bpy.props.IntProperty(default=0)  # type: ignore
    scroll: bpy.props.FloatProperty(default=0.0, min=0.0)  # type: ignore
    tab: bpy.props.StringProperty(default='TEXTURES')  # type: ignore
    manufacturer: bpy.props.StringProperty()  # type: ignore
    collection: bpy.props.StringProperty()  # type: ignore
    search: bpy.props.StringProperty()  # type: ignore
    category: bpy.props.StringProperty()  # type: ignore
    line: bpy.props.StringProperty(default='COZ')  # type: ignore
    opening_material: bpy.props.EnumProperty(name="Material da esquadria", items=OPENING_MATERIALS,
                                             default='branca')  # type: ignore
    theme: bpy.props.EnumProperty(name="Tema", items=[('LIGHT', "Light", ""), ('DARK', "Dark", "")],
                                  default='LIGHT')  # type: ignore
    account_open: bpy.props.BoolProperty(default=False)  # type: ignore
    # Detalhe branco do módulo (medidas e ambiente antes de inserir/arrastar).
    detail_open: bpy.props.BoolProperty(default=False)  # type: ignore
    detail_key: bpy.props.StringProperty()  # type: ignore
    detail_model: bpy.props.StringProperty()  # type: ignore
    detail_name: bpy.props.StringProperty()  # type: ignore
    detail_line: bpy.props.StringProperty(default='COZ')  # type: ignore
    detail_width: bpy.props.FloatProperty(default=0.0, min=0.0)  # type: ignore
    detail_height: bpy.props.FloatProperty(default=0.0, min=0.0)  # type: ignore
    detail_depth: bpy.props.FloatProperty(default=0.0, min=0.0)  # type: ignore
    detail_thickness: bpy.props.FloatProperty(default=15.0, min=0.0)  # type: ignore
    detail_field: bpy.props.StringProperty()  # type: ignore
    detail_text: bpy.props.StringProperty()  # type: ignore
    detail_error: bpy.props.StringProperty()  # type: ignore


classes = (BTM_PG_LibraryState,)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    bpy.types.WindowManager.btm_library = bpy.props.PointerProperty(type=BTM_PG_LibraryState)


def unregister():
    if hasattr(bpy.types.WindowManager, 'btm_library'):
        del bpy.types.WindowManager.btm_library
    for cls in reversed(classes):
        if cls.is_registered:
            bpy.utils.unregister_class(cls)
