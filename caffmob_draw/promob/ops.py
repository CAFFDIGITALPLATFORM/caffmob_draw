"""Operadores da importação do `.promob` (071 D-12 a D-17): importar, escolher o ambiente e salvar como `.blend`."""
import hashlib
import os
import traceback

import bpy
from bpy_extras.io_utils import ExportHelper, ImportHelper  # type: ignore

from ..data.i18n import tr
from ..object_library import item_io
from . import complemento, leitor, para_v2

_PENDENTE = {}
_AMBIENTES = {}      # caminho → itens do enum (o Blender exige manter as strings vivas)


def _ambientes(caminho):
    if caminho not in _AMBIENTES:
        pacote = leitor.abrir(caminho)
        lista = pacote.ambientes()
        _AMBIENTES.clear()
        _AMBIENTES[caminho] = (pacote, [(str(a.indice), f'{a.nome} ({a.contagem} itens)', '') for a in lista],
                               str(pacote.maior_ambiente()))
    return _AMBIENTES[caminho]


def _relatorio(rel):
    linhas = [tr("{} paredes, {} aberturas, {} móveis em caixas, {} lajes, {} malhas").format(
        rel['paredes'], rel['aberturas'], rel['caixas'], rel['lajes'], rel['malhas'])]
    if rel.get('chapas') or rel.get('moveis_que_abrem') or rel.get('cameras'):
        linhas.append(tr("{} chapas no plano de corte, {} portas e gavetas que abrem, {} câmeras").format(
            rel.get('chapas', 0), rel.get('moveis_que_abrem', 0), rel.get('cameras', 0)))
    caixas = [i for i in rel['ignorados'] if 'caixa' in i['motivo']]
    if caixas:
        linhas.append(tr("{} itens entraram como caixa: {}").format(len(caixas), caixas[0]['motivo']))
    fora = [i for i in rel['ignorados'] if 'caixa' not in i['motivo']]
    if fora:
        linhas.append(tr("{} itens ficaram fora (forro, luz ou sem medida)").format(len(fora)))
    linhas.extend(rel['avisos'][:3])
    return linhas


def _popup(titulo, linhas, icone='INFO'):
    def desenhar(menu, _context):
        for linha in linhas:
            menu.layout.label(text=linha)
    wm = bpy.context.window_manager
    janela = bpy.context.window or (wm.windows[0] if wm.windows else None)
    if bpy.app.background or janela is None:      # sem janela, o popup derruba o Blender
        print(titulo, *linhas, sep='\n')
        return
    with bpy.context.temp_override(window=janela):
        wm.popup_menu(desenhar, title=titulo, icon=icone)


def _montar():
    pendente = dict(_PENDENTE)
    _PENDENTE.clear()
    if not pendente:
        return None
    context = bpy.context
    try:
        from ..mobi.cena_v2 import construir_cena
        conversao = pendente['conversao']
        construir_cena(context, conversao['documento'])
        complemento.montar(context, pendente['pacote'], conversao)
        complemento.registrar(context, pendente['caminho'], pendente['sha256'], conversao)
        for janela in context.window_manager.windows:
            for area in janela.screen.areas:
                if area.type == 'VIEW_3D':
                    regiao = next((r for r in area.regions if r.type == 'WINDOW'), None)
                    if regiao is not None:
                        with context.temp_override(window=janela, area=area, region=regiao):
                            bpy.ops.view3d.view_all()
        bpy.ops.ed.undo_push(message=tr("Importar projeto .Promob"))
        _popup(tr("Projeto importado"), _relatorio(conversao['relatorio']))
    except Exception as exc:
        traceback.print_exc()
        _popup(tr("Falha ao montar o projeto importado"), [str(exc)[:200]], 'ERROR')
    return None


def importar(caminho, indice):
    """Lê e converte (puro), abre um arquivo novo e monta no timer (D-12). Devolve a mensagem de erro ou None."""
    try:
        pacote = _ambientes(caminho)[0]
        conversao = para_v2.converter(pacote.projeto(indice))
    except leitor.PromobErro as exc:
        return str(exc)
    if conversao['erros']:
        # As paredes não passaram nas regras do editor: o projeto entra sem elas, e o relatório avisa.
        documento = conversao['documento']
        documento['paredes'], documento['aberturas'], documento['materiais'] = [], [], []
        conversao['relatorio']['paredes'] = conversao['relatorio']['aberturas'] = 0
        conversao['relatorio']['avisos'].insert(0, tr("As paredes não passaram nas regras do editor e ficaram fora"))
    with open(caminho, 'rb') as f:
        sha256 = hashlib.sha256(f.read()).hexdigest()
    _PENDENTE.update(pacote=pacote, conversao=conversao, caminho=caminho, sha256=sha256)
    _AMBIENTES.clear()
    bpy.ops.wm.read_homefile(use_empty=True)
    bpy.app.timers.register(_montar, first_interval=0.0)
    return None


