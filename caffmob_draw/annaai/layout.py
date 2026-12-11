"""Layout da janela Controle Remoto / AnnaAi no design da Biblioteca. Python puro.

Mesma direção visual da Biblioteca CAFF MOBI (`library_panel/style.py`): página
creme, cartões claros, texto café, laranja de ação e teal de estado. Aqui só
se calcula ONDE cada coisa fica — lista de elementos com retângulo, linhas de
texto já quebradas na largura certa (nada cortado) e ids clicáveis. Quem
desenha é `desenho.py` (GPU); quem clica é o modal em `janela.py`. A medição
de texto é injetada (`medir(texto, tamanho) -> largura`), então o layout é
testável sem Blender: centro ocupado, texto dentro do cartão, botão dentro da
janela.

Coordenadas finais: pixels da região, origem embaixo à esquerda (o padrão do
desenho POST_PIXEL). Internamente monta-se de cima para baixo e converte no fim.
"""

CABECALHO_H = 54.0
MARGEM = 20.0
LARGURA_MAX = 1020.0
ESPACO = 14.0
PAD_CARTAO = 16.0
BOTAO_H = 30.0
CAMPO_H = 30.0
ENTRADA_H = 58.0          # linha da pergunta da AnnaAi, fixa embaixo

TITULO, CORPO, PEQUENO, MINI = 14.0, 12.0, 11.0, 10.0


def quebrar(texto, tamanho, largura_max, medir):
    """Quebra por palavra (e por caractere em palavra maior que a largura)."""
    linhas = []
    for paragrafo in str(texto or "").split("\n"):
        atual = ""
        for palavra in paragrafo.split():
            tentativa = f"{atual} {palavra}".strip()
            if not atual or medir(tentativa, tamanho) <= largura_max:
                atual = tentativa
                continue
            linhas.append(atual)
            atual = palavra
            while medir(atual, tamanho) > largura_max and len(atual) > 1:
                corte = len(atual)
                while corte > 1 and medir(atual[:corte], tamanho) > largura_max:
                    corte -= 1
                linhas.append(atual[:corte])
                atual = atual[corte:]
        linhas.append(atual)
    return linhas


def _altura_linhas(linhas, tamanho):
    return len(linhas) * tamanho * 1.4


class _Tela:
    def __init__(self, largura, altura, escala, medir):
        self.largura = float(largura)
        self.altura = float(altura)
        self.s = float(escala) if escala else 1.0
        self.medir = medir
        self.elementos = []

    def add(self, tipo, elemento_id, x, y_topo, w, h, fixo=False, **extra):
        elemento = {"id": elemento_id, "tipo": tipo, "x": x, "y_topo": y_topo,
                    "w": w, "h": h, "fixo": fixo}
        elemento.update(extra)
        self.elementos.append(elemento)
        return elemento

    def texto(self, elemento_id, x, y_topo, w, texto, tamanho, cor="TEXT", fixo=False):
        tamanho_px = tamanho * self.s
        linhas = quebrar(texto, tamanho_px, w, self.medir)
        altura = _altura_linhas(linhas, tamanho_px)
        self.add("texto", elemento_id, x, y_topo, w, altura, fixo=fixo,
                 linhas=linhas, tamanho=tamanho_px, cor=cor)
        return altura

    def botao(self, elemento_id, x, y_topo, w, rotulo, estilo="neutro", fixo=False):
        self.add("botao", elemento_id, x, y_topo, w, BOTAO_H * self.s, fixo=fixo,
                 rotulo=rotulo, estilo=estilo)
        return BOTAO_H * self.s

    def campo(self, elemento_id, x, y_topo, w, texto, placeholder, focado,
              mascarado=False, fixo=False):
        exibido = "•" * len(texto) if mascarado and texto else texto
        self.add("campo", elemento_id, x, y_topo, w, CAMPO_H * self.s, fixo=fixo,
                 texto=exibido, placeholder=placeholder, focado=bool(focado))
        return CAMPO_H * self.s

    def cartao(self, x, y_topo, w, titulo, montar_conteudo, destaque=False):
        """Cartão claro com título; `montar_conteudo(x, y, w)` devolve o y final."""
        inicio = len(self.elementos)
        pad = PAD_CARTAO * self.s
        y = y_topo + pad
        y += self.texto(f"titulo:{titulo}", x + pad, y, w - 2 * pad, titulo, TITULO)
        y += 8 * self.s
        y = montar_conteudo(x + pad, y, w - 2 * pad)
        altura = (y - y_topo) + pad
        self.elementos.insert(inicio, {
            "id": f"cartao:{titulo}", "tipo": "cartao", "x": x, "y_topo": y_topo,
            "w": w, "h": altura, "fixo": False, "destaque": destaque})
        return y_topo + altura


