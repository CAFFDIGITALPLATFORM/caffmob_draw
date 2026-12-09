"""
BlenderToMob UI Panels — Interface de Marcenaria e CAD Paramétrico
Organizada em abas (CONSTRUTOR, GALERIA, CONFIGURAÇÕES e PLANO DE CORTE)
com suporte integral a Português do Brasil (pt_BR) e unidades dinâmicas (mm, cm, m).
"""

import bpy  # type: ignore

from ..data.i18n import N_, tr


# ==========================================================================
# Helpers de cena
# ==========================================================================

def _scene_has_walls(context):
    from ..selection import classify
    return any(classify.btm_kind(obj) == 'WALL' for obj in context.scene.objects)


def _addon_preferences():
    """Preferências do addon (o mesmo objeto de `BTM_AddonPreferences`), ou `None`."""
    addon = bpy.context.preferences.addons.get((__package__ or '').rsplit('.', 1)[0])
    return getattr(addon, 'preferences', None)


def draw_gallery_v2_nativa(layout, context):
    """Galeria nativa v2: modelos do catálogo da biblioteca inseridos já pelo motor novo.

    Mesma prateleira do catálogo (`data/library_models.json`) que o painel BIBLIOTECA CAFFMob desenha, mas o armário
    nasce no construtor v2 com caixa, fundo, frente, base, prateleiras e gavetas do modelo.
    """
    from ..armario_v2 import galeria_v2, previews as previews_galeria

    caixa = layout.box()
    caixa.label(text="Galeria v2 (nativa)", icon='ASSET_MANAGER')
    linha = galeria_v2.linha_da_cena(context)
    if hasattr(context.scene, 'btm_galeria_linha'):
        caixa.prop(context.scene, "btm_galeria_linha", text="Linha")
    grupos = galeria_v2.catalogo(context, linha)
    if not grupos:
        caixa.label(text="Catálogo de modelos indisponível", icon='ERROR')
        return
    rotulos = dict((chave, rotulo) for chave, rotulo, _icone in galeria_v2.GRUPOS)
    icones = dict((chave, icone) for chave, _rotulo, icone in galeria_v2.GRUPOS)
    for tipo, itens in grupos.items():
        coluna = caixa.column(align=True)
        coluna.label(text=rotulos.get(tipo, tipo), icon=icones.get(tipo, 'CUBE'))
        grade = coluna.grid_flow(columns=2, even_columns=True, align=True)
        for dados in itens:
            # Miniatura embutida (`armario_v2/thumbnails/<id>.png`); sem PNG, o botão fica só com
            # o texto, como antes — a galeria nunca renderiza ao abrir.
            icone = previews_galeria.icon_id(dados['id'])
            kwargs = {'icon_value': icone} if icone else {}
            op = grade.operator("caffmob.armario_v2_galeria_inserir",
                                text=f"{dados['label']} · {dados['largura']:.0f}", **kwargs)
            op.modelo = dados['id']
            op.linha = linha
    caixa.label(text="Entra no cursor 3D, com a caixa e as frentes do modelo", icon='INFO')

    # Catálogo integral da galeria (032, Pacote E): as 9 abas da especificação, com os tampos e
    # componentes avulsos (os armários das abas já aparecem nos grupos acima, por tipo).
    from ..armario_v2 import catalogo_galeria, galeria_v2 as galeria_v2_mod
    caixa2 = layout.box()
    caixa2.label(text="Catálogo da galeria (9 abas)", icon='ASSET_MANAGER')
    for aba_id, rotulo, feitos, total in catalogo_galeria.resumo_por_aba():
        caixa2.label(text=f"{rotulo}: {feitos}/{total} implementados")
    pecas = galeria_v2_mod.pecas_avulsas_catalogo()
    if pecas:
        coluna = caixa2.column(align=True)
        coluna.label(text="Tampos e componentes avulsos", icon='CUBE')
        grade = coluna.grid_flow(columns=2, even_columns=True, align=True)
        for peca_id, rotulo_peca, _aba, _tipo, _comp, _prof, _esp in pecas:
            grade.operator("caffmob.armario_v2_peca_avulsa_inserir",
                           text=rotulo_peca).peca = peca_id


