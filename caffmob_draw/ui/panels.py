"""
Blocos de desenho compartilhados da interface de Marcenaria e CAD Paramétrico.

A barra lateral única (`ui/sidebar.py`) desenha as seções (Construir, Inserir, Selecionado,
Verificar, Produção/Projeto) e usa as funções `draw_*` daqui. O painel antigo
(`BTM_PT_EnvironmentBuilder`, abas CONSTRUTOR/GALERIA/CONFIGURAÇÕES/PLANO DE CORTE) e a
galeria v2 foram excluídos (decisão do Leonardo, 2026-12-09): a Biblioteca é o único lugar
onde se insere modelo. Suporte integral a Português do Brasil (pt_BR) e unidades dinâmicas
(mm, cm, m).
"""

import bpy  # type: ignore

from ..data.i18n import N_, tr


# ==========================================================================
# Helpers de cena
# ==========================================================================

# ==========================================================================
# Blocos reutilizáveis: Padrão de Dimensões e Plano de Corte (T039)
# ==========================================================================

SUMMARY_KEYS = (
    ('COZ.sheets.LAT.thickness', N_("Lateral")),
    ('COZ.sheets.FUN_INF.thickness', N_("Fundo")),
    ('COZ.sheets.POR.thickness', N_("Portas")),
    ('COZ.sheets.PRAT.thickness', N_("Prateleiras")),
    ('COZ.external.base_height', N_("Altura balcão")),
    ('COZ.external.base_depth', N_("Prof. balcão")),
)


def draw_standards_box(layout, context):
    """Definição ativa, Configurador e gestão das definições."""
    from ..data import dimension_schema as schema
    from ..standards import api
    scene = context.scene
    box = layout.box()
    box.label(text="Padrão de Dimensões", icon='CON_SIZELIMIT')
    definition = api.active_definition(scene)
    row = box.row(align=True)
    row.operator_menu_enum("caffmob.standards_set_active", "definition",
                           text=definition.name if definition else "Nenhuma definição",
                           icon='LOCKED' if definition is not None and definition.builtin else 'PRESET')
    row.operator("caffmob.standards_duplicate", text="", icon='DUPLICATE')
    row.operator("caffmob.standards_rename", text="", icon='GREASEPENCIL')
    row.operator("caffmob.standards_delete", text="", icon='TRASH')

    col = box.column()
    col.scale_y = 1.3
    col.operator("caffmob.standards_configurator", text="Abrir Configurador de Dimensões", icon='WINDOW')

    if definition is not None:
        unit = api.user_unit(scene)
        grid = box.grid_flow(columns=2, even_columns=True, align=True)
        for key, title in SUMMARY_KEYS:
            param = schema.get_param(key)
            value = api.get_definition_value(definition, key)
            grid.label(text=f"{tr(title)}: {api.format_param_value(param, value, unit)}")

    sub = box.column(align=True)
    row = sub.row(align=True)
    row.operator("caffmob.standards_import_json", text="Importar", icon='IMPORT')
    row.operator("caffmob.standards_export_json", text="Exportar", icon='EXPORT')
    row = sub.row(align=True)
    row.operator("caffmob.standards_import_promob", text="Importar dimensões", icon='IMPORT')
    row.operator("caffmob.standards_export_promob", text="Exportar dimensões", icon='EXPORT')
    row = sub.row(align=True)                       # 067 RF-033: o padrão da marcenaria inteiro
    row.operator("caffmob.standards_import_all", text=tr("Importar todas"), icon='IMPORT')
    row.operator("caffmob.standards_export_all", text=tr("Exportar todas"), icon='EXPORT')
    draw_standards_conflicts(box)


# Escolhas de cada tipo de conflito (rótulo do botão) — 067 onda 7, RF-035.
_CONFLICT_BUTTONS = {
    'EDIT_CONFLICT': (('KEEP_MINE', "Manter a minha"), ('KEEP_CLOUD', "Manter a da nuvem")),
    'DELETE_CONFLICT': (('KEEP_DELETED', "Manter apagado"), ('KEEP_EDIT', "Manter a edição")),
}


