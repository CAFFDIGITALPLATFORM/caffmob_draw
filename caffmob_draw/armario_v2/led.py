"""Sistema LED do nicho no Blender (032): perfil, difusor e Area Light.

Só roda dentro do Blender (`bpy` por import tardio nas funções, como `build.py`): o núcleo puro — medidas, cor,
energia e validação — vive em `nicho.py` e é importável nos testes sem `bpy`.

A sub-coleção `LED_System_<id>` é filha da coleção do armário, visível no viewport e fora da
seleção direta (`hide_select` na coleção e em cada objeto — decisão 7 do Leonardo, 2026-12-05: o sistema aparece na
vista, mas nada dele é selecionável): só o painel do nicho a controla. Os objetos são filhos da raiz, com
a matriz inversa identidade, como as chapas do `build.gerar` — as coordenadas já vêm em metros no referencial do
armário (X centrado, Y de −profundidade/frente a 0/trás, Z de 0/piso a altura).

O perfil é a calha de alumínio em U (3 faces: alma + duas abas), o difusor é um plano fino de 15 mm de largura e
a Area Light fica 2 mm abaixo do difusor: shape `RECTANGLE`, `size` = comprimento − 10 mm, `size_y` 0,015 m,
`spread` 120° (110–130°), energia de 15–25 W por metro linear e sombra DESLIGADA. A fita tem 15 mm de largura,
fica 2 mm abaixo do difusor e dentro do nicho: a sombra custava um mapa de sombra por luz no Eevee e não mudava
quase nada no visual (nada entre a fita e a prateleira de baixo além do próprio difusor, que é emissivo) — o
brilho do LED continua no difusor e a luz continua iluminando. Funciona em Eevee Next e Cycles; a
coleção visível mostra o perfil, o difusor e a luz no viewport, sem deixar selecionar nada dela.
"""

import math

from . import nicho as nicho_mod

MM = 0.001

MATERIAL_PERFIL = "MAT_LED_PERFIL"
MATERIAL_DIFUSOR = "MAT_LED_DIFUSOR"


def nome_colecao(raiz):
    """`LED_System_<id>`: o id é o nome da raiz sem o que não cabe em nome de coleção."""
    seguro = ''.join(caractere if caractere.isalnum() or caractere in ('_', '-') else '_'
                     for caractere in str(getattr(raiz, 'name', 'nicho')))
    return f"LED_System_{seguro}"


def _definir_entrada(bsdf, nomes, valor):
    """Escreve o primeiro input existente da lista; sem ele, não faz nada (não quebra o Gerar)."""
    for nome in nomes:
        entrada = bsdf.inputs.get(nome) if bsdf is not None else None
        if entrada is not None:
            entrada.default_value = valor
            return True
    return False


def material_perfil():
    """Material da calha: alumínio escuro/anodizado (metálico, sem textura)."""
    import bpy  # type: ignore

    material = bpy.data.materials.get(MATERIAL_PERFIL)
    if material is None:
        material = bpy.data.materials.new(MATERIAL_PERFIL)
    material.use_nodes = True
    bsdf = material.node_tree.nodes.get('Principled BSDF') if material.node_tree else None
    if bsdf is not None:
        _definir_entrada(bsdf, ('Base Color',), (0.08, 0.08, 0.09, 1.0))
        _definir_entrada(bsdf, ('Metallic',), 0.9)
        _definir_entrada(bsdf, ('Roughness',), 0.4)
    material.diffuse_color = (0.08, 0.08, 0.09, 1.0)
    return material


def material_difusor(temperatura_k, intensidade_pct):
    """`MAT_LED_DIFUSOR`: Principled BSDF com emissão na cor da temperatura e força pela intensidade."""
    import bpy  # type: ignore

    material = bpy.data.materials.get(MATERIAL_DIFUSOR)
    if material is None:
        material = bpy.data.materials.new(MATERIAL_DIFUSOR)
    material.use_nodes = True
    bsdf = material.node_tree.nodes.get('Principled BSDF') if material.node_tree else None
    cor = nicho_mod.cor_temperatura_rgb(temperatura_k)
    if bsdf is not None:
        _definir_entrada(bsdf, ('Base Color',), (cor[0], cor[1], cor[2], 1.0))
        _definir_entrada(bsdf, ('Emission Color', 'Emission'), (cor[0], cor[1], cor[2], 1.0))
        _definir_entrada(bsdf, ('Emission Strength',), nicho_mod.emissao_forca(intensidade_pct))
    material.diffuse_color = (cor[0], cor[1], cor[2], 1.0)
    return material