def draw_gallery_v2_box(layout, context):
    """Caixa do construtor novo na aba GALERIA: o que a galeria insere passa a nascer no armário v2."""
    from ..armario_v2 import galeria

    caixa = layout.box()
    caixa.label(text="Construtor novo (v2)", icon='MOD_SOLIDIFY')
    col = caixa.column(align=True)
    prefs = _addon_preferences()
    if prefs is not None and hasattr(prefs, 'converter_galeria_em_v2'):
        col.prop(prefs, "converter_galeria_em_v2", text="Converter ao inserir")
    if galeria.preferencia_ligada():
        col.label(text="O que a galeria inserir já nasce em v2", icon='CHECKMARK')
    else:
        col.label(text="Os inseridos ficam na construção antiga", icon='INFO')
    grade = caixa.grid_flow(columns=2, even_columns=True, align=True)
    grade.operator("caffmob.armario_v2_galeria_converter", text="Converter inseridos").alvo = 'NOVOS'
    grade.operator("caffmob.armario_v2_galeria_converter", text="Converter selecionado").alvo = 'SELECAO'
    caixa.operator("caffmob.armario_v2_galeria_converter", text="Converter todos os módulos da cena",
                   icon='SCENE_DATA').alvo = 'TODOS'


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
    row.operator("caffmob.standards_import_promob", text="Importar do Promob", icon='IMPORT')
    row.operator("caffmob.standards_export_promob", text="Exportar p/ Promob", icon='EXPORT')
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


