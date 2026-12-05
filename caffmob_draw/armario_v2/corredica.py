"""Corrediça telescópica ST48 do armário v2 (feature 017, T036; RN-08, D-19, RF-10).

Python puro, em milímetros. Calcula as duas corrediças de cada gaveta — uma em cada lateral — e as três partes de cada
conjunto: o **trilho externo**, preso na lateral do vão (fora da caixa da gaveta), o **trilho interno**, preso na
caixa da gaveta (dentro dela), e a **gaiola** de esferas a meio curso. As medidas saem do modelo do anexo
(`assets/slides/slide-st48-0200-0.obj`, 200 mm de curso, 35 mm de altura): o conjunto de reserva do `build` usa
exatamente estas caixas quando o arquivo não está disponível, então as três partes aparecem com as mesmas marcas e
medidas nas duas situações.

Nenhuma parte entra no plano de chapa: `papel` fica **vazio** e o papel de ferragem vai no campo `ferragem`
(`TRILHO_EXT`, `TRILHO_INT`, `GAIOLA`). `resumo.lista_de_pecas`, `conferencia.conferir` e
`cutting.part_sources.armario_v2_records` já descartam papel vazio, então a corrediça não aparece no corte (RF-19) e
a animação passa a reconhecer a gaiola por `ferragem` em vez do papel (RN-10, D-19).

Referencial igual ao de `build`: X centrado na largura, Y de `−profundidade` (frente) a 0 (trás), Z de 0 (piso) a
`altura`. A caixa recebida é a da gaveta, já descontada a frente e o recuo do trilho da deslizante (RN-06).

Catálogo v2 (elicitação `_reversa_forward/031-catalogo-ferragens/elicitacao-ferragens-v2.md` §4): modelos reais de
mercado com folga, comprimentos nominais, carga, fundo_subida e laterais_mdf. Os códigos `TELESCOPICA`, `OCULTA` e
`SLIM` são aliases retrocompatíveis de arquivos existentes.
"""

import re

from . import portas as portas_mod

TRILHO_EXT, TRILHO_INT, GAIOLA = 'TRILHO_EXT', 'TRILHO_INT', 'GAIOLA'
FERRAGENS = (TRILHO_EXT, TRILHO_INT, GAIOLA)
ESQUERDA, DIREITA = 'ESQUERDA', 'DIREITA'
LADOS = (ESQUERDA, DIREITA)

# Corrediça oculta Hettich Quadro V6 (031, malha medida, CC BY-ND 4.0 — no pacote desde 2026-12-05, assets/ferragens/):
# a malha é o par dividido por lado (`quadro_v6_oculta_<nominal>_<lado>.obj`, 3 sólidos por lado).
CORREDICA_QUADRO = 'CORREDICA_QUADRO'
# Largura de um lado do conjunto e altura do conjunto, em mm (medidos na malha dividida).
QUADRO_LARGURA_LADO_MM = 35.5
QUADRO_ALTURA_MM = 44.5
# Âncora local da malha, em mm, no referencial da malha (origem no centro da face frontal do par):
# face externa do lado, face frontal (Y 0) e topo do conjunto (Z +22,25) — medidos na divisão.
QUADRO_ANCORA_LOCAL = {'ESQUERDA': (-120.5, 0.0, 22.25), 'DIREITA': (120.5, 0.0, 22.25)}
# Nominais com malha medida no pacote (os demais nominais usam o fallback procedural).
QUADRO_NOMINAIS_COM_MALHA = (250.0, 450.0)

# Medidas do conjunto ST48 do anexo, em milímetros: curso, altura e espessura de cada parte.
MEDIDAS = {
    TRILHO_EXT: {'comprimento': 200.0, 'altura': 35.0, 'espessura': 8.5},
    TRILHO_INT: {'comprimento': 173.5, 'altura': 20.0, 'espessura': 6.0},
    GAIOLA: {'comprimento': 60.0, 'altura': 3.92, 'espessura': 5.8},
}

ROTULOS = {TRILHO_EXT: "trilho externo", TRILHO_INT: "trilho interno", GAIOLA: "gaiola"}

