"""Miniaturas 3D reais da lista de armários (item D).

A grade da biblioteca desenhava a frente do armário em traço 2D (`draw._draw_model_front`
+ `models_core.thumb_shapes`). Aqui a miniatura sai da geometria real: o modelo é montado
pelo mesmo código que o insere (`galeria_v2.inserir`), numa cena temporária, e renderizado
em Workbench (FLAT + TEXTURE, cavidade, 256 px, PNG com transparência) — a mesma técnica de
`catalog/render_thumbnails.py`, adaptada para os modelos da galeria.

O MatCap cinza da 1.49.0 ignorava o material e tudo saía preto (fix 2026-12-09): agora a cor
vem do material/textura do acabamento — branco por padrão (RF-17), madeirado por opção — e a
câmera fica na frente do armário (a frente é o lado das portas: −Y nos retos/oblíquos/CR/
côncavos, +Y no L), para as portas e gavetas aparecerem; antes ela ficava atrás e só o fundo
era visível. O azimute gira por lado do L (DIR 225°, ESQ 135°) para o recorte aparecer.

A luz é FLAT, não STUDIO: o STUDIO escurece o branco (238,238,235) até cinza médio
(luminância ~115 medida) e o preview saía cinza, não branco/madeirado; o FLAT mostra a cor
verdadeira do material (luminância ~188) e a cavidade marca as frestas entre portas/gavetas.

Leve: a miniatura é um arquivo por modelo, gerado uma vez e guardado no cache do usuário
(`extension_path_user`, pasta `thumbnails`); a lista só lê o cache (`draw.block_entries`
põe o caminho no `thumb_file` quando o arquivo existe). O que ainda não existe entra numa
fila: um timer renderiza um modelo por vez, fora do desenho da grade, e o desenho 2D fica
como reserva até o PNG existir.
"""

import math
import os
import time

import bpy  # type: ignore
from mathutils import Vector

TAMANHO = 256
_TIMER_INTERVAL = 0.5

# Vista 3/4 da frente, levemente de cima — a mesma convenção do catálogo. A frente do armário
# (portas/gavetas) fica no lado −Y nos retos, oblíquos, CR e côncavos (portas em y=−P, fundo em
# y≈0) e no lado +Y só no L (porta do braço da frente em y=0, fundo em y=−A): o azimute tem de
# pôr a câmera do lado das portas, senão o render mostra o fundo e as portas nunca aparecem
# (fix 2026-12-09 — era −45°/+45° para todos, que punham a câmera atrás nos retos). O azimute
# gira por lado do L: o DIR tem as duas portas voltadas para o vão à esquerda, então a câmera
# vai para a frente-esquerda (225°); o ESQ e os demais cantos em L vão para a frente-direita
# (135°), para o recorte aparecer. Os retos vão para a frente-direita do lado −Y (45°).
_AZIMUTE_GRAUS = 135.0
_AZIMUTE_DIR_GRAUS = 225.0
_AZIMUTE_FRENTE_GRAUS = 45.0
_ELEVACAO_GRAUS = 25.0

_fila = []
_na_fila = set()
_timer = False


def _pacote():
    return (__package__ or 'caffmob_draw.library_panel').rsplit('.', 1)[0]


def cache_dir():
    """Pasta do cache de miniaturas (arquivos do usuário, fora do pacote)."""
    return bpy.utils.extension_path_user(_pacote(), path='thumbnails', create=True)


def caminho(modelo_id):
    """Caminho do PNG em cache do modelo."""
    return os.path.join(cache_dir(), '{}.png'.format(modelo_id))


def caminho_embutido(modelo_id):
    """PNG embutido no pacote (`armario_v2/thumbnails/<id>.png`), ou '' quando não existe.

    É o preview pré-gerado pelo gerador reproduzível (`tests/gerar_previews_galeria.py`): a lista e a
    galeria mostram o embutido sem renderizar nada em tempo de execução; o cache do usuário só entra
    quando o modelo não tem PNG embutido. O import é tardio para não criar ciclo com `armario_v2`.
    """
    try:
        from ..armario_v2 import previews as previews_galeria
    except ImportError:
        return ""
    caminho = previews_galeria.caminho(modelo_id)
    return caminho if os.path.isfile(caminho) else ""


def caminho_leitura(modelo_id):
    """PNG a mostrar: o mais novo entre o cache e o embutido no pacote, ou ''.

    Só leitura — nunca é caminho de escrita: `render_modelo` grava sempre em `caminho()` (cache),
    para um render nunca sobrescrever o PNG embutido do pacote. A regra do mais novo vive em
    `armario_v2.previews` (a galeria usa a mesma): o cache velho não esconde o embutido novo, e o
    render novo do usuário não perde para o embutido velho.
    """
    from ..armario_v2 import previews as previews_galeria

    return previews_galeria.caminho_leitura(modelo_id)


