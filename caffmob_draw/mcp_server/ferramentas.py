"""Catálogo de ferramentas do CAFFMob Draw para o servidor MCP embutido.

O cliente descobre as ferramentas com `{"type": "tools/list"}` e chama com
`{"type": "tools/call", "name": "...", "arguments": {...}}` — mesmo framing JSON
+ byte nulo do `execute`.

REGRA PARA O CLIENTE (também em `INSTRUCOES`, devolvida pelo `tools/list`):
para qualquer operação do addon — parede, porta, janela, armário, galeria,
material, textura — use OBRIGATORIAMENTE estas ferramentas; nunca recrie a
operação com `bpy` solto nem com o `execute`. O `execute` só vale para Python
fora do addon.

Cada ferramenta tem nome estável, descrição em português, esquema JSON dos
argumentos e um handler que chama O CÓDIGO REAL DO ADDON (o operador, a função
interna ou o construtor que a interface usa) — nada aqui reimplementa a lógica
do addon com `bpy` solto.

Convenção de medidas: comprimentos em milímetros, posições em metros no espaço
da cena; o `x_mm` da porta/janela é a distância do início da parede até a
borda esquerda da abertura, preso a [largura/2, comprimento − largura/2] e com
snap de 5 mm — a mesma convenção do modal de arraste.

O módulo é importável nos testes puros: nada de `bpy` no topo — os handlers
importam `bpy` e o addon dentro da função.
"""

import math

# Instruções que o `tools/list` devolve junto com o catálogo. O cliente tem que
# ler antes de chamar qualquer coisa: o uso das ferramentas é obrigatório para
# operações do addon, e o `execute` fica só para Python fora do addon.
INSTRUCOES = (
    "Você está operando o CAFFMob Draw pelo servidor MCP embutido. Para QUALQUER operação do addon — "
    "parede, porta, janela, armário, galeria, material, textura, medida — use OBRIGATORIAMENTE as "
    "ferramentas desta lista; nunca recrie a operação com bpy solto nem com o execute. O execute só "
    "vale para Python fora do addon (consultas genéricas e objetos simples de teste). Leia o esquema "
    "de cada ferramenta antes de chamar: argumentos fora da faixa, com tipo errado ou com objeto "
    "inexistente são recusados com erro. Comprimentos em milímetros; posições em metros no espaço "
    "da cena; o x_mm da porta/janela é a distância do início da parede até a borda esquerda da "
    "abertura.\n"
    "You are driving CAFFMob Draw through its embedded MCP server. For ANY addon operation — wall, "
    "door, window, cabinet, gallery, material, texture, measurement — you MUST use the listed tools; "
    "never reimplement the operation with raw bpy or execute. execute is only for Python outside the "
    "addon. Lengths are in millimetres; positions are in metres in scene space."
)

_SUPERFICIES_PAREDE = ("Top Surface", "Bottom Surface", "Inside Face",
                       "Outside Face", "Left Edge", "Right Edge")
_ACABAMENTOS_ABERTURA = ("branca", "madeira", "aluminio", "blindex")


# Validação pura dos argumentos (sem `bpy`) ------------------------------------------------

_TIPOS = {"string": str, "number": (int, float), "integer": int,
          "boolean": bool, "array": list, "object": dict}


def _tipo_certo(valor, tipo):
    if tipo == "integer":
        return isinstance(valor, int) and not isinstance(valor, bool)
    if tipo == "number":
        return isinstance(valor, (int, float)) and not isinstance(valor, bool)
    return isinstance(valor, _TIPOS[tipo])


