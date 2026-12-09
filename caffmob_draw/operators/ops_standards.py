"""Operadores do Padrão de Dimensões (T032–T034, T045; D-16, D-16a, RN-23, RF-057, RF-058).

- `caffmob.standards_configurator`: Configurador de Dimensões (rascunho → aplicar com confirmação de N módulos).
- `caffmob.standards_apply`: aplica o rascunho atual (uso em painéis e scripts).
- Gestão: definir ativa, duplicar, renomear, excluir (embutidas protegidas).
- Arquivos: exportar/importar `.btmdim.json` e `DIMENSIONEXPORT` (formato de exportação de dimensões).
- `caffmob.standards_report`: janela com o relatório da última aplicação/importação.

Feature 012 (T033, T034; D-22, RN-10): mudar o padrão global (Configurador, Aplicar, Definir ativa) só grava e
ativa; quem decide o que muda na cena são as duas perguntas: `caffmob.standards_apply_scene` ("Aplicar a todos os
módulos existentes na cena?") e, se houver módulos com padrão diferente do global anterior,
`caffmob.standards_apply_differ` ("Aplicar também nos móveis que diferem do padrão global anterior?").
"""

import os

import bpy  # type: ignore
from bpy_extras.io_utils import ExportHelper, ImportHelper  # type: ignore

from ..data.i18n import tr
from ..data import dimension_schema as schema
from ..standards import api, io_json, io_promob, sync

# Relatório da última aplicação/importação (mostrado por caffmob.standards_report).
_LAST_REPORT = {'title': "", 'lines': []}
PENDING_ROWS = 8


def _set_report(title, lines):
    _LAST_REPORT['title'] = title
    _LAST_REPORT['lines'] = list(lines)


def _show_report(context):
    if bpy.app.background or context.window is None:
        return
    bpy.ops.caffmob.standards_report('INVOKE_DEFAULT')


def _apply_report_lines(report):
    lines = [tr("Definição: {}").format(report.get('definition', '')),
             tr("Módulos atualizados: {} (cozinha {}, dormitório {})").format(report.get('modules_updated', 0), report.get('frameless', 0), report.get('closets', 0))]
    changes = report.get('changes') or []
    if changes:
        lines.append(tr("Parâmetros alterados: {}").format(len(changes)))
        lines += [f"  {c['label']}: {c['old']} → {c['new']}" for c in changes[:20]]
        if len(changes) > 20:
            lines.append(tr("  … e mais {}").format(len(changes) - 20))
    skipped = report.get('skipped_manual') or []
    if skipped:
        lines.append(tr("Medidas manuais preservadas: {}").format(len(skipped)))
        lines += [f"  {module}: {name}" for module, name in skipped[:10]]
    without = report.get('without_target') or []
    if without:
        lines.append(tr("Sem destino nas bibliotecas atuais (valem para a lista de peças): {}").format(len(without)))
        lines += [f"  {schema.label(k)}" for k in without[:10]]
    return lines


def _sync_report_message(report):
    return (tr("Padrão aplicado: {} módulo(s) atualizado(s); {} medida(s) manual(is) preservada(s).").format(report.get('modules_updated', 0), len(report.get('skipped_manual') or [])))


# ----------------------------------------------------------------------------------------------------------------
# Banco local do padrão da marcenaria (feature 067, D-26, D-27, R11)
# ----------------------------------------------------------------------------------------------------------------

def _persist(operator, context, definition):
    """Grava a definição no banco depois da mudança no arquivo. Versão mais antiga que a do banco: pergunta antes."""
    from ..standards import store
    status = store.persist(context.scene, definition)
    if status == 'OLDER':
        if bpy.app.background or context.window is None:
            operator.report({'WARNING'}, tr("O banco tem uma versão mais nova de \"{}\"; nada foi gravado nele.")
                            .format(definition.name))
        else:
            bpy.ops.caffmob.standards_store_overwrite('INVOKE_DEFAULT', uid=definition.uid)
    elif status == 'UNAVAILABLE':
        operator.report({'WARNING'}, tr("O padrão ficou só neste arquivo: o banco local está indisponível."))
    return status


class BTM_OT_StandardsStoreOverwrite(bpy.types.Operator):
    """Grava no banco local uma definição mais antiga que a versão guardada nele"""
    bl_idname = "caffmob.standards_store_overwrite"
    bl_label = "Gravar versão mais antiga?"
    bl_options = {'REGISTER', 'INTERNAL'}

    uid: bpy.props.StringProperty(options={'HIDDEN'})  # type: ignore

    def invoke(self, context, event):
        definition = api.find_definition(context.scene, uid=self.uid)
        name = definition.name if definition is not None else self.uid
        return context.window_manager.invoke_confirm(
            self, event, title=tr("Gravar versão mais antiga?"),
            message=tr("O banco do padrão tem uma versão mais nova de \"{}\". Substituir pela deste arquivo?").format(name),
            confirm_text=tr("Substituir"), icon='WARNING')

    def execute(self, context):
        from ..standards import store
        definition = api.find_definition(context.scene, uid=self.uid)
        if definition is None:
            return {'CANCELLED'}
        store.persist(context.scene, definition, confirmed=True)
        return {'FINISHED'}