def tem_miniatura(modelo_id):
    """True quando o PNG do modelo já existe (em cache ou embutido no pacote)."""
    return os.path.isfile(caminho(modelo_id)) or bool(caminho_embutido(modelo_id))


def _caixa(raiz, view_layer):
    """(centro, maior dimensão) da caixa das malhas visíveis sob a raiz, ou None."""
    minimo = Vector((float('inf'),) * 3)
    maximo = Vector((float('-inf'),) * 3)
    achou = False
    for obj in [raiz] + list(raiz.children_recursive):
        if obj.type != 'MESH' or not obj.visible_get(view_layer=view_layer):
            continue
        achou = True
        for canto in obj.bound_box:
            mundo = obj.matrix_world @ Vector(canto)
            for i in range(3):
                minimo[i] = min(minimo[i], mundo[i])
                maximo[i] = max(maximo[i], mundo[i])
    if not achou or minimo[0] == float('inf'):
        return None
    tamanho = max(maximo[i] - minimo[i] for i in range(3))
    if tamanho <= 0:
        return None
    return (minimo + maximo) * 0.5, tamanho


def _isolar_armario(cena, raiz):
    """Move o armário recém-montado para uma coleção própria da miniatura e tira a
    `Marcenaria` compartilhada da cena temporária; devolve a coleção própria.

    `galeria_v2.inserir` monta o armário na coleção `Marcenaria`, que `layers`
    reutiliza pelo nome em `bpy.data.collections` — a cena temporária era apagada,
    mas a coleção órfã sobrevivia com os armários dos renders anteriores, e o próximo
    render os mostrava dentro do preview (o "T" da galeria: o aéreo renderizado
    depois da torre mostrava a torre saindo por baixo dele). Cada render passa a ver
    só o seu armário; a coleção compartilhada não é alterada (só desvinculada da cena
    temporária), então a cena principal não perde nada.
    """
    from ..data import layers

    colecao_propria = bpy.data.collections.new('_caffmob_miniatura')
    cena.collection.children.link(colecao_propria)
    for objeto in [raiz] + list(raiz.children_recursive):
        layers.place(objeto, colecao_propria, cena)
    marcenaria = cena.collection.children.get('Marcenaria')
    if marcenaria is not None:
        cena.collection.children.unlink(marcenaria)
    return colecao_propria


def _descartar_miniatura(colecao_propria, cam, dados_cam):
    """Apaga o que o render criou e só ele usa: o armário temporário, a coleção própria e a câmera.

    Sem isso cada render deixava a câmera e o armário como órfãos em `bpy.data` (a cena
    temporária era apagada, mas os objetos dela não). Só apaga o objeto quando ele está
    exclusivamente na coleção própria — nunca toca em objeto de outra coleção.
    """
    if colecao_propria is not None:
        for objeto in list(colecao_propria.objects):
            if [c for c in objeto.users_collection] != [colecao_propria]:
                continue
            malha = objeto.data if objeto.type == 'MESH' else None
            bpy.data.objects.remove(objeto, do_unlink=True)
            if malha is not None and malha.users == 0:
                bpy.data.meshes.remove(malha)
        if colecao_propria.name in bpy.data.collections:
            bpy.data.collections.remove(colecao_propria)
    if cam is not None and cam.name in bpy.data.objects:
        bpy.data.objects.remove(cam, do_unlink=True)
    if dados_cam is not None and dados_cam.users == 0:
        bpy.data.cameras.remove(dados_cam)