def _itens_do_ambiente(self, _context):
    try:
        return _ambientes(self.filepath)[1]
    except leitor.PromobErro:
        return [('0', tr("Ambiente"), '')]


class CAFFMOB_OT_promob_reparar_matrizes(bpy.types.Operator):
    """Repara matrizes de mundo de ferragens e peças ocultas de um projeto importado (ELEDE, 2026-12-10).

    O importador já avalia os ocultos ao importar; este operador serve para os arquivos já importados
    antes da correção, nos quais as dobradiças ficaram empilhadas na origem do mundo.
    """
    bl_idname = 'caffmob.promob_reparar_matrizes'
    bl_label = 'Reparar matrizes do importado'
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return context.scene is not None

    def execute(self, context):
        colecao = complemento.colecao_importada(context.scene)
        objetos = list(colecao.all_objects) if colecao is not None else list(context.scene.objects)
        avaliados, movidos = complemento.reparar_matrizes(context, objetos)
        self.report({'INFO'}, tr("Matrizes reparadas: {} avaliados, {} estavam no lugar errado").format(
            avaliados, movidos))
        return {'FINISHED'}


def _materiais_da_cena(context):
    """[{'nome', 'tem_imagem', 'usos', 'eh_parede'}] dos materiais com ao menos um uso na cena."""
    materiais = []
    for mat in bpy.data.materials:
        if mat is None or mat.users == 0:
            continue
        usos, eh_parede = 0, False
        for obj in bpy.data.objects:
            if obj.type != 'MESH' or mat.name not in obj.data.materials:
                continue
            usos += 1
            if obj.get('caffmob_tipo') == 'parede' or obj.name.startswith('Parede'):
                eh_parede = True
        if usos == 0:
            continue
        tem_imagem = False
        if getattr(mat, 'node_tree', None) is not None:
            tem_imagem = any(n.type == 'TEX_IMAGE' and getattr(n, 'image', None) is not None
                             for n in mat.node_tree.nodes)
        materiais.append(dict(nome=mat.name, tem_imagem=tem_imagem, usos=usos, eh_parede=eh_parede))
    return materiais


def materiais_nao_resolvidos(context):
    """[(nome, usos, alvo, confiança, origem)] dos materiais sem textura, com sugestão do mapa."""
    from . import mapeamento_texturas
    itens = para_v2._catalogo_do_addon()
    mapa_usuario = mapeamento_texturas.carregar_mapa_usuario(item_io.user_dir())
    saida = mapeamento_texturas.nao_resolvidos(_materiais_da_cena(context), itens, mapa_usuario)
    parede = {m['nome'] for m in _materiais_da_cena(context) if m['eh_parede']}
    return [(nome, usos, alvo or (('cor', (255, 255, 255)) if nome in parede else None),
             confianca or ('alta' if nome in parede else None),
             origem or ('parede' if nome in parede else None))
            for nome, usos, alvo, confianca, origem in saida]


def _cor_linear(rgb_0_255):
    from mathutils import Color
    cor = Color(tuple(v / 255.0 for v in rgb_0_255))
    cor.from_srgb_to_scene_linear()   # 5.2: o nome antigo `srgb_to_linearrgb` não existe mais
    return tuple(cor) + (1.0,)


def _bsdf(mat):
    if getattr(mat, 'node_tree', None) is None:
        return None
    for no in mat.node_tree.nodes:
        if no.type == 'BSDF_PRINCIPLED':
            return no
    return None