def _validar(esquema, argumentos):
    """Lista de erros em português (vazia = válido) — nunca toca no `bpy`."""
    if not isinstance(argumentos, dict):
        return ["os argumentos têm que ser um objeto JSON"]
    erros = []
    props = esquema.get("properties", {})
    for nome in esquema.get("required", ()):
        if nome not in argumentos or argumentos[nome] is None:
            erros.append(f"falta o argumento obrigatório {nome!r}")
    for nome, valor in argumentos.items():
        espec = props.get(nome)
        if espec is None:
            erros.append(f"argumento desconhecido {nome!r}")
            continue
        tipo = espec.get("type")
        if tipo and not _tipo_certo(valor, tipo):
            erros.append(f"o argumento {nome!r} tem que ser {tipo}, não {type(valor).__name__}")
            continue
        if isinstance(valor, (int, float)) and not isinstance(valor, bool):
            if "minimum" in espec and valor < espec["minimum"]:
                erros.append(f"o argumento {nome!r} tem que ser no mínimo {espec['minimum']}")
            if "maximum" in espec and valor > espec["maximum"]:
                erros.append(f"o argumento {nome!r} tem que ser no máximo {espec['maximum']}")
        if isinstance(valor, str):
            if "minLength" in espec and len(valor) < espec["minLength"]:
                erros.append(f"o argumento {nome!r} não pode estar vazio")
            if "enum" in espec and valor not in espec["enum"]:
                erros.append(f"o argumento {nome!r} tem que ser um de {list(espec['enum'])}")
        if isinstance(valor, list) and "items" in espec:
            itens = espec["items"]
            for item in valor:
                if itens.get("type") and not _tipo_certo(item, itens["type"]):
                    erros.append(f"o argumento {nome!r} só aceita itens {itens['type']}")
                    break
            for item in valor:
                if "enum" in itens and item not in itens["enum"]:
                    erros.append(f"o argumento {nome!r} só aceita {list(itens['enum'])}")
                    break
    return erros


def _esquema(props, obrigatorios=()):
    return {"type": "object", "properties": props, "required": list(obrigatorios)}


def _numero(descricao, minimo=None, maximo=None):
    espec = {"type": "number", "description": descricao}
    if minimo is not None:
        espec["minimum"] = minimo
    if maximo is not None:
        espec["maximum"] = maximo
    return espec


def _texto(descricao, enum=None):
    espec = {"type": "string", "description": descricao, "minLength": 1}
    if enum is not None:
        espec["enum"] = list(enum)
    return espec


# Ajudantes (com `bpy`, só dentro das funções) ----------------------------------------------

def _objeto(nome):
    import bpy
    obj = bpy.data.objects.get(nome)
    if obj is None:
        raise ValueError(f"não há objeto com o nome {nome!r} na cena")
    return obj


def _parede(nome):
    obj = _objeto(nome)
    if not obj.get("IS_WALL_BP"):
        raise ValueError(f"o objeto {nome!r} não é uma parede")
    return obj


def _abertura(nome):
    obj = _objeto(nome)
    if not (obj.get("IS_ENTRY_DOOR_BP") or obj.get("IS_WINDOW_BP")):
        raise ValueError(f"o objeto {nome!r} não é uma porta nem uma janela")
    return obj


def _geo_parede(obj):
    from .. import hb_types
    return hb_types.GeoNodeWall(obj)


def _resumo_parede(obj):
    geo = _geo_parede(obj)
    return {
        "nome": obj.name,
        "comprimento_mm": round(float(geo.get_input("Length")) * 1000.0, 1),
        "altura_mm": round(float(geo.get_input("Height")) * 1000.0, 1),
        "espessura_mm": round(float(geo.get_input("Thickness")) * 1000.0, 1),
        "posicao": [round(float(v), 4) for v in obj.location],
        "rotacao_z_graus": round(math.degrees(float(obj.rotation_euler.z)), 1),
    }


def _resumo_abertura(obj):
    from .. import hb_types
    geo = hb_types.GeoNodeCage(obj)
    parede = obj.parent
    return {
        "nome": obj.name,
        "tipo": "janela" if obj.get("IS_WINDOW_BP") else "porta",
        "parede": parede.name if parede is not None else None,
        "x_mm": round(float(obj.location.x) * 1000.0, 1),
        "largura_mm": round(float(geo.get_input("Dim X")) * 1000.0, 1),
        "altura_mm": round(float(geo.get_input("Dim Z")) * 1000.0, 1),
        "chao_mm": round(float(obj.location.z) * 1000.0, 1),
    }


