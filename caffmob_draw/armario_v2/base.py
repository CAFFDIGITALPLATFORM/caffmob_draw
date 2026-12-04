"""Base do modulo: rodape, pes niveladores, rodizios ou suspenso (spec 1.1).

Python puro, em milimetros. A base fica **abaixo de z = 0** do armario: o corpo continua comecando em 0, entao a
peca que muda de altura e so o pe do movel, nao a caixaria inteira.

- RODAPE: chapa de MDF recuada da frente (rodape_recuo), no comprimento interno e com a altura da base;
- SUSPENSO: dois sarrafos de 18 x 80 mm na face de tras, no topo, para fixar na parede;
- PES e RODIZIO: nao sao chapa, vao para a lista de ferragens (BOM) com a quantidade e a altura.
"""

NENHUMA, RODAPE, PES, RODIZIO, SUSPENSO = 'NENHUMA', 'RODAPE', 'PES', 'RODIZIO', 'SUSPENSO'

ITEM_BASE = [(NENHUMA, "Sem base", ""), (RODAPE, "Rodape em MDF", ""),
             (PES, "Pes niveladores", ""), (RODIZIO, "Rodizios", ""),
             (SUSPENSO, "Suspenso (sarrafo na parede)", "")]

ALTURA_PADRAO = {NENHUMA: 0.0, RODAPE: 100.0, PES: 100.0, RODIZIO: 50.0, SUSPENSO: 0.0}
ESPESSURA_RODAPE = 15.0
ESPESSURA_SARRAFO = 18.0
ALTURA_SARRAFO = 80.0


def codigo(spec):
    """Tipo de base do spec, em maiusculas; vazio conta como NENHUMA."""
    return str(getattr(spec, 'base_tipo', '') or NENHUMA).upper()


def altura(spec):
    """Altura da base em milimetros: a do spec quando informada, senao o padrao do tipo."""
    tipo = codigo(spec)
    if tipo == NENHUMA:
        return 0.0
    return float(getattr(spec, 'base_altura', 0.0) or ALTURA_PADRAO.get(tipo, 0.0))


def pecas(spec, x0, x1, y_frente, y_tras, altura_modulo, x_interno0, dir_):
    """[dict] das pecas de chapa da base (rodape e sarrafos), no referencial do armario.

    x0 e x1 sao as bordas externas, y_frente e y_tras as faces de frente e de tras, altura_modulo o topo
    do corpo e dir_ a espessura da lateral direita. A base fica abaixo de z = 0.
    """
    tipo = codigo(spec)
    h = altura(spec)
    saida = []
    if tipo == RODAPE and h > 0.0:
        recuo = float(getattr(spec, 'rodape_recuo', 0.0) or 0.0)
        # Espessura parametrizada (032, Pacote E): 15 mm no módulo, 18 mm na peça avulsa do catálogo.
        t = float(getattr(spec, 'rodape_espessura', 0.0) or ESPESSURA_RODAPE)
        saida.append({'papel': 'RODAPE', 'nome': 'Rodape',
                      'box': ((x_interno0, y_frente + recuo, -h), (x1 - dir_, y_frente + recuo + t, 0.0)),
                      'espessura': t})
    if tipo == SUSPENSO:
        t = ESPESSURA_SARRAFO
        topo = altura_modulo
        for indice in range(2):
            # dois sarrafos na face de tras, um no topo e outro 200 mm abaixo, para pendurar na parede
            z1 = topo - indice * 200.0
            saida.append({'papel': 'SARRAFO_SUS', 'nome': f"Sarrafo de fixacao {indice + 1}",
                          'box': ((x_interno0, y_tras - t, z1 - ALTURA_SARRAFO), (x1 - dir_, y_tras, z1)),
                          'espessura': t})
    return saida


def itens(spec):
    """[dict] de BOM da base: pes niveladores e rodizios (nao sao chapa)."""
    tipo = codigo(spec)
    h = altura(spec)
    if tipo == PES:
        quantidade = int(getattr(spec, 'pes_quantidade', 4) or 4)
        return [{'code': 'PE_NIVELADOR', 'name': f"Pe nivelador {h:g} mm", 'quantity': quantidade, 'unit': 'un'}]
    if tipo == RODIZIO:
        trava = "com trava" if bool(getattr(spec, 'rodizio_trava', False)) else "sem trava"
        return [{'code': 'RODIZIO', 'name': f"Rodizio {h:g} mm ({trava})", 'quantity': 4, 'unit': 'un'}]
    return []