def _aplicar_alvo(context, material, alvo):
    """Aplica o alvo ('catalogo'|'cor'|'metal'|'vidro') ao material; devolve True ou False."""
    from ..object_library import retexture
    from ..texture_library import catalog, downloads
    tipo, valor = alvo
    if tipo == 'catalogo':
        entrada = catalog.item(valor)
        if entrada is None:
            return False
        caminho = downloads.cached(entrada['id'], entrada) or catalog.thumb_path(entrada)
        if caminho is None or not os.path.isfile(caminho):
            return False
        novo = retexture.image_material(caminho, *catalog.default_size(entrada), texture_id=entrada['id'])
        if novo is None:
            return False
        novo['btm_promob_origem'] = material.name
        for obj in bpy.data.objects:
            if obj.type != 'MESH':
                continue
            for i, slot in enumerate(obj.data.materials):
                if slot == material:
                    obj.data.materials[i] = novo
        if material.users == 0:
            bpy.data.materials.remove(material)
        return True
    bsdf = _bsdf(material)
    if bsdf is None:
        return False
    if tipo == 'cor':
        bsdf.inputs['Base Color'].default_value = _cor_linear(valor)
        bsdf.inputs['Metallic'].default_value = 0.0
        bsdf.inputs['Roughness'].default_value = 0.6
    elif tipo == 'metal':
        bsdf.inputs['Base Color'].default_value = _cor_linear(valor)
        bsdf.inputs['Metallic'].default_value = 1.0
        bsdf.inputs['Roughness'].default_value = 0.3
    elif tipo == 'vidro':
        escuro = valor == 'preto'
        bsdf.inputs['Base Color'].default_value = _cor_linear((13, 13, 13) if escuro else (255, 255, 255))
        bsdf.inputs['Metallic'].default_value = 0.0
        bsdf.inputs['Roughness'].default_value = 0.05
        bsdf.inputs['Alpha'].default_value = 0.55 if escuro else 0.25
        material.blend_method = 'BLEND'
    material.name = material.name.replace(' (não resolvido)', '').replace('(não resolvido)', '')
    return True


class CAFFMOB_OT_promob_resolver_texturas(bpy.types.Operator):
    """Aplica as sugestões do mapa (curado + do usuário) aos materiais sem textura da cena."""
    bl_idname = 'caffmob.promob_resolver_texturas'
    bl_label = 'Resolver texturas do importado'
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return context.scene is not None

    def execute(self, context):
        from . import mapeamento_texturas
        mapa = mapeamento_texturas.carregar_mapa_usuario(item_io.user_dir())
        resolvidos = sem_sugestao = 0
        for nome, _usos, alvo, _conf, _orig in materiais_nao_resolvidos(context):
            material = bpy.data.materials.get(nome)
            if material is None or alvo is None:
                sem_sugestao += 1
                continue
            if _aplicar_alvo(context, material, alvo):
                mapa[mapeamento_texturas.normalizar(nome)] = [list(alvo), 'alta']
                resolvidos += 1
            else:
                sem_sugestao += 1
        mapeamento_texturas.gravar_mapa_usuario(item_io.user_dir(), mapa)
        if sem_sugestao:
            self.report({'WARNING'}, tr("Texturas resolvidas: {}; sem sugestão: {} — associe à mão").format(
                resolvidos, sem_sugestao))
        else:
            self.report({'INFO'}, tr("Texturas resolvidas: {}").format(resolvidos))
        return {'FINISHED'}


def _itens_materiais_nao_resolvidos(self, context):
    itens = [(nome, nome, tr("{} usos").format(usos))
             for nome, usos, _a, _c, _o in materiais_nao_resolvidos(context)]
    return itens or [('NENHUM', 'Nenhum material sem textura', '')]


def _itens_texturas_sugeridas(self, context):
    from . import texturas
    if not self.material or self.material == 'NENHUM':
        return [('NENHUMA', 'Escolha o material primeiro', '')]
    itens = para_v2._catalogo_do_addon()
    sugestoes = texturas.sugerir(self.material, itens, limite=8)
    if not sugestoes:
        return [('NENHUMA', 'Sem sugestão no catálogo', '')]
    return [(item['id'], item['name'], tr("confiança {}").format(conf)) for item, conf in sugestoes]


class CAFFMOB_OT_promob_associar_textura(bpy.types.Operator):
    """Associa uma textura do catálogo a um material sem textura e grava no mapa do usuário."""
    bl_idname = 'caffmob.promob_associar_textura'
    bl_label = 'Associar textura'
    bl_options = {'REGISTER', 'UNDO'}

    material: bpy.props.EnumProperty(name='Material', items=_itens_materiais_nao_resolvidos)  # type: ignore
    textura: bpy.props.EnumProperty(name='Textura', items=_itens_texturas_sugeridas)  # type: ignore

    def invoke(self, context, _event):
        return context.window_manager.invoke_props_dialog(self)

    def execute(self, context):
        from . import mapeamento_texturas
        if self.textura in ('', 'NENHUMA') or self.material in ('', 'NENHUM'):
            self.report({'WARNING'}, tr("Escolha o material e a textura"))
            return {'CANCELLED'}
        material = bpy.data.materials.get(self.material)
        if material is None:
            self.report({'WARNING'}, tr("Material não encontrado: {}").format(self.material))
            return {'CANCELLED'}
        if not _aplicar_alvo(context, material, ('catalogo', self.textura)):
            self.report({'WARNING'}, tr("Não foi possível baixar a textura {}").format(self.textura))
            return {'CANCELLED'}
        mapa = mapeamento_texturas.carregar_mapa_usuario(item_io.user_dir())
        mapa[mapeamento_texturas.normalizar(self.material)] = [['catalogo', self.textura], 'manual']
        mapeamento_texturas.gravar_mapa_usuario(item_io.user_dir(), mapa)
        self.report({'INFO'}, tr("Textura {} associada a {}").format(self.textura, self.material))
        return {'FINISHED'}


