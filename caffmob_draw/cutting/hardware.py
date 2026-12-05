"""Lista de ferragens do projeto (feature 008, T059; RN-16, D-24).

Núcleo puro (`summarize`, `drawer_items`) e o coletor da cena (`collect`):
- objetos marcados com `btm_hardware` (pés plásticos, pistões, trilhos dos deslizantes) contam 1 cada;
- cada frente de gaveta conta 1 par de corrediça; a do vão marcado com `slide_kind` "BLUM" conta como Blum.

Contrato: `_reversa_forward/008-editor-armario-construtor/interfaces/cut-plan-json.md` (`hardware[]`).
"""

from ..data.i18n import N_, tr

HARDWARE_PROP = 'btm_hardware'
NAMES = {
    'PE_PLASTICO': N_("Pé plástico"),
    'PISTAO': N_("Pistão"),
    'CORREDICA': N_("Corrediça (par)"),
    'CORREDICA_BLUM': N_("Corrediça Blum (par)"),
    'DOBRADICA': N_("Dobradiça"),
    # Catálogo v2 (031): códigos por modelo de dobradiça; a configuração padrão continua como `DOBRADICA`.
    'DOBRADICA_RETA_155': N_("Dobradiça reta 155° (abertura zero)"),
    'DOBRADICA_RETA_165': N_("Dobradiça reta 165° (abertura zero)"),
    'DOBRADICA_RETA_95': N_("Dobradiça reta 95° (canto falso)"),
    'DOBRADICA_CURVA_110': N_("Dobradiça curva 110°"),
    'DOBRADICA_SUPERCURVA_110': N_("Dobradiça supercurva 110° (embutida)"),
    'TRILHO_SUP': N_("Trilho superior deslizante"),
    'TRILHO_INF': N_("Trilho inferior deslizante"),
    # Feature 015 (T040; interfaces/cut-plan-json.md 2.3.0)
    'RODIZIO': N_("Rodízio"),
    'TUBO_CABIDEIRO': N_("Tubo de cabideiro"),
    'CALCEIRO_ARAMADO': N_("Calceiro aramado"),
    'PORTA_CINTOS': N_("Porta cintos/gravatas"),
    'PRATELEIRA_ARAMADA': N_("Prateleira aramada"),
    'CORREDICA_PRATELEIRA': N_("Corrediça de prateleira (par)"),
    # Feature 071 (D-27): corrimão da escada, em metros do percurso
    'CORRIMAO': N_("Corrimão da escada"),
}
# Variante de divisão (feature 015) que leva ferragem: a aramada é só ferragem; a corrediça tem chapa e par de
# corrediças. A divisão aramada fica oculta na cena, por isso conta pela divisão, e não pela visibilidade.
DIVISION_HARDWARE = {'ARAMADA': 'PRATELEIRA_ARAMADA', 'CORREDICA': 'CORREDICA_PRATELEIRA'}


def _order(row):
    return (row['module_uid'] is None, row['module_uid'] or "", row['code'])


def summarize(items):
    """[(código, módulo)] → linhas {code, name, quantity, module_uid}, somadas e ordenadas (módulo, código)."""
    counts = {}
    for code, module_uid in items:
        counts[(code, module_uid)] = counts.get((code, module_uid), 0) + 1
    rows = [{"code": code, "name": tr(NAMES.get(code, code)), "quantity": n, "module_uid": module_uid}
            for (code, module_uid), n in counts.items()]
    return sorted(rows, key=_order)


def drawer_items(count, module_uid, blum=False):
    """Um par de corrediça por gaveta."""
    return [('CORREDICA_BLUM' if blum else 'CORREDICA', module_uid)] * int(count)


# Coletor da cena -------------------------------------------------------------------------------------------------
def _is_drawer_front(obj):
    if obj.get('btm_drawer') is not None:          # 072 (D-08): a gaveta do construtor conta pela corrediça dela
        return False
    return bool(obj.get('IS_DRAWER_FRONT') or obj.get('IS_PULLOUT_FRONT')
                or obj.get('hb_part_role') in ('DRAWER_FRONT', 'PULLOUT_FRONT'))


def _blum(obj, root):
    node = obj.parent
    while node is not None and node is not root.parent:
        custom = getattr(node, 'btm_custom', None)
        if custom is not None and getattr(custom, 'slide_kind', "") == 'BLUM':
            return True
        node = node.parent
    return False