def _cabecalho(tela, aba):
    s = tela.s
    altura = CABECALHO_H * s
    tela.add("cabecalho", "cabecalho", 0, 0, tela.largura, altura, fixo=True)
    x = MARGEM * s
    tela.add("logo", "logo", x, (altura - 22 * s) / 2, 22 * s, 22 * s, fixo=True)
    x += 30 * s
    titulo = "CAFFMob Draw"
    largura_titulo = tela.medir(titulo, 15 * s)
    tela.add("texto", "titulo-janela", x, (altura - 15 * s * 1.4) / 2,
             largura_titulo + 4, 15 * s * 1.4, fixo=True,
             linhas=[titulo], tamanho=15 * s, cor="TEXT")
    x += largura_titulo + 24 * s
    for aba_id, rotulo in (("mcp", "Controle Remoto"), ("annaai", "AnnaAi")):
        largura_aba = tela.medir(rotulo, CORPO * s) + 28 * s
        tela.add("aba", f"aba:{aba_id}", x, (altura - 32 * s) / 2, largura_aba, 32 * s,
                 fixo=True, rotulo=rotulo, ativa=(aba == aba_id))
        x += largura_aba + 8 * s
    tela.add("botao", "fechar", tela.largura - MARGEM * s - 32 * s,
             (altura - 32 * s) / 2, 32 * s, 32 * s, fixo=True,
             rotulo="✕", estilo="icone")
    return altura


# Aba Controle Remoto -----------------------------------------------------------------------------------

def _cartao_servidor(tela, dados, x, y, w):
    s = tela.s

    def conteudo(cx, cy, cw):
        cor_ponto = "SUCCESS" if dados["ligado"] else "TEXT_SUBTLE"
        tela.add("ponto", "ponto-servidor", cx, cy + 3 * s, 10 * s, 10 * s, cor=cor_ponto)
        estado = (f"Ligado em {dados['endereco']}" if dados["ligado"] else "Desligado")
        cy += tela.texto("estado-servidor", cx + 18 * s, cy, cw - 18 * s, estado, CORPO)
        cy += 10 * s
        if not dados["prefs_ok"]:
            cy += tela.texto("prefs-indisponiveis", cx, cy, cw,
                             "Preferências do addon indisponíveis nesta instalação. "
                             "Reative o addon em Editar > Preferências > Extensões.",
                             PEQUENO, cor="ERROR")
            return cy
        rotulo = "Desligar servidor" if dados["ligado"] else "Ligar servidor"
        cy += tela.botao("mcp-toggle", cx, cy, min(cw, 200 * s), rotulo,
                         estilo="neutro" if dados["ligado"] else "primario")
        cy += 10 * s
        cy += tela.texto("rotulo-porta", cx, cy, cw, "Porta (TCP local, 127.0.0.1)",
                         PEQUENO, cor="TEXT_MUTED")
        cy += 4 * s
        largura_campo = min(cw * 0.45, 150 * s)
        tela.campo("campo-porta", cx, cy, largura_campo, dados["porta_texto"],
                   "9877", dados["foco"] == "campo-porta")
        tela.botao("mcp-porta-livre", cx + largura_campo + 8 * s, cy,
                   min(cw - largura_campo - 8 * s, 170 * s), "Usar porta livre")
        cy += CAMPO_H * s + 12 * s
        cy += tela.texto("aviso-servidor", cx, cy, cw,
                         "Ligado, qualquer programa neste computador pode executar código "
                         "Python dentro do Blender — ligue só enquanto for usar.",
                         PEQUENO, cor="TEXT_MUTED")
        return cy

    return tela.cartao(x, y, w, "Servidor MCP", conteudo)