class CAFFMOB_OT_promob_salvar_na_biblioteca(bpy.types.Operator):
    """Salva o armário importado selecionado na Biblioteca do addon (categoria Armários)."""
    bl_idname = 'caffmob.promob_salvar_na_biblioteca'
    bl_label = 'Salvar na Biblioteca'
    bl_options = {'REGISTER', 'UNDO'}

    nome: bpy.props.StringProperty(name='Nome', default='')  # type: ignore

    @classmethod
    def poll(cls, context):
        obj = context.active_object
        return obj is not None and obj.get('btm_promob_item') is not None

    def invoke(self, context, _event):
        obj = context.active_object
        self.nome = obj.name.replace('Importado · ', '')
        return context.window_manager.invoke_props_dialog(self)

    def execute(self, context):
        obj = context.active_object
        if obj is None or obj.get('btm_promob_item') is None:
            self.report({'WARNING'}, tr("Selecione um armário importado do Promob"))
            return {'CANCELLED'}
        arvore = [obj] + list(obj.children_recursive)
        avaliados, movidos = complemento.reparar_matrizes(context, arvore)
        folhas = sum(1 for o in arvore if o.get('btm_leaf_base') is not None)
        item, erros = item_io.save(context, obj, self.nome or obj.name, 'ARMARIOS',
                                   source=tr("Importado do Promob"))
        if item is None:
            self.report({'ERROR'}, ' '.join(erros) or tr("Não foi possível salvar na Biblioteca"))
            return {'CANCELLED'}
        self.report({'INFO'}, tr("Salvo na Biblioteca: {} ({}×{}×{} mm, {} folhas; {} matrizes avaliadas)").format(
            item.entry.name, *item.entry.size_mm, folhas, avaliados))
        return {'FINISHED'}


class CAFFMOB_OT_promob_converter_para_v2(bpy.types.Operator):
    """Converte o armário importado selecionado em armário CAFFMob paramétrico (127).

    As medidas, portas e gavetas saem do grupo importado (nome + bbox); o armário novo nasce na
    mesma posição, editável no editor, e o grupo importado vai para a coleção "Importado · original",
    oculta. Não converte nicho, eletrodoméstico nem peça solta — o operador avisa e não mexe na cena.
    """
    bl_idname = 'caffmob.promob_converter_para_v2'
    bl_label = 'Converter em armário paramétrico'
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        obj = context.active_object
        return obj is not None and obj.get('btm_promob_item') is not None

    def execute(self, context):
        from . import converter_para_v2

        obj = context.active_object
        if obj is None or obj.get('btm_promob_item') is None:
            self.report({'WARNING'}, tr("Selecione um armário importado do Promob"))
            return {'CANCELLED'}
        nova, gerou, avisos = converter_para_v2.converter(context, obj)
        if nova is None:
            self.report({'WARNING'}, ' '.join(avisos) or tr("Não foi possível converter"))
            return {'CANCELLED'}
        self.report({'INFO'}, tr("Convertido em armário paramétrico: {} (origem: {})").format(
            nova.name, obj.name) + (' — ' + '; '.join(avisos) if avisos else ''))
        return {'FINISHED'}


class CAFFMOB_OT_promob_importar(bpy.types.Operator, ImportHelper):
    """Abre um projeto .Promob (.promob) num arquivo novo, com paredes, portas, janelas e móveis"""
    bl_idname = 'caffmob.promob_importar'
    bl_label = "Importar projeto .Promob"
    bl_options = {'REGISTER'}

    filename_ext = '.promob'
    filter_glob: bpy.props.StringProperty(default='*.promob', options={'HIDDEN'})  # type: ignore
    filepath: bpy.props.StringProperty(subtype='FILE_PATH', options={'SKIP_SAVE'})  # type: ignore

    def invoke(self, context, event):
        if self.filepath:                         # arrastado para a janela (FileHandler)
            return self.execute(context)
        return ImportHelper.invoke(self, context, event)

    def execute(self, context):
        try:
            _pacote, itens, _maior = _ambientes(self.filepath)
        except (leitor.PromobErro, OSError) as exc:
            self.report({'ERROR'}, str(exc))
            return {'CANCELLED'}
        if len(itens) > 1 or bpy.data.is_dirty:
            bpy.ops.caffmob.promob_confirmar('INVOKE_DEFAULT', filepath=self.filepath)
            return {'FINISHED'}
        erro = importar(self.filepath, None)
        if erro:
            self.report({'ERROR'}, erro)
            return {'CANCELLED'}
        return {'FINISHED'}