def _prender_x(x_m, comprimento_m, largura_m):
    """x (m) preso a [largura/2, comprimento − largura/2], com snap de 5 mm — a convenção do modal."""
    margem = largura_m / 2.0
    maximo = max(margem, comprimento_m - margem)
    x_m = max(margem, min(maximo, float(x_m)))
    return round(x_m / 0.005) * 0.005


# Handlers: chamam o código real do addon ---------------------------------------------------

def _criar_parede(args):
    import bpy
    from .. import hb_types
    geo = hb_types.GeoNodeWall()
    geo.create(args.get("nome") or "Parede")
    geo.set_input("Length", float(args["comprimento_mm"]) / 1000.0)
    geo.set_input("Height", float(args["altura_mm"]) / 1000.0)
    geo.set_input("Thickness", float(args.get("espessura_mm", 150.0)) / 1000.0)
    pos = args.get("posicao", [0.0, 0.0, 0.0])
    geo.obj.location = (float(pos[0]), float(pos[1]), float(pos[2]))
    geo.obj.rotation_euler = (0.0, 0.0, math.radians(float(args.get("rotacao_z_graus", 0.0))))
    bpy.context.view_layer.update()
    return _resumo_parede(geo.obj)


def _editar_parede(args):
    import bpy
    parede = _parede(args["parede"])
    geo = _geo_parede(parede)
    if "comprimento_mm" in args:
        geo.set_input("Length", float(args["comprimento_mm"]) / 1000.0)
    if "altura_mm" in args:
        geo.set_input("Height", float(args["altura_mm"]) / 1000.0)
    if "espessura_mm" in args:
        geo.set_input("Thickness", float(args["espessura_mm"]) / 1000.0)
    if "posicao" in args:
        pos = args["posicao"]
        parede.location = (float(pos[0]), float(pos[1]), float(pos[2]))
    if "rotacao_z_graus" in args:
        parede.rotation_euler = (0.0, 0.0, math.radians(float(args["rotacao_z_graus"])))
    bpy.context.view_layer.update()
    return _resumo_parede(parede)


def _listar_paredes(_args):
    import bpy
    paredes = [o for o in bpy.data.objects if o.get("IS_WALL_BP")]
    return {"paredes": [_resumo_parede(o) for o in paredes]}


def _criar_abertura(parede, x_mm, largura_mm, altura_mm, chao_mm, janela, acabamento):
    """Caixa + corte + montagem, no mesmo caminho do teste 039 e da colocação."""
    import bpy
    from .. import hb_types
    from ..operators import doors_windows as dw
    geo_parede = _geo_parede(parede)
    comprimento = float(geo_parede.get_input("Length"))
    espessura = float(geo_parede.get_input("Thickness"))
    largura_m = float(largura_mm) / 1000.0
    porta = hb_types.GeoNodeCage()
    porta.create("Janela" if janela else "Porta")
    porta.obj["IS_WINDOW_BP" if janela else "IS_ENTRY_DOOR_BP"] = True
    porta.set_input("Dim X", largura_m)
    porta.set_input("Dim Y", espessura)
    porta.set_input("Dim Z", float(altura_mm) / 1000.0)
    porta.obj.parent = parede
    porta.obj.location = (_prender_x(float(x_mm) / 1000.0, comprimento, largura_m),
                          0.0, float(chao_mm) / 1000.0)
    porta.obj.btm_opening_real.kind = "WINDOW" if janela else "DOOR"
    dw.cut_wall(parede, porta.obj)
    montou = bool(dw._sync_opening(bpy.context, porta.obj))
    avisos = []
    if not montou:
        avisos.append("a montagem da folha falhou; o vão e o furo continuam valendo")
    try:
        # O acabamento mora em `btm_opening_real.opening_material`; trocar dispara a
        # remontagem com o material certo (o padrão é branca).
        porta.obj.btm_opening_real.opening_material = acabamento
    except Exception as erro:  # noqa: BLE001 — a abertura existe mesmo sem o acabamento novo
        avisos.append(f"não foi possível aplicar o acabamento {acabamento!r}: {erro}")
    if not janela:
        try:
            from ..openings import direcao
            avisos.extend(direcao.definir(porta.obj, "DENTRO_ESQ"))
        except Exception as erro:  # noqa: BLE001 — a porta existe mesmo sem o símbolo de giro
            avisos.append(f"não foi possível criar o símbolo de giro: {erro}")
    bpy.context.view_layer.update()
    resumo = _resumo_abertura(porta.obj)
    resumo["montagem"] = montou
    resumo["acabamento"] = acabamento
    if avisos:
        resumo["avisos"] = avisos
    return resumo