def remover_sistema(raiz):
    """Apaga a sub-coleção LED do armário e os objetos dela, sem tocar no resto da cena.

    Apaga também os blocos de dados órfãos (luz e malhas): sem isto, cada Gerar deixava um bloco por fita
    em `bpy.data.lights` / `bpy.data.meshes` — um nicho de 6 prateleiras somava 6 luzes órfãs a cada Gerar,
    sem nunca sumir da sessão.
    """
    import bpy  # type: ignore

    colecao = bpy.data.collections.get(nome_colecao(raiz))
    if colecao is None:
        return
    for objeto in list(colecao.objects):
        dados = objeto.data
        tipo = objeto.type
        bpy.data.objects.remove(objeto, do_unlink=True)
        if dados is not None and dados.users == 0:
            if tipo == 'LIGHT':
                bpy.data.lights.remove(dados)
            elif tipo == 'MESH':
                bpy.data.meshes.remove(dados)
    bpy.data.collections.remove(colecao)


def _malha_de_pydata(nome, vertices, faces):
    """Malha de `from_pydata` com os vértices já em metros no referencial do armário."""
    import bpy  # type: ignore

    from . import build as build_mod

    malha = bpy.data.meshes.new(nome)
    malha.from_pydata(vertices, [], faces)
    malha.update()
    build_mod._uv_metros(malha)  # 16:21 — o difusor também nasce com o seu UV, como as demais peças
    return malha


def _perfil_u(comprimento_m):
    """(vértices, faces) da calha em U no referencial canônico: corrida em X, 17 mm em Y, 8 mm em Z, boca para −Z.

    Três faces (alma + duas abas), sem tampas: a alma fica em z = +8 mm e a boca em z = 0.
    """
    metade_c = comprimento_m / 2.0
    metade_l = nicho_mod.CANALETA_LARGURA_MM * MM / 2.0
    profundidade = nicho_mod.CANALETA_PROFUNDIDADE_MM * MM
    vertices = [
        (-metade_c, -metade_l, profundidade), (metade_c, -metade_l, profundidade),
        (metade_c, metade_l, profundidade), (-metade_c, metade_l, profundidade),
        (-metade_c, -metade_l, 0.0), (metade_c, -metade_l, 0.0),
        (-metade_c, metade_l, 0.0), (metade_c, metade_l, 0.0),
    ]
    faces = [(0, 1, 2, 3), (4, 5, 1, 0), (3, 2, 7, 6)]
    return vertices, faces


