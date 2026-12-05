"""Nicho com iluminação LED (032): medidas, validação, canaleta e BOM.

Python puro, em milímetros, sem `bpy`: o painel lê estes campos do `BTM_PG_ArmarioV2` e os testes rodam fora do
Blender. O nicho é um módulo sem portas: caixaria perimetral (laterais, base e topo, MDF 18 ou 25 mm), fundo de 6 ou
15 mm encaixado em rasgo a 18 mm da borda traseira (`usinagem.CANAL_DISTANCIA_TRASEIRA`) ou parafusado por trás, e
prateleiras internas 0..N com recuo frontal automático. Os suportes são pinos Ø5 mm na linha de 32 mm
(`cutting.drilling`: `DIAMETER_MM`, `PITCH_MM`).

A fita LED tem 3 modos de instalação:

- `PRAT_FRENTE`: embutida nas prateleiras, rasgo inferior a 30 mm da borda frontal;
- `PRAT_FUNDO`: embutida nas prateleiras, rasgo inferior encostado no fundo;
- `LATERAIS`: embutida nas laterais verticais, rasgo vertical contínuo nas faces internas, recuado 25 mm da
  frente — exige recuo frontal mínimo de 35 mm nas prateleiras;
- `TOPO_BASE`: embutida no topo (face inferior) e na base (face superior).

O recuo frontal das prateleiras do nicho é imposto no `build.pecas` (o `ops.divisoes_do_armario` zera os recuos
gravados, então confiar no campo da divisória deixaria a prateleira encostar no perfil vertical): 15 mm no geral,
35 mm com LED lateral. A profundidade da prateleira é `P_prat = P_ext − E_fundo − Recuo_tras − Recuo_front`.

O LED visual vive em `led.py`: sub-coleção `LED_System_<id>` visível no viewport e fora da seleção direta,
perfil em U, difusor `MAT_LED_DIFUSOR` e Area Light retangular. O que aqui é número (comprimento do perfil, energia, emissão, cor) é o que `led.py` aplica na cena.
"""

from . import spec as spec_mod

# Canaleta do LED (032): rasgo de 17 mm de largura por 8 mm de profundidade.
CANALETA_LARGURA_MM = 17.0
CANALETA_PROFUNDIDADE_MM = 8.0
# Rasgo nas prateleiras: 30 mm da borda frontal (modo frente) ou encostado no fundo (modo fundo).
CANALETA_DISTANCIA_FRENTE_MM = 30.0
# Rasgo vertical nas laterais: 25 mm recuado da frente.
LED_LATERAL_RECUO_FRENTE_MM = 25.0
# Recuo frontal automático da prateleira do nicho (15–20 mm, usa o mínimo) e o mínimo com LED lateral.
RECUO_FRONTAL_AUTOMATICO_MM = 15.0
RECUO_FRONTAL_MIN_LED_LATERAL_MM = 35.0
# Fundo do nicho: rasgo a 18 mm da borda traseira (o mesmo do `usinagem.CANAL_DISTANCIA_TRASEIRA`).
FUNDO_RASGO_MM = 18.0
# Suportes das prateleiras: pino Ø5 mm na linha de 32 mm (`cutting.drilling`).
PINO_DIAMETRO_MM = 5.0
LINHA_32_MM = 32.0
# Difusor acrílico: plano fino de 15 mm de largura; a Area Light fica 2 mm abaixo dele.
DIFUSOR_LARGURA_MM = 15.0
LUZ_AFASTAMENTO_MM = 2.0
# Area Light: 15–25 W por metro linear (padrão 20 W/m), abertura de 110–130° (padrão 120°).
ENERGIA_W_POR_M_MIN = 15.0
ENERGIA_W_POR_M_MAX = 25.0
ENERGIA_W_POR_M_PADRAO = 20.0
LUZ_SPREAD_MIN_GRAUS = 110.0
LUZ_SPREAD_MAX_GRAUS = 130.0
LUZ_SPREAD_PADRAO_GRAUS = 120.0
LUZ_SIZE_Y_M = 0.015
# Difusor: Emission Strength de 3.0 a 8.0; 100% de intensidade vale 8.0 e 0% apaga (0.0).
EMISSAO_MIN = 3.0
EMISSAO_MAX = 8.0