def _inserir_porta(args):
    parede = _parede(args["parede"])
    return _criar_abertura(parede, args["x_mm"], args.get("largura_mm", 900.0),
                           args.get("altura_mm", 2100.0), args.get("chao_mm", 0.0),
                           janela=False, acabamento=args.get("acabamento", "branca"))


def _inserir_janela(args):
    parede = _parede(args["parede"])
    return _criar_abertura(parede, args["x_mm"], args.get("largura_mm", 1200.0),
                           args.get("altura_mm", 1200.0), args.get("peitoril_mm", 900.0),
                           janela=True, acabamento=args.get("acabamento", "branca"))


def _arrastar_porta(args):
    import bpy
    from .. import hb_types
    from ..openings import ops_transfer
    porta = _abertura(args["porta"])
    if not porta.get("IS_ENTRY_DOOR_BP"):
        raise ValueError(f"o objeto {porta.name!r} é uma janela, não uma porta")
    x_mm = float(args["x_mm"])
    destino = args.get("parede")
    if destino:
        parede = _parede(destino)
        if parede is not porta.parent:
            # A transferência mede a distância do início até a borda da porta, em mm.
            ok, motivo = ops_transfer.transfer(bpy.context, porta, parede,
                                               reference="START", distance=x_mm)
            if not ok:
                raise ValueError(motivo or "a porta não cabe nesta posição")
            bpy.context.view_layer.update()
            return _resumo_abertura(porta)
    parede = porta.parent
    if parede is None or not parede.get("IS_WALL_BP"):
        raise ValueError(f"a porta {porta.name!r} não está numa parede")
    geo = _geo_parede(parede)
    comprimento = float(geo.get_input("Length"))
    largura = float(hb_types.GeoNodeCage(porta).get_input("Dim X"))
    porta.location.x = _prender_x(x_mm / 1000.0, comprimento, largura)
    bpy.context.view_layer.update()
    return _resumo_abertura(porta)


def _inverter_sentido_porta(args):
    from ..openings import direcao
    porta = _abertura(args["porta"])
    if not porta.get("IS_ENTRY_DOOR_BP"):
        raise ValueError(f"o objeto {porta.name!r} é uma janela, não uma porta")
    avisos = direcao.inverter(porta)
    if avisos:
        raise ValueError("; ".join(avisos))
    return {"porta": porta.name, "direcao": direcao.ler(porta)}


def _listar_aberturas(args):
    import bpy
    parede = args.get("parede")
    aberturas = [o for o in bpy.data.objects
                 if o.get("IS_ENTRY_DOOR_BP") or o.get("IS_WINDOW_BP")]
    if parede:
        _parede(parede)
        aberturas = [o for o in aberturas if o.parent is not None and o.parent.name == parede]
    return {"aberturas": [_resumo_abertura(o) for o in aberturas]}


def _listar_materiais(_args):
    import bpy
    from ..openings import materials as mats
    materiais = [{"nome": m.name, "usuarios": m.users,
                  "chave_abertura": m.get(mats.TAG)} for m in bpy.data.materials]
    chaves = [{"chave": chave, "nome": espec[0]} for chave, espec in mats.SPECS.items()]
    return {"materiais": materiais, "chaves_abertura": chaves}


def _nome_material(valor):
    if valor is None or valor == "":
        return None
    if hasattr(valor, "name"):
        return valor.name
    return str(valor)