# ----------------------------------------------------------------------------------------------------------------
# Configurador
# ----------------------------------------------------------------------------------------------------------------

def draw_pending(layout, scene, draft):
    changes = api.pending_changes(scene, draft)
    box = layout.box()
    if not changes:
        box.label(text="Nenhuma alteração pendente.", icon='CHECKMARK')
        return changes
    box.label(text=tr("Alterações pendentes: {}").format(len(changes)), icon='MODIFIER')
    col = box.column(align=True)
    for change in changes[:PENDING_ROWS]:
        col.label(text=f"{change['label']}: {change['old']} → {change['new']}")
    if len(changes) > PENDING_ROWS:
        col.label(text=tr("… e mais {}").format(len(changes) - PENDING_ROWS))
    return changes


def draw_editor(layout, context, draft):
    """Painel direito do Configurador: imagem de referência, campo do valor, faixa e erro."""
    from ..standards import previews
    param = schema.get_param(draft.selected_key)
    col = layout.column()
    icon = previews.icon_id(param.image_key if param else 'max_measures')
    if icon:
        col.template_icon(icon_value=icon, scale=12.0)
    else:
        col.label(text="Imagem de referência indisponível.", icon='IMAGE_DATA')
    if param is None:
        col.label(text="Selecione um parâmetro na árvore.", icon='INFO')
        return
    title = schema.line_label(param.line) if param.line != 'GLOBAL' else tr("Medidas Máximas")
    if param.component:
        title += f" › {schema.COMPONENTS_BY_CODE[param.component].label_pt}"
    col.label(text=title)
    col.label(text=param.label_pt, icon='DRIVER_DISTANCE')
    if param.type == 'ENUM':
        col.prop(draft, "edit_enum", text="")
    else:
        col.prop(draft, "edit_text", text="")
        unit = api.user_unit(context.scene)
        low = api.format_param_value(param, param.min, unit) if param.min is not None else "—"
        high = api.format_param_value(param, param.max, unit) if param.max is not None else "—"
        col.label(text=tr("Faixa: {} a {}").format(low, high), icon='INFO')
    if draft.error:
        row = col.row()
        row.alert = True
        row.label(text=draft.error, icon='ERROR')


class BTM_OT_StandardsConfigurator(bpy.types.Operator):
    """Abre o Configurador de Dimensões: padrão de medidas, chapas, fitas e limites de todas as linhas"""
    bl_idname = "caffmob.standards_configurator"
    bl_label = "Configurador de Dimensões"
    bl_options = {'REGISTER', 'UNDO'}

    def invoke(self, context, event):
        try:
            api.begin_draft(context.scene, context.window_manager)
        except api.StandardsError as exc:
            self.report({'ERROR'}, str(exc))
            return {'CANCELLED'}
        definition = api.active_definition(context.scene)
        confirm = "Fechar" if definition.builtin else "Aplicar"
        return context.window_manager.invoke_props_dialog(self, width=980, title="Configurador de Dimensões",
                                                          confirm_text=confirm)

    def draw(self, context):
        scene = context.scene
        draft = context.window_manager.btm_standards_draft
        definition = api.draft_definition(scene, draft)
        layout = self.layout
        row = layout.row()
        if definition is not None and definition.builtin:
            row.label(text=tr("{} (somente leitura)").format(definition.name), icon='LOCKED')
            row.operator("caffmob.standards_duplicate", text="Duplicar para editar", icon='DUPLICATE')
        else:
            row.prop(draft, "definition_name", text="Definição")
        split = layout.split(factor=0.55)
        left = split.column()
        left.prop(draft, "search", text="", icon='VIEWZOOM')
        left.template_list("BTM_UL_StandardsTree", "", draft, "tree", draft, "tree_index", rows=20, maxrows=20)
        right = split.column()
        draw_editor(right, context, draft)
        changes = draw_pending(layout, scene, draft)
        if definition is not None and not definition.builtin:
            row = layout.row(align=True)
            row.label(text=tr("Montagem"))
            row.prop(draft, "assembly", expand=True)
        if changes and definition is not None and not definition.builtin:
            row = layout.row()
            row.active = False
            row.label(text=tr("Ao aplicar, o sistema pergunta se os módulos da cena devem mudar."), icon='MOD_BUILD')

    def execute(self, context):
        scene = context.scene
        draft = context.window_manager.btm_standards_draft
        definition = api.draft_definition(scene, draft)
        if definition is None:
            self.report({'ERROR'}, "A definição em edição não existe mais.")
            return {'CANCELLED'}
        if definition.builtin:
            return {'FINISHED'}
        try:
            api.apply_draft(scene, draft, modules=[])
        except api.StandardsError as exc:
            self.report({'ERROR'}, str(exc))
            return {'CANCELLED'}
        _persist(self, context, definition)
        ask_apply(context, definition.uid)
        return {'FINISHED'}


