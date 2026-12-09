"""Janela própria do construtor de armário v2 (feature 023, T001/T005/T019/T021; RN-01, RN-02, RN-06, RN-07, D-01).

Abre uma **nova janela do sistema** pelo mesmo caminho do Editor de Paredes (`canvas2d.window.open_window`: duplica a
área 3D com `screen.area_dupli` e troca o tipo da nova área para Image Editor sem imagem), e não converte a Vista 3D
do usuário.

A sessão guarda ponteiros, o instantâneo do armário para o Cancelar, o desenho do preview dividido (frontal + corte
lateral) e o estado de interface da janela: os hits do último desenho, a **seleção** (uma ou várias peças), a aba ativa
e as opções Cotas / Mostrar Portas.

Sincronização com a cena (046): o editor relê o armário — não congela o estado da abertura. `assinatura` é a
impressão digital do estado vivo (spec, coleções, ajustes, objetos da cena e posição da raiz); `sincronizar`
compara com a última e, quando muda, adota o movimento, a duplicata e a remoção feitos fora (como `ajustes` —
e, para a divisão, tirando-a do spec — para o Gerar não desfazê-los) e redesenha. O handler de depsgraph só
levanta a bandeira `precisa_sincronizar`; quem escreve é o timer do modal — o handler nunca toca nos dados da cena.

Desde a Fase 7:

- os botões do painel **enfileiram** pedidos (`enfileirar`); o modal executa a fila e é quem escreve na cena (RN-02);
- o clique com Shift/Ctrl acumula peças e as ações em lote (mover, espelhar, apagar) valem para o conjunto (RN-06);
- a aba e o tamanho da janela ficam gravados **por cena**; ao abrir, a aba volta, e o tamanho é registrado para
  inspeção, porque o Blender expõe `Window.width/height` só como leitura (RN-07).
"""

import json

import bpy  # type: ignore
from bpy.app.handlers import persistent  # type: ignore

from ..canvas2d import window as canvas_window
from ..selection import component_select
from . import fila as fila_mod
from . import interacao
from . import preview as preview_mod
from . import selecao
from . import vaos as vaos_mod

MEMORIA_CHAVE = "caffmob_armario_v2_janela"
ABAS = ('ESTRUTURA', 'DIVISOES', 'GAVETAS', 'INTERNOS', 'PORTAS', 'DESLIZANTES', 'FUNDOS')
ABA_PADRAO = 'ESTRUTURA'
VISTAS = ('SPLIT', 'FRONTAL', 'LATERAL')
TEMAS = ('LIGHT', 'DARK')
DELTA_LOTE = 10.0           # mm por toque nas ações de mover
ARRASTE_MIN_PX = 3.0        # abaixo disso o clique continua sendo clique
PAPEIS_DIVISAO = ('DIVISORIA', 'PRATELEIRA')
MODOS_EDICAO = ('MOVER', 'REDIMENSIONAR', 'DUPLICAR')


class JanelaSessao:
    """Estado da janela própria do construtor."""

    def __init__(self):
        self.window_ptr = 0
        self.area_ptr = 0
        self.region_ptr = 0
        self.restore_area_type = None
        self._armario = None        # raiz viva; o desfazer do Blender invalida a referência
        self._armario_nome = ''
        self.snapshot = None
        self.aberto = False
        self.suja = False
        self.draw_handler = None
        self.fila = []
        self.hits = []              # retângulos das peças desenhados no preview, em pixels da região
        self.selecionado = None     # último item escolhido (compatibilidade com a barra de uma peça)
        self.selecionados = []      # itens escolhidos, na ordem do clique (RN-06)
        self.aba = ABA_PADRAO       # aba ativa da janela (persistida por cena, RN-07)
        self.mostrar_cotas = True
        self.mostrar_portas = True
        self.wireframe = False      # modo Arestas do editor em L (só os contornos, sem preenchimento)
        self.inline = False         # editor inline no 3D (sem janela própria): a sessão vive na
        # viewport e o modal é o do inline, não o da janela; `area_ptr` fica 0.
        self._inline_anterior = None  # assinatura do spec no tique anterior (debounce da regeneração)
        self._inline_gerada = None    # assinatura do spec da última regeneração ao vivo
        self.vista = 'SPLIT'        # SPLIT, FRONTAL ou LATERAL (toolbar do mockup)
        self.tema = 'LIGHT'         # LIGHT/DARK do preview (o chrome nativo segue o tema do Blender)
        self.apenas_laterais = False
        self.escala_frontal = 1.0
        self.escala_lateral = 1.0
        self.deslocamento_frontal = 0.0
        # Zoom e pan independentes por vista, do mockup (RF-PY-01..03): a escala calculada continua sendo a base de
        # encaixe; o zoom do usuário multiplica por cima e o pan desloca em pixels.
        self.zoom_frontal = 1.0
        self.zoom_lateral = 1.0
        self.pan_frontal = (0.0, 0.0)
        self.pan_lateral = (0.0, 0.0)
        # (029) Vistas de corte: a frontal sempre existe; planta, direita e esquerda entram e saem (RN-13).
        self.vistas_ativas = (interacao.VISTAS_OBRIGATORIA,)
        self.zoom_por_vista = {}
        self.pan_por_vista = {}
        self.vistas_rects = []      # [(vista, (x0, y0, x1, y1))] do último desenho, para o ponteiro
        self.edicao = None          # MOVER/REDIMENSIONAR/DUPLICAR em andamento (RF-03..RF-07)
        # Sincronização com a cena (046): impressão digital do estado vivo e bandeira do handler de depsgraph.
        self.assinatura = None      # {seção: texto} da última leitura; None até a primeira sincronização
        self.precisa_sincronizar = False
        self.sincronizando = False  # guarda de reentrância da sincronização
        self.tiques_desde_sync = 0  # tiques do timer do modal desde a última verificação
        self.duplicatas_descartadas = set()  # nomes das cópias recusadas na última sincronização (sem espaço)
        self.identidades_abertura = None  # {identidades} das peças do spec da abertura (097): a peça sem
        # objeto que já estava nele é fantasma (apagada fora antes de abrir); a que não estava é trabalho
        # novo desta sessão. None até a primeira sessão com instantâneo; vazio sem instantâneo.

    @property
    def armario_root(self):
        """Raiz do armário, resolvida de novo quando o desfazer do Blender derrubou a referência.

        Um Ctrl+Z (do Blender ou do botão da janela) reescreve os blocos de dados e invalida todo ponteiro `Object`
        guardado em Python: a janela inteira passava a levantar `ReferenceError: StructRNA of type Object has been
        removed` no desenho e nos operadores (achado da sessão gráfica de 2026-12-02). Guardar o nome e re-resolver
        pelo `bpy.data` mantém a sessão viva depois de desfazer e refazer.
        """
        objeto = self._armario
        if objeto is not None:
            try:
                objeto.name
                return objeto
            except ReferenceError:
                self._armario = None
        if self._armario_nome:
            self._armario = bpy.data.objects.get(self._armario_nome)
        return self._armario

    @armario_root.setter
    def armario_root(self, objeto):
        self._armario = objeto
        self._armario_nome = objeto.name if objeto is not None else ''


_sessao = [None]


def sessao():
    """Devolve a sessão ativa, ou None."""
    return _sessao[0]


def inline_ativo():
    """True quando o editor inline no 3D está aberto (sessão sem janela própria)."""
    s = _sessao[0]
    return s is not None and bool(getattr(s, 'inline', False))


def iniciar_sessao(s=None):
    """Define a sessão ativa. Se `s` for fornecido, usa esse objeto; caso contrário, cria um novo."""
    if s is not None:
        _sessao[0] = s
    else:
        _sessao[0] = JanelaSessao()
        _restaurar_estado(_sessao[0])
    # As identidades da abertura são as do instantâneo tomado na abertura (097): o instantâneo é refeito
    # quando a sincronização adota alguma coisa, então guardar as identidades aqui — e não as recalcular
    # do instantâneo atual — é o que distingue o trabalho novo desta sessão do fantasma.
    _identidades_abertura(_sessao[0])


def _identidades_abertura(s):
    """Identidades do spec da abertura, calculadas uma vez do instantâneo da abertura (097).

    O instantâneo é o da abertura enquanto a sincronização não o refaz (depois de adotar alguma coisa);
    calcular aqui — no início da sessão ou no início da primeira sincronização — garante que a base é a
    da abertura, e não a do estado já adotado. Sem instantâneo, devolve None e o preview e a sincronização
    mantêm o comportamento de antes.
    """
    if s is None:
        return None
    if s.identidades_abertura is None and s.snapshot:
        s.identidades_abertura = preview_mod.identidades_do_snapshot(s.snapshot)
    return s.identidades_abertura


def persistir_estado(s):
    """Guarda no `WindowManager` as vistas ativas (T038); nada vai para o `.blend`."""
    if s is None:
        return
    wm = getattr(bpy.context, 'window_manager', None)
    grupo = getattr(wm, 'btm_armario_sessao', None) if wm is not None else None
    if grupo is not None:
        grupo.vistas_ativas = ','.join(interacao.vistas_ativas(s))


def _restaurar_estado(s):
    wm = getattr(bpy.context, 'window_manager', None)
    grupo = getattr(wm, 'btm_armario_sessao', None) if wm is not None else None
    if grupo is not None and grupo.vistas_ativas:
        interacao.definir_vistas(s, tuple(grupo.vistas_ativas.split(',')))


def encerrar_sessao():
    desativar_sincronizacao()
    _sessao[0] = None