def _cartao_conexoes(tela, dados, x, y, w):
    s = tela.s

    def conteudo(cx, cy, cw):
        if not dados["conexoes"]:
            cy += tela.texto("sem-conexao", cx, cy, cw, "Nenhuma conexão ativa.",
                             CORPO, cor="TEXT_MUTED")
            return cy
        for indice, conexao in enumerate(dados["conexoes"]):
            tela.add("ponto", f"ponto-conexao-{indice}", cx, cy + 3 * s, 10 * s, 10 * s,
                     cor="SUCCESS")
            cy += tela.texto(f"conexao-{indice}", cx + 18 * s, cy, cw - 18 * s,
                             conexao, CORPO)
            cy += 4 * s
        return cy - 4 * s

    return tela.cartao(x, y, w, "Conexões ativas", conteudo)


def _cartao_instrucoes(tela, dados, x, y, w):
    s = tela.s

    def conteudo(cx, cy, cw):
        cy += tela.texto("texto-instrucoes", cx, cy, cw,
                         "Para um agente externo (Claude Code, Codex...) operar o Blender, "
                         "copie as instruções de conexão e cole no agente. A AnnaAi, na aba "
                         "ao lado, já conversa e controla sem precisar disso.",
                         PEQUENO, cor="TEXT_MUTED")
        cy += 10 * s
        cy += tela.botao("mcp-copiar-instrucoes", cx, cy, min(cw, 210 * s),
                         "Copiar instruções")
        return cy

    return tela.cartao(x, y, w, "Instruções para o agente", conteudo)


def _cartao_ferramentas(tela, dados, x, y, w):
    s = tela.s
    ferramentas = dados["ferramentas"]

    def conteudo(cx, cy, cw):
        for nome, descricao in ferramentas:
            cy += tela.texto(f"ferramenta-nome:{nome}", cx, cy, cw, nome, PEQUENO,
                             cor="ACCENT")
            cy += tela.texto(f"ferramenta-desc:{nome}", cx, cy, cw, descricao, MINI,
                             cor="TEXT_MUTED")
            cy += 7 * s
        return cy - 7 * s

    return tela.cartao(x, y, w, f"Ferramentas MCP ({len(ferramentas)})", conteudo)