def _ler_material(args):
    from ..customize import finish
    obj = _objeto(args["objeto"])
    saida = {"objeto": obj.name, "slots": []}
    if obj.type == "MESH" and obj.data is not None:
        saida["slots"] = [_nome_material(m) for m in obj.data.materials]
    if obj.get("IS_WALL_BP"):
        geo = _geo_parede(obj)
        superficies = {}
        for entrada in _SUPERFICIES_PAREDE:
            try:
                superficies[entrada] = _nome_material(geo.get_input(entrada))
            except Exception:  # noqa: BLE001 — superfície sem material vira None
                superficies[entrada] = None
        saida["superficies_parede"] = superficies
    if obj.get("IS_ENTRY_DOOR_BP") or obj.get("IS_WINDOW_BP"):
        saida["acabamento"] = obj.btm_opening_real.opening_material
    elif not obj.get("IS_WALL_BP"):
        # Só fora de parede e abertura: a parede lê as superfícies e a
        # abertura lê o `opening_material`; o resumo de domínios aqui
        # sobrescreveria o acabamento com os domínios vazios.
        dono = finish.owner_of(obj)
        if dono is not None and finish.has_roles(dono):
            resumo = finish.summary(dono)
            saida["acabamento"] = {dominio: _nome_material(valor[0])
                                    for dominio, valor in resumo.items()}
    return saida


def _resolver_material(nome):
    import bpy
    from ..openings import materials as mats
    mat = bpy.data.materials.get(nome)
    if mat is not None:
        return mat, "biblioteca"
    if nome in mats.SPECS:
        return mats.get(nome), "abertura"
    if nome.lower() in mats.FINISH_KEYS:
        return mats.get(mats.FINISH_KEYS[nome.lower()]), "abertura"
    raise ValueError(f"não há material com o nome {nome!r} nem acabamento de abertura com essa chave")


def _aplicar_material(args):
    import bpy
    from ..customize import finish
    from ..customize import finish_core as fc
    obj = _objeto(args["objeto"])
    material, origem = _resolver_material(args["material"])
    dominios = tuple(args.get("dominios") or list(fc.DOMAINS))
    escala = float(args.get("escala_mm", 0.0))
    if obj.get("IS_ENTRY_DOOR_BP") or obj.get("IS_WINDOW_BP"):
        # O acabamento da porta/janela mora em `opening_material`; trocar dispara a
        # remontagem da folha com o material certo.
        chave = None
        if args["material"] in ("branca", "madeira", "aluminio", "blindex"):
            chave = args["material"]
        elif origem == "abertura":
            for nome, valor in (("branca", "BRANCA"), ("madeira", "WOOD"),
                                ("aluminio", "ALU"), ("blindex", "GLASS")):
                from ..openings import materials as mats
                if mats.get(valor) is material:
                    chave = nome
                    break
        if chave is None:
            raise ValueError("para porta e janela use um acabamento de abertura "
                             "(branca, madeira, aluminio ou blindex)")
        obj.btm_opening_real.opening_material = chave
        bpy.context.view_layer.update()
        return {"objeto": obj.name, "material": material.name, "origem": origem,
                "aplicado_em": obj.name, "acabamento": chave}
    if obj.get("IS_WALL_BP"):
        # Antes do acabamento por domínio: a parede é malha solta e o finish
        # a trataria como peça aparente, pintando só Top e Bottom; as 6
        # superfícies do Geometry Nodes são o caminho da parede.
        geo = _geo_parede(obj)
        for entrada in _SUPERFICIES_PAREDE:
            geo.set_input(entrada, material)
        bpy.context.view_layer.update()
        return {"objeto": obj.name, "material": material.name, "origem": origem,
                "aplicado_em": obj.name, "superficies": len(_SUPERFICIES_PAREDE)}
    dono = finish.owner_of(obj)
    if dono is not None and finish.has_roles(dono):
        mudados = finish.apply(dono, dominios, material, pieces=None, scale_mm=escala)
        if not mudados:
            raise ValueError("nenhuma face ou peça do alvo pertence aos domínios escolhidos")
        return {"objeto": obj.name, "material": material.name, "origem": origem,
                "aplicado_em": dono.name, "pecas": mudados, "dominios": list(dominios)}
    if obj.type == "MESH" and obj.data is not None:
        if len(obj.data.materials):
            obj.data.materials[0] = material
        else:
            obj.data.materials.append(material)
        return {"objeto": obj.name, "material": material.name, "origem": origem,
                "aplicado_em": obj.name, "slots": len(obj.data.materials)}
    raise ValueError(f"não sei aplicar material em {obj.name!r} (não é móvel, parede, porta, janela nem malha)")