class CAFFMOB_OT_promob_confirmar(bpy.types.Operator):
    """Escolhe o ambiente do projeto .Promob e confirma o fechamento do arquivo atual"""
    bl_idname = 'caffmob.promob_confirmar'
    bl_label = "Importar projeto .Promob"
    bl_options = {'INTERNAL'}

    filepath: bpy.props.StringProperty(options={'HIDDEN', 'SKIP_SAVE'})  # type: ignore
    ambiente: bpy.props.EnumProperty(name="Ambiente", items=_itens_do_ambiente)  # type: ignore

    def invoke(self, context, event):
        try:
            self.ambiente = _ambientes(self.filepath)[2]
        except leitor.PromobErro as exc:
            self.report({'ERROR'}, str(exc))
            return {'CANCELLED'}
        return context.window_manager.invoke_props_dialog(self, width=460)

    def draw(self, context):
        layout = self.layout
        if len(_itens_do_ambiente(self, context)) > 1:
            layout.prop(self, 'ambiente')
        if bpy.data.is_dirty:
            layout.label(text=tr("O arquivo atual tem alterações não salvas, que serão descartadas."), icon='ERROR')
        layout.label(text=tr("O projeto abre num arquivo novo do Blender."))

    def execute(self, context):
        erro = importar(self.filepath, int(self.ambiente))
        if erro:
            self.report({'ERROR'}, erro)
            return {'CANCELLED'}
        return {'FINISHED'}


class CAFFMOB_OT_promob_salvar_blend(bpy.types.Operator, ExportHelper):
    """Salva o projeto importado como arquivo do Blender, com as texturas embutidas"""
    bl_idname = 'caffmob.promob_salvar_blend'
    bl_label = "Salvar como .blend"

    filename_ext = '.blend'
    filter_glob: bpy.props.StringProperty(default='*.blend', options={'HIDDEN'})  # type: ignore

    @classmethod
    def poll(cls, context):
        return complemento.lido(context) is not None

    def invoke(self, context, event):
        dados = complemento.lido(context) or {}
        nome = os.path.splitext(dados.get('arquivo') or 'projeto')[0] + '.blend'
        self.filepath = os.path.join(dados.get('pasta') or os.path.expanduser('~'), nome)
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}

    def execute(self, context):
        try:
            bpy.ops.file.pack_all()
            bpy.ops.wm.save_as_mainfile(filepath=self.filepath, check_existing=False)
        except RuntimeError as exc:
            self.report({'ERROR'}, str(exc))
            return {'CANCELLED'}
        self.report({'INFO'}, tr("Projeto salvo em {}").format(self.filepath))
        return {'FINISHED'}


class CAFFMOB_FH_promob(bpy.types.FileHandler):
    bl_idname = 'CAFFMOB_FH_promob'
    bl_label = "Projeto importado"
    bl_import_operator = 'caffmob.promob_importar'
    bl_file_extensions = '.promob'

    @classmethod
    def poll_drop(cls, context):
        return context.area is not None and context.area.type == 'VIEW_3D'


def menu_importar(self, _context):
    self.layout.operator(CAFFMOB_OT_promob_importar.bl_idname, text=tr("Projeto do Promob (.promob)"))


classes = (CAFFMOB_OT_promob_importar, CAFFMOB_OT_promob_confirmar, CAFFMOB_OT_promob_salvar_blend,
           CAFFMOB_OT_promob_reparar_matrizes, CAFFMOB_OT_promob_resolver_texturas,
           CAFFMOB_OT_promob_associar_textura, CAFFMOB_OT_promob_salvar_na_biblioteca,
           CAFFMOB_OT_promob_converter_para_v2, CAFFMOB_FH_promob)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    bpy.types.TOPBAR_MT_file_import.append(menu_importar)


def unregister():
    bpy.types.TOPBAR_MT_file_import.remove(menu_importar)
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