def _cartao_prompt(tela, dados, x, y, w):
    s = tela.s

    def conteudo(cx, cy, cw):
        cy += tela.texto("texto-prompt", cx, cy, cw,
                         "Código Python (caminho 'execute' do MCP) ou JSON de ferramenta. "
                         "Para pedir em linguagem natural, use a aba AnnaAi.",
                         PEQUENO, cor="TEXT_MUTED")
        cy += 10 * s
        largura_chip = (cw - 8 * s) / 2
        tela.add("chip", "prompt-modo:PYTHON", cx, cy, largura_chip, 28 * s,
                 rotulo="Código Python", ativa=dados["modo_prompt"] == "PYTHON")
        tela.add("chip", "prompt-modo:FERRAMENTA", cx + largura_chip + 8 * s, cy,
                 largura_chip, 28 * s, rotulo="Ferramenta (JSON)",
                 ativa=dados["modo_prompt"] == "FERRAMENTA")
        cy += 28 * s + 8 * s
        placeholder = ("ex.: print(len(bpy.data.objects))" if dados["modo_prompt"] == "PYTHON"
                       else 'ex.: {"name": "listar_paredes", "arguments": {}}')
        tela.campo("campo-prompt", cx, cy, cw, dados["prompt_texto"], placeholder,
                   dados["foco"] == "campo-prompt")
        cy += CAMPO_H * s + 8 * s
        cy += tela.botao("mcp-executar-prompt", cx, cy, min(cw, 160 * s), "Executar",
                         estilo="primario")
        resultado = (dados["resultado"] or "").strip()
        if resultado:
            cy += 12 * s
            cy += tela.texto("rotulo-resultado", cx, cy, cw, "Resultado", PEQUENO,
                             cor="TEXT_MUTED")
            cy += 4 * s
            linhas = quebrar(resultado, MINI * s, cw, tela.medir)
            mostradas = linhas[:16]
            if len(linhas) > 16:
                mostradas = mostradas + [f"… (+{len(linhas) - 16} linhas)"]
            altura = _altura_linhas(mostradas, MINI * s)
            tela.add("texto", "resultado-prompt", cx, cy, cw, altura,
                     linhas=mostradas, tamanho=MINI * s, cor="TEXT")
            cy += altura
        return cy

    return tela.cartao(x, y, w, "Prompt direto", conteudo)


def _conteudo_mcp(tela, dados, x, y, w):
    s = tela.s
    if w >= 780 * s:
        coluna = (w - ESPACO * s) / 2
        y_esq = _cartao_servidor(tela, dados, x, y, coluna)
        y_esq = _cartao_conexoes(tela, dados, x, y_esq + ESPACO * s, coluna)
        y_esq = _cartao_instrucoes(tela, dados, x, y_esq + ESPACO * s, coluna)
        x_dir = x + coluna + ESPACO * s
        y_dir = _cartao_ferramentas(tela, dados, x_dir, y, coluna)
        y_dir = _cartao_prompt(tela, dados, x_dir, y_dir + ESPACO * s, coluna)
        return max(y_esq, y_dir)
    y = _cartao_servidor(tela, dados, x, y, w)
    y = _cartao_conexoes(tela, dados, x, y + ESPACO * s, w)
    y = _cartao_ferramentas(tela, dados, x, y + ESPACO * s, w)
    y = _cartao_prompt(tela, dados, x, y + ESPACO * s, w)
    y = _cartao_instrucoes(tela, dados, x, y + ESPACO * s, w)
    return y


# Aba AnnaAi --------------------------------------------------------------------------------------------

