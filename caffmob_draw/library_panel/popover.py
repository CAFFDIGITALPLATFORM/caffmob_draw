"""Conteúdo de uma categoria da Biblioteca CAFFMob (feature 012, T024; D-15, D-16, RN-02, RN-15).

Abre num popover nativo (`WindowManager.popover`) com:
- os modelos prontos CAFFMob (`models_core`), montados pelo Padrão de Dimensões na linha da categoria;
- os módulos que o usuário salvou nessa categoria (`customize/library_io`).

A biblioteca de objetos (009) continua separada, em Inserir › Objetos.
"""

import bpy  # type: ignore

from ..data.i18n import tr
from . import categories, categories_core, models_core

_open = {'category': "", 'drawn': 0}       # `drawn`: quantas vezes o popover desenhou (testes de interface)


def _draw(self, context):
    layout = self.layout
    _open['drawn'] += 1
    name = _open['category']
    found = categories.find(name)
    line = found.line if found is not None else categories_core.DEFAULT_LINE
    head = layout.row(align=True)
    head.label(text=name, icon='ASSET_MANAGER')
    head.label(text=tr("Linha: {}").format(tr(categories_core.LINE_LABELS.get(line, line))))
    if found is not None and not found.fixed:
        op = head.operator("caffmob.library_category_set_line", text="", icon='PREFERENCES')
        op.category = name
    layout.separator()
    layout.label(text=tr("Modelos prontos"))
    models, warnings = models_core.load_default()
    grid = layout.grid_flow(columns=2, align=True)
    for model in models:
        op = grid.operator("caffmob.library_insert_model", text=tr(model.label), icon='MESH_CUBE')
        op.model_id, op.line = model.id, line
    for warning in warnings:
        layout.label(text=warning, icon='ERROR')
    layout.separator()
    layout.label(text=tr("Meus módulos"))
    from ..customize import library_io
    try:
        entries = [e for e in library_io.list_modules() if e["category"].casefold() == name.casefold()]
    except (OSError, ValueError) as exc:
        layout.label(text=tr("Biblioteca indisponível: {}").format(exc), icon='ERROR')
        return
    if not entries:
        hint = layout.row()
        hint.active = False
        hint.label(text=tr("Nenhum módulo salvo nesta categoria"))
    col = layout.column(align=True)
    for entry in entries:
        col.operator("caffmob.module_insert", text=entry["name"], icon='IMPORT').filepath = entry["blend"]


def show(context, category):
    _open['category'] = category
    context.window_manager.popover(_draw, ui_units_x=16)


