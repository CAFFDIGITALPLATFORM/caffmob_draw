"""Spec do armário v2 em milímetros (feature 017, T012; RN-04, RN-05, RN-15).

Python puro, sem `bpy`: o painel lê estes campos do `BTM_PG_ArmarioV2` (T003) e os testes rodam fora do Blender. O
spec **não converte unidade**; quem converte é a geração das malhas, em `build.py` (T020), dividindo por 1000 num
único ponto.

Dezessete medidas: as nove espessuras por papel (`THICKNESS_FIELDS`, restritas a 6, 15, 18 e 25 mm) e as oito medidas
com faixa (`RANGES`). O `data-delta.md` §2 é a verdade; o texto de T005/T012 fala em "dezesseis", contagem que não
fecha com a tabela.

Encontro das chapas (RN-04, D-10): em "lateral passante" as laterais vão do piso ao topo e as bases ficam entre elas;
em "base passante" **as duas bases** cobrem a largura e as laterais ficam entre elas. `carcass_lengths` delega para
`cabinet_editor.structure.carcass_lengths` na montagem lateral passante; na base passante a conta é feita aqui porque
a função antiga (feature 012) mantém o topo entre as laterais, enquanto a RN-04 desta feature manda as duas bases
passarem. A divergência está registrada nas notas de execução do `actions.md`.

Fundo (RN-15): encaixado em canal, o recuo afasta o painel da face de trás sem consumir a profundidade útil além da
própria chapa; sobreposto, ele fica na face de trás e o recuo sai da profundidade útil.
"""

from dataclasses import dataclass

from ..cabinet_editor import structure
from ..data.i18n import tr

# Encontros, orientações, fixação do fundo e origem das frestas (mesmas grafias dos enums de `props.py`).
LATERAL_PASSANTE, BASE_PASSANTE = 'LATERAL_PASSANTE', 'BASE_PASSANTE'
EM_PE, DEITADA = 'EM_PE', 'DEITADA'
CANAL, SOBREPOSTO = 'CANAL', 'SOBREPOSTO'

THICKNESSES = (6, 15, 18, 25)

# Altura da travessa de contra-frente e de peça de trás: o valor do motor anexo (`__init__.py:558-568`), não a altura
# do armário. `EM_PE` deixa os 90 mm na vertical e a espessura na profundidade; `DEITADA` troca os dois eixos (D-22).
ALTURA_TRAVESSA = 90.0

# Montagem da frente (spec 3.2): sobreposta cobre a borda das laterais; embutida fica no vao.
SOBREPOSTA, EMBUTIDA = 'SOBREPOSTA', 'EMBUTIDA'

# As nove espessuras do armário (§2). O contrato de chapas grava oito: a `espessura_folha` é ferragem da deslizante.
THICKNESS_FIELDS = (
    'espessura_lateral',
    'espessura_base_inferior',
    'espessura_base_superior',
    'espessura_divisoria',
    'espessura_prateleira',
    'espessura_fundo',
    'espessura_gaveta',
    'espessura_porta',
    'espessura_folha',
)

RANGES = {
    'largura': (100.0, 6000.0),
    'altura': (100.0, 3000.0),
    'profundidade': (100.0, 1200.0),
    'porta_folhas': (1, 4),
    'deslizante_folhas': (2, 4),
    'deslizante_sobreposicao': (10.0, 60.0),
    'trilho_profundidade': (30.0, 120.0),
    'fundo_recuo': (0.0, 40.0),
}

# Nome de cada medida com faixa nas mensagens de `validate`.
RANGE_LABELS = {
    'largura': "Largura",
    'altura': "Altura",
    'profundidade': "Profundidade",
    'porta_folhas': "Folhas da porta",
    'deslizante_folhas': "Folhas da deslizante",
    'deslizante_sobreposicao': "Sobreposição da deslizante",
    'trilho_profundidade': "Profundidade do trilho",
    'fundo_recuo': "Recuo do fundo",
}