def slide_rows(items):
    """[(corrediça, comprimento em mm, uid do módulo)] → uma linha por corrediça e comprimento, em pares (072 D-08)."""
    counts, names = {}, {}
    for corredica, mm, module_uid in items:
        code = corredica.codigo_de_ferragem(mm)
        counts[(code, module_uid)] = counts.get((code, module_uid), 0) + 1
        names[code] = corredica.nome_de_ferragem(mm)
    rows = [{"code": code, "name": names[code], "quantity": n, "module_uid": uid} for (code, uid), n in counts.items()]
    return sorted(rows, key=_order)


def _drawer_slides(scene):
    from ..drawers import scene as drawer_scene
    from ..drawers.build import pasta_do_usuario
    from ..selection import classify
    pasta = pasta_do_usuario()
    items = []
    for front in drawer_scene.drawers(scene):
        corredica = drawer_scene.corredica(front, pasta)
        if corredica is None or not drawer_scene.visible(front):
            continue
        root, _library = classify.module_root(front)
        uid = str(root.get('btm_uid', '')) if root is not None and root.get('btm_uid') else None
        items.append((corredica, drawer_scene.comprimento(front), uid))
    return items


def handrail_rows(handrails):
    """[(uid da escada, percurso em mm)] → uma linha por corrimão, com o comprimento no nome (071 D-27; sem preço).

    O `hardware[]` do JSON exige quantidade inteira: o corrimão conta 1 e os metros vão no nome (072, correção da
    1.19.0, que gravava a quantidade decimal e fazia a exportação recusar o arquivo).
    """
    rows = [{"code": 'CORRIMAO', "name": tr("{} de {:.2f} m").format(tr(NAMES['CORRIMAO']), mm / 1000.0),
             "quantity": 1, "module_uid": uid, "length_m": round(mm / 1000.0, 2)}
            for uid, mm in handrails if mm > 0]
    return sorted(rows, key=_order)


def _stair_handrails(scene):
    from ..stairs import scene as stairs_scene
    return [(stairs_scene.uid(root), stairs_scene.handrail_mm(root)) for root in stairs_scene.roots(scene)
            if stairs_scene.visible(root)]


def _armario_v2_hinges(scene):
    """[(código da dobradiça, uid do armário)] das dobradiças geradas pelo armário v2 (026, catálogo v2 031).

    A dobradiça é peça de ferragem do armário (`papel` vazio e `ferragem = 'DOBRADICA'`), e o armário v2 é um vazio,
    fora de `iter_modules`: por isso a coleta é própria, pela raiz do armário, como no adaptador de corte. A
    configuração padrão (reta 110° soft-close Ø35 click) mantém o código genérico `DOBRADICA`; só a configuração
    diferente ganha código próprio (`DOBRADICA_RETA_155`, ...), para não quebrar a paridade 026. Na articulada
    procedural (031, opção 2) cada dobradiça é 5 peças — conta só o copo, 1 por dobradiça.
    """
    from .part_sources import UID_PROP, _armario_root, _visible
    from ..armario_v2 import dobradica as dobradica_mod
    items = []
    for obj in scene.objects:
        parte = getattr(obj, 'btm_armario_parte', None)
        if (parte is None or str(parte.ferragem or '') not in ('DOBRADICA', dobradica_mod.DOBRADICA_COPO)
                or not _visible(obj)):
            continue
        raiz = _armario_root(obj)
        if raiz is not None and not _visible(raiz):
            continue
        codigo = 'DOBRADICA'
        if raiz is not None:
            armario = getattr(raiz, 'btm_armario', None)
            if armario is not None:
                codigo = dobradica_mod.codigo_bom(getattr(armario, 'dobradica_tipo', 'RETA'),
                                                  getattr(armario, 'dobradica_angulo', 110),
                                                  getattr(armario, 'dobradica_tecnologia', 'SOFT_CLOSE'),
                                                  getattr(armario, 'dobradica_caneco', 35),
                                                  getattr(armario, 'dobradica_fixacao', 'CLICK'))
        items.append((codigo, str(raiz.get(UID_PROP) or raiz.name) if raiz is not None else None))
    return items