def _cartao_provedor(tela, dados, x, y, w):
    s = tela.s

    def conteudo(cx, cy, cw):
        cy += tela.texto("texto-provedor", cx, cy, cw,
                         "Pergunte sobre o projeto e peça alterações: a AnnaAi lê a cena e "
                         "controla o addon pelas ferramentas MCP, pedindo a sua confirmação "
                         "antes de alterar qualquer coisa.",
                         PEQUENO, cor="TEXT_MUTED")
        cy += 12 * s
        # Chips dos provedores, quebrando em linhas.
        chip_x, chip_y = cx, cy
        for provedor_id, nome in dados["provedores"]:
            largura_chip = tela.medir(nome, PEQUENO * s) + 24 * s
            if chip_x + largura_chip > cx + cw and chip_x > cx:
                chip_x = cx
                chip_y += 28 * s + 6 * s
            tela.add("chip", f"provedor:{provedor_id}", chip_x, chip_y, largura_chip,
                     28 * s, rotulo=nome, ativa=provedor_id == dados["provedor_ativo"])
            chip_x += largura_chip + 6 * s
        cy = chip_y + 28 * s + 12 * s
        # Modelo + chave lado a lado (ou empilhados em janela estreita).
        estreito = cw < 560 * s
        largura_modelo = cw if estreito else cw * 0.42
        y_rotulos = cy
        cy += tela.texto("rotulo-modelo", cx, cy, largura_modelo, "Modelo",
                         PEQUENO, cor="TEXT_MUTED")
        if dados["precisa_chave"] and not estreito:
            tela.texto("rotulo-chave", cx + largura_modelo + 10 * s, y_rotulos,
                       cw - largura_modelo - 10 * s, "Chave de API (fica só no seu computador)",
                       PEQUENO, cor="TEXT_MUTED")
        cy += 4 * s
        tela.campo("campo-modelo", cx, cy, largura_modelo, dados["modelo_texto"],
                   dados["modelo_padrao"] or "nome do modelo",
                   dados["foco"] == "campo-modelo")
        if dados["precisa_chave"]:
            if estreito:
                cy += CAMPO_H * s + 8 * s
                cy += tela.texto("rotulo-chave", cx, cy, cw,
                                 "Chave de API (fica só no seu computador)",
                                 PEQUENO, cor="TEXT_MUTED")
                cy += 4 * s
                tela.campo("campo-chave", cx, cy, cw, dados["chave_texto"],
                           dados["chave_mascarada"] or "cole a sua chave aqui",
                           dados["foco"] == "campo-chave", mascarado=True)
            else:
                tela.campo("campo-chave", cx + largura_modelo + 10 * s, cy,
                           cw - largura_modelo - 10 * s, dados["chave_texto"],
                           dados["chave_mascarada"] or "cole a sua chave aqui",
                           dados["foco"] == "campo-chave", mascarado=True)
        cy += CAMPO_H * s + 10 * s
        # Botões: entrar na plataforma / salvar chave / testar.
        botoes = []
        if dados["tem_pagina_chave"]:
            botoes.append(("annaai-entrar", "Entrar na plataforma", "neutro"))
        if dados["chave_texto"]:
            botoes.append(("annaai-salvar-chave", "Salvar chave", "primario"))
        botoes.append(("annaai-testar", "Testar conexão", "neutro"))
        botao_x = cx
        for botao_id, rotulo, estilo in botoes:
            largura_botao = tela.medir(rotulo, CORPO * s) + 32 * s
            if botao_x + largura_botao > cx + cw and botao_x > cx:
                botao_x = cx
                cy += BOTAO_H * s + 6 * s
            tela.botao(botao_id, botao_x, cy, largura_botao, rotulo, estilo=estilo)
            botao_x += largura_botao + 8 * s
        cy += BOTAO_H * s + 10 * s
        cor_ponto = "SUCCESS" if dados["conectado"] else "TEXT_SUBTLE"
        tela.add("ponto", "ponto-annaai", cx, cy + 3 * s, 10 * s, 10 * s, cor=cor_ponto)
        cy += tela.texto("estado-annaai", cx + 18 * s, cy, cw - 18 * s,
                         dados["estado_texto"], PEQUENO, cor="TEXT_MUTED")
        if dados["aviso"]:
            cy += 6 * s
            cy += tela.texto("aviso-annaai", cx, cy, cw, dados["aviso"], PEQUENO,
                             cor="ACCENT")
        return cy

    return tela.cartao(x, y, w, "AnnaAi — assistente de IA", conteudo)


def _cartao_como_conectar(tela, dados, x, y, w):
    s = tela.s

    def conteudo(cx, cy, cw):
        passos = [
            f"1. Toque em “Entrar na plataforma” e faça login na sua conta {dados['provedor_nome']}.",
            "2. Na página que abrir, crie uma chave de API nova.",
            "3. Copie a chave, cole no campo “Chave de API” acima e toque em “Salvar chave”.",
            "A chave fica guardada só nas preferências do addon, neste computador. "
            "Sem chave, a AnnaAi não chama a plataforma — nada é enviado.",
        ]
        for indice, passo in enumerate(passos):
            cy += tela.texto(f"passo-{indice}", cx, cy, cw, passo, CORPO)
            cy += 5 * s
        return cy - 5 * s

    return tela.cartao(x, y, w, "Como conectar", conteudo)