# Posições da fita LED (mesmas grafias dos enums de `props.py`).
PRAT_FRENTE, PRAT_FUNDO, LATERAIS, TOPO_BASE = 'PRAT_FRENTE', 'PRAT_FUNDO', 'LATERAIS', 'TOPO_BASE'
POSICOES = (PRAT_FRENTE, PRAT_FUNDO, LATERAIS, TOPO_BASE)

# Temperatura de cor: kelvin → cor sRGB da emissão do difusor (hex da especificação).
TEMPERATURAS = {
    2700: '#FFB46B',      # Quente
    3000: '#FFD1A3',      # Branco Quente / Aconchegante
    4000: '#FFF4E8',      # Neutro
    6000: '#E6F2FF',      # Frio
}
TEMPERATURA_PADRAO = 3000


def _hex_para_rgb(texto):
    """(r, g, b) em 0..1 do hex `#RRGGBB`."""
    texto = str(texto or '').lstrip('#')
    return (int(texto[0:2], 16) / 255.0, int(texto[2:4], 16) / 255.0, int(texto[4:6], 16) / 255.0)


def cor_temperatura_rgb(kelvin):
    """(r, g, b) da temperatura de cor; temperatura desconhecida volta ao padrão de 3000K."""
    return _hex_para_rgb(TEMPERATURAS.get(int(kelvin or 0), TEMPERATURAS[TEMPERATURA_PADRAO]))


def recuo_frontal_minimo(posicao_led):
    """Recuo frontal mínimo da prateleira do nicho: 35 mm com LED lateral, 15 mm nos demais modos."""
    return RECUO_FRONTAL_MIN_LED_LATERAL_MM if posicao_led == LATERAIS else RECUO_FRONTAL_AUTOMATICO_MM


def prateleira_profundidade(profundidade_ext, espessura_fundo, recuo_tras, recuo_frente):
    """P_prat = P_ext − E_fundo − Recuo_tras − Recuo_front, em milímetros."""
    return (float(profundidade_ext) - float(espessura_fundo) - float(recuo_tras) - float(recuo_frente))


def comprimento_perfil_mm(spec, posicao, n_prateleiras):
    """Comprimento total do perfil LED em milímetros.

    Prateleiras: uma fita por prateleira, na largura interna; laterais: duas fitas verticais, na altura interna;
    topo e base: duas fitas horizontais, na largura interna.
    """
    largura = spec_mod.largura_interna(spec)
    altura = spec_mod.altura_interna(spec)
    if posicao in (PRAT_FRENTE, PRAT_FUNDO):
        return max(0.0, float(n_prateleiras)) * largura
    if posicao == LATERAIS:
        return 2.0 * altura
    if posicao == TOPO_BASE:
        return 2.0 * largura
    return 0.0


def metros_perfil(spec, posicao, n_prateleiras):
    """Comprimento total do perfil LED em metros, com duas casas (o que vai para o BOM)."""
    return round(comprimento_perfil_mm(spec, posicao, n_prateleiras) / 1000.0, 2)


def tamanho_luz_m(spec):
    """Comprimento da Area Light em metros: L_nicho − 2·E_lat − 10 mm (a largura interna menos 10 mm)."""
    return max(0.0, (spec_mod.largura_interna(spec) - 10.0) / 1000.0)


def energia_luz_watts(comprimento_m, intensidade_pct, w_por_m=ENERGIA_W_POR_M_PADRAO):
    """Energia da Area Light em watts: 15–25 W por metro linear, ponderada pela intensidade (0–100%)."""
    intensidade = max(0.0, min(100.0, float(intensidade_pct))) / 100.0
    return round(max(0.0, float(comprimento_m)) * float(w_por_m) * intensidade, 3)


def emissao_forca(intensidade_pct):
    """Emission Strength do difusor: 0.0 a 100% apaga; 8.0 a 100% (a faixa de uso 3.0–8.0 começa em 37,5%)."""
    intensidade = max(0.0, min(100.0, float(intensidade_pct))) / 100.0
    return round(EMISSAO_MAX * intensidade, 3)