class BTM_OT_StandardsApply(bpy.types.Operator):
    """Aplica o rascunho do Configurador à definição e atualiza os módulos do projeto"""
    bl_idname = "caffmob.standards_apply"
    bl_label = "Aplicar Padrão de Dimensões"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        draft = context.window_manager.btm_standards_draft
        definition = api.draft_definition(context.scene, draft)
        try:
            api.apply_draft(context.scene, draft, modules=[])
        except api.StandardsError as exc:
            self.report({'ERROR'}, str(exc))
            return {'CANCELLED'}
        _persist(self, context, definition)
        ask_apply(context, definition.uid if definition is not None else "")
        return {'FINISHED'}


# ----------------------------------------------------------------------------------------------------------------
# Gestão das definições
# ----------------------------------------------------------------------------------------------------------------

def _definition_items(self, context):
    data = api.standards(context.scene)
    items = []
    if data is not None:
        for index, definition in enumerate(data.definitions):
            icon = 'LOCKED' if definition.builtin else 'PRESET'
            items.append((definition.uid, definition.name, definition.source, icon, index))
    _definition_items.cache = items   # mantém as strings vivas (EnumProperty dinâmico)
    return items or [('NONE', "Nenhuma", "", 'NONE', 0)]


class BTM_OT_StandardsSetActive(bpy.types.Operator):
    """Define a definição ativa do projeto e atualiza os módulos existentes"""
    bl_idname = "caffmob.standards_set_active"
    bl_label = "Definir Definição Ativa"
    bl_options = {'REGISTER', 'UNDO'}
    bl_property = "definition"

    definition: bpy.props.EnumProperty(name="Definição", items=_definition_items)  # type: ignore

    def invoke(self, context, event):
        return context.window_manager.invoke_props_dialog(self, title="Definir Definição Ativa",
                                                          confirm_text="Definir")

    def draw(self, context):
        layout = self.layout
        layout.prop(self, "definition")
        hint = layout.row()
        hint.active = False
        hint.label(text=tr("Depois o sistema pergunta se os módulos da cena devem mudar."), icon='MOD_BUILD')

    def execute(self, context):
        scene = context.scene
        definition = api.find_definition(scene, uid=self.definition)
        if definition is None:
            self.report({'ERROR'}, "Definição não encontrada.")
            return {'CANCELLED'}
        previous = api.active_definition(scene)
        previous_uid = previous.uid if previous is not None else ""
        api.set_active(scene, definition)
        from ..standards import store
        store.remember_active(definition.uid)                    # 067 D-26: arquivo novo abre com ela
        sync.apply_definition(scene, definition, modules=[])     # propriedades de cena; módulos pelas perguntas
        ask_apply(context, previous_uid)
        return {'FINISHED'}


class BTM_OT_StandardsDuplicate(bpy.types.Operator):
    """Duplica a definição ativa como cópia editável (a cópia passa a ser a ativa)"""
    bl_idname = "caffmob.standards_duplicate"
    bl_label = "Duplicar Definição"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        scene = context.scene
        try:
            api.ensure_ready(scene)
            new = api.duplicate_definition(scene, api.active_definition(scene))
        except api.StandardsError as exc:
            self.report({'ERROR'}, str(exc))
            return {'CANCELLED'}
        draft = context.window_manager.btm_standards_draft
        if draft.definition_uid:
            # Configurador aberto sobre a embutida: o rascunho passa a editar a cópia.
            draft.definition_uid = new.uid
            draft.definition_name = new.name
        if _persist(self, context, new) == 'SAVED':
            from ..standards import store
            store.remember_active(new.uid)
        self.report({'INFO'}, tr("Definição \"{}\" criada e ativa.").format(new.name))
        return {'FINISHED'}


class BTM_OT_StandardsRename(bpy.types.Operator):
    """Renomeia a definição ativa"""
    bl_idname = "caffmob.standards_rename"
    bl_label = "Renomear Definição"
    bl_options = {'REGISTER', 'UNDO'}

    name: bpy.props.StringProperty(name="Nome")  # type: ignore

    @classmethod
    def poll(cls, context):
        definition = api.active_definition(context.scene)
        return definition is not None and not definition.builtin

    def invoke(self, context, event):
        self.name = api.active_definition(context.scene).name
        return context.window_manager.invoke_props_dialog(self, title="Renomear Definição")

    def execute(self, context):
        name = self.name.strip()
        if not name:
            self.report({'ERROR'}, "Informe um nome.")
            return {'CANCELLED'}
        definition = api.active_definition(context.scene)
        if name != definition.name:
            definition.name = api.unique_name(context.scene, name)
            _persist(self, context, definition)
        return {'FINISHED'}