def render_modelo(context, modelo_id, linha='COZ', tamanho=TAMANHO, saida=None, acabamento=None):
    """Renderiza a miniatura 3D do modelo e grava o PNG. Devolve o caminho ou None.

    Monta o armário de verdade (o mesmo `inserir` da galeria, com LED quando houver) numa
    cena temporária e restaura tudo no fim. Roda sem janela (o contexto temporário leva a
    cena e a camada de vista); sem janela, o chamador é o teste ou o timer da fila.
    Sem `saida`, grava em cache (`caminho()`); com `saida`, grava no caminho informado — é o
    que o gerador de previews embutidos (`tests/gerar_previews_galeria.py`) usa para escrever
    dentro do pacote, sem tocar no cache do usuário. `acabamento` ('BRANCO', 'MADEIRADO', ...)
    troca o acabamento do armário antes do render (o padrão é o do spec, branco, RF-17);
    acabamento desconhecido devolve None sem renderizar.
    """
    from ..armario_v2 import galeria_v2

    cena_miniatura = bpy.data.scenes.new('_caffmob_miniatura')
    # Instantâneo dos blocos de dados antes do render: o descarte abaixo só cobre objetos, malhas
    # sem usuário e câmera — o render também cria materiais, texturas, malhas de ferragem com
    # usuário falso e a `Marcenaria` órfã. O `finally` remove só a diferença (o que este render
    # criou); o que já existia na cena principal não é tocado.
    antes = set(bpy.data.all_ids)
    colecao_propria = None
    cam = None
    dados_cam = None
    try:
        with context.temp_override(scene=cena_miniatura, view_layer=cena_miniatura.view_layers[0]):
            ctx = bpy.context
            ctx.scene.cursor.location = (0.0, 0.0, 0.0)
            raiz, gerou, _avisos = galeria_v2.inserir(ctx, modelo_id, linha)
            if raiz is None:
                return None
            if acabamento is not None:
                from ..armario_v2 import build as build_mod
                from ..armario_v2 import ops as ops_mod

                acabamento = str(acabamento).upper()
                if acabamento not in build_mod.ACABAMENTOS:
                    return None
                if str(getattr(raiz.btm_armario, 'acabamento', '') or '').upper() != acabamento:
                    raiz.btm_armario.acabamento = acabamento
                    gerou, _avisos = ops_mod.gerar_armario(raiz, ctx)
                    if not gerou:
                        return None
            # RESET: o preview sai de uma cena limpa — só o armário deste modelo, sem os
            # renders anteriores nem os armários da cena principal (ver `_isolar_armario`).
            colecao_propria = _isolar_armario(cena_miniatura, raiz)
            if not gerou:
                return None
            ctx.view_layer.update()
            caixa = _caixa(raiz, ctx.view_layer)
            if caixa is None:
                return None
            centro, tamanho_caixa = caixa
            # Azimute do lado das portas: só o L tem a frente em +Y (porta do braço da frente
            # em y=0, fundo em y=−A) — DIR 225° (frente-esquerda, as duas portas olham para o
            # vão à esquerda), ESQ 135° (frente-direita). Retos, oblíquos, CR e côncavos têm a
            # frente em −Y (portas em y=−P, fundo em y≈0): 45° (frente-direita, −Y).
            tipo = str(getattr(raiz.btm_armario, 'corner_kind', 'NONE') or 'NONE').upper()
            if tipo == 'L':
                lado = str(getattr(raiz.btm_armario, 'corner_side', 'ESQ') or 'ESQ').upper()
                az = math.radians(_AZIMUTE_DIR_GRAUS if lado == 'DIR' else _AZIMUTE_GRAUS)
            else:
                az = math.radians(_AZIMUTE_FRENTE_GRAUS)
            el = math.radians(_ELEVACAO_GRAUS)
            distancia = tamanho_caixa * 2.0
            deslocamento = Vector((
                distancia * math.cos(el) * math.sin(az),
                distancia * math.cos(el) * (-math.cos(az)),
                distancia * math.sin(el),
            ))
            dados_cam = bpy.data.cameras.new('_caffmob_miniatura_cam')
            dados_cam.lens = 50.0
            cam = bpy.data.objects.new('_caffmob_miniatura_cam', dados_cam)
            ctx.scene.collection.objects.link(cam)
            cam.location = centro + deslocamento
            cam.rotation_mode = 'QUATERNION'
            cam.rotation_quaternion = (centro - cam.location).to_track_quat('-Z', 'Y')
            ctx.scene.camera = cam
            ctx.scene.render.engine = 'BLENDER_WORKBENCH'
            ctx.scene.render.resolution_x = tamanho
            ctx.scene.render.resolution_y = tamanho
            ctx.scene.render.resolution_percentage = 100
            ctx.scene.render.film_transparent = True
            ctx.scene.render.image_settings.file_format = 'PNG'
            ctx.scene.render.image_settings.color_mode = 'RGBA'
            sombra = ctx.scene.display.shading
            # FLAT + TEXTURE + cavidade (fix 2026-12-09): o STUDIO escurecia o branco até
            # cinza médio (luminância ~115) e a câmera ficava atrás nos retos; o FLAT mostra a
            # cor verdadeira do material/textura do acabamento (branco ~188, madeirado com o tom
            # da madeira) e a cavidade marca as frestas entre portas/gavetas e as arestas do L.
            sombra.light = 'FLAT'
            sombra.color_type = 'TEXTURE'
            sombra.show_cavity = True
            sombra.cavity_type = 'BOTH'
            sombra.show_object_outline = False
            saida = saida or caminho(modelo_id)
            os.makedirs(os.path.dirname(saida), exist_ok=True)
            ctx.scene.render.filepath = saida
            bpy.ops.render.render(write_still=True)
            return saida if os.path.isfile(saida) else None
    finally:
        if cena_miniatura.name in bpy.data.scenes:
            bpy.data.scenes.remove(cena_miniatura, do_unlink=True)
        _descartar_miniatura(colecao_propria, cam, dados_cam)
        # O resto do que o render criou (materiais, texturas, malhas de ferragem com usuário falso,
        # a `Marcenaria` órfã): sem isso cada render deixava esses blocos em `bpy.data` e a pilha
        # crescia — a mesma forma de contaminação da PR #63, em blocos que o descarte acima não cobre.
        bpy.data.batch_remove(list(set(bpy.data.all_ids) - antes))