def draw_standards_conflicts(layout):
    """Lista "Conflitos de padrão": some sem conflito. Lê a cópia de `sync_cloud` (nunca o banco no draw)."""
    from ..standards import sync_cloud
    items = sync_cloud.conflicts()
    if not items:
        return
    box = layout.box()
    box.label(text=tr("Conflitos de padrão"), icon='ERROR')
    for item in items:
        local, remote = item['documento_local'] or {}, item['documento_remoto'] or {}
        col = box.column(align=True)
        col.label(text=str(local.get('name') or remote.get('name') or item['uid']), icon='PRESET')
        if item['tipo'] == 'DELETE_CONFLICT':
            deleted_here = item['lado'] == 'LOCAL'
            col.label(text=tr("Neste computador: apagada") if deleted_here else
                      tr("Neste computador: editada ({})").format(local.get('name') or ''))
            col.label(text=tr("Na nuvem: editada (versão {})").format(item['versao_remota']) if deleted_here else
                      tr("Na nuvem: apagada"))
        else:
            col.label(text=tr("Neste computador: {}").format(local.get('name') or ''))
            col.label(text=tr("Na nuvem: {} (versão {})").format(remote.get('name') or '', item['versao_remota']))
            if item['campos']:
                col.label(text=tr("Diferem: {}").format(", ".join(item['campos'])))
        col.label(text=tr("Detectado em {}").format(item['detectado_em']))
        row = col.row(align=True)
        for choice, label in _CONFLICT_BUTTONS.get(item['tipo'], ()):
            op = row.operator("caffmob.standards_conflict_resolve", text=tr(label))
            op.uid, op.choice = item['uid'], choice


def draw_inspection_box(layout, context):
    """Inspeção de portas e gavetas: modo de clique, abrir/fechar tudo, salvar fechado e interferência (T076)."""
    state = getattr(context.window_manager, 'btm_inspection', None)
    settings = context.scene.btm_settings
    box = layout.box()
    box.label(text="Inspeção de Portas e Gavetas", icon='HIDE_OFF')
    if state is None:
        box.label(text="Inspeção indisponível.", icon='ERROR')
        return
    row = box.row()
    row.scale_y = 1.2
    row.operator("caffmob.inspect_fronts", text="Sair do Modo de Abrir" if state.active else "Abrir Portas e Gavetas",
                 icon='CANCEL' if state.active else 'RESTRICT_SELECT_OFF', depress=state.active)
    row = box.row(align=True)
    other = '45' if state.default_angle == '90' else '90'      # "Abrir tudo" segue o ângulo de abertura
    op = row.operator("caffmob.fronts_set_open", text=tr("Abrir tudo {}°").format(state.default_angle),
                      icon='TRIA_RIGHT_BAR')
    op.scope, op.mode = 'ALL', 'OPEN_DEFAULT'
    op = row.operator("caffmob.fronts_set_open", text=f"{other}°")
    op.scope, op.mode = 'ALL', 'OPEN_' + other
    op = row.operator("caffmob.fronts_set_open", text="Fechar tudo", icon='TRIA_LEFT_BAR')
    op.scope, op.mode = 'ALL', 'CLOSE'
    col = box.column(align=True)
    col.prop(state, "default_angle", text="Ângulo do clique")
    col.prop(state, "snap_stops")
    col.prop(settings, "save_fronts_open")

    sub = box.box()
    sub.operator("caffmob.check_front_interference", text="Verificar Interferência", icon='MOD_PHYSICS')
    if state.checked_fronts < 0:
        sub.label(text="Ainda não verificado.", icon='INFO')
    elif state.checked_fronts == 0:
        sub.label(text="Nenhuma frente verificada.", icon='INFO')
    elif state.stale:                     # algo se moveu depois da verificação (questions.md, pergunta 93)
        warn = sub.row()
        warn.alert = True
        warn.label(text=tr("Desatualizado, verifique de novo"), icon='ERROR')
    elif not state.interferences:
        sub.label(text=tr("Sem interferência em {} frente(s).").format(state.checked_fronts), icon='CHECKMARK')
    else:
        warn = sub.column(align=True)
        warn.alert = True
        warn.label(text=tr("{} interferência(s) em {} frente(s):").format(len(state.interferences), state.checked_fronts),
                   icon='ERROR')
        for index, item in enumerate(state.interferences[:8]):
            row = sub.row(align=True)
            row.label(text=f"{item.module_name} › {item.front_name} × {item.hit_name}")
            row.operator("caffmob.interference_goto", text="", icon='VIEWZOOM').index = index
        if len(state.interferences) > 8:
            sub.label(text=tr("… e mais {}").format(len(state.interferences) - 8))