def _metros_perfil_led(spec, n_prateleiras):
    """Metros de perfil LED do nicho (032): 0 sem LED ativo; as prateleiras são as peças geradas."""
    from ..armario_v2 import nicho as nicho_mod

    if not getattr(spec, 'led_ativo', False):
        return 0.0
    return nicho_mod.metros_perfil(spec, getattr(spec, 'led_posicao', nicho_mod.PRAT_FRENTE), n_prateleiras)


def bom_v2_rows(scene):
    """BOM do armario v2 (spec 7): chapa por espessura, fita, ferragens e acessorios.

    Le as pecas que o Gerar deixou na cena (comprimento, largura, espessura, material e fitas), entao nao
    recalcula nada: o BOM e o reflexo do que esta no arquivo.
    """
    from ..armario_v2 import bom as bom_mod
    from ..armario_v2 import spec as spec_mod
    rows = []
    for obj in scene.objects:
        if not obj.get("btm_armario_v2_root"):     # so a raiz do armario v2, nao cada peca
            continue
        armario = getattr(obj, "btm_armario", None)
        if armario is None:
            continue
        dados = {}
        for campo in spec_mod.Spec.__dataclass_fields__:
            if hasattr(armario, campo):
                # As espessuras são floats em mm nos campos `_mm` (decisão 11); o enum legado não é lido.
                valor = getattr(armario, campo + '_mm', getattr(armario, campo)) \
                    if campo in spec_mod.THICKNESS_FIELDS else getattr(armario, campo)
                dados[campo] = float(valor) if campo in spec_mod.THICKNESS_FIELDS else valor
        spec = spec_mod.Spec(**dados)
        partes = []
        gavetas = 0
        portas = 0
        prateleiras = 0
        area_gavetas = 0.0
        for filho in obj.children_recursive:
            parte = getattr(filho, "btm_armario_parte", None)
            if parte is None or not parte.papel:
                continue
            if parte.papel == "FRENTE_GAVETA":
                gavetas += 1
            elif parte.papel in ("PORTA", "FOLHA"):
                portas += 1
            elif parte.papel == "PRATELEIRA":
                prateleiras += 1
            if parte.papel == "GAV_FUNDO":
                area_gavetas += (parte.comprimento_mm * parte.largura_mm) / 1000000.0
            partes.append({"espessura_mm": parte.espessura_mm, "comprimento_mm": parte.comprimento_mm,
                           "largura_mm": parte.largura_mm, "material": parte.material,
                           "fita_l1": parte.fita_l1, "fita_l2": parte.fita_l2,
                           "fita_w1": parte.fita_w1, "fita_w2": parte.fita_w2})
        for linha in bom_mod.chapas(partes):
            chapas = bom_mod.chapas_estimadas(linha["m2"])
            rows.append({"code": "CHAPA_%g" % linha["espessura"],
                         "name": "Chapa %g mm %s (%d chapa(s))" % (linha["espessura"], linha["material"], chapas),
                         "quantity": linha["m2"], "module_uid": obj.name, "unit": "m2"})
        for linha in bom_mod.fitas(partes):
            rows.append({"code": "FITA_%g" % linha["espessura"],
                         "name": "Fita %g mm x %g mm" % (linha["largura"], linha["espessura"]),
                         "quantity": linha["metros"], "module_uid": obj.name, "unit": "m"})
        oculta = str(getattr(spec, "corredica", "")).upper() == "OCULTA"
        for linha in bom_mod.ferragens(gavetas, portas, prateleiras, oculta):
            if linha["code"] == "CORREDICA":
                continue  # 031: substituida pela linha por modelo de _armario_v2_slide_rows
            linha["module_uid"] = obj.name
            rows.append(linha)
        for linha in bom_mod.acessorios(spec, gavetas, area_gavetas, _metros_perfil_led(spec, prateleiras)):
            linha["module_uid"] = obj.name
            rows.append(linha)
    return rows