# Nome de cada espessura nas mensagens de `validate`.
THICKNESS_LABELS = {
    'espessura_lateral': "Espessura da lateral",
    'espessura_base_inferior': "Espessura da base inferior",
    'espessura_base_superior': "Espessura da base superior",
    'espessura_divisoria': "Espessura da divisória",
    'espessura_prateleira': "Espessura da prateleira",
    'espessura_fundo': "Espessura do fundo",
    'espessura_gaveta': "Espessura da gaveta",
    'espessura_porta': "Espessura da porta",
    'espessura_folha': "Espessura da folha",
}


@dataclass(frozen=True)
class Spec:
    """O armário em milímetros: medidas externas, montagem, espessuras por papel, portas, deslizante e fundo."""

    largura: float = 1000.0
    altura: float = 2400.0
    profundidade: float = 510.0
    tipo_montagem: str = LATERAL_PASSANTE
    orientacao_frente: str = EM_PE
    orientacao_tras: str = EM_PE
    # Altura da travessa (contra-frente e peça de trás): 90 mm é o padrão; balcões usam 70 mm. Antes era constante.
    travessa_altura: float = ALTURA_TRAVESSA

    espessura_lateral: float = 15.0
    espessura_base_inferior: float = 15.0
    espessura_base_superior: float = 15.0
    espessura_divisoria: float = 15.0
    espessura_prateleira: float = 15.0
    espessura_fundo: float = 6.0
    espessura_gaveta: float = 15.0
    espessura_porta: float = 15.0
    espessura_folha: float = 15.0
    # Corrediça das gavetas (spec §4.1): o modelo define a folga lateral da caixa e o comprimento nominal.
    corredica: str = 'TELESCOPICA'
    corredica_comprimento: float = 0.0        # 0 = automático (maior nominal que cabe na profundidade)

    # Frentes (spec 3.1 e 3.2): layout do bloco, montagem e folgas configuraveis, em milimetros.
    layout_frentes: str = 'IGUAIS'
    frente_montagem: str = SOBREPOSTA
    folga_superior: float = 2.0
    folga_inferior: float = 2.0
    folga_frentes: float = 3.0
    recuo_lateral_frente: float = 1.5

    # Puxadores (spec 5): sistema, modelo livre, altura do perfil e furacao da alca, em milimetros.
    puxador: str = 'NENHUM'
    puxador_modelo: str = ''
    puxador_altura_perfil: float = 20.0
    puxador_furacao: float = 160.0

    # Base do modulo (spec 1.1): rodape, pes, rodizios ou suspenso, em milimetros.
    base_tipo: str = 'NENHUMA'
    base_altura: float = 0.0        # 0 = padrao do tipo
    rodape_recuo: float = 0.0
    pes_quantidade: int = 4
    rodizio_trava: bool = False

    # Tamponamento por face (spec 1.2): engrossamento externo, em milimetros.
    tamponamento_lat_esq: bool = False
    tamponamento_lat_dir: bool = False
    tamponamento_topo: bool = False
    tamponamento_base: bool = False
    tamponamento_espessura: float = 18.0
    tamponamento_avanco: float = 0.0

    # Acessorios internos opcionais (spec 7), so entram no BOM.
    acessorio_tapete: bool = False
    acessorio_divisor: bool = False
    acessorio_led: bool = False
    acessorio_lixeira: bool = False

    # Nicho com LED (032): modulo sem portas; a caixaria é a do armário, as prateleiras são as divisórias
    # horizontais e o LED usa os campos abaixo (`nicho.py`/`led.py`).
    nicho: bool = False
    led_ativo: bool = False
    led_posicao: str = 'PRAT_FRENTE'
    led_temperatura: int = 3000
    led_intensidade: float = 80.0

    # Cantos da galeria (032, Pacote E): 'NONE' reto, 'L' duas pernas, 'OBLIQUE' quina cortada a 45°,
    # 'CR' canto reto (confirmado por Leonardo, 2026-12-04; o vão sem uso ao lado do canto é o vão cego),
    # 'CONCAVO' canto com arco reentrante (raio padrão 250 mm, decisão 13),
    # 'CURVO' canto com frente em quarto de círculo (127): o armário ocupa o canto com duas faces
    # retas nas paredes e a frente curva convexa de raio `raio_curvo_mm` (0 = o menor de largura e
    # profundidade); a porta é o setor anular do arco, como a do côncavo.
    # `right_width_mm` é a segunda perna (L/obliquo/côncavo) ou a largura do vão cego (CR);
    # `testa_ajuste_mm` é a testa lateral de 15–60 mm do oblíquo com ajuste.
    # No L (modelo do mockup, 2026-12-08): `profundidade` é o total P e `right_width_mm` espelha P;
    # `medida_a_mm` é a profundidade do braço da frente e `medida_b_mm` a largura do braço lateral
    # (0 = spec antigo ainda não migrado — ver `cantos.migrar_l_antigo`).
    corner_kind: str = 'NONE'
    corner_side: str = 'ESQ'
    right_width_mm: float = 0.0
    medida_a_mm: float = 0.0
    medida_b_mm: float = 0.0
    testa_ajuste_mm: float = 0.0
    raio_concavo_mm: float = 250.0
    raio_curvo_mm: float = 0.0

    # Frentes especiais da galeria (032, Pacote E): bifold (folhas articuladas), basculante (folha de eixo
    # no topo, com pistão no BOM), dupla-face (portas na frente e atrás, sem fundo) e nicho vazado (nicho
    # passante, sem fundo, com LED — reutiliza `nicho.py`/`led.py` do Pacote D).
    bifold: bool = False
    basculante: bool = False
    pistao: bool = False
    dupla_face: bool = False
    nicho_vazado: bool = False

    # Puxadores (032, Pacote E): orientação do sistema (a gola e a cava nascem horizontais; a vertical é o
    # perfil na lateral; VERTICAL_2L é o perfil nos DOIS lados verticais, simétrico) e borda de alumínio
    # nos 4 LADOS da porta (perfil de proteção/acabamento, filete visível 2–8 mm, canto meia-esquadria
    # 45°; item de BOM, não puxador). `frente_estilo` é o estilo da folha (Imagem 9): Reta e Lisa são
    # diferentes (plana com fita 0,45–2 mm vs. minimalista laqueada, sem relevos); os estilos perfilados
    # (Almofada/Fresada/Colonial/Chanfrada/Country/Bicolor) nascem com o relevo na malha da folha e a
    # operação CNC no dado de usinagem (`relevo.py`, decisão 13). `frente_miolo_material` é o material do
    # miolo bicolor e `frente_country_desenho` é o desenho das réguas do Country (Z, X ou DIAGONAL).
    puxador_orientacao: str = 'HORIZONTAL'
    borda_aluminio: bool = False
    borda_aluminio_filete_mm: float = 4.0
    frente_estilo: str = 'RETA'
    frente_miolo_material: str = 'BRANCO'
    frente_country_desenho: str = 'Z'

    # Espessura do rodapé avulso/componente (032, Pacote E): 15 mm é o padrão do módulo; a spec do catálogo
    # pede 18 mm para a peça avulsa 18×100×2100 — a espessura é parametrizada, não hardcodada.
    rodape_espessura: float = 15.0

    # Módulo misto lado a lado (Leonardo, 2026-12-04): portas e gavetas em colunas, em altura inteira.
    # O `porta_abaixo_das_gavetas` abaixo é o outro misto, o empilhado (gavetas em cima, porta embaixo),
    # hoje só no basculante de 3 gavetas.
    misto_lado_a_lado: bool = False
    # Lado do misto lado a lado: a coluna de gavetas fica à DIREITA (padrão) ou à ESQUERDA; as portas
    # ficam na outra coluna. A escolha sobrevive ao Gerar (o spec manda, a estrutura segue).
    misto_lado: str = 'DIREITA'
    # Dobradiça da porta do misto lado a lado (Leonardo, 2026-12-04): PADRAO segue `porta_dobradica`
    # (comportamento atual); EXTERNA é a borda externa do armário, DIVISORIA é a borda junto à
    # divisória fixa. A escolha sobrevive ao Gerar, como `misto_lado`.
    misto_dobradica: str = 'PADRAO'
    # Modulo misto empilhado (spec 3.1): portas de abrir abaixo do bloco de gavetas.
    porta_abaixo_das_gavetas: bool = False
    vista: str = 'MONTADA'         # MONTADA ou RAIO_X (spec 8.2)
    bloquear_chapa: bool = True

    # Presença das chapas da caixa (RN-01, D-18): Montar Caixa liga as quatro, o usuário alterna peça por peça.
    lateral_esq_ativa: bool = False
    lateral_dir_ativa: bool = False
    base_inf_ativa: bool = False
    base_sup_ativa: bool = False

    # Presença das travessas (RF-05, D-22): nascem desligadas pelo mesmo motivo das chapas da caixa (RN-01).
    contra_frente_ativa: bool = False
    peca_tras_ativa: bool = False

    porta_ativa: bool = False
    porta_folhas: int = 1
    porta_dobradica: str = 'ESQUERDA'
    # Sentido de abertura da porta de giro (044, direção do armário): FORA (para o ambiente, padrão) ou DENTRO
    # (para dentro do armário, com o sinal do giro invertido). Junto com `porta_dobradica` dá os quatro lados.
    porta_sentido: str = 'FORA'
    # Dobradiça do catálogo v2 (031): tipo, ângulo, tecnologia, caneco e fixação; o padrão é o comportamento anterior.
    dobradica_tipo: str = 'RETA'
    dobradica_angulo: int = 110
    dobradica_tecnologia: str = 'SOFT_CLOSE'
    dobradica_caneco: int = 35
    dobradica_fixacao: str = 'CLICK'

    deslizante_ativa: bool = False
    deslizante_folhas: int = 2
    deslizante_sobreposicao: float = 30.0
    deslizante_material: str = 'MDF'
    deslizante_base: str = 'DENTRO'
    trilho_profundidade: float = 70.0

    fundo_ativo: bool = False
    fundo_fixacao: str = CANAL
    fundo_recuo: float = 10.0

    acabamento: str = 'BRANCO'         # RF-17: branco é o padrão dos armários (mesmo tom da textura)