class BTM_PT_EnvironmentBuilder(bpy.types.Panel):
    bl_label = "CAFFMob Draw"
    bl_idname = "BTM_PT_environment_builder"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "CAFFMob Draw"
    bl_order = 0

    def draw(self, context):
        layout = self.layout
        scene = context.scene
        settings = scene.btm_settings
        hb_scene = getattr(scene, 'home_builder', None)

        # Seletor de Abas (Segmented Buttons)
        row = layout.row(align=True)
        row.scale_y = 1.3
        row.prop(settings, "btm_active_tab", expand=True)

        layout.separator(factor=0.8)

        tab = settings.btm_active_tab

        # ------------------------------------------------------------------
        # ABA: CONSTRUTOR
        # ------------------------------------------------------------------
        if tab == 'CONSTRUTOR':
            # Seção: Paredes e Piso
            box = layout.box()
            box.label(text="Paredes & Piso", icon='GREASEPENCIL')
            grid = box.grid_flow(columns=2, even_columns=True, even_rows=True, align=True)
            grid.operator("caffmob_walls.draw_walls", text="Desenhar Paredes", icon='GREASEPENCIL')
            grid.operator("caffmob.wall_editor", text="Editor de Paredes", icon='MESH_GRID')
            grid.operator("caffmob.adjust_floor", text="Ajustar Piso", icon='MESH_GRID')
            grid.operator("caffmob.floor_builder", text="Piso Manual", icon='MESH_PLANE')
            grid.operator("caffmob_walls.add_ceiling", text="Criar Teto", icon='MESH_CUBE')

            # Seção: Aberturas
            box = layout.box()
            box.label(text="Aberturas & Vãos", icon='MOD_BOOLEAN')
            grid = box.grid_flow(columns=2, even_columns=True, even_rows=True, align=True)
            grid.operator("caffmob_doors_windows.place_door", text="Porta Simples", icon='IMPORT')
            grid.operator("caffmob_doors_windows.place_double_door", text="Porta Dupla", icon='EXPORT')
            grid.operator("caffmob_doors_windows.place_window", text="Janela", icon='MESH_GRID')
            grid.operator("caffmob_doors_windows.place_open_door", text="Portal (só batente)", icon='MOD_SOLIDIFY')
            grid.operator("caffmob_doors_windows.place_hole", text="Abertura (só vão)", icon='WORLD')
            box.operator("caffmob.openings_cleanup", text="Limpar furos sem porta", icon='BRUSH_DATA')
            # Direção da folha (os quatro lados) e inversão: valem para a porta selecionada.
            linha_dir = box.row(align=True)
            linha_dir.operator("caffmob.door_arrastar", text="Arrastar", icon='MOVE')
            linha_dir.operator("caffmob.door_direcao", text="Direção da folha", icon='ANIM')
            linha_dir.operator("caffmob.door_inverter_lado", text="Inverter folha", icon='ARROW_LEFTRIGHT')
            # Galeria de cores da abertura: branca (padrão), madeira, alumínio e vidro.
            from ..openings import finish as openings_finish
            openings_finish.draw(box, context)

            # Seção: Módulos & Iluminação (Obstáculos virou item visual da galeria, na categoria Técnico; Placa e
            # Caixa vivem na categoria própria "Chapas e Peças" da janela do addon).
            box = layout.box()
            box.label(text="Mobiliário & Iluminação", icon='LIGHT')
            grid = box.grid_flow(columns=2, even_columns=True, even_rows=True, align=True)
            grid.operator("caffmob.armario_v2_modulo_rapido", text="Módulo Rápido", icon='OUTLINER_OB_MESH')
            grid.operator("caffmob.standards_configurator", text="Config. Dimensões", icon='PREFERENCES')
            grid.operator("caffmob_walls.add_room_lights", text="Luzes do Quarto", icon='LIGHT')

            # Seção: Inspeção (abrir portas e gavetas, interferência)
            draw_inspection_box(layout, context)

        # ------------------------------------------------------------------
        # ABA: GALERIA DE MÓDULOS
        # ------------------------------------------------------------------
        elif tab == 'GALERIA':
            draw_gallery_v2_nativa(layout, context)
            draw_gallery_v2_box(layout, context)

            if hb_scene is None:
                layout.label(text="Biblioteca de módulos indisponível", icon='ERROR')
                return

            layout.prop(hb_scene, "product_tab", text="Bibliotecas herdadas")
            layout.separator(factor=0.5)

            box = layout.box()
            if hb_scene.product_tab == 'FRAMELESS' and hasattr(scene, 'hb_frameless'):
                scene.hb_frameless.draw_library_ui(box, context)
            elif hb_scene.product_tab == 'FACE FRAME' and hasattr(scene, 'hb_face_frame'):
                scene.hb_face_frame.draw_library_ui(box, context)
            elif hasattr(scene, 'hb_closets'):
                scene.hb_closets.draw_library_ui(box, context)

        # ------------------------------------------------------------------
        # ABA: CONFIGURAÇÕES (Unidades, Dimensões e Limites MDF)
        # ------------------------------------------------------------------
        elif tab == 'CONFIGURACOES':
            # 1. Unidades e Snap
            box_unit = layout.box()
            box_unit.label(text="Unidade & Precisão", icon='SCENE_DATA')
            col = box_unit.column(align=True)
            col.prop(settings, "btm_unit", text="Unidade do Projeto")
            col.prop(settings, "snap_grid", text="Atrair ao Grid (Snap)")
            if settings.snap_grid:
                col.prop(settings, "snap_increment", text="Incremento do Snap")
            col.prop(settings, "block_penetration", text="Impedir atravessamento")      # 066, RF-022

            # 2. Padrão de Dimensões (Configurador de Dimensões)
            draw_standards_box(layout, context)

            # 3. Limites e Especificações de Chapas MDF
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

            # 4. Gerenciador de Ambientes e Elevações
            if hb_scene is not None:
                from .. import hb_project
                room_scenes = hb_project.get_room_scenes()
                room_scenes.sort(key=lambda s: s.home_builder.sort_order if hasattr(s, 'home_builder') else 0)

                box_rooms = layout.box()
                box_rooms.label(text="Gerenciador de Ambientes", icon='HOME')

                col_rooms = box_rooms.column(align=True)
                for r_scene in room_scenes:
                    row = col_rooms.row(align=True)
                    is_selected = r_scene == context.scene
                    icon = 'CHECKBOX_HLT' if is_selected else 'CHECKBOX_DEHLT'

                    op = row.operator("caffmob.switch_room", text=r_scene.name, icon=icon)
                    op.scene_name = r_scene.name

                    if len(room_scenes) > 1:
                        del_op = row.operator("caffmob.delete_room", text="", icon='X')
                        del_op.scene_name = r_scene.name

                row_actions = box_rooms.row(align=True)
                row_actions.operator("caffmob.create_room", text="Novo Ambiente", icon='ADD')
                row_actions.operator("caffmob.rename_room", text="Renomear", icon='GREASEPENCIL')

        # ------------------------------------------------------------------
        # ABA: PLANO DE CORTE (Nesting & Exportação JSON)
        # ------------------------------------------------------------------
        elif tab == 'PLANO_CORTE':
            box_actions = layout.box()
            box_actions.label(text="Lista de Peças e Plano de Corte", icon='ALIGN_JUSTIFY')
            draw_cut_plan(box_actions, context)


# ==========================================================================
# PAINEL: Plano de Corte (Nesting)
# ==========================================================================

class BTM_PT_NestingPanel(bpy.types.Panel):
    bl_label = "Plano de Corte (Nesting)"
    bl_idname = "BTM_PT_nesting_panel"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "CAFFMob Draw"
    bl_order = 2
    bl_options = {'DEFAULT_CLOSED'}

    def draw(self, context):
        layout = self.layout
        layout.label(text="Otimizador de Chapas MDF", icon='ALIGN_JUSTIFY')
        draw_cut_plan(layout, context, compact=True)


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
