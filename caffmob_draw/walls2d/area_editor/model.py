"""Modelo do Editor de AREA (item 1, V1). Python puro.

Uma AREA é um polígono (região) sobre a face de uma parede: X ao longo da parede, a partir do
início dela (0..comprimento), Y a altura a partir do piso (0..pé-direito). Tudo em milímetros; a
área sai em m², como no diálogo do REGIÃO. A base é a face da parede — retângulo quando o
pé-direito final é igual ao inicial, trapézio quando a parede tem o topo inclinado (End Height).

As arestas são retas (v1): Ângulo do Arco, Flecha e Raio valem 0, como no REGIÃO para a aresta
reta. A região nasce como um retângulo recuado do `deslocamento` (100 mm, o "Deslocamento" do
diálogo) das bordas da base.
"""

import json
import math

DESLOCAMENTO_PADRAO_MM = 100.0
AREA_MINIMA_M2 = 0.01


def _norm_angulo(rad):
    while rad > math.pi:
        rad -= 2 * math.pi
    while rad < -math.pi:
        rad += 2 * math.pi
    return rad


def base_pontos(comprimento_mm, altura_mm, altura_final_mm):
    """[(x, y)] da face da parede, em mm: (0,0), (L,0), (L,Hf), (0,H)."""
    largura, altura, final = float(comprimento_mm), float(altura_mm), float(altura_final_mm)
    return [(0.0, 0.0), (largura, 0.0), (largura, final), (0.0, altura)]


def altura_topo_em(x_mm, comprimento_mm, altura_mm, altura_final_mm):
    """Altura da face em `x` (a borda de cima é reta entre H e Hf)."""
    largura = float(comprimento_mm)
    if largura <= 0:
        return float(altura_mm)
    t = max(0.0, min(1.0, float(x_mm) / largura))
    return float(altura_mm) + (float(altura_final_mm) - float(altura_mm)) * t


def retangulo_inicial(comprimento_mm, altura_mm, altura_final_mm, deslocamento_mm=DESLOCAMENTO_PADRAO_MM):
    """Retângulo recuado de `deslocamento` das bordas da base (o ponto de partida do REGIÃO)."""
    largura, altura, final = float(comprimento_mm), float(altura_mm), float(altura_final_mm)
    d = min(float(deslocamento_mm), largura * 0.25, altura * 0.25, final * 0.25)
    d = max(d, 0.0)
    x0, x1 = d, largura - d
    y0 = d
    y1 = min(altura, final) - d
    if x1 - x0 < 1.0 or y1 - y0 < 1.0:      # parede miúda demais para o recuo: metade da face
        x0, x1 = largura * 0.25, largura * 0.75
        y0, y1 = min(altura, final) * 0.25, min(altura, final) * 0.75
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def area_poligono_m2(pontos):
    """Área do polígono fechado em m² (shoelace; pontos em mm)."""
    total = 0.0
    for k in range(len(pontos)):
        (x0, y0), (x1, y1) = pontos[k], pontos[(k + 1) % len(pontos)]
        total += x0 * y1 - x1 * y0
    return abs(total) / 2.0 / 1_000_000.0