def thickness_ok(value):
    """A espessura está na faixa aceita (6–25 mm, decisão 11)? Decimal vale: 15,5 mm é chapa de verdade."""
    try:
        valor = float(value)
    except (TypeError, ValueError):
        return False
    return 6.0 - 1e-9 <= valor <= 25.0 + 1e-9


def espessura_item(valor):
    """Item do enum legado mais próximo da espessura (6, 15, 18 ou 25 mm, como texto).

    O enum é só o armazenamento legado (decisão 11): quem grava o spec no armário mantém o enum sincronizado
    com o float, para o arquivo seguir legível pela versão antiga do addon.
    """
    return str(min(THICKNESSES, key=lambda item: abs(item - float(valor))))


def _fmt(value):
    """Número em milímetros sem zero à toa: 100.0 → "100", 12.5 → "12.5"."""
    return f"{value:g}"


def validate(spec):
    """Lista dos problemas do spec (vazia = pode gerar). Medidas de faixa, espessuras e exclusividade das portas."""
    problemas = []
    for campo, (lo, hi) in RANGES.items():
        # No L a profundidade total P vai até 2000 mm (mockup) — a faixa genérica (100–1200) é
        # substituída pela regra do L abaixo; nas outras medidas a genérica continua valendo.
        if campo == 'profundidade' and str(getattr(spec, 'corner_kind', 'NONE') or 'NONE').upper() == 'L':
            continue
        valor = getattr(spec, campo)
        if not lo - 1e-9 <= valor <= hi + 1e-9:
            problemas.append(tr("{} fora da faixa: {} mm (use {}–{} mm)").format(
                tr(RANGE_LABELS[campo]), _fmt(valor), _fmt(lo), _fmt(hi)))
    for campo in THICKNESS_FIELDS:
        valor = getattr(spec, campo)
        if not thickness_ok(valor):
            problemas.append(tr("{} fora das espessuras aceitas: {} mm (use 6–25 mm)").format(
                tr(THICKNESS_LABELS[campo]), _fmt(valor)))
    if spec.porta_ativa and spec.deslizante_ativa:
        problemas.append(tr("Porta de abrir e porta deslizante não podem estar ativas ao mesmo tempo"))
    if spec.porta_ativa and str(getattr(spec, 'porta_sentido', 'FORA')).upper() not in ('FORA', 'DENTRO'):
        problemas.append(tr("Sentido de abertura da porta desconhecido: {}").format(spec.porta_sentido))
    if spec.misto_lado_a_lado and str(getattr(spec, 'misto_lado', 'DIREITA')).upper() not in ('DIREITA', 'ESQUERDA'):
        problemas.append(tr("Lado do misto desconhecido: {}").format(spec.misto_lado))
    if spec.misto_lado_a_lado and str(getattr(spec, 'misto_dobradica', 'PADRAO')).upper() not in (
            'PADRAO', 'EXTERNA', 'DIVISORIA'):
        problemas.append(tr("Dobradiça do misto desconhecida: {}").format(spec.misto_dobradica))
    # Catálogo de ferragens v2 (031, RF03): corrediça fora da RN02 e dobradiça fora do catálogo.
    from . import corredica as corredica_mod
    from . import dobradica as dobradica_mod
    disponivel = float(spec.profundidade) - float(spec.espessura_porta)
    comprimento = float(getattr(spec, 'corredica_comprimento', 0.0) or 0.0)
    if comprimento:
        problemas.extend(corredica_mod.validar_corredica(spec.corredica, disponivel, comprimento))
    else:
        problemas.extend(corredica_mod.validar_corredica(spec.corredica, disponivel))
    dados_dobradica = dobradica_mod.modelo_dobradica(getattr(spec, 'dobradica_tipo', 'RETA'),
                                                     getattr(spec, 'dobradica_angulo', 110),
                                                     getattr(spec, 'dobradica_tecnologia', 'SOFT_CLOSE'),
                                                     getattr(spec, 'dobradica_caneco', 35),
                                                     getattr(spec, 'dobradica_fixacao', 'CLICK'))
    if dados_dobradica['angulo'] != int(float(getattr(spec, 'dobradica_angulo', 110) or 110)):
        problemas.append(tr("Ângulo da dobradiça fora do catálogo: {}°").format(spec.dobradica_angulo))
    if dados_dobradica['tipo'] == 'SUPERCURVA' and min(spec.folga_superior, spec.folga_inferior) < 2.0:
        problemas.append(tr("Dobradiça supercurva (embutida) exige folga perimetral de 2 a 3 mm"))
    # Cantos e frentes da galeria (032, Pacote E).
    if spec.corner_kind not in ('NONE', 'L', 'OBLIQUE', 'CR', 'CONCAVO', 'CURVO'):
        problemas.append(tr("Tipo de canto desconhecido: {}").format(spec.corner_kind))
    if spec.corner_kind == 'CURVO':
        # O curvo é um quarto de círculo: largura e profundidade são o raio (0 = o menor dos dois).
        raio = float(getattr(spec, 'raio_curvo_mm', 0.0) or 0.0) or min(
            float(spec.largura), float(spec.profundidade))
        if not 300.0 <= raio <= 1200.0:
            problemas.append(tr("Raio do curvo fora da faixa: {} mm (use 300–1200 mm)").format(f"{raio:g}"))
        if abs(float(spec.largura) - raio) > 1.0 or abs(float(spec.profundidade) - raio) > 1.0:
            problemas.append(tr("O curvo é um quarto de círculo: largura e profundidade têm de ser o raio "
                                "({} mm)").format(f"{raio:g}"))
    if spec.corner_kind == 'CONCAVO':
        segunda = float(getattr(spec, 'right_width_mm', 0.0) or 0.0)
        if segunda <= float(spec.profundidade):
            problemas.append(tr("Segunda perna do côncavo precisa passar da profundidade: {} mm").format(
                f"{segunda:g}"))
        raio = float(getattr(spec, 'raio_concavo_mm', 250.0) or 0.0)
        if not 50.0 <= raio <= 600.0:
            problemas.append(tr("Raio do côncavo fora da faixa: {} mm (use 50–600 mm)").format(f"{raio:g}"))
        livre = min(float(spec.largura), segunda) - float(spec.profundidade)
        if livre < 70.0:
            problemas.append(tr("Côncavo precisa de 70 mm livres no canto (tem {} mm)").format(f"{livre:g}"))
    if str(getattr(spec, 'corner_side', 'ESQ')).upper() not in ('ESQ', 'DIR'):
        problemas.append(tr("Lado do canto desconhecido: {}").format(getattr(spec, 'corner_side', '')))
    testa = float(getattr(spec, 'testa_ajuste_mm', 0.0) or 0.0)
    if testa and not 15.0 <= testa <= 60.0:
        problemas.append(tr("Testa de ajuste fora da faixa: {} mm (use 15–60 mm)").format(f"{testa:g}"))
    if spec.corner_kind == 'CR':
        segunda = float(getattr(spec, 'right_width_mm', 0.0) or 0.0)
        if segunda <= 0.0 or segunda >= float(spec.largura):
            problemas.append(tr("Vão cego fora da faixa: {} mm").format(f"{segunda:g}"))
    elif spec.corner_kind in ('L', 'OBLIQUE'):
        segunda = float(getattr(spec, 'right_width_mm', 0.0) or 0.0)
        if segunda <= 0.0:
            problemas.append(tr("Segunda perna do canto fora da faixa: {} mm").format(f"{segunda:g}"))
    if spec.corner_kind == 'L':
        # Regras do mockup (editor em L): totais W/P 400–2000, altura 300–2400, braços A/B ≥ 150 e
        # com 50 mm de folga para o vão morto (A < P − 50, B < W − 50). `right_width_mm` espelha o
        # total P no modelo novo, então não há mais a regra antiga (perna > profundidade).
        from . import cantos as cantos_mod

        largura, profundidade, altura = float(spec.largura), float(spec.profundidade), float(spec.altura)
        medida_a, medida_b = cantos_mod.medida_a(spec), cantos_mod.medida_b(spec)
        if not cantos_mod.LARGURA_MINIMA_MM <= largura <= cantos_mod.LARGURA_MAXIMA_MM:
            problemas.append(tr("Largura do L fora da faixa: {} mm (use {}–{} mm)").format(
                f"{largura:g}", f"{cantos_mod.LARGURA_MINIMA_MM:g}", f"{cantos_mod.LARGURA_MAXIMA_MM:g}"))
        if not cantos_mod.LARGURA_MINIMA_MM <= profundidade <= cantos_mod.LARGURA_MAXIMA_MM:
            problemas.append(tr("Profundidade do L fora da faixa: {} mm (use {}–{} mm)").format(
                f"{profundidade:g}", f"{cantos_mod.LARGURA_MINIMA_MM:g}",
                f"{cantos_mod.LARGURA_MAXIMA_MM:g}"))
        if not cantos_mod.ALTURA_MINIMA_MM <= altura <= cantos_mod.ALTURA_MAXIMA_MM:
            problemas.append(tr("Altura do L fora da faixa: {} mm (use {}–{} mm)").format(
                f"{altura:g}", f"{cantos_mod.ALTURA_MINIMA_MM:g}", f"{cantos_mod.ALTURA_MAXIMA_MM:g}"))
        if medida_a < cantos_mod.BRACO_MINIMO_MM:
            problemas.append(tr("Medida A do L precisa de ao menos {} mm (tem {} mm)").format(
                f"{cantos_mod.BRACO_MINIMO_MM:g}", f"{medida_a:g}"))
        if medida_b < cantos_mod.BRACO_MINIMO_MM:
            problemas.append(tr("Medida B do L precisa de ao menos {} mm (tem {} mm)").format(
                f"{cantos_mod.BRACO_MINIMO_MM:g}", f"{medida_b:g}"))
        if medida_a >= profundidade - cantos_mod.FOLGA_VAO_MORTO_MM:
            problemas.append(tr("Medida A do L precisa deixar {} mm de vão morto: {} mm com profundidade {} mm")
                             .format(f"{cantos_mod.FOLGA_VAO_MORTO_MM:g}", f"{medida_a:g}",
                                     f"{profundidade:g}"))
        if medida_b >= largura - cantos_mod.FOLGA_VAO_MORTO_MM:
            problemas.append(tr("Medida B do L precisa deixar {} mm de vão morto: {} mm com largura {} mm")
                             .format(f"{cantos_mod.FOLGA_VAO_MORTO_MM:g}", f"{medida_b:g}",
                                     f"{largura:g}"))
    if spec.corner_kind == 'CR' and spec.deslizante_ativa:
        problemas.append(tr("Canto cego não tem porta deslizante"))
    if getattr(spec, 'basculante', False) and not spec.porta_ativa:
        problemas.append(tr("Basculante precisa da porta de abrir ativa"))
    if getattr(spec, 'bifold', False) and (not spec.porta_ativa or spec.deslizante_ativa):
        problemas.append(tr("Bifold precisa da porta de abrir ativa, sem deslizante"))
    if getattr(spec, 'dupla_face', False) and (not spec.porta_ativa or spec.deslizante_ativa):
        problemas.append(tr("Dupla-face precisa da porta de abrir ativa, sem deslizante"))
    if getattr(spec, 'dupla_face', False) and spec.fundo_ativo:
        problemas.append(tr("Dupla-face não tem fundo: desligue o fundo"))
    if getattr(spec, 'nicho_vazado', False) and (not getattr(spec, 'nicho', False)
                                                or spec.porta_ativa or spec.deslizante_ativa
                                                or spec.fundo_ativo):
        problemas.append(tr("Nicho vazado é nicho passante: sem portas e sem fundo"))
    if str(getattr(spec, 'puxador_orientacao', 'HORIZONTAL')).upper() not in ('HORIZONTAL', 'VERTICAL',
                                                                              'VERTICAL_2L'):
        problemas.append(tr("Orientação do puxador desconhecida: {}").format(
            getattr(spec, 'puxador_orientacao', '')))
    from . import frentes as frentes_mod
    if str(getattr(spec, 'frente_estilo', 'RETA')).upper() not in frentes_mod.VALIDOS:
        problemas.append(tr("Estilo de frente desconhecido: {}").format(getattr(spec, 'frente_estilo', '')))
    if str(getattr(spec, 'frente_miolo_material', 'BRANCO')).upper() not in ('BRANCO', 'MADEIRADO',
                                                                              'CINZA', 'PRETO'):
        problemas.append(tr("Material do miolo bicolor desconhecido: {}").format(
            getattr(spec, 'frente_miolo_material', '')))
    if str(getattr(spec, 'frente_country_desenho', 'Z')).upper() not in ('Z', 'X', 'DIAGONAL'):
        problemas.append(tr("Desenho do Country desconhecido: {}").format(
            getattr(spec, 'frente_country_desenho', '')))
    if getattr(spec, 'borda_aluminio', False):
        filete = float(getattr(spec, 'borda_aluminio_filete_mm', 4.0) or 0.0)
        if not 2.0 <= filete <= 8.0:
            problemas.append(tr("Filete visível da borda de alumínio fora da faixa: {} mm (use 2–8 mm)").format(
                f"{filete:g}"))
    if not thickness_ok(float(getattr(spec, 'rodape_espessura', 15.0) or 0.0)):
        problemas.append(tr("Espessura do rodapé fora das aceitas: {} mm (use 6–25 mm)").format(
            f"{float(getattr(spec, 'rodape_espessura', 15.0) or 0.0):g}"))
    # Nicho com LED (032): sem portas, temperatura e intensidade dentro do catálogo (sem as divisórias aqui).
    from . import nicho as nicho_mod
    problemas.extend(nicho_mod.validar_nicho(spec))
    return problemas