# Modelos de corrediça (spec §4.1): cada um muda a **folga lateral** da caixa da gaveta, o **comprimento nominal**
# disponível e a altura do fundo. Antes o v2 só conhecia a telescópica e descontava 3 mm por lado, qualquer que fosse
# a ferragem. `laterais_mdf = False` é o sistema de lateral metálica slim, que tira as laterais de MDF do corte.
TELESCOPICA, OCULTA, SLIM = 'TELESCOPICA', 'OCULTA', 'SLIM'
TELESCOPICA_H45, TELESCOPICA_PESADA = 'TELESCOPICA_H45', 'TELESCOPICA_PESADA'
OCULTA_TANDEM, OCULTA_QUADRO, OCULTA_TOQUE = 'OCULTA_TANDEM', 'OCULTA_QUADRO', 'OCULTA_TOQUE'
LEGRABOX, MERIVOBOX, ROLDANA = 'LEGRABOX', 'MERIVOBOX', 'ROLDANA'

# RN02 (elicitação v2, §6): folga traseira de segurança entre a corrediça e o fundo do módulo, em milímetros.
FOLGA_TRASEIRA_MM = 15.0
# RF03: abertura por toque exige barra de sincronização quando a gaveta passa desta largura, em milímetros.
LARGURA_SINCRONIZACAO_MM = 600.0

NOMINAIS_PADRAO = (300.0, 350.0, 400.0, 450.0, 500.0, 550.0)

MODELOS = {
    TELESCOPICA: {'nome': "Telescópica 45 mm", 'folga': 25.4, 'comprimentos': NOMINAIS_PADRAO,
                  'fundo_subida': 10.0, 'laterais_mdf': True, 'carga_kg': 45.0,
                  'referencia': "Telescópica genérica H45 (legado)"},
    TELESCOPICA_H45: {'nome': "Telescópica FGVTN H45", 'folga': 25.4,
                      'comprimentos': (250.0, 300.0, 350.0, 400.0, 450.0, 500.0, 550.0),
                      'fundo_subida': 10.0, 'laterais_mdf': True, 'carga_kg': 40.0,
                      'referencia': "FGVTN H45: 40 kg/par, 250-550 mm (PDF técnico FGVTN)"},
    TELESCOPICA_PESADA: {'nome': "Telescópica pesada H50-H53", 'folga': 26.0, 'folga_max': 38.0,
                         'comprimentos': (300.0, 350.0, 400.0, 450.0, 500.0, 550.0, 600.0),
                         'fundo_subida': 10.0, 'laterais_mdf': True, 'carga_kg': 90.0,
                         'referencia': "FGVTN TT90: 90 kg; folga 26 mm, 38 mm no máximo por fabricante"},
    OCULTA: {'nome': "Oculta (sob a gaveta)", 'folga': 12.0,
             'comprimentos': (270.0, 300.0, 350.0, 400.0, 450.0, 500.0, 550.0),
             'fundo_subida': 15.0, 'laterais_mdf': True, 'carga_kg': 50.0,
             'referencia': "Oculta genérica (legado)"},
    OCULTA_TANDEM: {'nome': "Oculta Blum TANDEM / MOVENTO", 'folga': 12.0,
                    'comprimentos': (270.0, 300.0, 350.0, 400.0, 450.0, 500.0, 550.0),
                    'fundo_subida': 15.0, 'laterais_mdf': True, 'carga_kg': 60.0,
                    'referencia': "Blum TANDEM / MOVENTO 60 kg (MOVENTO também em 40 kg)"},
    OCULTA_QUADRO: {'nome': "Oculta Hettich Quadro V6", 'folga': 10.0,
                    'comprimentos': (250.0, 300.0, 350.0, 400.0, 450.0, 500.0, 550.0),
                    'fundo_subida': 12.0, 'laterais_mdf': True, 'carga_kg': 30.0,
                    'referencia': "Hettich Quadro V6: 30 kg (a confirmar no catálogo Hettich); "
                                  "250 mm existe (art. 9135981) e 250/450 têm malha medida no pacote"},
    OCULTA_TOQUE: {'nome': "Oculta push-to-open", 'folga': 12.0,
                   'comprimentos': (300.0, 350.0, 400.0, 450.0, 500.0, 550.0),
                   'fundo_subida': 15.0, 'laterais_mdf': True, 'carga_kg': 50.0, 'toque': True,
                   'referencia': "Oculta com abertura por toque; sincronização acima de 600 mm (RF03)"},
    SLIM: {'nome': "Lateral metálica slim", 'folga': 2.0,
           'comprimentos': (270.0, 300.0, 350.0, 400.0, 450.0, 500.0),
           'fundo_subida': 12.0, 'laterais_mdf': False, 'carga_kg': 70.0,
           'referencia': "Sistema box genérico (legado)"},
    LEGRABOX: {'nome': "Blum Legrabox", 'folga': 42.0,
               'comprimentos': (270.0, 300.0, 350.0, 400.0, 450.0, 500.0, 550.0),
               'fundo_subida': 12.0, 'laterais_mdf': False, 'carga_kg': 40.0,
               'referencia': "Blum Legrabox: 42 mm é exemplo de um perfil, não regra universal (v2 §2)"},
    MERIVOBOX: {'nome': "Blum Merivobox", 'folga': 42.0,
                'comprimentos': (270.0, 300.0, 350.0, 400.0, 450.0, 500.0, 550.0),
                'fundo_subida': 12.0, 'laterais_mdf': False, 'carga_kg': 40.0,
                'referencia': "Blum Merivobox: desconto por perfil, como o Legrabox (v2 §2)"},
    ROLDANA: {'nome': "Roldana epóxi (econômica)", 'folga': 25.0,
              'comprimentos': (250.0, 300.0, 350.0, 400.0, 450.0, 500.0, 550.0),
              'fundo_subida': 10.0, 'laterais_mdf': True, 'carga_kg': 25.0,
              'referencia': "Corrediça convencional pintada, extração parcial sem amortecimento"},
}