class Regiao:
    """Polígono da AREA sobre a face da parede (pontos em mm, anti-horário)."""

    def __init__(self, pontos, comprimento_mm, altura_mm, altura_final_mm,
                 deslocamento_mm=DESLOCAMENTO_PADRAO_MM):
        self.comprimento_mm = float(comprimento_mm)
        self.altura_mm = float(altura_mm)
        self.altura_final_mm = float(altura_final_mm)
        self.deslocamento_mm = float(deslocamento_mm)
        self.pontos = [(float(x), float(y)) for x, y in pontos]

    @classmethod
    def inicial(cls, comprimento_mm, altura_mm, altura_final_mm,
                deslocamento_mm=DESLOCAMENTO_PADRAO_MM):
        return cls(retangulo_inicial(comprimento_mm, altura_mm, altura_final_mm, deslocamento_mm),
                   comprimento_mm, altura_mm, altura_final_mm, deslocamento_mm)

    # Geometria --------------------------------------------------------------------------------------
    def base(self):
        return base_pontos(self.comprimento_mm, self.altura_mm, self.altura_final_mm)

    def area_m2(self):
        return area_poligono_m2(self.pontos)

    def dentro_da_base(self, ponto):
        """O ponto está dentro da face (x em [0, L], y em [0, topo(x)])?"""
        x, y = float(ponto[0]), float(ponto[1])
        if not 0.0 <= x <= self.comprimento_mm:
            return False
        return 0.0 <= y <= altura_topo_em(x, self.comprimento_mm, self.altura_mm, self.altura_final_mm)

    def limitar(self, ponto):
        """O ponto preso dentro da face (x primeiro, depois y pelo topo em x)."""
        x = max(0.0, min(self.comprimento_mm, float(ponto[0])))
        topo = altura_topo_em(x, self.comprimento_mm, self.altura_mm, self.altura_final_mm)
        return (x, max(0.0, min(topo, float(ponto[1]))))

    def aresta(self, i):
        """(p0, p1) da aresta `i`."""
        n = len(self.pontos)
        return self.pontos[i % n], self.pontos[(i + 1) % n]

    def dados_aresta(self, i):
        """Os dados da aresta selecionada, como no painel do REGIÃO (mm, graus, m²)."""
        n = len(self.pontos)
        p0, p1 = self.aresta(i)
        dx, dy = p1[0] - p0[0], p1[1] - p0[1]
        corda = math.hypot(dx, dy)
        absoluto = math.degrees(math.atan2(dy, dx)) % 360.0
        anterior = self.pontos[(i - 1) % n]
        ax, ay = p0[0] - anterior[0], p0[1] - anterior[1]
        relativo = math.degrees(_norm_angulo(math.atan2(dy, dx) - math.atan2(ay, ax)))
        return {'corda_mm': corda, 'angulo_absoluto': absoluto, 'angulo_relativo': relativo,
                'angulo_arco': 0.0, 'flecha_mm': 0.0, 'raio_mm': 0.0, 'area_m2': self.area_m2()}

    def bbox(self):
        """(min_x, max_y) da região — o X/Y do painel "Forma Base" do REGIÃO."""
        xs = [p[0] for p in self.pontos]
        ys = [p[1] for p in self.pontos]
        return min(xs), max(ys)

    # Edição -----------------------------------------------------------------------------------------
    def mover_vertice(self, k, ponto):
        """Move o vértice `k` para o ponto (preso dentro da face). Devolve o ponto aplicado."""
        aplicado = self.limitar(ponto)
        self.pontos[k % len(self.pontos)] = aplicado
        return aplicado

    def mover_aresta(self, i, delta):
        """Move a aresta `i` de `delta` (dx, dy): os dois vértices andam juntos, cada um preso na
        face (na borda a aresta deforma — o REGIÃO trava na borda; v1 não trava a aresta inteira)."""
        p0, p1 = self.aresta(i)
        novos = [self.limitar((p0[0] + delta[0], p0[1] + delta[1])),
                 self.limitar((p1[0] + delta[0], p1[1] + delta[1]))]
        self.pontos[i % len(self.pontos)] = novos[0]
        self.pontos[(i + 1) % len(self.pontos)] = novos[1]
        return novos

    def recriar_retangulo(self, deslocamento_mm):
        """Volta a região ao retângulo recuado de `deslocamento` das bordas da base."""
        self.deslocamento_mm = float(deslocamento_mm)
        self.pontos = retangulo_inicial(self.comprimento_mm, self.altura_mm, self.altura_final_mm,
                                        self.deslocamento_mm)

    def validar(self):
        """(ok, motivo): 3+ vértices, todos dentro da base, área mínima."""
        if len(self.pontos) < 3:
            return False, "A região precisa de ao menos 3 vértices."
        if any(not self.dentro_da_base(p) for p in self.pontos):
            return False, "A região saiu da face da parede."
        if self.area_m2() < AREA_MINIMA_M2:
            return False, "A região é pequena demais (mínimo {:.2f} m²).".format(AREA_MINIMA_M2)
        return True, ""

    # Persistência -----------------------------------------------------------------------------------
    def para_json(self):
        return json.dumps({'pontos': [[round(x, 3), round(y, 3)] for x, y in self.pontos],
                           'deslocamento_mm': round(self.deslocamento_mm, 3),
                           'area_m2': round(self.area_m2(), 4),
                           'comprimento_mm': round(self.comprimento_mm, 3),
                           'altura_mm': round(self.altura_mm, 3),
                           'altura_final_mm': round(self.altura_final_mm, 3)})

    @classmethod
    def de_json(cls, texto, comprimento_mm, altura_mm, altura_final_mm):
        """Região guardada na parede (ou None sem dados válidos). Os pontos são presos na face atual."""
        try:
            dados = json.loads(texto)
            pontos = [(float(p[0]), float(p[1])) for p in dados['pontos']]
        except (TypeError, ValueError, KeyError, IndexError):
            return None
        if len(pontos) < 3:
            return None
        regiao = cls(pontos, comprimento_mm, altura_mm, altura_final_mm,
                     dados.get('deslocamento_mm', DESLOCAMENTO_PADRAO_MM))
        regiao.pontos = [regiao.limitar(p) for p in regiao.pontos]
        return regiao

    def assinatura(self):
        """Assinatura da região (para saber se houve alteração desde a abertura)."""
        return (tuple((round(x, 3), round(y, 3)) for x, y in self.pontos),
                round(self.deslocamento_mm, 3))
