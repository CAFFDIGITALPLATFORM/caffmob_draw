"""Puxadores e sistemas de abertura do armário v2 (spec 5).

Python puro. O sistema escolhido muda o corte e o BOM:

- CAVA: usinagem na borda da frente, sem desconto na altura e sem item de compra;
- PERFIL: perfil de alumínio de sobrepor/embutir, que **desconta** a altura visível do perfil da altura da frente;
- GOLA: perfil gola cavado na caixaria, que recua a travessa e abre a folga entre frentes para 30 mm;
- TIP_ON: toque, mantém as folgas curtas, um dispositivo por frente e haste quando a frente passa de 600 mm;
- ALCA: puxador convencional, frente intacta e furação parametrizada no BOM.

Quem converte medida é o build: aqui tudo é milímetro.
"""

NENHUM, CAVA, PERFIL, GOLA, TIP_ON, ALCA = 'NENHUM', 'CAVA', 'PERFIL', 'GOLA', 'TIP_ON', 'ALCA'
HORIZONTAL, VERTICAL, VERTICAL_2L = 'HORIZONTAL', 'VERTICAL', 'VERTICAL_2L'
ORIENTACOES = (HORIZONTAL, VERTICAL, VERTICAL_2L)

ITEM_PUXADOR = [(NENHUM, "Sem puxador", ""), (CAVA, "Cava usinada no MDF", ""),
                (PERFIL, "Perfil de alumínio", ""), (GOLA, "Perfil gola na caixaria", ""),
                (TIP_ON, "Tip-On (toque)", ""), (ALCA, "Alça / ponto", "")]

PERFIL_DESCONTO = 20.0        # mm subtraidos da altura da frente (18 ou 20 conforme o perfil)
GOLA_RECUO = 30.0             # recuo da travessa e folga minima entre frentes com perfil gola
HASTE_ACIMA_DE = 600.0        # frente mais larga que isso pede haste sincronizadora no tip-on


def codigo(spec):
    """Sistema de puxador do spec, em maiusculas; vazio conta como NENHUM."""
    return str(getattr(spec, 'puxador', '') or NENHUM).upper()


def orientacao(spec):
    """Orientação do puxador (032, Pacote E): 'VERTICAL' é o perfil na lateral; 'VERTICAL_2L' é o perfil
    nos DOIS lados verticais (Gola Vertical 2L, simétrica); o resto é horizontal."""
    valor = str(getattr(spec, 'puxador_orientacao', '') or HORIZONTAL).upper()
    return valor if valor in (VERTICAL, VERTICAL_2L) else HORIZONTAL


def desconto(spec):
    """Milimetros a descontar da altura da frente: so o perfil de alumínio encurta a frente (spec 5)."""
    if codigo(spec) == PERFIL:
        return float(getattr(spec, 'puxador_altura_perfil', 0.0) or PERFIL_DESCONTO)
    return 0.0


def folga_entre(spec):
    """Folga entre frentes: a gola exige 30 mm para o encaixe dos dedos; os outros sistemas seguem o spec."""
    folga = float(getattr(spec, 'folga_frentes', 3.0) or 0.0)
    return max(folga, GOLA_RECUO) if codigo(spec) == GOLA else folga


def recuo_travessa(spec):
    """Quanto a travessa da frente recua na caixaria para o perfil gola (0 nos outros sistemas)."""
    return GOLA_RECUO if codigo(spec) == GOLA else 0.0


def itens(spec, larguras_frentes):
    """[dict] de BOM do sistema escolhido: perfil linear em metros, dispositivos, haste e alca."""
    tipo = codigo(spec)
    larguras = [float(w) for w in (larguras_frentes or ())]
    if tipo == NENHUM or not larguras:
        return []
    nome = str(getattr(spec, 'puxador_modelo', '') or '').strip()
    orientacao_valor = orientacao(spec)
    dois_lados = orientacao_valor == VERTICAL_2L
    sufixo = " vertical nos 2 lados" if dois_lados else (" vertical" if orientacao_valor == VERTICAL else "")
    if tipo in (PERFIL, GOLA):
        total = sum(larguras) / 1000.0
        if dois_lados:
            total *= 2.0  # perfil nas duas laterais da frente
        etiqueta = "Perfil gola" if tipo == GOLA else "Perfil puxador"
        return [{'code': 'PERFIL_GOLA' if tipo == GOLA else 'PERFIL_PUXADOR',
                 'name': (etiqueta + sufixo + (' ' + nome if nome else '')), 'quantity': round(total, 2),
                 'unit': 'm'}]
    if tipo == TIP_ON:
        linhas = [{'code': 'TIP_ON', 'name': "Dispositivo Tip-On", 'quantity': len(larguras), 'unit': 'un'}]
        if any(w > HASTE_ACIMA_DE for w in larguras):
            linhas.append({'code': 'HASTE_SINC', 'name': "Haste sincronizadora", 'quantity': 1, 'unit': 'kit'})
        return linhas
    if tipo == ALCA:
        furacao = float(getattr(spec, 'puxador_furacao', 0.0) or 0.0)
        rotulo = "Puxador" + (' ' + nome if nome else '') + (f" (furo {furacao:g} mm)" if furacao else '')
        return [{'code': 'PUXADOR', 'name': rotulo, 'quantity': len(larguras), 'unit': 'un'}]
    return []      # CAVA: so usinagem, nada a comprar