# Sincronização com a cena (046) -----------------------------------------------------------------------------------
#
# O editor lia o estado do armário só na abertura (o `snapshot`, que é o ponto de retorno do Cancelar) e o preview
# era puramente paramétrico (`build.pecas` do spec): mover ou duplicar uma prateleira na viewport não aparecia
# dentro do editor, e o Gerar seguinte apagava as duas mudanças (`build.gerar` começa com `limpar(root)`).
#
# O mecanismo tem três peças:
#
# 1. `assinatura_do_estado` — impressão digital do estado vivo, por seção (raiz, spec, divisões, gavetas,
#    internos, ajustes, cena). A comparação por seção diz o que mudou e evita reler tudo à toa.
# 2. `_ao_atualizar_depsgraph` — handler `depsgraph_update_post`: só levanta `precisa_sincronizar` quando a
#    atualização toca a raiz, a cena ou um filho do armário. Ele NUNCA escreve na cena: escrever dentro de um
#    handler de depsgraph é proibido pelo guia do projeto e seria o caminho para um loop. O `update.id` é o ID
#    avaliado (cópia do depsgraph): compara-se o `.original`. E a edição de propriedade sem callback de update
#    (ex.: `armario.largura = 900`) não marca o depsgraph — a sonda 046 provou que a atribuição via API
#    não gera NENHUMA atualização no depsgraph (lista de updates vazia mesmo após `view_layer.update()`).
#    Por isso a rede de segurança é conferir a assinatura a cada tique do timer (0,1 s): a edição aparece
#    no editor em no máximo um tique, com ou sem bandeira do handler.
# 3. `sincronizar` — roda no timer do modal (0,1 s, que já existia), na abertura e no operador manual. Ele lê,
#    adota e redesenha; a adoção é absoluta e idempotente (o ajuste passa a valer o deslocamento atual do
#    objeto, não um incremento), então a segunda leitura já não vê diferença — é isso que impede o loop
#    editor -> cena -> editor. Enquanto um gesto de edição está ativo (`s.edicao`), a sincronização adia tudo:
#    o gesto é dono da base das divisões até confirmar ou cancelar.
#
# A adoção escreve `ajustes` (e, para a divisão apagada, tira a divisão do spec) — o mecanismo que o Gerar já
# usa para reaplicar o arraste, a duplicata e a remoção do editor. Quando a adoção escreve alguma coisa, o
# instantâneo do Cancelar é refeito junto: o ponto de retorno acompanha a verdade da cena, então o Cancelar
# descarta só o que o editor fez e preserva o que o usuário fez fora. Sem isso, fechar sem confirmar apagaria
# a edição externa adotada. As edições de spec/coleções feitas fora (ex.: largura) aparecem na hora, mas o
# Cancelar ainda as reverte para o estado da abertura — é o contrato do Cancelar, e OK/Aplicar as mantêm.

# Conferir a assinatura a cada tique custa 0,2 ms (armário pequeno) a 1,0 ms (67 objetos) por chamada,
# medido no Blender 5.2.0 headless — 2 a 10 ms/s a 10 Hz, desprezível perto de um redesenho. Por isso o
# check é a cada tique (0,1 s) e não a cada 10: a edição de propriedade sem callback (que não marca o
# depsgraph) aparecia só depois de ~1 s; agora aparece no tique seguinte. Alternativa descartada: callbacks
# `update=` nas ~187 propriedades (só 1 tem hoje) — superfície grande, dispara em toda escrita programática
# (Gerar, desfazer, carregar arquivo) e não traz nada que o check por tique já não cubra. O anti-loop não
# muda: o check só compara; só há escrita quando a assinatura difere, e a adoção é absoluta e idempotente.
TIQUES_PARA_VERIFICAR = 1       # sem bandeira, o timer confere a assinatura a cada tique (0,1 s)
EPSILON_ADOCAO_M = 0.0005       # abaixo de 0,5 mm o deslocamento é ruído, não edição


def _numero(valor):
    """Float arredondado para a assinatura (o ruído de ponto flutuante não pode parecer edição)."""
    try:
        return round(float(valor), 6)
    except (TypeError, ValueError):
        return valor


def _texto(valor):
    """Texto estável de um valor para a assinatura; `default=str` cobre enums e vetores."""
    return json.dumps(valor, sort_keys=True, default=str)


def assinatura_do_estado(root):
    """{seção: texto} do estado vivo do armário; {} sem raiz ou sem o grupo do armário."""
    if root is None or getattr(root, 'btm_armario', None) is None:
        return {}
    from . import ops

    armario = root.btm_armario
    secoes = {
        'raiz': _texto({'nome': root.name, 'loc': [_numero(v) for v in root.location],
                        'rot': [_numero(v) for v in root.rotation_euler],
                        'esc': [_numero(v) for v in root.scale]}),
        'spec': _texto(ops._dados(root)),
        'divisoes': _texto(ops._itens(armario.divisoes, ops.CAMPOS_DIVISAO)),
        'gavetas': _texto(ops._itens(armario.gavetas, ops.CAMPOS_GAVETA)),
        'internos': _texto(ops._itens(armario.internos, ops.CAMPOS_INTERNO)),
        # 'duplicada' entrou em CAMPOS_AJUSTE (046): sem ela, o instantâneo do Cancelar perdia a duplicata
        # adotada e o Gerar seguinte a apagava. Instantâneos antigos não têm a chave e seguem válidos.
        'ajustes': _texto(ops._itens(armario.ajustes, ops.CAMPOS_AJUSTE)),
        'gerado': _texto(bool(armario.gerado)),
    }
    cena = []
    for filho in root.children:
        parte = getattr(filho, 'btm_armario_parte', None)
        if parte is None:
            continue
        cena.append({'nome': filho.name, 'uid': parte.uid or '', 'papel': parte.papel or '',
                     'origem': getattr(parte, 'origem', '') or '',
                     'loc': [_numero(v) for v in filho.location],
                     'esc': [_numero(v) for v in filho.scale]})
    secoes['cena'] = _texto(sorted(cena, key=lambda item: item['nome']))
    return secoes


@persistent
def _ao_atualizar_depsgraph(cena, depsgraph):
    """Só levanta a bandeira: a atualização tocou o armário da sessão? Nada aqui escreve na cena."""
    s = _sessao[0]
    if s is None:
        return
    try:
        raiz = s.armario_root
    except ReferenceError:
        return
    if raiz is None:
        return
    try:
        alvos = {raiz.as_pointer(), cena.as_pointer() if cena is not None else 0}
        alvos.update(filho.as_pointer() for filho in raiz.children)
    except ReferenceError:
        return
    for atualizacao in depsgraph.updates:
        try:
            # `update.id` é o ID avaliado (a cópia do depsgraph), com outro ponteiro: o original é o da cena.
            original = atualizacao.id.original
        except (AttributeError, ReferenceError):
            continue
        try:
            if original.as_pointer() in alvos:
                s.precisa_sincronizar = True
                return
        except (AttributeError, ReferenceError):
            continue


def ativar_sincronizacao():
    """Registra o handler de depsgraph (idempotente); chamado na abertura do editor."""
    if _ao_atualizar_depsgraph not in bpy.app.handlers.depsgraph_update_post:
        bpy.app.handlers.depsgraph_update_post.append(_ao_atualizar_depsgraph)


def desativar_sincronizacao():
    """Remove o handler (idempotente); chamado em todo fim de sessão e no `unregister()`."""
    if _ao_atualizar_depsgraph in bpy.app.handlers.depsgraph_update_post:
        bpy.app.handlers.depsgraph_update_post.remove(_ao_atualizar_depsgraph)


def _podar_selecao(s, root):
    """Tira da seleção as peças que não existem mais (divisão apagada fora); devolve quantas saíram."""
    if s is None or root is None:
        return 0
    from . import ops

    uids = {d.uid for d in ops.divisoes_do_armario(root.btm_armario)}
    _spec, pecas = preview_mod.estado_da_raiz(root, _identidades_abertura(s))
    nomes = {peca.get('nome') for peca in pecas}
    antes = len(s.selecionados)
    mantidos = []
    for item in s.selecionados:
        origem = (item or {}).get('origem_uid') or ''
        if origem:
            if origem in uids:
                mantidos.append(item)
        elif (item or {}).get('nome') in nomes:
            mantidos.append(item)
    s.selecionados = mantidos
    if s.selecionado is not None and s.selecionado not in mantidos:
        s.selecionado = mantidos[-1] if mantidos else None
    return antes - len(mantidos)


def _adotar_copia_divisao(divisoes, spec, alvo, posicao):
    """(lista, adotou): a cópia vira uma divisão nova no spec.

    Na posição da cópia quando cabe (sem sobrepor a vizinha e dentro do vão, na grade de 5 mm); senão,
    junto à original com a folga mínima (`FOLGA_MINIMA`, a mesma regra do gesto Duplicar do editor,
    que nasce ao lado da original em vez de no maior vão livre — a cópia feita fora no lugar, sobre
    a original, caía no meio do maior vão livre e aparecia "uma mais em cima", no topo). Sem lugar
    nos dois, não adota: quem chama conta a recusa (`_adotar_edicoes_externas` devolve os nomes) e o
    preview marca a cópia como descartada no Gerar — sem isso ela sumia em silêncio.
    """
    from . import vaos as vaos_mod

    _largura, altura = vaos_mod._regiao(divisoes, spec, alvo.vao)
    total = altura if alvo.eixo == vaos_mod.HORIZONTAL else _largura
    try:
        posicao = vaos_mod._encaixar(float(posicao), 0.0, float(total) - float(alvo.espessura))
        vaos_mod._conferir_lugar(divisoes, alvo.vao, alvo.eixo, posicao, alvo.espessura, total, "Divisão")
        nova = vaos_mod.Divisao(vaos_mod._uid(), alvo.eixo, alvo.vao, posicao, alvo.tipo, alvo.espessura,
                                alvo.recuo_tras, alvo.recuo_frente)
        return list(divisoes) + [nova], True
    except ValueError:
        pass
    novas, copia, _motivo = vaos_mod.duplicar(divisoes, alvo.uid, spec,
                                              distancia=vaos_mod.FOLGA_MINIMA)
    return novas, copia is not None