ITEM_CORREDICA = [(codigo, dados['nome'], "") for codigo, dados in MODELOS.items()]


def modelo(codigo):
    """Dados do modelo de corrediça; código desconhecido cai na telescópica (o mesmo padrão do armário)."""
    return MODELOS.get(str(codigo or TELESCOPICA).upper(), MODELOS[TELESCOPICA])


def folga_lateral(codigo):
    """Folga total na largura da caixa da gaveta, em milímetros (spec §4.1)."""
    return float(modelo(codigo)['folga'])


def largura_caixa(vao_interno, codigo):
    """Largura líquida da caixa da gaveta: vão interno menos a folga total do modelo, em milímetros."""
    return float(vao_interno) - folga_lateral(codigo)


def comprimento_nominal(codigo, disponivel):
    """Maior comprimento nominal do modelo que cabe na profundidade disponível (spec §4.1 e §7, RN02).

    RN02 (v2): `C ≤ P_interna − 15 mm` — a folga traseira de segurança entra aqui. Sem nenhum nominal que caiba,
    volta o menor do modelo (a validação de `validar_corredica` sinaliza o problema em vez de silenciar).
    """
    opcoes = modelo(codigo)['comprimentos']
    limite = float(disponivel) - FOLGA_TRASEIRA_MM
    cabem = [valor for valor in opcoes if float(valor) <= limite + 1e-6]
    return float(cabem[-1]) if cabem else float(opcoes[0])


def codigo_bom(codigo, comprimento_mm):
    """Código da lista de ferragens de um par de corrediças, ex. `CORREDICA_TELESCOPICA_H45_450`."""
    codigo = str(codigo or TELESCOPICA).upper()
    if codigo not in MODELOS:
        codigo = TELESCOPICA
    return f"CORREDICA_{codigo}_{int(float(comprimento_mm))}"


def nome_bom(codigo, comprimento_mm):
    """Nome da lista de ferragens de um par de corrediças, ex. `Telescópica FGVTN H45 450 mm (par)`."""
    return f"{modelo(codigo)['nome']} {int(float(comprimento_mm))} mm (par)"