def base_rows(scene):
    """Linhas de BOM da base dos armarios v2 (spec 1.1): pes niveladores e rodizios."""
    from ..armario_v2 import base as base_mod
    from ..armario_v2 import spec as spec_mod
    rows = []
    for obj in scene.objects:
        if not obj.get("btm_armario_v2_root"):     # so a raiz do armario v2, nao cada peca
            continue
        armario = getattr(obj, "btm_armario", None)
        if armario is None:
            continue
        dados = {}
        for campo in spec_mod.Spec.__dataclass_fields__:
            if hasattr(armario, campo):
                # As espessuras são floats em mm nos campos `_mm` (decisão 11); o enum legado não é lido.
                valor = getattr(armario, campo + '_mm', getattr(armario, campo)) \
                    if campo in spec_mod.THICKNESS_FIELDS else getattr(armario, campo)
                dados[campo] = float(valor) if campo in spec_mod.THICKNESS_FIELDS else valor
        for item in base_mod.itens(spec_mod.Spec(**dados)):
            rows.append({"code": item["code"], "name": item["name"], "quantity": item["quantity"],
                         "module_uid": obj.name, "unit": item.get("unit", "un")})
    return rows


def _armario_v2_slide_rows(scene):
    """Linhas de BOM das corrediças dos armários v2: um par por gaveta, com o código do modelo (031).

    Conta pela coleção de gavetas do armário (não pelas peças 3D, que podem estar desligadas), como `drawer_items`
    conta um par por frente de gaveta. O comprimento é o manual ou o nominal automático (RN02, −15 mm).
    """
    from ..armario_v2 import corredica as corredica_mod
    rows = []
    for obj in scene.objects:
        armario = getattr(obj, "btm_armario", None)
        if armario is None or not len(armario.gavetas):
            continue
        disponivel = float(armario.profundidade) - float(armario.espessura_porta_mm)
        comprimento = float(getattr(armario, 'corredica_comprimento', 0.0) or 0.0) \
            or corredica_mod.comprimento_nominal(armario.corredica, disponivel)
        codigo = corredica_mod.codigo_bom(armario.corredica, comprimento)
        rows.append({"code": codigo, "name": corredica_mod.nome_bom(armario.corredica, comprimento),
                     "quantity": len(armario.gavetas), "module_uid": obj.name})
    return sorted(rows, key=_order)


def puxador_rows(scene):
    """Linhas de BOM dos puxadores dos armarios v2 (spec 5): perfil em metros, dispositivos, haste e alca."""
    from ..armario_v2 import puxadores as puxadores_mod
    from ..armario_v2 import spec as spec_mod
    rows = []
    for obj in scene.objects:
        if not obj.get("btm_armario_v2_root"):     # so a raiz do armario v2, nao cada peca
            continue
        armario = getattr(obj, "btm_armario", None)
        if armario is None:
            continue
        dados = {}
        for campo in spec_mod.Spec.__dataclass_fields__:
            if hasattr(armario, campo):
                dados[campo] = getattr(armario, campo)
        larguras = [o.dimensions.x * 1000.0 for o in obj.children_recursive
                    if getattr(o, "btm_armario_parte", None) is not None
                    and o.btm_armario_parte.papel in ("FRENTE_GAVETA", "PORTA", "FOLHA")]
        for item in puxadores_mod.itens(spec_mod.Spec(**dados), larguras):
            rows.append({"code": item["code"], "name": item["name"], "quantity": item["quantity"],
                         "module_uid": obj.name, "unit": item.get("unit", "un")})
    return rows


def collect(scene, ensure_uid=True):
    """Linhas de `hardware[]` de todos os módulos e armários visíveis da cena (`ensure_uid=False` na interface)."""
    from .part_sources import _visible, iter_modules
    items = []
    for module in iter_modules(scene, ensure_uid):
        for obj in module.obj.children_recursive:
            division = getattr(obj, 'btm_division', None)
            if division is not None and division.is_division and division.variant in DIVISION_HARDWARE:
                items.append((DIVISION_HARDWARE[division.variant], module.uid))
            if not _visible(obj):
                continue
            code = obj.get(HARDWARE_PROP)
            if code:
                items.append((str(code), module.uid))
            elif _is_drawer_front(obj):
                items += drawer_items(1, module.uid, _blum(obj, module.obj))
    items += _armario_v2_hinges(scene)
    return (summarize(items) + slide_rows(_drawer_slides(scene)) + handrail_rows(_stair_handrails(scene))
            + puxador_rows(scene) + _armario_v2_slide_rows(scene) + base_rows(scene) + bom_v2_rows(scene))
