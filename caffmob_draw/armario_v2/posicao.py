"""Posição absoluta e cotas do armário em L (editor em L pelo mockup, 2026-12-08).

Python puro, em milímetros, sem `bpy`: as contas que o painel e o arraste usam — cota superior
derivada, afastamento, snap magnético ao canto e "encostar no canto". Quem lê/escreve a cena
(`props.py`, `ops_move_on_wall.py`) usa estas funções sobre a `location` da raiz.

Referencial (o do mockup, traduzido para a raiz do armário): a raiz fica hospedada na parede e a
`location` dela está no referencial da parede — X ao longo da parede direita, Y afastado dela
(o afastamento, que no canto é também a posição ao longo da parede esquerda) e Z a altura do piso.
Sem parede hospedeira, a `location` está no referencial do mundo e os campos leem os mesmos eixos.
"""

# Teto padrão (mm) quando a cena não diz a altura do pé-direito (o mockup usa parede de 2600 mm).
TETO_PADRAO_MM = 2600.0
# Alcance do ímã do canto no arraste (mm): X=0 quando o arraste passa a menos que isso do canto.
LIMITE_SNAP_CANTO_MM = 60.0


def cota_superior_mm(teto_mm, inferior_mm, altura_mm):
    """Cota superior (mm): o vão entre o topo do armário e o teto (teto − inferior − altura)."""
    return float(teto_mm) - float(inferior_mm) - float(altura_mm)


def cota_inferior_de_superior_mm(teto_mm, superior_mm, altura_mm):
    """Cota inferior (mm) que deixa a cota superior pedida; nunca abaixo do piso (0 mm)."""
    return max(0.0, float(teto_mm) - float(superior_mm) - float(altura_mm))


def encaixar_no_canto(x0_mm, limite_mm=LIMITE_SNAP_CANTO_MM):
    """X do arraste com o ímã do canto: 0 quando está a menos de `limite_mm` do canto, senão o X."""
    return 0.0 if abs(float(x0_mm)) < float(limite_mm) else float(x0_mm)


def posicao_encostada():
    """(X, Z) do "Encostar no Canto": zero nos dois eixos horizontais (o Y, altura, não muda)."""
    return 0.0, 0.0