def _uid_estrutural(root, peca, indice):
    """Uid que o Gerar grava na peça (`build.gerar`, o mesmo de `preview._removida`)."""
    return f"{root.name}/{(peca.get('ferragem') or peca['papel'])}/{indice}"


def _objeto_da_peca(root, peca, indice):
    """O objeto da peça na cena (pelo uid estrutural ou pela origem), ou None.

    A correspondência é por uid/origem, e não pelo nome do spec: a segunda prateleira se chama
    \"Prateleira.001\" na cena e o nome do spec (\"Prateleira\") é o da primeira — exigir o nome fazia a
    peça rodada parecer apagada e a sincronização adotava a remoção dela (bug 052: a prateleira rodada
    fora do editor sumia do spec). A cópia herda uid e origem da original, então ela também vale aqui:
    para a pergunta \"a peça existe?\", a cópia conta como a peça presente.
    """
    uid = _uid_estrutural(root, peca, indice)
    origem = peca.get('origem_uid') or ''
    for filho in root.children:
        parte = getattr(filho, 'btm_armario_parte', None)
        if parte is None:
            continue
        if getattr(parte, 'uid', '') == uid:
            return filho
        if origem and getattr(parte, 'origem', '') == origem:
            return filho
    if not origem:
        # O uid estrutural é posicional: ao acrescentar uma divisão, o índice das peças seguintes muda e o
        # uid gravado na cena (da geração anterior) já não casa — a porta parecia apagada (097). O nome é
        # único entre as peças sem origem, então casa por (papel, nome).
        for filho in root.children:
            parte = getattr(filho, 'btm_armario_parte', None)
            if parte is not None and parte.papel == peca['papel'] and filho.name == peca['nome']:
                return filho
    return None


def _objeto_da_peca_existe(root, peca, indice):
    """O objeto da peça existe na cena, mesmo rodado (fora do mapa de chapas legíveis)?

    A correspondência só vê chapas legíveis: a peça rodada some do mapa e pareceria apagada. O uid
    estrutural e a origem não mudam com a rotação, então conferem-se nos filhos da raiz — sem exigir o
    nome do spec, que a cópia e a segunda peça não têm (bug 052).
    """
    return _objeto_da_peca(root, peca, indice) is not None


def _ajuste_da_peca_no_spec(root, peca, indice):
    """Ajuste gravado para esta peça do spec (uid + papel + nome do spec), ou None.

    O Gerar casa o ajuste por uid + papel + nome, e o objeto recriado se chama como o spec — por isso a
    chave inclui o nome do spec, e não o nome que o objeto tinha na cena (a cópia se chama "Prateleira.001").
    """
    armario = getattr(root, 'btm_armario', None)
    if armario is None:
        return None
    uid = _uid_estrutural(root, peca, indice)
    for ajuste in armario.ajustes:
        if ajuste.uid == uid and ajuste.papel == peca['papel'] and ajuste.nome == peca['nome']:
            return ajuste
    return None


def _adotar_remocao(root, peca, indice):
    """Marca a peça apagada fora como removida (o Gerar não a recria); devolve True quando escreveu.

    É o mesmo mecanismo do apagar dentro do editor (`aplicar_lote` APAGAR e o operador do menu): o ajuste
    fica gravado e o Gerar seguinte não recria a peça, e o preview já a esconde (`preview._removida`). Só
    vale para a peça que não é divisão — a divisão sai do spec (ver `_adotar_edicoes_externas`).
    """
    armario = getattr(root, 'btm_armario', None)
    if armario is None:
        return False
    ajuste = _ajuste_da_peca_no_spec(root, peca, indice)
    if ajuste is not None:
        if ajuste.removida:
            return False
        ajuste.removida = True
        return True
    ajuste = armario.ajustes.add()
    ajuste.uid = _uid_estrutural(root, peca, indice)
    ajuste.nome = peca['nome']
    ajuste.papel = peca['papel']
    ajuste.removida = True
    return True


def _vistos_na_assinatura(assinatura):
    """{origem_uid e uid estrutural} que a última leitura viu na cena.

    A remoção externa só é adotada para a peça que o editor já viu na cena: sem essa evidência, a peça sem
    objeto pode ser uma divisão acrescentada sem Gerar — ou apagada antes de abrir — e apagar a divisão do
    spec seria apagar o trabalho novo, não adotar uma remoção.
    """
    if not assinatura:
        return set()
    try:
        itens = json.loads(assinatura.get('cena', '[]'))
    except (TypeError, ValueError):
        return set()
    vistos = set()
    for item in itens or ():
        if not isinstance(item, dict):
            continue
        if item.get('origem'):
            vistos.add(item['origem'])
        if item.get('uid'):
            vistos.add(item['uid'])
    return vistos


def _na_abertura(peca, abertura):
    """A peça estava no spec da abertura (identidades do instantâneo da abertura, 097).

    A identidade é a mesma de `preview._identidade`: divisão pelo uid, o resto por (papel, nome). Sem
    `abertura` (sessão sem instantâneo), nada está nela — o comportamento é o de antes.
    """
    if not abertura:
        return False
    origem = peca.get('origem_uid') or ''
    if origem:
        return ('div', origem) in abertura
    return ('peca', peca.get('papel') or '', peca.get('nome') or '') in abertura


def _girar_externo(root, spec, divisoes, alvo, objeto):
    """Divisão girada fora do editor (ou None): a tábua rodada 90° troca de eixo (bug 052).

    A tábua rodada some do mapa de chapas legíveis, então a sincronização não a vê como principal — sem
    isto, o giro era ignorado e o Gerar seguinte desfazia o trabalho fora do editor. O eixo novo sai do
    eixo fino da tábua no referencial do armário: fino em X é divisória, fino em Z é prateleira (decisão
    12: o giro preserva a posição e a espessura — uid, tipo e recuos ficam). A posição nova é a da tábua
    na cena, no eixo novo, na grade de 5 mm e conferida como a do gesto Girar (`_conferir_lugar`): sem
    lugar, ou com o centro fora do vão, não gira — a peça fica como está, sem sumir (a remoção não é
    adotada: o objeto existe). A inclinação pequena (0,26 rad, 046) não gira: o eixo fino continua o
    mesmo. A tábua virada para a frente (fino em Y) não tem eixo no spec e também não gira.
    """
    from mathutils import Vector  # type: ignore

    eixo_atual = str(getattr(alvo, 'eixo', '') or '').upper()
    fino_local = (0.0, 0.0, 1.0) if eixo_atual != vaos_mod.VERTICAL else (1.0, 0.0, 0.0)
    try:
        relativa = root.matrix_world.inverted() @ objeto.matrix_world
        fino = relativa.to_3x3() @ Vector(fino_local)
        if fino.length < 1e-9:
            return None
        fino.normalize()
    except (AttributeError, ReferenceError, TypeError, ValueError):
        return None
    if abs(fino.x) >= 0.9:
        novo_eixo = vaos_mod.VERTICAL
    elif abs(fino.z) >= 0.9:
        novo_eixo = vaos_mod.HORIZONTAL
    else:
        return None
    if novo_eixo == eixo_atual:
        return None
    regioes = vaos_mod.regioes(divisoes, spec)
    regiao = regioes.get(alvo.vao)
    if regiao is None:
        return None
    reg_x, reg_z, reg_largura, reg_altura = regiao
    try:
        inversa = root.matrix_world.inverted()
        cantos = [inversa @ objeto.matrix_world @ Vector(c) for c in objeto.bound_box]
    except (AttributeError, ReferenceError, TypeError, ValueError):
        return None
    largura = float(getattr(spec, 'largura', 0.0) or 0.0)
    esq = float(getattr(spec, 'espessura_lateral', 0.0) or 0.0) if getattr(spec, 'lateral_esq_ativa', False) else 0.0
    inf = float(getattr(spec, 'espessura_base_inferior', 0.0) or 0.0) if getattr(spec, 'base_inf_ativa', False) else 0.0
    x_interno0 = -largura / 2.0 + esq
    if novo_eixo == vaos_mod.VERTICAL:
        total = float(reg_largura)
        origem_eixo = x_interno0 + float(reg_x)
        valores = [c.x * 1000.0 for c in cantos]
    else:
        total = float(reg_altura)
        origem_eixo = float(inf) + float(reg_z)
        valores = [c.z * 1000.0 for c in cantos]
    espessura = float(alvo.espessura)
    # A caixa vem da matriz (float): arredondar antes da grade, senão 277,5 vira 277,4999... e a grade de
    # 5 mm cai para 275 em vez de 280 (o mesmo 280 do `trocar_eixo`, que parte do spec exato).
    posicao = round(min(valores) - origem_eixo, 3)
    centro = round((min(valores) + max(valores)) / 2.0 - origem_eixo, 3)
    if centro < -1e-6 or centro > total + 1e-6:
        return None
    posicao = vaos_mod._encaixar(posicao, 0.0, max(0.0, total - espessura))
    try:
        restante = [d for d in divisoes if d.uid != alvo.uid]
        vaos_mod._conferir_lugar(restante, alvo.vao, novo_eixo, posicao, espessura, total, "Divisão")
    except ValueError:
        return None
    return vaos_mod.Divisao(alvo.uid, novo_eixo, alvo.vao, posicao, alvo.tipo, espessura,
                            alvo.recuo_tras, alvo.recuo_frente)