class BTM_OT_StandardsDelete(bpy.types.Operator):
    """Exclui a definição ativa (as embutidas não podem ser excluídas)"""
    bl_idname = "caffmob.standards_delete"
    bl_label = "Excluir Definição"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        definition = api.active_definition(context.scene)
        return definition is not None and not definition.builtin

    def invoke(self, context, event):
        definition = api.active_definition(context.scene)
        return context.window_manager.invoke_confirm(
            self, event, title="Excluir Definição", message=tr("Excluir \"{}\"?").format(definition.name),
            confirm_text="Excluir", icon='WARNING')

    def execute(self, context):
        definition = api.active_definition(context.scene)
        uid = definition.uid if definition is not None else ""
        try:
            api.remove_definition(context.scene, definition)
        except api.StandardsError as exc:
            self.report({'ERROR'}, str(exc))
            return {'CANCELLED'}
        from ..standards import store
        store.forget(uid)
        active = api.active_definition(context.scene)
        if active is not None:
            store.remember_active(active.uid)
        return {'FINISHED'}


# ----------------------------------------------------------------------------------------------------------------
# Arquivos
# ----------------------------------------------------------------------------------------------------------------

def _default_filename(context, extension):
    definition = api.active_definition(context.scene)
    base = definition.name if definition else "padrao"
    safe = "".join(ch if ch.isalnum() or ch in " -_." else "_" for ch in base).strip() or "padrao"
    return safe + extension


class BTM_OT_StandardsExportJSON(bpy.types.Operator, ExportHelper):
    """Exporta a definição ativa para um arquivo .btmdim.json"""
    bl_idname = "caffmob.standards_export_json"
    bl_label = "Exportar Definição (JSON)"
    bl_options = {'REGISTER'}

    filename_ext = ".btmdim.json"
    filter_glob: bpy.props.StringProperty(default="*.btmdim.json;*.json", options={'HIDDEN'})  # type: ignore

    def invoke(self, context, event):
        if not self.filepath:
            self.filepath = os.path.join(io_json.user_folder(), _default_filename(context, self.filename_ext))
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}

    def execute(self, context):
        definition = api.active_definition(context.scene)
        if definition is None:
            self.report({'ERROR'}, "Nenhuma definição ativa.")
            return {'CANCELLED'}
        try:
            io_json.export_definition(self.filepath, definition)
        except OSError as exc:
            self.report({'ERROR'}, tr("Não foi possível gravar: {}").format(exc))
            return {'CANCELLED'}
        self.report({'INFO'}, tr("Definição exportada: {}").format(self.filepath))
        return {'FINISHED'}


class BTM_OT_StandardsImportJSON(bpy.types.Operator, ImportHelper):
    """Importa uma definição de um arquivo .btmdim.json"""
    bl_idname = "caffmob.standards_import_json"
    bl_label = "Importar Definição (JSON)"
    bl_options = {'REGISTER', 'UNDO'}

    filename_ext = ".btmdim.json"
    filter_glob: bpy.props.StringProperty(default="*.btmdim.json;*.json", options={'HIDDEN'})  # type: ignore

    def execute(self, context):
        try:
            definition, warnings = io_json.import_definition(context.scene, self.filepath)
        except (io_json.StandardFileError, api.StandardsError) as exc:
            self.report({'ERROR'}, str(exc))
            return {'CANCELLED'}
        _persist(self, context, definition)
        _set_report("Definição importada", [tr("Definição: {}").format(definition.name)] + [tr("  {}").format(w) for w in warnings])
        self.report({'INFO'}, tr("Definição \"{}\" importada ({} aviso(s)).").format(definition.name, len(warnings)))
        _show_report(context)
        return {'FINISHED'}