def validar_corredica(codigo, profundidade_interna_mm, comprimento_mm=None, largura_vao_mm=None):
    """[str] dos problemas da corrediça escolhida (RF03); lista vazia = combinação válida.

    `comprimento_mm=None` valida o comprimento automático; com valor, valida o manual. A barra de sincronização
    só é exigida quando o modelo é de toque e a gaveta passa de 600 mm de largura.
    """
    dados = modelo(codigo)
    profundidade = float(profundidade_interna_mm)
    comprimento = float(comprimento_mm) if comprimento_mm else comprimento_nominal(codigo, profundidade)
    problemas = []
    if comprimento > profundidade - FOLGA_TRASEIRA_MM + 1e-6:
        problemas.append(
            f"Corrediça de {comprimento:g} mm não cabe: profundidade interna de {profundidade:g} mm exige no "
            f"máximo {profundidade - FOLGA_TRASEIRA_MM:g} mm (RN02, folga traseira de {FOLGA_TRASEIRA_MM:g} mm)")
    if dados.get('toque') and largura_vao_mm is not None and float(largura_vao_mm) > LARGURA_SINCRONIZACAO_MM:
        problemas.append(
            f"Gaveta com {float(largura_vao_mm):g} mm e abertura por toque exige barra de sincronização "
            f"(largura acima de {LARGURA_SINCRONIZACAO_MM:g} mm)")
    return problemas

# O OBJ traz quatro objetos (`slide-st48-0200-0_1` a `_4`): trilho externo, trilho interno e as duas gaiolas.
PAPEIS_DO_OBJ = {'1': TRILHO_EXT, '2': TRILHO_INT, '3': GAIOLA, '4': GAIOLA}

_OBJ = re.compile(r'_([1-4])(?:[._]\d+)?$')


def recuo(spec):
    """Quanto a gaveta e o conjunto recuam com a base da deslizante por dentro (RN-06), em milímetros."""
    if spec is None:
        return 0.0
    return portas_mod.recuo_por_papel(spec.deslizante_ativa, spec.deslizante_base, spec.trilho_profundidade)['GAVETA']


def papel_do_objeto(nome):
    """Papel de ferragem de um objeto importado do OBJ, pelo sufixo `_1` a `_4`, ou `None`.

    O import pode renomear por colisão (`_1.001`), então o sufixo é lido do fim do nome. Nada no arquivo identifica o
    papel: o casamento é este, como o `investigation.md` já registrava.
    """
    achado = _OBJ.search(str(nome or ''))
    return PAPEIS_DO_OBJ.get(achado.group(1)) if achado else None


def _caixa(x0, x1, y0, y1, z0, z1):
    return ((x0, y0, z0), (x1, y1, z1))


def _parte(ferragem, lado, indice, espessura, caixa, curso, conjunto):
    """Uma parte de ferragem: `papel` vazio e o papel em `ferragem`, fora do plano de chapa."""
    return {'papel': '', 'ferragem': ferragem,
            'nome': f"Corrediça {lado.lower()} {ROTULOS[ferragem]} da gaveta {indice}",
            'box': caixa, 'espessura': espessura, 'material': 'FERRAGEM', 'movel': ferragem != TRILHO_EXT,
            'curso': 0.0 if ferragem == TRILHO_EXT else curso, 'eixo': 'Y', 'lado': lado, 'conjunto': conjunto}