def _bolha(tela, bolha, x, y, w):
    s = tela.s
    autor, texto = bolha["autor"], bolha["texto"]
    if autor in ("ferramenta", "sistema", "erro"):
        cor = "ERROR" if autor == "erro" else "TEXT_MUTED"
        altura = tela.texto(f"bolha:{texto[:24]}", x + 14 * s, y, w - 14 * s, texto,
                            PEQUENO, cor=cor)
        tela.add("barra", f"barra:{texto[:24]}", x, y, 3 * s, altura,
                 cor="ERROR" if autor == "erro" else "BORDER_STRONG")
        return y + altura
    largura_max = w * 0.82
    pad = 12 * s
    rotulo = "Você" if autor == "usuario" else "AnnaAi"
    linhas = quebrar(texto, CORPO * s, largura_max - 2 * pad, tela.medir)
    altura_texto = _altura_linhas(linhas, CORPO * s)
    altura = pad + PEQUENO * s * 1.4 + 3 * s + altura_texto + pad
    largura = largura_max
    bx = x + (w - largura) if autor == "usuario" else x
    tela.add("bolha", f"bolha:{autor}:{texto[:24]}", bx, y, largura, altura, autor=autor)
    tela.add("texto", f"bolha-rotulo:{texto[:24]}", bx + pad, y + pad,
             largura - 2 * pad, PEQUENO * s * 1.4, linhas=[rotulo],
             tamanho=PEQUENO * s, cor="ACCENT" if autor == "annaai" else "TEXT_MUTED")
    tela.add("texto", f"bolha-texto:{texto[:24]}", bx + pad,
             y + pad + PEQUENO * s * 1.4 + 3 * s, largura - 2 * pad, altura_texto,
             linhas=linhas, tamanho=CORPO * s, cor="TEXT")
    return y + altura


def _cartao_confirmacao(tela, pendente, x, y, w):
    s = tela.s

    def conteudo(cx, cy, cw):
        cy += tela.texto("texto-confirmacao", cx, cy, cw,
                         "A AnnaAi quer alterar a cena com esta ação. Só executa se você confirmar:",
                         CORPO)
        cy += 8 * s
        cy += tela.texto("acao-confirmacao", cx, cy, cw,
                         f"{pendente['nome']}({pendente['argumentos_texto']})",
                         PEQUENO, cor="ACCENT")
        cy += 12 * s
        largura_botao = min((cw - 8 * s) / 2, 190 * s)
        tela.botao("annaai-confirmar", cx, cy, largura_botao, "Confirmar e executar",
                   estilo="primario")
        tela.botao("annaai-recusar", cx + largura_botao + 8 * s, cy, largura_botao,
                   "Recusar", estilo="neutro")
        return cy + BOTAO_H * s

    return tela.cartao(x, y, w, "Confirmação necessária", conteudo, destaque=True)


def _conteudo_annaai(tela, dados, x, y, w):
    s = tela.s
    y = _cartao_provedor(tela, dados, x, y, w)
    if dados["precisa_chave"] and not dados["tem_chave"] and not dados["chave_texto"]:
        y = _cartao_como_conectar(tela, dados, x, y + ESPACO * s, w)
    y += ESPACO * s
    if not dados["bolhas"] and not dados["pendente"]:
        y += tela.texto("rotulo-sugestoes", x, y, w, "Experimente perguntar:", PEQUENO,
                        cor="TEXT_MUTED")
        y += 8 * s
        for indice, sugestao in enumerate(dados["sugestoes"]):
            largura_chip = min(w, tela.medir(sugestao, PEQUENO * s) + 28 * s)
            tela.add("chip", f"sugestao:{indice}", x, y, largura_chip, 30 * s,
                     rotulo=sugestao, ativa=False)
            y += 30 * s + 6 * s
        y -= 6 * s
    for bolha in dados["bolhas"]:
        y = _bolha(tela, bolha, x, y, w) + 10 * s
    if dados["pendente"]:
        y = _cartao_confirmacao(tela, dados["pendente"], x, y, w) + 10 * s
    if dados["ocupada"] and not dados["pendente"]:
        y += tela.texto("pensando", x, y, w, "AnnaAi está pensando…", PEQUENO,
                        cor="TEXT_MUTED")
        y += 10 * s
    if dados["bolhas"]:
        y += 2 * s
        tela.botao("annaai-limpar", x, y, min(w, 190 * s), "Limpar conversa",
                   estilo="neutro")
        y += BOTAO_H * s
    return y