class BTM_OT_StandardsImportPromob(bpy.types.Operator, ImportHelper):
    """Importa uma configuração de dimensões exportada (DIMENSIONEXPORT)"""
    bl_idname = "caffmob.standards_import_promob"
    bl_label = "Importar dimensões"
    bl_options = {'REGISTER', 'UNDO'}

    filename_ext = ".xml"
    filter_glob: bpy.props.StringProperty(default="*.xml;*.dimensionExport", options={'HIDDEN'})  # type: ignore

    def execute(self, context):
        scene = context.scene
        try:
            doc = io_promob.read_dimensionexport(self.filepath)
            data = io_promob.to_definition_data(doc)
            standards = api.ensure_ready(scene)
        except (io_promob.PromobFormatError, api.StandardsError) as exc:
            self.report({'ERROR'}, str(exc))
            return {'CANCELLED'}
        from ..standards import builtin
        name = api.unique_name(scene, data['name'])
        definition = standards.definitions.add()
        definition.uid = api.new_uid()
        definition.name = name
        definition.market = 'BR'
        definition.source = 'PROMOB_IMPORT'
        definition.updated_at = builtin.now_iso()
        builtin.fill_from_schema(definition, 'BR')
        for key, value in data['values'].items():
            api.set_value(definition, key, value)
        for raw in data['raw_attributes']:
            item = definition.raw_attributes.add()
            item.attr_id, item.value, item.key = raw['id'], raw['value'], raw['key']
        definition.assembly = data.get('assembly', 'LATERAL')      # feature 012 (D-27): CAFF_MONTAGEM
        from ..standards import group_assembly
        definition.group_assembly = group_assembly.dumps(data.get('group_assembly') or {})   # feature 015 (D-08)
        rep = data['report']
        lines = [tr("Definição: {}").format(name),
                 tr("Atributos no arquivo: {}; reconhecidos: {}").format(rep['total'], rep['mapped']),
                 tr("Não reconhecidos (mantidos para reexportação): {}").format(len(rep['unrecognized'])),
                 tr("  dos quais de família conhecida sem componente equivalente: {}").format(len(rep['confirmed_without_equivalent']))]
        if rep['invalid']:
            lines.append(tr("Valores inválidos ignorados: {}").format(', '.join(rep['invalid'][:10])))
        if rep['duplicates']:
            lines.append(tr("IDs duplicados (vale o último): {}").format(', '.join(rep['duplicates'][:10])))
        if rep.get('assembly_warning'):
            lines.append(rep['assembly_warning'])
        lines.extend(rep.get('caff_warnings') or [])
        lines.append(tr("Use \"Definir ativa\" para aplicar esta definição ao projeto."))
        _persist(self, context, definition)
        _set_report(tr("Importação de dimensões"), lines)
        self.report({'INFO'}, tr("\"{}\": {} de {} atributos reconhecidos.").format(name, rep['mapped'], rep['total']))
        _show_report(context)
        return {'FINISHED'}


class BTM_OT_StandardsExportPromob(bpy.types.Operator, ExportHelper):
    """Exporta a definição ativa no formato DIMENSIONEXPORT"""
    bl_idname = "caffmob.standards_export_promob"
    bl_label = "Exportar dimensões"
    bl_options = {'REGISTER'}

    filename_ext = ".xml"
    filter_glob: bpy.props.StringProperty(default="*.xml", options={'HIDDEN'})  # type: ignore

    def execute(self, context):
        definition = api.active_definition(context.scene)
        if definition is None:
            self.report({'ERROR'}, "Nenhuma definição ativa.")
            return {'CANCELLED'}
        values = api.definition_values(definition)
        raw = [{'id': r.attr_id, 'value': r.value, 'key': r.key} for r in definition.raw_attributes]
        if not raw:
            raw = io_promob.attributes_from_values(values)
        try:
            io_promob.write_dimensionexport(self.filepath, definition.name, values, raw,
                                            assembly=getattr(definition, 'assembly', 'LATERAL'),
                                            group_assembly=definition.group_assembly)
        except OSError as exc:
            self.report({'ERROR'}, tr("Não foi possível gravar: {}").format(exc))
            return {'CANCELLED'}
        self.report({'INFO'}, tr("Dimensões exportadas: {}").format(self.filepath))
        return {'FINISHED'}


# Tudo de uma vez (067 D-28, RF-033) -----------------------------------------------------------------------------

def _all_documents(scene):
    """O padrão da marcenaria: as definições do banco e as não embutidas do arquivo (a do arquivo vale no uid igual)."""
    from ..standards import store
    documents = {}
    try:
        for document in store.get().documents():
            documents[document["uid"]] = document
    except (store.StoreError, OSError):
        pass
    data = api.standards(scene)
    for definition in (data.definitions if data is not None else ()):
        if not definition.builtin:
            documents[definition.uid] = io_json.definition_document(definition)
    return sorted(documents.values(), key=lambda d: str(d.get("name", "")))