def pecas(caixa, curso=0.0, indice=1, lados=LADOS):
    """[dict] das corrediças de uma gaveta, em milímetros, na ordem trilho externo, interno e gaiola por lado.

    `caixa` é a caixa da gaveta no referencial do armário; `curso` é o curso da gaveta em milímetros (o mesmo que
    `build` grava na frente), usado pelo trilho interno e pela gaiola, que anda `MEIO_CURSO` dele na animação.
    """
    (x0, y0, z0), (x1, y1, z1) = caixa
    altura = z1 - z0
    profundidade = y1 - y0
    if altura <= 0.0 or profundidade <= 0.0:
        return []
    z_centro = (z0 + z1) / 2.0
    itens = []
    for lado in lados:
        esquerda = lado == ESQUERDA
        conjunto = None
        for ferragem in FERRAGENS:
            medidas = MEDIDAS[ferragem]
            espessura = medidas['espessura']
            comprimento = min(medidas['comprimento'], profundidade)
            if comprimento <= 0.0:
                continue
            # A gaiola fica a meio curso; os trilhos ficam ancorados no fundo da gaveta.
            y_ini = (y0 + (profundidade - comprimento) / 2.0) if ferragem == GAIOLA else (y1 - comprimento)
            altura_parte = min(medidas['altura'], altura)
            z_ini = z_centro - altura_parte / 2.0
            # Trilho externo e gaiola por fora da caixa; trilho interno por dentro dela.
            if ferragem == TRILHO_INT:
                x_a, x_b = (x0, x0 + espessura) if esquerda else (x1 - espessura, x1)
            else:
                x_a, x_b = (x0 - espessura, x0) if esquerda else (x1, x1 + espessura)
            parte = _caixa(x_a, x_b, y_ini, y_ini + comprimento, z_ini, z_ini + altura_parte)
            if ferragem == TRILHO_EXT:
                conjunto = parte
            itens.append(_parte(ferragem, lado, indice, espessura, parte, curso, conjunto))
        # O conjunto alinha o modelo importado pelo trilho externo, que é a caixa do conjunto inteiro.
        for item in itens:
            if item['lado'] == lado and item['conjunto'] is None:
                item['conjunto'] = conjunto
    return itens


def pecas_quadro(caixa, comprimento_nominal, curso=0.0, indice=1, fundo_subida=12.0, lados=LADOS):
    """[dict] da corrediça oculta Quadro V6 de uma gaveta, um item por lado, em milímetros.

    `caixa` é a caixa da gaveta no referencial do armário; `comprimento_nominal` é o nominal do modelo
    (só 250 e 450 têm malha medida no pacote — os demais usam o fallback procedural, com a mesma caixa).
    O topo do conjunto encosta no fundo da gaveta (`z0 + fundo_subida`, 12 mm para a Quadro).

    O item leva `ferragem='CORREDICA_QUADRO'`, `lado`, `ancora` (face externa do lado + face frontal
    da caixa + topo do conjunto) e `ancora_local` (o mesmo ponto no referencial da malha, medido na
    divisão): o alinhamento usa a âncora, não a bbox. `movel` é False: a malha de cada lado é um
    objeto só com os três sólidos fundidos (trilho fixo + trilho da gaveta + gaiola), então o conjunto
    inteiro fica parado na animação — o trilho da gaveta não desliza junto com ela (limitação conhecida).
    """
    (x0, y0, z0), (x1, y1, z1) = caixa
    if x1 - x0 <= 0.0 or y1 - y0 <= 0.0 or z1 - z0 <= 0.0:
        return []
    itens = []
    for lado in lados:
        esquerda = lado == ESQUERDA
        if esquerda:
            x_a, x_b = x0, x0 + QUADRO_LARGURA_LADO_MM
            ancora = (x_a, y0, z0 + fundo_subida)
        else:
            x_a, x_b = x1 - QUADRO_LARGURA_LADO_MM, x1
            ancora = (x_b, y0, z0 + fundo_subida)
        caixa_lado = _caixa(x_a, x_b, y0, y0 + float(comprimento_nominal),
                            z0 + fundo_subida - QUADRO_ALTURA_MM, z0 + fundo_subida)
        itens.append({'papel': '', 'ferragem': CORREDICA_QUADRO,
                      'nome': f"Corrediça Quadro {lado.lower()} da gaveta {indice}",
                      'box': caixa_lado, 'espessura': QUADRO_LARGURA_LADO_MM,
                      'material': 'FERRAGEM', 'movel': False, 'curso': 0.0, 'eixo': 'Y',
                      'lado': lado, 'conjunto': caixa_lado, 'ancora': ancora,
                      'ancora_local': QUADRO_ANCORA_LOCAL[lado],
                      'comprimento_nominal': float(comprimento_nominal)})
    return itens