def _caixa_centrada(dx, dy, dz):
    """(vértices, faces) de uma caixa centrada na origem, em metros."""
    hx, hy, hz = dx / 2.0, dy / 2.0, dz / 2.0
    vertices = [(-hx, -hy, -hz), (hx, -hy, -hz), (hx, hy, -hz), (-hx, hy, -hz),
                (-hx, -hy, hz), (hx, -hy, hz), (hx, hy, hz), (-hx, hy, hz)]
    faces = [(0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    return vertices, faces


def _transformar(vertices, matriz):
    """Vértices (tuplas) transformados pela matriz 4x4, de volta como tuplas."""
    from mathutils import Vector  # type: ignore

    return [tuple(matriz @ Vector(vertice)) for vertice in vertices]


def _fitas(spec, pecas):
    """[{matriz, comprimento_m, nome}] das fitas, em metros no referencial do armário.

    A matriz leva o referencial canônico (corrida em X, boca para −Z) até a posição da fita: sob a prateleira
    (frente: 30 mm da borda frontal; fundo: encostada no fundo), nas faces internas das laterais (25 mm da frente,
    boca para o interior) ou no topo/base (topo: boca para baixo; base: boca para cima).
    """
    from mathutils import Matrix  # type: ignore

    posicao = getattr(spec, 'led_posicao', nicho_mod.PRAT_FRENTE)
    profundidade = float(spec.profundidade)
    x0, x1 = -float(spec.largura) / 2.0, float(spec.largura) / 2.0
    esq = float(spec.espessura_lateral) if spec.lateral_esq_ativa else 0.0
    dir_ = float(spec.espessura_lateral) if spec.lateral_dir_ativa else 0.0
    inf = float(spec.espessura_base_inferior) if spec.base_inf_ativa else 0.0
    sup = float(spec.espessura_base_superior) if spec.base_sup_ativa else 0.0
    fitas = []

    def _horizontal(nome, comprimento_mm, centro_y_mm, topo_z_mm, virada=False):
        rotacao = Matrix.Rotation(math.pi, 4, 'X') if virada else Matrix.Identity(4)
        # A alma canônica fica em +8 mm: sem virada ela encosta por cima (sob a prateleira/topo); virada, por baixo.
        translacao = Matrix.Translation((0.0, centro_y_mm * MM,
                                         (topo_z_mm + (8.0 if virada else -8.0)) * MM))
        fitas.append({'matriz': translacao @ rotacao, 'comprimento_m': comprimento_mm * MM, 'nome': nome})

    def _vertical(nome, x_face_mm, para_direita):
        # Roda a corrida para Z e a boca para o interior: −90° em Y abre para +X, +90° abre para −X.
        angulo = math.radians(-90.0 if para_direita else 90.0)
        rotacao = Matrix.Rotation(angulo, 4, 'Y')
        # A alma canônica (+8 mm em Z) vira ∓8 mm em X: a translação encosta a alma na face interna da lateral.
        centro_x = x_face_mm + (8.0 if para_direita else -8.0)
        centro_y = (-profundidade + nicho_mod.LED_LATERAL_RECUO_FRENTE_MM
                    + nicho_mod.CANALETA_LARGURA_MM / 2.0)
        centro_z = (inf + (float(spec.altura) - sup)) / 2.0
        translacao = Matrix.Translation((centro_x * MM, centro_y * MM, centro_z * MM))
        fitas.append({'matriz': translacao @ rotacao,
                      'comprimento_m': (float(spec.altura) - inf - sup) * MM, 'nome': nome})

    if posicao in (nicho_mod.PRAT_FRENTE, nicho_mod.PRAT_FUNDO):
        for indice, peca in enumerate(peca for peca in pecas if peca.get('papel') == 'PRATELEIRA'):
            (px0, py0, pz0), (px1, py1, _pz1) = peca['box']
            if posicao == nicho_mod.PRAT_FRENTE:
                centro_y = py0 + nicho_mod.CANALETA_DISTANCIA_FRENTE_MM
            else:
                centro_y = py1 - nicho_mod.CANALETA_LARGURA_MM / 2.0
            _horizontal(f"Prateleira {indice + 1}", px1 - px0, centro_y, pz0)
    elif posicao == nicho_mod.LATERAIS:
        if spec.lateral_esq_ativa:
            _vertical("Lateral esquerda", x0 + esq, True)
        if spec.lateral_dir_ativa:
            _vertical("Lateral direita", x1 - dir_, False)
    elif posicao == nicho_mod.TOPO_BASE:
        # A fita corre entre as laterais: o comprimento é a largura interna, como nas prateleiras.
        largura_interna = (x1 - x0) - esq - dir_
        # 30 mm da frente (decisão 7 do Leonardo, 2026-12-05): o centro da canaleta fica a 30 mm da borda
        # frontal, como nas prateleiras (`CANALETA_DISTANCIA_FRENTE_MM`) — antes ficava no meio da profundidade.
        centro_y = -profundidade + nicho_mod.CANALETA_DISTANCIA_FRENTE_MM
        if spec.base_sup_ativa:
            _horizontal("Topo", largura_interna, centro_y, float(spec.altura) - sup)
        if spec.base_inf_ativa:
            _horizontal("Base", largura_interna, centro_y, inf, virada=True)
    return fitas


def _criar_luz(nome, colecao, raiz, matriz, comprimento_m, spec):
    """Area Light retangular 2 mm abaixo do difusor, com a energia da metragem e da intensidade."""
    import bpy  # type: ignore

    dados = bpy.data.lights.new(nome, 'AREA')
    dados.shape = 'RECTANGLE'
    dados.size = max(0.01, comprimento_m - 0.010)
    dados.size_y = nicho_mod.LUZ_SIZE_Y_M
    dados.spread = math.radians(nicho_mod.LUZ_SPREAD_PADRAO_GRAUS)
    dados.energy = nicho_mod.energia_luz_watts(comprimento_m, getattr(spec, 'led_intensidade', 100.0))
    dados.color = nicho_mod.cor_temperatura_rgb(getattr(spec, 'led_temperatura', 3000))
    # Sombra desligada: a fita tem 15 mm de largura, fica 2 mm abaixo do difusor e dentro do nicho — o mapa
    # de sombra custava um passe de render por luz no Eevee e não mudava quase nada no visual. O brilho do
    # LED continua no difusor emissivo e a luz continua iluminando a prateleira de baixo.
    dados.use_shadow = False
    ciclos = getattr(dados, 'cycles', None)
    if ciclos is not None and hasattr(ciclos, 'use_multiple_importance_sampling'):
        ciclos.use_multiple_importance_sampling = True
    objeto = bpy.data.objects.new(nome, dados)
    colecao.objects.link(objeto)
    objeto.parent = raiz
    objeto.matrix_parent_inverse = _identidade()
    # A luz fica 2 mm abaixo do difusor: o difusor está na boca (z = 0 canônico) e a luz desce daí.
    from mathutils import Matrix  # type: ignore

    deslocamento = Matrix.Translation((0.0, 0.0, -nicho_mod.LUZ_AFASTAMENTO_MM * MM))
    objeto.matrix_basis = matriz @ deslocamento
    objeto.hide_select = True
    objeto['IS_LED_SYSTEM'] = True     # não é peça: o editor de armário e a colisão pulam o sistema LED
    return objeto


def _identidade():
    from mathutils import Matrix  # type: ignore

    return Matrix.Identity(4)


def aplicar_led(raiz, spec, pecas):
    """Refaz o sistema LED do nicho a partir do spec; sem LED ativo, só remove o que havia. Devolve [objetos]."""
    import bpy  # type: ignore

    remover_sistema(raiz)
    if not getattr(spec, 'led_ativo', False):
        return []
    colecao = bpy.data.collections.new(nome_colecao(raiz))
    destino = (raiz.users_collection or (bpy.context.scene.collection,))[0]
    destino.children.link(colecao)
    # Decisão 7 do Leonardo (2026-12-05): o sistema LED aparece no viewport (`hide_viewport` falso) e não é
    # selecionável (`hide_select` na coleção e em cada objeto) — antes a coleção era oculta.
    colecao.hide_viewport = False
    colecao.hide_select = True
    perfil = material_perfil()
    difusor = material_difusor(getattr(spec, 'led_temperatura', 3000), getattr(spec, 'led_intensidade', 100.0))
    objetos = []
    for indice, fita in enumerate(_fitas(spec, pecas)):
        comprimento = fita['comprimento_m']
        matriz = fita['matriz']
        vertices, faces = _perfil_u(comprimento)
        objeto = bpy.data.objects.new(f"Perfil LED {indice + 1}",
                                      _malha_de_pydata(f"Perfil LED {indice + 1}",
                                                       _transformar(vertices, matriz), faces))
        colecao.objects.link(objeto)
        objeto.parent = raiz
        objeto.matrix_parent_inverse = _identidade()
        objeto.data.materials.append(perfil)
        objeto.hide_select = True
        objeto['IS_LED_SYSTEM'] = True     # não é peça: o editor de armário e a colisão pulam o sistema LED
        objetos.append(objeto)
        vertices_d, faces_d = _caixa_centrada(comprimento, nicho_mod.DIFUSOR_LARGURA_MM * MM, MM)
        difusor_obj = bpy.data.objects.new(
            f"Difusor LED {indice + 1}",
            _malha_de_pydata(f"Difusor LED {indice + 1}", _transformar(vertices_d, matriz), faces_d))
        colecao.objects.link(difusor_obj)
        difusor_obj.parent = raiz
        difusor_obj.matrix_parent_inverse = _identidade()
        difusor_obj.data.materials.append(difusor)
        difusor_obj.hide_select = True
        difusor_obj['IS_LED_SYSTEM'] = True     # não é peça: o editor de armário e a colisão pulam o sistema LED
        objetos.append(difusor_obj)
        objetos.append(_criar_luz(f"Luz LED {indice + 1}", colecao, raiz, matriz, comprimento, spec))
    return objetos


def atualizar_intensidade(raiz, intensidade_pct, temperatura_k=None):
    """Aplica a intensidade (0–100%) no que já existe: energia das Area Lights e emissão do difusor, juntas.

    Devolve (n_luzes, energia_total_w): (0, 0.0) sem sistema LED na cena.
    """
    import bpy  # type: ignore

    colecao = bpy.data.collections.get(nome_colecao(raiz))
    if colecao is None:
        return 0, 0.0
    luzes = [objeto for objeto in colecao.objects if objeto.type == 'LIGHT']
    total = 0.0
    for objeto in luzes:
        dados = objeto.data
        comprimento = float(getattr(dados, 'size', 0.0) or 0.0) + 0.010
        dados.energy = nicho_mod.energia_luz_watts(comprimento, intensidade_pct)
        total += dados.energy
    material = bpy.data.materials.get(MATERIAL_DIFUSOR)
    if material is not None and material.use_nodes:
        bsdf = material.node_tree.nodes.get('Principled BSDF') if material.node_tree else None
        _definir_entrada(bsdf, ('Emission Strength',), nicho_mod.emissao_forca(intensidade_pct))
        if temperatura_k is not None:
            cor = nicho_mod.cor_temperatura_rgb(temperatura_k)
            _definir_entrada(bsdf, ('Emission Color', 'Emission'), (cor[0], cor[1], cor[2], 1.0))
    return len(luzes), round(total, 3)