class BTM_OT_LibraryInsertModel(bpy.types.Operator):
    """Insere o modelo pronto com as medidas, as chapas e a montagem do Padrão de Dimensões da linha"""
    bl_idname = "caffmob.library_insert_model"
    bl_label = "Inserir modelo"
    bl_options = {'REGISTER', 'UNDO'}

    model_id: bpy.props.StringProperty()  # type: ignore
    line: bpy.props.StringProperty(default='COZ')  # type: ignore
    width_mm: bpy.props.FloatProperty(name="Largura (mm)", default=0.0, min=0.0)  # type: ignore
    height_mm: bpy.props.FloatProperty(name="Altura (mm)", default=0.0, min=0.0)  # type: ignore
    depth_mm: bpy.props.FloatProperty(name="Profundidade (mm)", default=0.0, min=0.0)  # type: ignore

    def _tentar_v2(self, context, model):
        """Insere pelo construtor v2 quando dá; `False` deixa o caminho da construção antiga seguir.

        A galeria nativa monta o mesmo catálogo no motor novo (`armario_v2/galeria_v2.py`), com as medidas do card da
        biblioteca. O L já existe no armário v2 (`cantos.carcassa_l`, editor de armário em L 2026-12-08), então ele
        entra no v2; canto reto, oblíquo e côncavo ainda não existem no v2 e continuam na construção antiga, e a
        preferência `converter_galeria_em_v2` desligada devolve o comportamento antigo inteiro — EXCETO no L
        (fix 2026-12-09): a construção antiga do L são duas caixas coladas (o bug do GEISE), então o L
        sempre usa o v2, com a preferência ligada ou não.
        """
        if model.kind != 'MODULE' or model.corner_kind not in ('NONE', 'L'):
            return False
        from ..armario_v2 import galeria, galeria_v2
        if model.corner_kind != 'L' and not galeria.preferencia_ligada():
            return False
        linha = self.line if self.line in categories_core.LINES else 'COZ'
        raiz, gerou, avisos = galeria_v2.inserir(
            context, model.id, linha, largura=self.width_mm or None, altura=self.height_mm or None,
            profundidade=self.depth_mm or None)
        if raiz is None:
            return False
        for aviso in avisos:
            self.report({'WARNING'}, aviso)
        raiz['btm_model_id'] = model.id
        if not gerou:
            self.report({'WARNING'}, tr("Armário no construtor novo: o Gerar recusou, confira o contrato de chapas"))
        return True

    def execute(self, context):
        model = models_core.find_any(self.model_id)
        if model is None:
            self.report({'ERROR'}, tr("Modelo não encontrado: {}").format(self.model_id))
            return {'CANCELLED'}
        if self._tentar_v2(context, model):
            return {'FINISHED'}
        if model.kind in ('DOOR', 'WINDOW'):
            from ..openings import build, door_core, window_core
            state = getattr(context.window_manager, 'btm_library', None) if context.window_manager else None
            mat = (getattr(state, 'opening_material', "") if state is not None else "") or model.default_material
            w = (self.width_mm / 1000.0) if self.width_mm > 0 else (model.width_mm / 1000.0)
            h = (self.height_mm / 1000.0) if self.height_mm > 0 else (model.height_mm / 1000.0)
            wall = 0.15
            if model.kind == 'WINDOW':
                parts = window_core.window_parts(w, h, wall, model=model.opening_model, material=mat)
            else:
                lw, lh = door_core.leaf_size(w, h, model=model.opening_model)
                parts = door_core.door_parts(lw, lh, wall, model=model.opening_model, material=mat)
            col = context.collection or context.scene.collection
            root = bpy.data.objects.new(model.label, None)
            col.objects.link(root)
            root.location = context.scene.cursor.location.copy()
            if model.kind == 'WINDOW' and abs(root.location.z) < 1e-9:
                root.location.z = model.sill_mm / 1000.0
            root.btm_plane.object_kind = 'OPENING'
            root.btm_opening_real['opening_model'] = model.opening_model
            # Medidas do vão guardadas na raiz: a troca de acabamento refaz as peças por elas, sem crescer a porta.
            root['btm_opening_w'] = float(w)
            root['btm_opening_h'] = float(h)
            from ..openings import props as openings_props
            indice = openings_props.material_index(mat)
            if indice >= 0:
                root.btm_opening_real['opening_material'] = indice
            # BUG-20261204-KIND: a porta/janela da biblioteca nasce sem o tipo gravado e o sync
            # (`openings/sync._kind`) lê 'NONE' como vão livre — a folha era descartada na montagem seguinte.
            root.btm_opening_real.kind = ('WINDOW' if model.kind == 'WINDOW'
                                          else 'DOUBLE_DOOR' if door_core.is_double_leaf(model.opening_model)
                                          else 'DOOR')
            # O painel mostra `btm_opening.opening_type` como "Tipo de Abertura" e o resolvedor o lê quando o
            # tipo real não foi gravado: sem gravar aqui ele ficava no padrão 'DOOR' e a janela da biblioteca
            # resolvia `detail='DOOR'` (e mostrava "Porta" no painel).
            root.btm_opening.opening_type = 'WINDOW' if model.kind == 'WINDOW' else 'DOOR'
            for key, child in build.build(parts, col, window=model.kind == 'WINDOW').items():
                child.parent = root
                child['caffmob_papel'] = str(key)
            for other in list(context.selected_objects):
                other.select_set(False)
            root.select_set(True)
            context.view_layer.objects.active = root
            # A porta/janela da biblioteca nasce solta no piso: sem parede por perto ela fica
            # onde caiu; sobre uma parede (ou perto dela, 0,3 m) ela é hospedada nela — pai,
            # direção, espessura e corte — para o arraste e o vão funcionarem como nas portas
            # do construtor de paredes (a porta solta era arrastada pelo G nativo até o meio
            # do cômodo, sem corte e fora da espessura).
            from ..operators import doors_windows as dw
            parede = dw.parede_mais_proxima_xy(context, context.scene.cursor.location)
            if parede is not None:
                dw.hospedar_abertura_na_parede(context, parede, root, context.scene.cursor.location)
            return {'FINISHED'}

        kwargs = dict(cabinet_type=model.cabinet_type, line=self.line if self.line in categories_core.LINES else 'COZ',
                      door_swing=model.door_swing, shelves=model.shelves)
        width_mm = self.width_mm if self.width_mm > 0 else model.width_mm
        if width_mm:
            kwargs['width'] = width_mm / 1000.0
        if self.height_mm > 0:
            kwargs['height'] = self.height_mm / 1000.0
        if self.depth_mm > 0:
            kwargs['depth'] = self.depth_mm / 1000.0
        kwargs['structure_id'] = models_core.model_structure(model, kwargs['line'])     # feature 015 (RN-13)
        res = bpy.ops.caffmob.cabinet_builder(**kwargs)
        if 'FINISHED' in res and context.active_object is not None:
            obj = context.active_object
            obj['btm_model_id'] = model.id
            obj['btm_drawers'] = int(model.drawers)
            obj['btm_corner_kind'] = model.corner_kind
            obj['btm_right_width_mm'] = float(model.right_width_mm)
            from . import ops_replace
            ops_replace.sync_preset_extras(obj)
        return res


classes = (BTM_OT_LibraryInsertModel,)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(classes):
        if cls.is_registered:
            bpy.utils.unregister_class(cls)