def _listar_armarios(_args):
    from ..armario_v2 import build
    import bpy
    armarios = []
    for obj in bpy.data.objects:
        if not build.e_raiz(obj):
            continue
        spec = getattr(obj, "btm_armario", None)
        pecas = [f for f in obj.children if getattr(f, "btm_armario_parte", None) is not None]
        armarios.append({
            "nome": obj.name,
            "largura_mm": float(spec.largura) if spec is not None else None,
            "altura_mm": float(spec.altura) if spec is not None else None,
            "profundidade_mm": float(spec.profundidade) if spec is not None else None,
            "gerado": bool(spec.gerado) if spec is not None else False,
            "pecas": len(pecas),
            "posicao": [round(float(v), 4) for v in obj.location],
        })
    return {"armarios": armarios}


def _listar_modelos_armario(args):
    from ..armario_v2 import galeria_v2
    linha = args.get("linha", "COZ")
    modelos = []
    for modelo in galeria_v2.modelos(linha):
        modelos.append({
            "id": modelo.id,
            "tipo": getattr(modelo, "cabinet_type", None),
            "ambientes": list(getattr(modelo, "environments", ()) or ()),
        })
    return {"linha": linha, "modelos": modelos}


def _inserir_armario(args):
    import bpy
    from ..armario_v2 import galeria_v2
    modelo_id = args["modelo"]
    linha = args.get("linha", "COZ")
    raiz, gerou, avisos = galeria_v2.inserir(
        bpy.context, modelo_id, linha,
        largura=args.get("largura_mm"), altura=args.get("altura_mm"),
        profundidade=args.get("profundidade_mm"), z=args.get("z_mm"))
    if raiz is None:
        raise ValueError(f"não há modelo de armário com o id {modelo_id!r} na linha {linha!r}")
    spec = getattr(raiz, "btm_armario", None)
    saida = {"armario": raiz.name, "gerou": bool(gerou),
             "largura_mm": float(spec.largura) if spec is not None else None,
             "altura_mm": float(spec.altura) if spec is not None else None,
             "profundidade_mm": float(spec.profundidade) if spec is not None else None}
    if avisos:
        saida["avisos"] = list(avisos)
    return saida


# Catálogo ---------------------------------------------------------------------------------

def _ferramenta(nome, descricao, esquema, funcao):
    return {"nome": nome, "descricao": descricao, "esquema": esquema, "funcao": funcao}