def draw_cut_plan(layout, context, compact=False):
    """Cálculo, aviso de desatualizado, incompatíveis e exportações do plano de corte."""
    from ..data import units as btm_units
    from ..operators import ops_cutting
    scene = context.scene
    settings = scene.btm_settings

    if settings.cut_plan_stale and "btm_nesting_sheets_count" in scene:
        warn = layout.box()
        warn.alert = True
        warn.label(text="O projeto mudou: recalcule o plano de corte.", icon='ERROR')

    # 027, T009: o plano de corte abre na janela própria; o cálculo antigo fica como recálculo.
    row = layout.row(align=True)
    row.scale_y = 1.3
    row.operator("caffmob.cut_plan_window", text="Abrir Plano de Corte", icon='WINDOW')
    layout.operator("caffmob.calculate_nesting", text="Recalcular Plano de Corte", icon='PLAY')

    col = layout.column(align=True)
    row = col.row(align=True)
    row.operator("caffmob.export_cut_plan_json", text="Exportar JSON Global", icon='EXPORT')
    row.operator("caffmob.export_parts_csv", text="Exportar Peças (CSV)", icon='SPREADSHEET')
    if not compact:
        col.operator("caffmob.import_cut_plan_json", text="Importar JSON Global", icon='IMPORT')
        col.prop(settings, "cut_include_client")

    box = layout.box()
    box.label(text=scene.get("btm_nesting_result", N_("Nenhuma otimização calculada.")), icon='INFO')
    if compact:
        return

    if "btm_nesting_sheets_count" in scene:
        col = box.column(align=True)
        col.label(text=tr("Total de peças: {}").format(scene.get('btm_nesting_parts_count', 0)))
        col.label(text=tr("Chapas necessárias: {}").format(scene.get('btm_nesting_sheets_count', 0)))
        col.label(text=tr("Aproveitamento: {}%").format(scene.get('btm_nesting_utilization', 0.0)))

    incompatible = ops_cutting.incompatible_parts(scene)
    if incompatible:
        bad = layout.box()
        bad.alert = True
        bad.label(text=tr("Peças maiores que o limite de chapa: {}").format(len(incompatible)), icon='ERROR')
        col = bad.column(align=True)
        for item in incompatible[:10]:
            size = (f"{btm_units.format_value(item['length'] / 1000.0, scene)} × "
                    f"{btm_units.format_value(item['width'] / 1000.0, scene)}")
            reason = "comprimento" if item['status'] == 'EXCEEDS_LENGTH' else "largura"
            col.label(text=tr("{} › {}: {} (excede {})").format(item['module'], item['name'], size, reason))
        if len(incompatible) > 10:
            col.label(text=tr("… e mais {}").format(len(incompatible) - 10))


# ==========================================================================
# PAINEL PRINCIPAL: Criador de Ambientes (Blender to Mob)
# ==========================================================================

def draw_settings(layout, context):
    """Configurações do projeto (feature 005, seção Produção/Projeto): unidade e snap, Evitar Sobreposição, padrão de
    dimensões e chapa MDF. O gerenciador de ambientes fica em Produção/Projeto › Ambientes (uma vez só)."""
    settings = context.scene.btm_settings
    box_unit = layout.box()
    box_unit.label(text="Unidade & Precisão", icon='SCENE_DATA')
    col = box_unit.column(align=True)
    col.prop(settings, "btm_unit", text="Unidade do Projeto")
    col.prop(settings, "snap_grid", text="Atrair ao Grid (Snap)")
    if settings.snap_grid:
        col.prop(settings, "snap_increment", text="Incremento do Snap")
    col.prop(settings, "block_penetration", text="Impedir atravessamento")      # 066, RF-022: controles próprios

    draw_standards_box(layout, context)

    box_mdf = layout.box()
    box_mdf.label(text="Limites & Configurações de Chapas MDF", icon='STICKY_UVS_DISABLE')
    mdf = settings.mdf_config
    col_mdf = box_mdf.column(align=True)
    col_mdf.prop(mdf, "sheet_format", text="Formato")
    col_mdf.prop(mdf, "sheet_width", text="Largura")
    col_mdf.prop(mdf, "sheet_height", text="Comprimento/Altura")
    box_refilo = box_mdf.box()
    box_refilo.label(text="Refilos (Descarte de Bordas)", icon='ARROW_LEFTRIGHT')
    grid_ref = box_refilo.grid_flow(columns=2, align=True)
    grid_ref.prop(mdf, "refilo_top", text="Superior")
    grid_ref.prop(mdf, "refilo_bottom", text="Inferior")
    grid_ref.prop(mdf, "refilo_left", text="Esquerdo")
    grid_ref.prop(mdf, "refilo_right", text="Direito")
    col_mdf.prop(mdf, "kerf", text="Lâmina de Serra (Kerf)")
    col_mdf.prop(mdf, "allow_rotation", text="Permitir Rotação de Peças")
    col_mdf.prop(mdf, "respect_grain", text="Respeitar Veio da Madeira")


# ==========================================================================
# PAINEL: Plano de Corte (Nesting)
# ==========================================================================

# ==========================================================================
# Registro
# ==========================================================================

# Conteúdo redistribuído na barra lateral única (feature 005): as funções `draw_*` são usadas pelas seções;
# as classes antigas não são mais registradas.
classes = ()


def register():
    for cls in classes:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