class BTM_OT_StandardsExportAll(bpy.types.Operator, ExportHelper):
    """Exporta todas as definições do padrão da marcenaria num arquivo .btmdim-pack.json"""
    bl_idname = "caffmob.standards_export_all"
    bl_label = "Exportar todas as definições"
    bl_options = {'REGISTER'}

    filename_ext = io_json.PACK_EXTENSION
    filter_glob: bpy.props.StringProperty(default="*.btmdim-pack.json", options={'HIDDEN'})  # type: ignore

    def execute(self, context):
        from ..standards import store_core
        documents = _all_documents(context.scene)
        if not documents:
            self.report({'WARNING'}, tr("Nenhuma definição própria para exportar."))
            return {'CANCELLED'}
        try:
            io_json.write_document(self.filepath, io_json.pack_documents(documents, store_core.now_utc()))
        except OSError as exc:
            self.report({'ERROR'}, tr("Não foi possível gravar: {}").format(exc))
            return {'CANCELLED'}
        self.report({'INFO'}, tr("{} definição(ões) exportada(s): {}").format(len(documents), self.filepath))
        return {'FINISHED'}


class BTM_PG_ImportChoice(bpy.types.PropertyGroup):
    uid: bpy.props.StringProperty()  # type: ignore
    label: bpy.props.StringProperty()  # type: ignore
    replace: bpy.props.BoolProperty(name="Substituir", default=False)  # type: ignore


class BTM_OT_StandardsImportAll(bpy.types.Operator, ImportHelper):
    """Importa um pacote .btmdim-pack.json (ou um .btmdim.json); nenhuma definição existente é substituída sem marcar"""
    bl_idname = "caffmob.standards_import_all"
    bl_label = "Importar definições"
    bl_options = {'REGISTER', 'UNDO'}

    filename_ext = io_json.PACK_EXTENSION
    filter_glob: bpy.props.StringProperty(default="*.btmdim-pack.json;*.btmdim.json;*.json", options={'HIDDEN'})  # type: ignore
    choices: bpy.props.CollectionProperty(type=BTM_PG_ImportChoice)  # type: ignore
    reviewed: bpy.props.BoolProperty(default=False, options={'HIDDEN', 'SKIP_SAVE'})  # type: ignore

    def _documents(self):
        return io_json.unpack_documents(io_json.read_document(self.filepath))

    def _conflicts(self, context, documents):
        """Uid já existente (no arquivo ou no banco) com conteúdo diferente."""
        from ..standards.store_core import same_content
        current = {d["uid"]: d for d in _all_documents(context.scene)}
        return [d for d in documents if d.get("uid") in current and not same_content(current[d["uid"]], d)]

    def execute(self, context):
        try:
            documents = self._documents()
        except io_json.StandardFileError as exc:
            self.report({'ERROR'}, str(exc))
            return {'CANCELLED'}
        conflicts = self._conflicts(context, documents)
        if conflicts and not self.reviewed and context.window is not None and not bpy.app.background:
            self.choices.clear()
            for document in conflicts:
                item = self.choices.add()
                item.uid, item.label = document["uid"], str(document.get("name", document["uid"]))
            self.reviewed = True
            return context.window_manager.invoke_props_dialog(self, width=420, title=tr("Definições já existentes"))
        replace = {c.uid for c in self.choices if c.replace}
        return self._apply(context, documents, replace)

    def draw(self, context):
        layout = self.layout
        layout.label(text=tr("Estas definições já existem com valores diferentes. Marque as que devem ser substituídas:"))
        for item in self.choices:
            layout.prop(item, "replace", text=item.label)

    def _apply(self, context, documents, replace):
        """Conflito não marcado não entra em lugar nenhum (nem no banco, nem no arquivo)."""
        from ..standards import store
        from ..standards.store_core import BUILTIN_UIDS
        scene = context.scene
        conflicts = {d["uid"] for d in self._conflicts(context, documents)}
        chosen = [d for d in documents if d.get("uid") not in BUILTIN_UIDS
                  and (d.get("uid") not in conflicts or d.get("uid") in replace)]
        try:
            store.get().import_documents(chosen, replace=replace)
            store.changed()                     # 067 onda 7: a importação também sobe para a nuvem
        except (store.StoreError, OSError) as exc:
            self.report({'WARNING'}, tr("O banco local está indisponível: {}").format(exc))
        added = replaced = 0
        for document in chosen:
            existing = api.find_definition(scene, uid=document["uid"])
            if existing is not None:
                if document["uid"] not in replace:
                    continue                     # mesmo conteúdo: nada a fazer
                api.remove_definition(scene, existing)
                replaced += 1
            else:
                added += 1
            io_json.definition_from_document(scene, document)
        self.report({'INFO'}, tr("Importadas: {}; substituídas: {}; mantidas sem marcar: {}.").format(
            added, replaced, len(conflicts - set(replace))))
        return {'FINISHED'}


# ----------------------------------------------------------------------------------------------------------------
# Relatório (T045)
# ----------------------------------------------------------------------------------------------------------------