def _entrada_annaai(tela, dados):
    """Linha da pergunta, fixa embaixo (não rola com a conversa)."""
    s = tela.s
    altura = ENTRADA_H * s
    y_topo = tela.altura - altura
    tela.add("rodape", "rodape", 0, y_topo, tela.largura, altura, fixo=True)
    margem = MARGEM * s
    largura_util = min(tela.largura - 2 * margem, LARGURA_MAX * s)
    x = (tela.largura - largura_util) / 2
    largura_botao = 110 * s
    tela.campo("campo-pergunta", x, y_topo + (altura - CAMPO_H * s) / 2,
               largura_util - largura_botao - 8 * s, dados["pergunta_texto"],
               "Pergunte sobre o projeto ou peça uma alteração… (Enter envia)",
               dados["foco"] == "campo-pergunta", fixo=True)
    tela.botao("annaai-enviar", x + largura_util - largura_botao,
               y_topo + (altura - BOTAO_H * s) / 2, largura_botao, "Enviar",
               estilo="primario", fixo=True)
    return altura


# Montagem ----------------------------------------------------------------------------------------------

def montar(largura, altura, escala, dados, medir):
    """Elementos da janela + rolagem máxima.

    `dados`: {"aba", "foco", "rolagem", "mcp": {...}, "annaai": {...}}.
    Devolve (elementos, rolagem_maxima) com coordenadas da região
    (origem embaixo à esquerda) e a rolagem já aplicada ao conteúdo.
    """
    tela = _Tela(largura, altura, escala, medir)
    s = tela.s
    tela.add("fundo", "fundo", 0, 0, tela.largura, tela.altura, fixo=True)
    cabecalho_h = _cabecalho(tela, dados["aba"])
    margem = MARGEM * s
    largura_util = max(200.0, min(tela.largura - 2 * margem, LARGURA_MAX * s))
    x = (tela.largura - largura_util) / 2
    y = cabecalho_h + ESPACO * s
    rodape_h = 0.0
    if dados["aba"] == "annaai":
        fim = _conteudo_annaai(tela, dados["annaai"], x, y, largura_util)
        rodape_h = _entrada_annaai(tela, dados["annaai"])
    else:
        fim = _conteudo_mcp(tela, dados["mcp"], x, y, largura_util)
    fim += ESPACO * s
    area_visivel = tela.altura - cabecalho_h - rodape_h
    rolagem_maxima = max(0.0, (fim - cabecalho_h) - area_visivel)
    rolagem = min(max(0.0, dados.get("rolagem") or 0.0), rolagem_maxima)
    elementos = []
    for elemento in tela.elementos:
        y_topo = elemento.pop("y_topo")
        if not elemento["fixo"]:
            y_topo -= rolagem
        elemento["y"] = tela.altura - y_topo - elemento["h"]
        elementos.append(elemento)
    return elementos, rolagem_maxima


def elemento_em(elementos, x, y):
    """Elemento clicável sob o ponto (o último desenhado ganha)."""
    for elemento in reversed(elementos):
        if elemento["tipo"] not in ("botao", "campo", "chip", "aba"):
            continue
        if (elemento["x"] <= x <= elemento["x"] + elemento["w"]
                and elemento["y"] <= y <= elemento["y"] + elemento["h"]):
            return elemento
    return None