# Encontro das chapas -------------------------------------------------------------------------------------------


def _side_thickness(spec):
    """Espessura que cada lateral ocupa, ou 0 quando a chapa não existe."""
    espessura = spec.espessura_lateral
    return (espessura if spec.lateral_esq_ativa else 0.0, espessura if spec.lateral_dir_ativa else 0.0)


def _base_thickness(spec):
    """Espessura da base inferior e da superior, ou 0 quando a chapa não existe."""
    return (spec.espessura_base_inferior if spec.base_inf_ativa else 0.0,
            spec.espessura_base_superior if spec.base_sup_ativa else 0.0)


def largura_interna(spec):
    """Largura livre entre as laterais que existem, em milímetros."""
    esq, dir_ = _side_thickness(spec)
    return spec.largura - esq - dir_


def altura_interna(spec):
    """Altura livre entre as bases que existem, em milímetros."""
    inf, sup = _base_thickness(spec)
    return spec.altura - inf - sup


def carcass_lengths(spec):
    """Comprimento de corte de cada chapa da caixa pela montagem (RN-04, D-10).

    Chaves `LEFT`, `RIGHT`, `BOTTOM` e `TOP`, em milímetros, mesmo quando a chapa não existe (o comprimento dela só é
    usado se ela for gerada). Na lateral passante delega para `cabinet_editor.structure.carcass_lengths`, que aplica a
    mesma regra já testada na feature 012; na base passante as duas bases cobrem a largura e as laterais ficam entre
    elas, conta que a função antiga não faz (ela mantém o topo entre as laterais).
    """
    esq, dir_ = _side_thickness(spec)
    inf, sup = _base_thickness(spec)
    if spec.tipo_montagem == BASE_PASSANTE:
        comprimento_lateral = spec.altura - inf - sup
        return {'LEFT': comprimento_lateral, 'RIGHT': comprimento_lateral,
                'BOTTOM': spec.largura, 'TOP': spec.largura}
    return dict(structure.carcass_lengths(spec.largura, spec.altura, esq, dir_, inf, structure.LATERAL))