CONFLICT_CHOICES = (
    ('KEEP_MINE', "Manter a minha", "Envia a versão deste computador por cima da versão da nuvem"),
    ('KEEP_CLOUD', "Manter a da nuvem", "Grava no banco local a versão que está na nuvem"),
    ('KEEP_DELETED', "Manter apagado", "Confirma a exclusão nos dois lados"),
    ('KEEP_EDIT', "Manter a edição", "Desfaz a exclusão com a versão editada"),
)


class BTM_OT_StandardsConflictResolve(bpy.types.Operator):
    """Resolve um conflito do Padrão de Dimensões com a nuvem"""
    bl_idname = "caffmob.standards_conflict_resolve"
    bl_label = "Resolver conflito de padrão"
    bl_options = {'INTERNAL'}

    uid: bpy.props.StringProperty()  # type: ignore
    choice: bpy.props.EnumProperty(items=CONFLICT_CHOICES)  # type: ignore

    @classmethod
    def description(cls, _context, properties):
        return next((tr(d) for key, _l, d in CONFLICT_CHOICES if key == properties.choice), "")

    def execute(self, context):
        from ..standards import sync_cloud, sync_core
        conflict = next((c for c in sync_cloud.conflicts() if c['uid'] == self.uid), None)
        if conflict is None or self.choice not in sync_core.CHOICES.get(conflict['tipo'], ()):
            self.report({'WARNING'}, tr("Este conflito já foi resolvido."))
            return {'CANCELLED'}
        result = {}

        def done(ok, message):
            result.update(ok=ok, message=message)
            if not ok and message:
                print(f"CAFFMob Draw: {message}")
        sync_cloud.resolve(self.uid, self.choice, done)
        if result and not result['ok']:                 # resposta imediata (escolha local ou sem nuvem)
            self.report({'WARNING'}, result['message'] or tr("Não foi possível resolver o conflito."))
            return {'CANCELLED'}
        return {'FINISHED'}


class BTM_OT_StandardsReport(bpy.types.Operator):
    """Mostra o relatório da última aplicação ou importação do Padrão de Dimensões"""
    bl_idname = "caffmob.standards_report"
    bl_label = "Relatório do Padrão de Dimensões"
    bl_options = {'INTERNAL'}

    def invoke(self, context, event):
        return context.window_manager.invoke_popup(self, width=620)

    def draw(self, context):
        layout = self.layout
        layout.label(text=_LAST_REPORT['title'] or tr("Sem relatório."), icon='INFO')
        col = layout.column(align=True)
        for line in _LAST_REPORT['lines']:
            col.label(text=line)

    def execute(self, context):
        return {'FINISHED'}


# ----------------------------------------------------------------------------------------------------------------
# As duas perguntas ao mudar o padrão global (feature 012, T033; D-22, RN-10, RN-11)
# ----------------------------------------------------------------------------------------------------------------

def ask_apply(context, previous_uid):
    """Abre a 1ª pergunta (com janela); sem janela, nada muda na cena (scripts chamam o operador com EXEC)."""
    if bpy.app.background or context.window is None:
        return
    bpy.ops.caffmob.standards_apply_scene('INVOKE_DEFAULT', previous_uid=previous_uid)


def _apply_names(context, names, objects):
    definition = api.active_definition(context.scene)
    chosen = [objects[name] for name in names if name in objects]
    if definition is None or not chosen:
        return 0
    report = sync.apply_definition(context.scene, definition, modules=chosen)
    _set_report(tr("Padrão de Dimensões aplicado"), _apply_report_lines(report))
    return report.get('caffmob', 0)


def _draw_counts(layout, the_plan):
    col = layout.column(align=True)
    col.label(text=tr("{} módulo(s) seguem o padrão global").format(len(the_plan.follow)), icon='CHECKMARK')
    col.label(text=tr("{} com padrão diferente do global anterior").format(len(the_plan.differ)), icon='MODIFIER')
    legacy_structure = 0                                    # feature 015 (T037): sem estrutura de caixa ainda
    for name in list(the_plan.follow) + list(the_plan.differ):
        obj = bpy.data.objects.get(name)
        cab = getattr(obj, 'btm_cabinet', None) if obj is not None else None
        if cab is not None and not cab.structure_id:
            legacy_structure += 1
    if legacy_structure:
        col.label(text=tr("{} módulo(s) passam para a estrutura de caixa nova").format(legacy_structure),
                  icon='MOD_BUILD')
    if the_plan.not_applicable:
        col.label(text=tr("{} não aplicável(is): itens importados ou armários antigos").format(
            len(the_plan.not_applicable)), icon='INFO')
    if the_plan.legacy:
        hint = col.row()
        hint.active = False
        hint.label(text=tr("Converta os armários antigos para CAFFMob para que recebam o padrão"))