def _adotar_edicoes_externas(root, vistos=frozenset(), abertura=None):
    """Adota no spec/`ajustes` o movimento, a duplicata e a remoção feitos fora do editor.

    Devolve (posições, duplicatas, remoções, restaurações, recusadas), onde recusadas são os nomes das cópias
    que não couberam em lugar nenhum. Só a peça principal de cada peça do spec é
    adotada — a cópia extra nunca ganha ajuste próprio (o Gerar não a acharia pelo nome e o ajuste viraria
    lixo). As peças aqui são as do spec puro (`build.pecas`): a lista mesclada do preview traz as cópias
    como peças e inverteria principal e extra. O valor é absoluto: o ajuste passa a ser o deslocamento atual
    do objeto, então mover a peça de volta a zero zera o ajuste e a leitura seguinte já não vê diferença.

    A duplicata de divisória/prateleira vira uma divisão nova no spec (a cópia ao lado não cabe: a prateleira
    tem a largura cheia do vão); a das outras peças usa o `registrar_duplicata` de sempre, que o Gerar recria
    ao lado da original. A duplicata sem espaço não é adotada — nem na posição da cópia nem no maior vão
    livre — e volta na lista de recusadas: o Gerar seguinte apaga a cópia, mas o usuário já foi avisado (o
    preview a marca e o operador manual avisa). Adotar sem espaço criaria spec inválido (sobreposição, que
    `vaos._conferir_lugar` proíbe) — o mesmo caso que o Duplicar do editor recusa com mensagem.

    A remoção é o simétrico da duplicata: a peça do spec sem objeto na cena, que o editor já viu na cena
    (`vistos`, da assinatura anterior) OU que já estava no spec da abertura (`abertura`, as identidades do
    instantâneo da abertura), foi apagada fora — a divisão sai do spec (a prateleira some da lista
    de divisões, como se apagada na aba Divisões) e a peça que não é divisão ganha `ajuste.removida` (o mesmo
    do apagar dentro do editor). A divisão sai do spec, e não só do ajuste, porque as prateleiras se chamam
    todas "Prateleira": o ajuste casa por nome e o Gerar renomeia a recriada ("Prateleira", "Prateleira.001"),
    então apagar as duas pelo ajuste deixava uma voltar (sonda 2026-12-05). Sem a segunda condição, a peça
    apagada antes de abrir nunca era adotada: na primeira sincronização `vistos` é vazio e a assinatura
    gravada já não tem a peça, então o fantasma ficava no spec para sempre e o preview o desenhava (097) —
    o editor mostrava prateleiras que não existem na cena nem no outliner. A peça sem objeto que NÃO está
    na abertura é trabalho novo desta sessão (a prateleira acabada de acrescentar, ainda sem Gerar) e não é
    adotada. Limite honesto: a divisão acrescentada numa sessão anterior, sem Gerar por recusa de validação,
    e salva assim, também está na abertura — ela é adotada como remoção na próxima abertura; o trabalho novo
    só está protegido dentro da sessão em que foi criado. A peça rodada não conta como apagada (o objeto
    existe, fora do mapa de chapas legíveis) e a peça que o editor nunca viu não é adotada. Quando a peça
    existe na cena, uma remoção adotada antes é desfeita (o desfazer trouxe a peça de volta).
    """
    from . import build
    from . import ops
    from . import validar as validar_mod
    from . import vaos as vaos_mod

    armario = root.btm_armario
    if not armario.gerado:
        return 0, 0, 0, 0, []
    spec = ops.spec_do_armario(root)
    divisoes = ops.divisoes_do_armario(armario)
    pecas = build.pecas(spec, divisoes, ops.gavetas_do_armario(armario), ops.internos_do_armario(armario))
    pares, _orfaos = preview_mod.correspondencias_da_cena(root, pecas)
    posicoes = duplicatas = remocoes = restauradas = 0
    descartadas = []
    divisoes_novas = None
    divisoes_mudaram = False
    for indice, (_peca, principal, extras) in enumerate(pares):
        if (_peca.get('ferragem') or '') not in ('', 'NENHUMA'):
            continue
        origem = _peca.get('origem_uid') or ''
        uid = _uid_estrutural(root, _peca, indice)
        if principal is None:
            # Peça do spec sem objeto na cena: apagada fora do editor — adota a remoção, salvo se o objeto
            # existir fora do mapa de chapas legíveis (peça rodada) ou se o editor nunca a viu na cena.
            objeto = _objeto_da_peca(root, _peca, indice)
            if objeto is not None:
                # A peça existe, mas rodada: o giro de 90° vira troca de eixo (a prateleira rodada vira
                # divisória, e vice-versa), com a posição lida da tábua — sem isto o giro era ignorado e o
                # Gerar seguinte desfazia o trabalho fora do editor (bug 052).
                if origem:
                    base = divisoes_novas if divisoes_novas is not None else divisoes
                    alvo = next((d for d in base if d.uid == origem), None)
                    if alvo is not None:
                        girada = _girar_externo(root, spec, base, alvo, objeto)
                        if girada is not None:
                            if divisoes_novas is None:
                                divisoes_novas = list(divisoes)
                            divisoes_novas = [girada if d.uid == girada.uid else d
                                              for d in divisoes_novas]
                            divisoes_mudaram = True
                            posicoes += 1
                continue
            if _peca.get('papel') in validar_mod.PAPEIS_BASE:
                # A base é mandada por `base_tipo`: apagar o objeto fora do editor não tira a peça
                # do spec, então a remoção não é adotada — e uma remoção adotada antes é desfeita,
                # para o Gerar seguinte recriar a peça. Sem isto, apagar o rodapé fora deixava a
                # faixa sumida do preview para sempre (o Gerar não a recriava) com o GEO-001
                # persistindo — o estado do vídeo a partir de ~70 s. Só mudar o `base_tipo` tira
                # a base do armário; as demais peças seguem o caminho de adoção abaixo.
                ajuste = _ajuste_da_peca_no_spec(root, _peca, indice)
                if ajuste is not None and ajuste.removida:
                    ajuste.removida = False
                    restauradas += 1
                continue
            if origem not in vistos and uid not in vistos and not _na_abertura(_peca, abertura):
                continue
            if origem:
                if divisoes_novas is None:
                    divisoes_novas = list(divisoes)
                antes = len(divisoes_novas)
                divisoes_novas = [d for d in divisoes_novas if d.uid != origem]
                if len(divisoes_novas) != antes:
                    divisoes_mudaram = True
                    remocoes += 1
            elif _adotar_remocao(root, _peca, indice):
                remocoes += 1
            continue
        # A peça existe na cena: uma remoção adotada antes não vale mais (o desfazer trouxe a peça de volta).
        for ajuste in armario.ajustes:
            if ajuste.uid == uid and ajuste.papel == _peca['papel'] and ajuste.removida:
                ajuste.removida = False
                restauradas += 1
        dx, dy, dz = (float(v) for v in principal.location)
        espelho = bool(principal.scale.x < 0.0)
        if abs(dx) > EPSILON_ADOCAO_M or abs(dy) > EPSILON_ADOCAO_M or abs(dz) > EPSILON_ADOCAO_M or espelho:
            ajuste = _ajuste_de(root, principal)
            if ajuste is not None and (abs(float(ajuste.dx) - dx) > EPSILON_ADOCAO_M
                                       or abs(float(ajuste.dy) - dy) > EPSILON_ADOCAO_M
                                       or abs(float(ajuste.dz) - dz) > EPSILON_ADOCAO_M
                                       or bool(ajuste.espelho_x) != espelho):
                ajuste.dx, ajuste.dy, ajuste.dz = dx, dy, dz
                ajuste.espelho_x = espelho
                ajuste.removida = False
                posicoes += 1
        else:
            # O objeto voltou ao lugar (ou o Gerar o devolveu para dentro) e o ajuste velho ficou: sem
            # isto, o próximo Gerar reaplica o ajuste e empurra a peça para fora de novo. É o caso que o
            # docstring desta função já prometia ("mover a peça de volta a zero zera o ajuste"). A busca
            # é sem criar (`_ajuste_da_peca`): sem ajuste guardado, não há nada para zerar.
            ajuste = build._ajuste_da_peca(root, principal)
            if ajuste is not None and (abs(float(ajuste.dx)) > EPSILON_ADOCAO_M
                                       or abs(float(ajuste.dy)) > EPSILON_ADOCAO_M
                                       or abs(float(ajuste.dz)) > EPSILON_ADOCAO_M
                                       or bool(ajuste.espelho_x)):
                ajuste.dx, ajuste.dy, ajuste.dz = 0.0, 0.0, 0.0
                ajuste.espelho_x = False
                posicoes += 1
        if extras:
            origem = getattr(principal.btm_armario_parte, 'origem', '') or ''
            alvo = next((d for d in divisoes if d.uid == origem), None)
            if alvo is not None:
                # A cópia é a duplicata gravada (`ajuste.duplicada`): o Gerar a recria a cada geração e
                # adotá-la como divisão nova multiplicaria a divisão (+1 a cada Gerar+sync, bug 091) — a
                # duplicata já está registrada, então ela fica como cópia e não vira divisão. Sem o ajuste,
                # a cópia feita fora vira divisão nova, como antes.
                ajuste = build._ajuste_da_peca(root, principal)
                if ajuste is not None and ajuste.duplicada:
                    continue
                if divisoes_novas is None:
                    divisoes_novas = list(divisoes)
                for extra in extras:
                    # Posição da cópia ao longo do eixo da peça, relativa à original (mm).
                    if alvo.eixo == vaos_mod.HORIZONTAL:
                        delta = (extra.location.z - principal.location.z) * 1000.0
                    else:
                        delta = (extra.location.x - principal.location.x) * 1000.0
                    if abs(delta) <= EPSILON_ADOCAO_M * 1000.0:
                        # Cópia no lugar (sobre a original): nasce junto a ela, com a folga mínima —
                        # no maior vão livre ela aparecia "uma mais em cima", no topo (bug 050).
                        novas, copia, _motivo = vaos_mod.duplicar(
                            divisoes_novas, alvo.uid, spec, distancia=vaos_mod.FOLGA_MINIMA)
                        adotou = copia is not None
                    else:
                        novas, adotou = _adotar_copia_divisao(divisoes_novas, spec, alvo,
                                                              float(alvo.posicao) + delta)
                    if adotou:
                        divisoes_novas = novas
                        divisoes_mudaram = True
                        duplicatas += 1
                    else:
                        # Sem lugar nem na posição da cópia nem junto à original: a cópia não entra no
                        # spec e o Gerar seguinte a apaga — quem chama conta a recusa para avisar antes.
                        descartadas.append(extra.name)
            else:
                ajuste = _ajuste_de(root, principal)
                if ajuste is not None and not ajuste.duplicada:
                    ajuste.duplicada = True
                    duplicatas += 1
    if divisoes_mudaram:
        # Escreve pela bandeira, e não pelo tamanho: adotar uma duplicata (+1) e uma remoção (−1) na mesma
        # leitura deixa o tamanho igual, mas o conteúdo mudou.
        ops.gravar_divisoes(armario, divisoes_novas)
    return posicoes, duplicatas, remocoes, restauradas, descartadas