def lateral_offset_z(spec):
    """Altura em que a lateral começa: 0 na lateral passante, a base inferior na base passante."""
    if spec.tipo_montagem == BASE_PASSANTE and spec.base_inf_ativa:
        return spec.espessura_base_inferior
    return 0.0


# Contra-frente, peça de trás e fundo -----------------------------------------------------------------------------


def _travessa(spec, orientacao):
    """Travessa de 90 mm entre as laterais: a orientação decide em que eixo ficam os 90 mm (RN-04, D-22).

    O comprimento de corte é sempre a largura interna e a espessura é a da base superior; `em_pe` diz como a peça
    senta na cena, e não muda a medida de corte. A leitura anterior (painel da altura total ou da profundidade) fecharia
    a frente do armário e está registrada nas premissas do roadmap §4.
    """
    return {'comprimento': largura_interna(spec),
            'altura': float(getattr(spec, 'travessa_altura', 0.0) or ALTURA_TRAVESSA),
            'espessura': spec.espessura_base_superior,
            'em_pe': orientacao == EM_PE}


def contra_frente(spec):
    """Contra-frente: travessa entre as laterais, com a orientação dela (RN-04, D-22)."""
    return _travessa(spec, spec.orientacao_frente)


def peca_de_tras(spec):
    """Peça de trás: mesma conta da contra-frente, com a orientação própria dela (RN-04, D-22)."""
    return _travessa(spec, spec.orientacao_tras)


def fundo(spec):
    """Medidas de corte do fundo encaixado (entre as chapas da caixa) ou sobreposto (nas medidas externas, RN-15)."""
    if spec.fundo_fixacao == SOBREPOSTO:
        return {'comprimento': spec.largura, 'largura': spec.altura, 'recuo': spec.fundo_recuo}
    return {'comprimento': largura_interna(spec), 'largura': altura_interna(spec),
            'recuo': spec.fundo_recuo}


def profundidade_util(spec):
    """Profundidade que sobra para os internos, descontado o fundo (RN-15).

    Encaixado em canal o recuo não consome vão nenhum: só a chapa do fundo ocupa profundidade. Sobreposto, o painel
    fica na face de trás e tanto o recuo quanto a chapa saem da profundidade útil.
    """
    if not spec.fundo_ativo:
        return spec.profundidade
    if spec.fundo_fixacao == SOBREPOSTO:
        return spec.profundidade - spec.fundo_recuo - spec.espessura_fundo
    return spec.profundidade - spec.espessura_fundo