def canaleta_usinagem(posicao):
    """Usinagem da canaleta do LED, ou None sem LED ativo: canaleta 17×8 mm no plano de corte."""
    if posicao not in POSICOES:
        return None
    return {'tipo': 'CANALETA_LED', 'largura': CANALETA_LARGURA_MM, 'profundidade': CANALETA_PROFUNDIDADE_MM,
            'posicao': posicao}


def usinagens_da_peca(spec, papel):
    """[usinagem] da canaleta LED para a peça: prateleiras (modos de prateleira), laterais, topo e base."""
    if not getattr(spec, 'led_ativo', False):
        return []
    posicao = getattr(spec, 'led_posicao', PRAT_FRENTE)
    canaleta = canaleta_usinagem(posicao)
    if canaleta is None:
        return []
    if posicao in (PRAT_FRENTE, PRAT_FUNDO) and papel == 'PRATELEIRA':
        return [dict(canaleta)]
    if posicao == LATERAIS and papel == 'LATERAL':
        return [dict(canaleta)]
    if posicao == TOPO_BASE and papel in ('BASE_INF', 'BASE_SUP'):
        return [dict(canaleta)]
    return []


def linhas_bom(metros_perfil):
    """[{code, name, quantity, unit}] do perfil LED: metros na lista de materiais.

    O `KIT_LED` (kit com sensor) continua em `bom.acessorios`, ligado ao `acessorio_led` antigo — não é duplicado
    aqui: o perfil é o material da fita em si, em metros.
    """
    if not metros_perfil or float(metros_perfil) <= 0.0:
        return []
    return [{'code': 'PERFIL_LED', 'name': 'Perfil LED em aluminio com difusor (canaleta 17x8 mm)',
             'quantity': round(float(metros_perfil), 2), 'unit': 'm'}]


def validar_nicho(spec, divisoes=()):
    """Problemas do nicho e do LED (lista vazia = pode gerar).

    O recuo frontal mínimo é imposto no `build.pecas`, então a prateleira nunca colide com o perfil vertical: o
    que aqui bloqueia é o nicho com portas/deslizante, a temperatura ou a intensidade fora da faixa, e a prateleira
    sem profundidade útil depois dos recuos.
    """
    from ..data.i18n import tr

    problemas = []
    if not getattr(spec, 'nicho', False):
        return problemas
    if getattr(spec, 'porta_ativa', False) or getattr(spec, 'deslizante_ativa', False):
        problemas.append(tr("Nicho não tem portas: desligue a porta de abrir e a deslizante"))
    if getattr(spec, 'led_ativo', False):
        posicao = getattr(spec, 'led_posicao', PRAT_FRENTE)
        if posicao not in POSICOES:
            problemas.append(tr("Posição do LED desconhecida: {}").format(posicao))
        if int(getattr(spec, 'led_temperatura', TEMPERATURA_PADRAO) or 0) not in TEMPERATURAS:
            problemas.append(tr("Temperatura de cor do LED fora do catálogo: {}K").format(
                getattr(spec, 'led_temperatura', '')))
        intensidade = float(getattr(spec, 'led_intensidade', 100.0) or 0.0)
        if not 0.0 <= intensidade <= 100.0:
            problemas.append(tr("Intensidade do LED fora da faixa: {}% (use 0–100%)").format(f"{intensidade:g}"))
        recuo_frente = recuo_frontal_minimo(posicao)
        profundidade = prateleira_profundidade(spec.profundidade, spec.espessura_fundo, 0.0, recuo_frente)
        if profundidade <= 0.0:
            problemas.append(tr("Prateleira do nicho sem profundidade útil: {} mm").format(f"{profundidade:g}"))
        for divisao in divisoes or ():
            if getattr(divisao, 'eixo', '') != 'HORIZONTAL':
                continue
            recuo = max(float(getattr(divisao, 'recuo_frente', 0.0) or 0.0), recuo_frente)
            fundo = prateleira_profundidade(spec.profundidade, spec.espessura_fundo,
                                            float(getattr(divisao, 'recuo_tras', 0.0) or 0.0), recuo)
            if fundo <= 0.0:
                problemas.append(tr("Prateleira sem profundidade útil depois do recuo do LED"))
                break
    return problemas