def sincronizar(s, forcar=False):
    """(mudou, info): relê o armário da cena e traz o editor para o estado atual.

    Sem `forcar`, só roda quando o handler levantou a bandeira ou a cada `TIQUES_PARA_VERIFICAR` tiques do timer
    (a rede de segurança para a atualização que o handler não viu). Com um gesto de edição ativo, adia: devolve
    `(False, {'adiado': True})` sem tocar em nada. A adoção escreve `ajustes` e, quando escreve, refaz o
    instantâneo do Cancelar para o ponto de retorno acompanhar a cena (ver o cabeçalho desta seção).
    O `info` traz também `duplicatas_descartadas` (quantas cópias sem espaço foram recusadas) e os nomes delas.
    """
    if s is None:
        return False, {}
    if s.sincronizando:
        return False, {}
    s.tiques_desde_sync += 1
    if not forcar and not s.precisa_sincronizar and s.tiques_desde_sync < TIQUES_PARA_VERIFICAR:
        return False, {}
    s.tiques_desde_sync = 0
    s.precisa_sincronizar = False
    root = s.armario_root
    if root is None:
        return False, {}
    _identidades_abertura(s)  # a base é o instantâneo da abertura, antes de qualquer adoção (097)
    atual = assinatura_do_estado(root)
    if not atual:
        return False, {}
    if s.assinatura is not None and atual == s.assinatura:
        return False, {}
    mudancas = sorted(secao for secao in atual if s.assinatura is None or atual[secao] != s.assinatura[secao])
    if s.edicao is not None:
        return False, {'adiado': True, 'secoes': mudancas}
    s.sincronizando = True
    try:
        posicoes, duplicatas, remocoes, restauradas, descartadas = _adotar_edicoes_externas(
            root, _vistos_na_assinatura(s.assinatura), s.identidades_abertura)
        # As recusadas são trocadas a cada leitura (e não acumuladas): a cópia que ganhou lugar some da lista
        # na sincronização seguinte, e a apagada pelo Gerar também. O preview lê este conjunto para marcar.
        s.duplicatas_descartadas = set(descartadas)
        podadas = _podar_selecao(s, root)
        if posicoes or duplicatas or remocoes or restauradas:
            # A adoção escreveu: o ponto de retorno do Cancelar passa a incluir a edição externa, para o fechar
            # sem confirmar não apagá-la. As edições do próprio editor não passam por aqui — o ajuste delas já
            # existe quando a sincronização lê — então o Cancelar continua revertendo só o que o editor fez.
            from . import ops

            novo = ops.snapshot_de(root)
            s.snapshot = novo
            root.btm_armario.snapshot = novo
        s.assinatura = assinatura_do_estado(root)
    finally:
        s.sincronizando = False
    _redesenhar()
    return True, {'secoes': mudancas, 'posicoes_adotadas': posicoes, 'duplicatas_adotadas': duplicatas,
                  'remocoes_adotadas': remocoes, 'remocoes_restauradas': restauradas,
                  'duplicatas_descartadas': len(descartadas),
                  'duplicatas_descartadas_nomes': sorted(descartadas),
                  'selecao_podada': podadas}


def janela_existe(context=None):
    """True quando uma janela própria do construtor está aberta **de verdade**.

    O ponteiro da área não basta: quando o usuário fecha a janela pelo botão do sistema, o Blender não devolve evento
    ao modal e a sessão fica pendurada com `area_ptr` preenchido. Enquanto isso, o `poll` de abrir recusava para
    sempre — era o estado bugado de "abrir, fechar, clicar de novo e nada acontecer" (028, item 2). Aqui a área é
    conferida na cena, então sessão órfã conta como janela fechada.
    """
    s = _sessao[0]
    if s is None or s.area_ptr == 0:
        return False
    return canvas_window.window_alive(context if context is not None else bpy.context, s)


def descartar_sessao_morta(context=None):
    """Esquece a sessão cuja janela não existe mais; devolve True quando havia uma órfã.

    A sessão inline não é órfã: ela vive sem janela de propósito (o editor é o painel do 3D) —
    descartá-la aqui mataria o editor inline a cada abertura da janela.
    """
    s = _sessao[0]
    if s is None or getattr(s, 'inline', False) or janela_existe(context):
        return False
    encerrar_sessao()
    return True


def _area_da_sessao():
    """(janela, área, região) da sessão, ou (None, None, None)."""
    return canvas_window.editor_area(bpy.context, _sessao[0])


def _desenhar_preview():
    """Callback do draw handler: desenha o preview quando a área existe."""
    s = _sessao[0]
    if s is None or s.area_ptr == 0:
        return
    _janela, area, region = _area_da_sessao()
    if area is None or region is None:
        return
    preview_mod.desenhar_preview(region, s.armario_root, area, s)
    from . import menu as menu_mod

    menu_mod.desenhar_sobreposicoes(region, s)


def open_editor(context, s):
    """Abre a janela própria do construtor. Devolve (janela, área, região) ou levanta RuntimeError."""
    alvo = "O Construtor de Armários precisa de uma janela do Blender aberta."
    janela, area, region = canvas_window.open_window(context, s, alvo)
    space = area.spaces.active
    try:
        s.draw_handler = space.draw_handler_add(_desenhar_preview, (), 'WINDOW', 'POST_PIXEL')
    except (RuntimeError, AttributeError):
        s.draw_handler = None
    aplicar_memoria(context.scene, s)
    focar_categoria(context, s)
    gravar_memoria(context.scene, s, janela)
    # Sincronização (046): o handler ao vivo passa a valer e a primeira leitura estabelece a linha de base —
    # inclusive adotando o que já mudou fora antes de abrir (a prateleira movida na viewport, a duplicata).
    ativar_sincronizacao()
    sincronizar(s, forcar=True)
    return janela, area, region


def focar_categoria(context, s):
    """Põe a região lateral na aba do construtor; só funciona depois do primeiro desenho (por isso o retry no timer)."""
    from . import panel_window

    _janela, area, _region = canvas_window.editor_area(context, s)
    if area is None:
        return False
    return canvas_window.focus_tab(area, panel_window.CATEGORIA)


# Memória por cena (RN-07, T021) -----------------------------------------------------------------------------------

def _memoria(scene):
    """Dicionário gravado na cena (ou vazio); só aceita os campos conhecidos."""
    dados = scene.get(MEMORIA_CHAVE) if scene is not None else None
    if dados is None:
        return {}
    try:                                     # o IDProperty da cena não é `dict`, mas tem as mesmas chaves
        return {chave: dados[chave] for chave in dados.keys()}
    except (AttributeError, TypeError, KeyError):
        return {}


def ler_memoria(scene):
    """{'aba', 'largura', 'altura'} gravados na cena; campos ausentes não aparecem."""
    dados = _memoria(scene)
    memoria = {}
    if dados.get('aba') in ABAS:
        memoria['aba'] = dados['aba']
    for campo in ('largura', 'altura'):
        valor = dados.get(campo)
        if isinstance(valor, int) and valor > 0:
            memoria[campo] = valor
    return memoria


def gravar_memoria(scene, s, janela=None):
    """Grava a aba ativa e, quando há janela, o tamanho atual — por cena."""
    if scene is None or s is None:
        return {}
    dados = {'aba': s.aba if s.aba in ABAS else ABA_PADRAO}
    janela = janela if janela is not None else _janela_da_area(s)
    if janela is not None:
        try:
            dados['largura'] = int(janela.width)
            dados['altura'] = int(janela.height)
        except (AttributeError, TypeError, ValueError):
            pass
    scene[MEMORIA_CHAVE] = dados
    return dados


def _janela_da_area(s):
    janela, _area, _region = canvas_window.editor_area(bpy.context, s)
    return janela


def aplicar_memoria(scene, s):
    """Devolve a aba gravada na cena (Estrutura quando não há histórico)."""
    if s is None:
        return ABA_PADRAO
    s.aba = ler_memoria(scene).get('aba', ABA_PADRAO)
    return s.aba