FERRAMENTAS = (
    _ferramenta(
        "criar_parede",
        "Cria uma parede do addon (Geometry Nodes, com comprimento, altura e espessura). "
        "Use sempre esta ferramenta para paredes — nunca crie a parede com bpy solto.",
        _esquema({
            "nome": _texto("Nome da parede (opcional)"),
            "comprimento_mm": _numero("Comprimento da parede em mm", 100, 30000),
            "altura_mm": _numero("Altura da parede em mm", 100, 6000),
            "espessura_mm": _numero("Espessura da parede em mm (padrão 150)", 50, 1000),
            "posicao": {"type": "array", "items": {"type": "number"},
                        "description": "Posição [x, y, z] em metros (padrão [0, 0, 0])"},
            "rotacao_z_graus": _numero("Rotação no plano em graus (padrão 0)", -360, 360),
        }, ("comprimento_mm", "altura_mm")),
        _criar_parede),
    _ferramenta(
        "editar_parede",
        "Edita comprimento, altura, espessura, posição ou rotação de uma parede existente, pelo nome. "
        "Só os argumentos informados mudam; o resto fica como está.",
        _esquema({
            "parede": _texto("Nome da parede"),
            "comprimento_mm": _numero("Comprimento novo em mm", 100, 30000),
            "altura_mm": _numero("Altura nova em mm", 100, 6000),
            "espessura_mm": _numero("Espessura nova em mm", 50, 1000),
            "posicao": {"type": "array", "items": {"type": "number"},
                        "description": "Posição nova [x, y, z] em metros"},
            "rotacao_z_graus": _numero("Rotação nova no plano em graus", -360, 360),
        }, ("parede",)),
        _editar_parede),
    _ferramenta(
        "listar_paredes",
        "Lista todas as paredes da cena, com comprimento, altura, espessura, posição e rotação.",
        _esquema({}),
        _listar_paredes),
    _ferramenta(
        "inserir_porta",
        "Insere uma porta real numa parede: abre o vão (o furo é cortado na parede) e monta a folha "
        "com o símbolo de giro. O x_mm é a distância do início da parede até a borda esquerda da porta.",
        _esquema({
            "parede": _texto("Nome da parede"),
            "x_mm": _numero("Distância do início da parede até a borda esquerda da porta, em mm", 0, 30000),
            "largura_mm": _numero("Largura da porta em mm (padrão 900)", 500, 2000),
            "altura_mm": _numero("Altura da porta em mm (padrão 2100)", 1800, 2600),
            "chao_mm": _numero("Altura do piso da porta em mm (padrão 0)", 0, 500),
            "acabamento": _texto("Acabamento da porta (padrão branca)", _ACABAMENTOS_ABERTURA),
        }, ("parede", "x_mm")),
        _inserir_porta),
    _ferramenta(
        "inserir_janela",
        "Insere uma janela real numa parede: abre o vão e monta as folhas de correr. O x_mm é a distância "
        "do início da parede até a borda esquerda da janela; o peitoril é a altura do piso até a janela.",
        _esquema({
            "parede": _texto("Nome da parede"),
            "x_mm": _numero("Distância do início da parede até a borda esquerda da janela, em mm", 0, 30000),
            "largura_mm": _numero("Largura da janela em mm (padrão 1200)", 300, 3000),
            "altura_mm": _numero("Altura da janela em mm (padrão 1200)", 300, 2000),
            "peitoril_mm": _numero("Altura do piso até a janela em mm (padrão 900)", 0, 2000),
            "acabamento": _texto("Acabamento da janela (padrão branca)", _ACABAMENTOS_ABERTURA),
        }, ("parede", "x_mm")),
        _inserir_janela),
    _ferramenta(
        "arrastar_porta",
        "Move uma porta ao longo da parede (o vão e o corte vão junto) ou para outra parede, quando "
        "informada. O x_mm é a distância do início da parede até a borda esquerda da porta; na troca de "
        "parede a transferência confere se a porta cabe e recusa quando não cabe.",
        _esquema({
            "porta": _texto("Nome da porta"),
            "x_mm": _numero("Distância do início da parede até a borda esquerda da porta, em mm", 0, 30000),
            "parede": _texto("Nome da parede de destino (opcional; sem ela, a porta desliza na mesma parede)"),
        }, ("porta", "x_mm")),
        _arrastar_porta),
    _ferramenta(
        "inverter_sentido_porta",
        "Troca a dobradiça da porta de lado (esquerda ↔ direita), mantendo o sentido de abertura. "
        "É o mesmo que o Ctrl+Shift+I na interface.",
        _esquema({
            "porta": _texto("Nome da porta"),
        }, ("porta",)),
        _inverter_sentido_porta),
    _ferramenta(
        "listar_aberturas",
        "Lista as portas e janelas da cena (ou só as de uma parede), com parede, posição, largura, altura e chão.",
        _esquema({
            "parede": _texto("Nome da parede para filtrar (opcional)"),
        }),
        _listar_aberturas),
    _ferramenta(
        "listar_materiais",
        "Lista os materiais da cena e os acabamentos de abertura disponíveis (branca, madeira, aluminio, blindex).",
        _esquema({}),
        _listar_materiais),
    _ferramenta(
        "ler_material",
        "Lê o material de um objeto: os slots da malha, as superfícies da parede, o acabamento da porta ou "
        "janela e o acabamento por domínio do móvel.",
        _esquema({
            "objeto": _texto("Nome do objeto"),
        }, ("objeto",)),
        _ler_material),
    _ferramenta(
        "aplicar_material",
        "Aplica um material ou textura num objeto, pelo código real do addon: no móvel, usa o acabamento por "
        "domínio; na parede, nas seis superfícies; na porta ou janela, troca o acabamento (branca, madeira, "
        "aluminio ou blindex) e remonta a folha; na malha solta, no slot do material. O material pode ser o "
        "nome de um material da cena ou uma chave de acabamento de abertura.",
        _esquema({
            "objeto": _texto("Nome do objeto"),
            "material": _texto("Nome do material da cena ou chave de acabamento (branca, madeira, aluminio, blindex)"),
            "dominios": {"type": "array", "items": {"type": "string",
                        "enum": ["INTERNAL", "EXTERNAL", "FRONTS", "EDGE"]},
                        "description": "Domínios do móvel (padrão: todos)"},
            "escala_mm": _numero("Escala da textura em mm (padrão 0)", 0),
        }, ("objeto", "material")),
        _aplicar_material),
    _ferramenta(
        "listar_armarios",
        "Lista os armários v2 da cena, com medidas em mm, se já foram gerados e quantas peças têm.",
        _esquema({}),
        _listar_armarios),
    _ferramenta(
        "listar_modelos_armario",
        "Lista os modelos de armário do catálogo da galeria para uma linha (padrão COZ), com id e tipo. "
        "Use antes de inserir_armario para descobrir o id do modelo.",
        _esquema({
            "linha": _texto("Linha do catálogo (padrão COZ)"),
        }),
        _listar_modelos_armario),
    _ferramenta(
        "inserir_armario",
        "Insere um modelo do catálogo da galeria como armário v2, no cursor 3D, com as medidas do modelo "
        "ou as informadas. Use listar_modelos_armario para descobrir o id.",
        _esquema({
            "modelo": _texto("Id do modelo do catálogo (ex.: balcao_2p)"),
            "linha": _texto("Linha do catálogo (padrão COZ)"),
            "largura_mm": _numero("Largura em mm (padrão: a do modelo)", 100, 6000),
            "altura_mm": _numero("Altura em mm (padrão: a do modelo)", 100, 3000),
            "profundidade_mm": _numero("Profundidade em mm (padrão: a do modelo)", 100, 1200),
            "z_mm": _numero("Altura da base em mm (padrão: a do modelo)", 0, 2000),
        }, ("modelo",)),
        _inserir_armario),
)


def listar():
    """O catálogo público (sem os handlers) + as instruções de uso obrigatório."""
    return {
        "tools": [{"name": f["nome"], "description": f["descricao"],
                   "inputSchema": f["esquema"]} for f in FERRAMENTAS],
        "instrucoes": INSTRUCOES,
    }


def chamar(nome, argumentos):
    """Executa uma ferramenta pelo nome; levanta ValueError com motivo claro quando recusa."""
    if not isinstance(nome, str):
        raise ValueError(f"o nome da ferramenta tem que ser texto, não {type(nome).__name__}")
    for ferramenta in FERRAMENTAS:
        if ferramenta["nome"] == nome:
            break
    else:
        disponiveis = ", ".join(f["nome"] for f in FERRAMENTAS)
        raise ValueError(f"ferramenta desconhecida: {nome!r} (disponíveis: {disponiveis})")
    erros = _validar(ferramenta["esquema"], argumentos)
    if erros:
        raise ValueError(f"argumentos inválidos para {nome!r}: " + "; ".join(erros))
    return ferramenta["funcao"](argumentos if argumentos is not None else {})