def regenerar_previews(ids, acabamento='BRANCO'):
    """Re-renderiza os previews dos `ids` para o cache do usuário; devolve ([renderizados], [falhas]).

    Função pública para o envio direto via MCP (o Blender do usuário): aplica o fix de cor/ângulo
    (FLAT + TEXTURE com cavidade, azimute do lado das portas, acabamento branco por padrão ou o informado), grava em
    `caminho()` (cache) — sem tocar no pacote instalado — e depois limpa o `thumbs_gpu`, a coleção
    `bpy.utils.previews` da galeria e força o redesenho, para o PNG novo aparecer sem reabrir.
    Id desconhecido ou acabamento inválido entra em [falhas] sem travar os demais.
    """
    from ..armario_v2 import galeria_v2

    linhas = {}
    for modelo in galeria_v2.modelos(''):
        ambientes = list(getattr(modelo, 'environments', ()) or ())
        linhas.setdefault(str(modelo.id), ambientes[0] if ambientes else 'COZ')
    renderizados = []
    falhas = []
    for modelo_id in ids:
        modelo_id = str(modelo_id)
        try:
            caminho = render_modelo(bpy.context, modelo_id, linhas.get(modelo_id, 'COZ'),
                                    acabamento=acabamento)
        except Exception as erro:  # noqa: BLE001 - um modelo com erro não trava os demais
            print('[CAFFMob] regenerar_previews falhou em {}: {}'.format(modelo_id, erro))
            caminho = None
        if caminho is not None and os.path.isfile(caminho):
            renderizados.append(modelo_id)
        else:
            falhas.append(modelo_id)
    free()
    try:
        from ..armario_v2 import previews as previews_galeria

        previews_galeria.limpar()
    except (ImportError, AttributeError, ReferenceError):
        pass
    _redesenhar()
    return renderizados, falhas


def enfileirar(modelo_id, linha='COZ'):
    """Põe o modelo na fila de renderização (uma vez só) e garante o timer."""
    if tem_miniatura(modelo_id) or modelo_id in _na_fila:
        return False
    _na_fila.add(modelo_id)
    _fila.append((modelo_id, linha))
    _garantir_timer()
    return True


def _redesenhar():
    try:
        for janela in bpy.context.window_manager.windows:
            for area in janela.screen.areas:
                if area.type == 'VIEW_3D':
                    area.tag_redraw()
    except (AttributeError, ReferenceError):
        pass


def _tick():
    inicio = time.perf_counter()
    while _fila:
        modelo_id, linha = _fila.pop(0)
        _na_fila.discard(modelo_id)
        try:
            render_modelo(bpy.context, modelo_id, linha)
        except Exception as erro:  # noqa: BLE001 - um modelo com erro não trava a fila
            print('[CAFFMob] miniatura 3D falhou em {}: {}'.format(modelo_id, erro))
        _redesenhar()
        if time.perf_counter() - inicio >= _TIMER_INTERVAL:
            break
    if _fila:
        return _TIMER_INTERVAL
    global _timer
    _timer = False
    return None


def _garantir_timer():
    global _timer
    if _timer or getattr(bpy.app, 'background', False):
        return
    _timer = True
    bpy.app.timers.register(_tick, first_interval=0.0)


def free():
    """Para o timer e esvazia a fila (chamado no `unregister`)."""
    global _timer
    if _timer and bpy.app.timers.is_registered(_tick):
        bpy.app.timers.unregister(_tick)
    _timer = False
    _fila.clear()
    _na_fila.clear()