def definir_aba(context, s, aba):
    """Troca a aba ativa, redesenha e grava a escolha na cena."""
    if s is None or aba not in ABAS:
        return False
    s.aba = aba
    gravar_memoria(context.scene, s)
    _janela, area, _region = _area_da_sessao()
    if area is not None:
        area.tag_redraw()
    return True


# Seleção (RN-06, T020) ---------------------------------------------------------------------------------------------

def selecionar_no_ponto(context, s, mouse_x, mouse_y, acumular=False, componente=None):
    """Atualiza a seleção com o clique; devolve o item escolhido ou None (fora do desenho / sobre o painel).

    Com a seleção por componente ligada, o clique inscreve os descendentes do componente na sessão e destaca todos
    (RN-12); o item clicado continua sendo o ativo. Alt+clique passa `componente=False` e isenta a peça.
    """
    _janela, area, region = canvas_window.editor_area(context, s)
    if area is None or region is None:
        return None
    if not (region.x <= mouse_x < region.x + region.width and region.y <= mouse_y < region.y + region.height):
        return None
    if canvas_window.over_side_panel(area, mouse_x, mouse_y):
        return None
    itens = selecao.aplicar_clique(s.hits, mouse_x - region.x, mouse_y - region.y, s.selecionados,
                                   acumular=acumular)
    escolhido = itens[-1] if itens else None
    if componente is None:
        componente = bool(getattr(getattr(context, 'scene', None), 'btm_component_select', False))
    if escolhido is not None and componente and not acumular:
        itens = component_select.expandir_componente(s.hits, escolhido)
    s.selecionados = itens
    s.selecionado = escolhido if escolhido in itens else (itens[-1] if itens else None)
    # RF-PY-04: a peça escolhida leva para a aba coerente com o tipo dela (divisória -> Divisões, porta -> Portas).
    if s.selecionado is not None:
        aba = interacao.aba_do_papel(s.selecionado.get('papel'))
        if aba is not None:
            s.aba = aba
    area.tag_redraw()
    return s.selecionado


def vistas_da_sessao(s):
    """Vistas ligadas na sessão, sempre com a frontal (RN-13)."""
    return interacao.vistas_ativas(s) if s is not None else (interacao.VISTAS_OBRIGATORIA,)


def definir_atalho_de_vista(s, atalho):
    """Atalho da toolbar (SPLIT/FRONTAL/LATERAL) para o conjunto de vistas (data-delta §3)."""
    if s is None:
        return (interacao.VISTAS_OBRIGATORIA,)
    s.vista = atalho if atalho in VISTAS else 'SPLIT'
    ativas = interacao.atalho_de_vista(s, s.vista)
    persistir_estado(s)
    return ativas


def alternar_vista(s, vista):
    """Liga/desliga planta baixa, corte direito e corte esquerdo; a frontal não sai (RN-13)."""
    if s is None:
        return (interacao.VISTAS_OBRIGATORIA,)
    ativas = interacao.alternar_vista(s, vista)
    persistir_estado(s)
    return ativas


def vista_do_ponteiro(s, mouse_x, mouse_y=None):
    """Vista sob o ponteiro, lida dos retângulos do último desenho; sem desenho, a frontal."""
    if s is None:
        return interacao.VISTAS_OBRIGATORIA
    rects = getattr(s, 'vistas_rects', ()) or ()
    return interacao.vista_no_ponto(rects, mouse_x, mouse_y) or interacao.VISTAS_OBRIGATORIA


def _coordenada_do_mouse(event):
    """(x, y) do evento em coordenadas da região da janela."""
    _janela, _area, region = _area_da_sessao()
    if region is None:
        return float(event.mouse_x), float(event.mouse_y)
    return float(event.mouse_x - region.x), float(event.mouse_y - region.y)


def aplicar_zoom(s, mouse_x, mouse_y, passos):
    """Roda do mouse: muda o zoom **só** da vista sob o ponteiro (RF-PY-01) e devolve o zoom novo."""
    if s is None:
        return 0.0
    vista = vista_do_ponteiro(s, mouse_x, mouse_y)
    valor = interacao.definir_zoom(s, vista, interacao.zoom_atual(interacao.zoom_da_vista(s, vista), passos))
    _janela, area, _region = _area_da_sessao()
    if area is not None:
        area.tag_redraw()
    return valor


def aplicar_pan(s, x0, y0, x1, y1, mouse_y=None):
    """Arraste com o botão central: desloca a cena da vista sob o ponteiro, sem tocar nas peças (RF-PY-02)."""
    if s is None:
        return
    vista = vista_do_ponteiro(s, x1, y1 if mouse_y is None else mouse_y)
    px, py = interacao.pan_da_vista(s, vista)
    interacao.definir_pan(s, vista, (interacao.pan_atual(px, x1 - x0), interacao.pan_atual(py, y1 - y0)))
    _janela, area, _region = _area_da_sessao()
    if area is not None:
        area.tag_redraw()


def _mapa_da_estrutura(root):
    """({nome: uid da divisória/prateleira}, motivo) das chapas do armário (RN-11, D-01)."""
    if root is None or getattr(root, 'btm_armario', None) is None:
        return {}, ''
    from . import ops

    return vaos_mod.resolver_por_origem(ops.descritores_das_pecas(root), ops.divisoes_do_armario(root.btm_armario))


def uid_selecionado(s):
    """uid da divisória/prateleira do armário correspondente à peça escolhida no preview, ou ''.

    O `uid` da chapa na cena é estrutural (`raiz/PAPEL/índice`) e nunca casou com o `uid` da linha do armário — foi
    o defeito que fazia a cota responder "Selecione uma divisória" com a peça escolhida. A ligação é o campo `origem`
    (RN-11); armário antigo, sem ele, cai na ordem das chapas do mesmo papel. A peça ativa do clique é tentada
    primeiro, para a ação do conjunto valer uma vez pela peça escolhida.

    A origem vem do hit do preview quando há (bug 043): duas prateleiras têm o mesmo nome ("Prateleira") e o mapa por
    nome sempre devolvia a primeira — apagar a segunda apagava a primeira, e a cota mostrava os vãos da primeira.
    """
    if s is None or s.armario_root is None:
        return ''
    uids = {d.uid for d in _divisoes_do_armario(s.armario_root)}
    for item in [s.selecionado] + list(s.selecionados or ()):
        origem = (item or {}).get('origem_uid') or ''
        if origem and origem in uids:
            return origem
        # Origem presente mas fora do spec: a seleção é obsoleta (a divisão sumiu) e o mapa por nome resolveria
        # para OUTRA prateleira — o Girar aparecia, mas para a peça errada (047). Sem origem, o mapa por nome
        # continua valendo (seleção por nome, armário antigo).
        if origem:
            continue
    mapa, _motivo = _mapa_da_estrutura(s.armario_root)
    # Só os itens sem origem usam o mapa por nome: o item com origem obsoleta já foi descartado acima e o nome
    # dele ("Prateleira") resolveria para a primeira prateleira do armário — a peça errada (047).
    sem_origem = [item for item in (s.selecionados or ()) if not (item or {}).get('origem_uid')]
    nomes = [item.get('nome') for item in sem_origem if item.get('nome')]
    ativo = (s.selecionado or {}).get('nome') if not (s.selecionado or {}).get('origem_uid') else None
    if ativo in nomes:
        nomes.remove(ativo)
        nomes.insert(0, ativo)
    for nome in nomes:
        if nome in mapa:
            return mapa[nome]
    return ''


def recusa_da_selecao(root, s):
    """Mensagem específica quando a peça escolhida não tem mais linha na estrutura (RN-11); '' quando há."""
    if root is None or s is None:
        return ''
    nomes = {item.get('nome') for item in (s.selecionados or ()) if item.get('nome')}
    if not nomes:
        return ''
    mapa, motivo = _mapa_da_estrutura(root)
    if nomes & set(mapa):
        return ''
    from ..data.i18n import tr

    return motivo or tr("Seleção desatualizada: nenhuma peça da seleção corresponde à estrutura do armário")


def ressincronizar_porta(s, root):
    """Depois de restaurar um instantâneo, o botão Portas volta a refletir a porta real (091).

    Sem isto, desligar a porta e Cancelar deixava o rótulo "Off" com a porta ligada (o flag da sessão
    não voltava) e a marca `porta_off_tipo` velha.
    """
    if s is None or root is None:
        return
    armario = root.btm_armario
    ativa = bool(getattr(armario, 'porta_ativa', False) or getattr(armario, 'deslizante_ativa', False))
    s.mostrar_portas = ativa
    if ativa:
        armario.porta_off_tipo = 'NENHUMA'


def portas_do_armario(armario):
    """True quando o armário tem porta para ligar/desligar (bug 043, 091).

    O botão "Portas: On/Off" desativa a porta de verdade (091): OFF esconde e tira do orçamento, ON
    traz de volta a mesma porta. O botão fica habilitado com a porta ativa OU com uma porta desligada
    por ele (`porta_off_tipo`); sem porta nenhuma no armário ele continua desabilitado, para o "On"
    nunca mentir sobre uma porta que não existe.
    """
    if armario is None:
        return False
    if getattr(armario, 'porta_ativa', False) or getattr(armario, 'deslizante_ativa', False):
        return True
    return getattr(armario, 'porta_off_tipo', 'NENHUMA') != 'NENHUMA'