class BTM_OT_StandardsApplyScene(bpy.types.Operator):
    """Aplica o Padrão de Dimensões global aos módulos que já estão na cena"""
    bl_idname = "caffmob.standards_apply_scene"
    bl_label = "Aplicar a todos os módulos existentes na cena?"
    bl_options = {'REGISTER', 'UNDO'}

    previous_uid: bpy.props.StringProperty(options={'HIDDEN', 'SKIP_SAVE'})  # type: ignore
    apply_differ: bpy.props.BoolProperty(
        name="Aplicar também nos que diferem", default=False, options={'HIDDEN', 'SKIP_SAVE'},
        description="Sem diálogo (scripts): já responde Sim à segunda pergunta")  # type: ignore
    interactive: bpy.props.BoolProperty(default=False, options={'HIDDEN', 'SKIP_SAVE'})  # type: ignore

    def invoke(self, context, event):
        self.interactive = True
        the_plan, _objects = sync.plan_for(context.scene, self.previous_uid, context)
        if not (the_plan.follow or the_plan.differ):
            if the_plan.not_applicable:
                self.report({'INFO'}, tr("Nenhum módulo CAFFMob na cena; {} item(ns) não aplicável(is)").format(
                    len(the_plan.not_applicable)))
            return {'FINISHED'}
        return context.window_manager.invoke_props_dialog(self, title=tr("Aplicar a todos os módulos existentes na "
                                                                         "cena?"), confirm_text=tr("Sim"))

    def draw(self, context):
        the_plan, _objects = sync.plan_for(context.scene, self.previous_uid, context)
        _draw_counts(self.layout, the_plan)
        hint = self.layout.row()
        hint.active = False
        hint.label(text=tr("Cancelar = Não: só os armários novos usam o padrão"))

    def execute(self, context):
        the_plan, objects = sync.plan_for(context.scene, self.previous_uid, context)
        count = _apply_names(context, the_plan.follow, objects)
        if the_plan.differ:
            if self.interactive:
                bpy.ops.caffmob.standards_apply_differ('INVOKE_DEFAULT', previous_uid=self.previous_uid)
            elif self.apply_differ:
                count += _apply_names(context, the_plan.differ, objects)
        self.report({'INFO'}, tr("{} módulo(s) atualizados").format(count))
        return {'FINISHED'}


def _pending_differ(context, previous_uid):
    """Plano da 2ª pergunta: sem os módulos que a 1ª já levou ao padrão global novo (DT-03)."""
    definition = api.active_definition(context.scene)
    return sync.plan_for(context.scene, previous_uid, context, definition.uid if definition is not None else None)


class BTM_OT_StandardsApplyDiffer(bpy.types.Operator):
    """Aplica o padrão global também aos módulos com padrão próprio ou de outro padrão"""
    bl_idname = "caffmob.standards_apply_differ"
    bl_label = "Aplicar também nos móveis que diferem do padrão global anterior?"
    bl_options = {'REGISTER', 'UNDO'}

    previous_uid: bpy.props.StringProperty(options={'HIDDEN', 'SKIP_SAVE'})  # type: ignore

    def invoke(self, context, event):
        return context.window_manager.invoke_props_dialog(
            self, title=tr("Aplicar também nos móveis que diferem do padrão global anterior?"), confirm_text=tr("Sim"))

    def draw(self, context):
        the_plan, _objects = _pending_differ(context, self.previous_uid)
        col = self.layout.column(align=True)
        for name in the_plan.differ[:6]:
            col.label(text=name, icon='MODIFIER')
        if len(the_plan.differ) > 6:
            col.label(text=tr("e mais {}").format(len(the_plan.differ) - 6))
        hint = self.layout.row()
        hint.active = False
        hint.label(text=tr("Cancelar = Não: esses ficam como estão"))

    def execute(self, context):
        the_plan, objects = _pending_differ(context, self.previous_uid)
        count = _apply_names(context, the_plan.differ, objects)
        self.report({'INFO'}, tr("{} módulo(s) atualizados").format(count))
        return {'FINISHED'}


classes = (
    BTM_PG_ImportChoice,
    BTM_OT_StandardsStoreOverwrite,
    BTM_OT_StandardsExportAll,
    BTM_OT_StandardsImportAll,
    BTM_OT_StandardsApplyScene,
    BTM_OT_StandardsApplyDiffer,
    BTM_OT_StandardsConfigurator,
    BTM_OT_StandardsApply,
    BTM_OT_StandardsSetActive,
    BTM_OT_StandardsDuplicate,
    BTM_OT_StandardsRename,
    BTM_OT_StandardsDelete,
    BTM_OT_StandardsExportJSON,
    BTM_OT_StandardsImportJSON,
    BTM_OT_StandardsImportPromob,
    BTM_OT_StandardsExportPromob,
    BTM_OT_StandardsReport,
    BTM_OT_StandardsConflictResolve,
)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