def alternar_porta(root):
    """Liga/desliga a porta do armário (091): devolve True com a porta ligada.

    OFF não apaga: só desliga o flag (`porta_ativa`/`deslizante_ativa`) e guarda o tipo em
    `porta_off_tipo` — o projeto da porta (folhas, dobradiça, sentido) continua no armário e o Gerar
    seguinte tira a porta da cena e do orçamento. ON religa o mesmo tipo. Quem chama gera de novo
    para a cena acompanhar. A folha apagada de verdade continua apagada até a ação explícita (048):
    ligar a porta é a ação explícita que a restaura.
    """
    armario = root.btm_armario
    if bool(getattr(armario, 'porta_ativa', False)) or bool(getattr(armario, 'deslizante_ativa', False)):
        armario.porta_off_tipo = 'DESLIZANTE' if bool(armario.deslizante_ativa) else 'GIRO'
        armario.porta_ativa = False
        armario.deslizante_ativa = False
        return False
    if getattr(armario, 'porta_off_tipo', 'NENHUMA') == 'DESLIZANTE':
        armario.deslizante_ativa = True
    else:
        armario.porta_ativa = True
    armario.porta_off_tipo = 'NENHUMA'
    return True


def definir_selecao(s, itens):
    """Define a seleção direto pelos itens (usado pelos testes e pelo operador de seleção)."""
    s.selecionados = [item for item in itens or () if item]
    s.selecionado = s.selecionados[-1] if s.selecionados else None
    return s.selecionados


def objetos_da_selecao(root, s):
    """Objetos das peças da seleção; divisória/prateleira sem linha correspondente fica de fora (RN-11).

    A linha é resolvida por `parte.origem` (com o fallback de ordem de `vaos.resolver_por_origem`), não pelo nome
    nem pelo índice da chapa, que erravam quando a ordem das peças mudava.
    """
    if root is None or s is None:
        return []
    mapa, _motivo = _mapa_da_estrutura(root)
    # A origem do hit vale primeiro (bug 043): a segunda prateleira é "Prateleira.001" na cena e o nome do preview
    # ("Prateleira") nunca a alcançava — o arraste e o lote pegavam a primeira prateleira no lugar da clicada.
    por_origem = {uid: nome for nome, uid in mapa.items()}
    nomes = set()
    for item in s.selecionados:
        origem = item.get('origem_uid') or ''
        if origem and origem in por_origem:
            nomes.add(por_origem[origem])
        elif item.get('nome'):
            nomes.add(item.get('nome'))
    if not nomes:
        # Sem clique na previa, vale a selecao da cena: e o que o botao direito do viewport enxerga
        # (o menu de contexto nao passa pelo clique da previa).
        import bpy as _bpy
        nomes = {obj.name for obj in (getattr(_bpy.context, "selected_objects", None) or ())
                 if getattr(obj, "parent", None) is root}
    alvos = []
    for filho in root.children:
        parte = getattr(filho, 'btm_armario_parte', None)
        if parte is None or filho.name not in nomes:
            continue
        if parte.papel in PAPEIS_DIVISAO and filho.name not in mapa:
            continue
        alvos.append(filho)
    return alvos


def _ajuste_de(root, obj):
    """Ajuste gravado no armário para a peça, criando-o na primeira edição (chave uid + papel + nome)."""
    armario = getattr(root, 'btm_armario', None)
    if armario is None:
        return None
    parte = obj.btm_armario_parte
    for ajuste in armario.ajustes:
        if ajuste.uid == parte.uid and ajuste.papel == parte.papel and ajuste.nome == obj.name:
            return ajuste
    ajuste = armario.ajustes.add()
    ajuste.uid, ajuste.nome, ajuste.papel = parte.uid, obj.name, parte.papel
    return ajuste


def deslocamento_da_copia(root, obj, folga_mm=20.0):
    """Deslocamento em X (metros) que deixa a cópia **ao lado** da peça, sem encostar; `None` quando não cabe.

    BUG-20261204-CHOC: a cópia nascia com 20 mm fixos em X, ou seja, praticamente **sobre** a peça original (duas
    prateleiras na mesma posição), e podia sair do vão. Agora ela anda a própria largura mais a folga, para o lado
    direito ou, se não couber, para o esquerdo; sem lugar dos dois lados, o Duplicar recusa.
    """
    from mathutils import Vector  # type: ignore
    from .spec import largura_interna
    from . import ops
    if root is None or obj is None or getattr(obj, 'type', '') != 'MESH':
        return None
    spec = ops.spec_do_armario(root)
    try:
        matriz = root.matrix_world.inverted() @ obj.matrix_world
    except (ValueError, ReferenceError):
        return None
    cantos = [(matriz @ Vector(canto)) * 1000.0 for canto in obj.bound_box]      # mm, no referencial do armário
    esquerda, direita = min(c.x for c in cantos), max(c.x for c in cantos)
    largura = direita - esquerda
    meia = largura_interna(spec) / 2.0
    passo = largura + float(folga_mm)
    if direita + passo <= meia + 1e-6:                 # cabe à direita
        return passo / 1000.0
    if esquerda - passo >= -meia - 1e-6:               # cabe à esquerda
        return -passo / 1000.0
    return None


def pode_duplicar(root, obj, folga_mm=20.0):
    """Cabe uma segunda peça inteira ao lado desta, dentro do vão interno?"""
    return deslocamento_da_copia(root, obj, folga_mm) is not None


def registrar_movimento(root, obj, dx_mm, dz_mm, dy_mm=0.0):
    """Grava no armário o deslocamento já aplicado ao objeto (arraste), para o Gerar reaplicar.

    O arraste chega em **milímetros** (a escala da prévia é mm por pixel) e o ajuste é um campo de distância do
    Blender, que guarda **metros** — o mesmo referencial da `location` das peças. Gravar milímetro no campo de
    distância punha a peça a 21 m de distância no Gerar seguinte (BUG-20261204-AJST: prateleira a 157 m de altura).
    """
    if root is None or obj is None:
        return False
    ajuste = _ajuste_de(root, obj)
    if ajuste is None:
        return False
    ajuste.removida = False
    ajuste.dx += float(dx_mm) * 0.001
    ajuste.dy += float(dy_mm) * 0.001
    ajuste.dz += float(dz_mm) * 0.001
    return True


def registrar_duplicata(root, obj):
    """Marca a peça duplicada para o Gerar recriar a cópia depois de regenerar o spec."""
    if root is None or obj is None:
        return False
    ajuste = _ajuste_de(root, obj)
    if ajuste is None:
        return False
    ajuste.duplicada = True
    return True


def aplicar_lote(root, s, acao, delta=DELTA_LOTE):
    """Aplica mover / espelhar / apagar à seleção e devolve quantas peças mudaram (RN-06).

    Mover desloca em X/Z, espelhar inverte o eixo X no lugar e apagar remove o objeto. Cada alteração fica gravada
    em `Armário v2.ajustes`, então o **Gerar** recria as peças e reaplica o ajuste (T020); Cancelar restaura o
    instantâneo com a coleção de ajustes junto. O `delta` chega em milímetros (o operador o rotula "Passo (mm)")
    e a `location` e o ajuste guardam metros: sem a conversão, um toque de 10 mm jogava a peça 10 m para longe
    do armário (bug 043/006, mesmo cheiro do BUG-20261204-AJST).
    """
    alvos = objetos_da_selecao(root, s)
    if not alvos:
        raise ValueError("Nenhuma peça selecionada")
    if acao in ('MOVER_ESQ', 'MOVER_DIR', 'MOVER_CIMA', 'MOVER_BAIXO'):
        sinal = -1.0 if acao in ('MOVER_ESQ', 'MOVER_BAIXO') else 1.0
        eixo = 2 if acao in ('MOVER_CIMA', 'MOVER_BAIXO') else 0
        campo = 'dz' if eixo == 2 else 'dx'
        for obj in alvos:
            passo = sinal * abs(delta) * 0.001      # mm -> m, como em `registrar_movimento`
            obj.location[eixo] += passo
            ajuste = _ajuste_de(root, obj)
            if ajuste is not None:
                ajuste.removida = False
                setattr(ajuste, campo, getattr(ajuste, campo) + passo)
    elif acao == 'ESPELHAR':
        # Reflexo em torno do centro do módulo (x = 0), não do pivô do objeto: peças fora do centro (portas,
        # ferragens com deslocamento) precisam trocar de lado, e isso é loc.x = −loc.x com scale.x = −scale.x.
        for obj in alvos:
            obj.location.x = -obj.location.x
            obj.scale.x *= -1.0
            ajuste = _ajuste_de(root, obj)
            if ajuste is not None:
                ajuste.espelho_x = obj.scale.x < 0.0
    elif acao == 'APAGAR':
        for obj in alvos:
            ajuste = _ajuste_de(root, obj)
            if ajuste is not None:
                ajuste.removida = True
            # A malha da peça apagada vira órfã se ficar (o mesmo que o Gerar já faz no ramo
            # `removida`): remove junto quando ninguém mais a usa.
            malha = obj.data if obj.type == 'MESH' else None
            bpy.data.objects.remove(obj, do_unlink=True)
            if malha is not None and malha.users == 0:
                bpy.data.meshes.remove(malha)
        s.selecionados = []
        s.selecionado = None
    else:
        raise ValueError(f"Ação em lote desconhecida: {acao}")
    s.suja = True
    return len(alvos)


# Edição pelo núcleo (029, T016/T018) ------------------------------------------------------------------------------

def spec_da_sessao(s):
    """Spec do armário da sessão."""
    from . import ops

    return ops.spec_do_armario(s.armario_root)


def _divisoes_do_armario(root):
    from . import ops

    return ops.divisoes_do_armario(root.btm_armario)


def _gravar_divisoes(root, divisoes):
    from . import ops

    ops.gravar_divisoes(root.btm_armario, divisoes)


def _redesenhar():
    _janela, area, _region = _area_da_sessao()
    if area is not None:
        area.tag_redraw()


def cota_no_ponto(s, x, y):
    """Campo do spec (LARGURA/ALTURA/PROFUNDIDADE/MEDIDA_A/MEDIDA_B) da cota sob o ponto da previa, ou ''.

    A regua e clicavel como no mockup: clicar na cota abre o popup de medida com o eixo ja escolhido.
    """
    if s is None:
        return ''
    for item in getattr(s, 'cotas', ()) or ():
        x0, y0, x1, y1 = item.get('rect') or (0.0, 0.0, 0.0, 0.0)
        if x0 <= x <= x1 and y0 <= y <= y1:
            return item.get('campo') or ''
    return ''


def iniciar_edicao(s, modo, uid=None):
    """(ok, motivo): começa MOVER/REDIMENSIONAR/DUPLICAR na peça escolhida (RN-05, RN-08, RN-10)."""
    if s is None or s.armario_root is None or modo not in MODOS_EDICAO:
        return False, ''
    uid = uid or uid_selecionado(s)
    if not uid:
        return False, ''
    root = s.armario_root
    base = _divisoes_do_armario(root)
    if modo == 'DUPLICAR':
        novas, copia, motivo = vaos_mod.duplicar(base, uid, spec_da_sessao(s), distancia=0.0)
        if copia is None:
            return False, motivo
        _gravar_divisoes(root, novas)
        s.edicao = {'modo': modo, 'uid': copia.uid, 'original': uid, 'valor': 0.0, 'campo': '',
                    'base': novas, 'antes': base, 'lado': 'dir'}
    else:
        s.edicao = {'modo': modo, 'uid': uid, 'valor': 0.0, 'campo': '', 'base': base, 'antes': base,
                    'lado': 'dir'}
        alvo = next((d for d in base if d.uid == uid), None)
        if alvo is not None:
            s.edicao['valor'] = float(alvo.espessura) if modo == 'REDIMENSIONAR' else 0.0
    s.suja = True
    _redesenhar()
    return True, ''


def _aplicar_edicao(s, novas, valor):
    """Grava as divisões do modo corrente e o valor exibido no campo inline.

    A lista de partida (`edicao['base']`) não muda: o arraste e o número digitado são sempre absolutos em relação ao
    início do gesto, e não se acumulam a cada movimento do mouse. Espessura fora da faixa aceita (6–25 mm, decisão
    11) recusa o passo sem gravar nada (bug 043: antes a persistência só aceita 6/15/18/25 mm).
    """
    try:
        _gravar_divisoes(s.armario_root, novas)
    except ValueError as erro:
        return False, str(erro)
    s.edicao['valor'] = round(float(valor), 3)
    s.suja = True
    _redesenhar()
    return True, ''


def editar_por_delta(s, delta_mm):
    """(ok, motivo): arraste do modo corrente — MOVER desloca, REDIMENSIONAR estica, DUPLICAR afasta (RN-03)."""
    ed = getattr(s, 'edicao', None)
    if not ed or s.armario_root is None:
        return False, ''
    espec = spec_da_sessao(s)
    if ed['modo'] == 'MOVER':
        novas, movida, motivo = vaos_mod.mover(ed['base'], espec, ed['uid'], float(delta_mm))
        if movida is None:
            return False, motivo
        if abs(float(delta_mm)) >= 1e-9:
            ed['lado'] = ('esq', 'baixo') if float(delta_mm) < 0.0 else ('dir', 'cima')
        distancias = interacao.distancias_adjacentes(novas, espec, ed['uid'])
        valor = min(distancias.values()) if distancias else 0.0
        # P5: o valor inline é a distância até a vizinha mais próxima — o lado dela fica gravado para
        # o rótulo dizer a referência (sem ele o número mudava de referência sem avisar).
        ed['lado_min'] = min(distancias, key=distancias.get) if distancias else ''
        return _aplicar_edicao(s, novas, valor)
    if ed['modo'] == 'REDIMENSIONAR':
        novas, nova, motivo = vaos_mod.redimensionar(ed['base'], espec, ed['uid'], float(delta_mm))
        if nova is None:
            return False, motivo
        return _aplicar_edicao(s, novas, nova.espessura)
    alvo = next((d for d in ed['base'] if d.uid == ed['uid']), None)
    original = next((d for d in ed['base'] if d.uid == ed.get('original')), None)
    if alvo is None or original is None:
        return False, ''
    total = max(0.0, round(float(ed['valor']) + float(delta_mm), 3))
    inicio = float(original.posicao) + float(original.espessura)
    novas, movida, motivo = vaos_mod.mover(ed['base'], espec, ed['uid'], inicio + total - float(alvo.posicao))
    if movida is None:
        return False, motivo
    return _aplicar_edicao(s, novas, movida.posicao - inicio)


def editar_por_valor(s, valor):
    """(ok, motivo): número digitado no campo inline, absoluto no modo corrente (RN-05, RN-08, RN-10)."""
    ed = getattr(s, 'edicao', None)
    if not ed or s.armario_root is None:
        return False, ''
    valor = float(valor)
    if ed['modo'] == 'REDIMENSIONAR':
        novas, nova, motivo = vaos_mod.redimensionar(ed['base'], spec_da_sessao(s), ed['uid'], valor=valor)
        if nova is None:
            return False, motivo
        return _aplicar_edicao(s, novas, nova.espessura)
    if ed['modo'] == 'DUPLICAR':
        return editar_por_delta(s, valor - float(ed['valor']))
    alvo = next((d for d in ed['base'] if d.uid == ed['uid']), None)
    if alvo is None:
        return False, ''
    espec = spec_da_sessao(s)
    distancias = interacao.distancias_adjacentes(ed['base'], espec, ed['uid'])
    lado = ed.get('lado') or 'dir'
    if lado not in distancias:
        lado = next(iter(distancias), '')
    if not lado:
        return False, ''
    if lado in ('esq', 'baixo'):
        destino = float(alvo.posicao) - distancias[lado] + valor
    else:
        destino = float(alvo.posicao) + distancias[lado] - valor
    return editar_por_delta(s, destino - float(alvo.posicao))


def digitar_valor(s, texto):
    """Digita um caractere no campo inline do modo corrente e aplica na hora."""
    ed = getattr(s, 'edicao', None)
    if not ed or texto not in '0123456789.':
        return False
    campo = (str(ed.get('campo') or '') + texto)[:8]
    if campo in ('.',):
        return False
    ed['campo'] = campo
    try:
        numero = float(campo)
    except ValueError:
        return False
    editar_por_valor(s, numero)
    return True


def apagar_digito(s):
    """Apaga o último caractere do campo inline."""
    ed = getattr(s, 'edicao', None)
    if not ed or not ed.get('campo'):
        return False
    ed['campo'] = str(ed['campo'])[:-1]
    _redesenhar()
    return True


def encerrar_edicao(s, context=None, confirmar=True):
    """(ok, avisos): solta/Enter confirma num passo de desfazer; Esc volta ao estado de partida (RN-02)."""
    ed = getattr(s, 'edicao', None)
    if not ed or s is None or s.armario_root is None:
        return True, ()
    root = s.armario_root
    s.edicao = None
    if not confirmar:
        _gravar_divisoes(root, ed['antes'])
        s.suja = True
        _redesenhar()
        return True, ()
    avisos = ()
    if root.btm_armario.gerado:
        from . import ops

        gerou, avisos = ops.gerar_armario(root, context)
        if not gerou:
            _gravar_divisoes(root, ed['antes'])
            s.suja = True
            _redesenhar()
            return False, tuple(avisos)
    s.suja = True
    try:
        bpy.ops.ed.undo_push(message="Armário: editar peça")
    except RuntimeError:
        pass
    _redesenhar()
    return True, avisos


# Fila de pedidos (RN-02, T019) -------------------------------------------------------------------------------------

def enfileirar(s, acao):
    """Acrescenta uma ação (callable ou (idname, kwargs)) à fila da sessão."""
    if s is not None:
        fila_mod.enfileirar(s.fila, acao)
        s.suja = True
    return acao


def _executar_pedido(acao):
    """Executa um pedido da fila: callable direto ou operador `grupo.nome` do `bpy.ops`."""
    if callable(acao):
        return acao()
    idname, kwargs = acao
    grupo, nome = idname.split('.', 1)
    return getattr(getattr(bpy.ops, grupo), nome)(**(kwargs or {}))


def processar_fila(s, executar=None):
    """Executa as ações enfileiradas e devolve a lista de avisos."""
    if s is None:
        return []
    return fila_mod.processar(s.fila, executar or _executar_pedido)


def close_window(s):
    """Fecha a janela própria e restaura o tipo da área (via timer, fora do modal)."""
    if s is None or s.area_ptr == 0:
        return
    if s.draw_handler is not None:
        try:
            for window in bpy.context.window_manager.windows:
                for area in window.screen.areas:
                    if area.as_pointer() == s.area_ptr:
                        space = area.spaces.active
                        space.draw_handler_remove(s.draw_handler, 'WINDOW')
                        break
        except (RuntimeError, AttributeError):
            pass
        s.draw_handler = None
    canvas_window.close_later(s.window_ptr, s.area_ptr, s.restore_area_type)


def janela_ativa(context, s):
    """A área do editor ainda existe (o usuário pode ter fechado a janela do sistema)."""
    return canvas_window.window_alive(context, s)


def register():
    """Nenhuma classe para registrar; mantido para compatibilidade com _MODULES."""
    pass


def unregister():
    """Nenhuma classe para desregistrar; o handler de sincronização é removido aqui (regra da casa)."""
    desativar_sincronizacao()
