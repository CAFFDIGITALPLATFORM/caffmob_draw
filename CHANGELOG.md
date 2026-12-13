# Changelog do CAFFMob Draw

## 1.55.1 — 2026-12-12

### Correção do manifesto para publicar no MOBI

- **Permissão de rede** (`caffmob_draw/blender_manifest.toml`): a descrição da permissão `network` entrou na 1.54.0 com 130 caracteres, acima do limite de 64 do Blender — o build do pacote MOBI (`extension build --split-platforms`) falhava com `FATAL_ERROR` no 5.2 e no 5.3, então a 1.54.0 e a 1.55.0 não geravam lote publicável. Descrição encurtada para 53 caracteres, sem mudar o comportamento do addon. Como o MOBI recusa versão igual ou menor, a correção sai como 1.55.1, trazendo o conteúdo da 1.53.1, da 1.54.0 (AnnaAi) e da 1.55.0 (menu persistente e caixa de sessão).

## 1.55.0 — 2026-12-11

### Menu do objeto sempre na tela no design da Biblioteca e caixa de sessão da conta

- **Menu de opções persistente** (`ui/menu_contexto_overlay.py`, `ui/menu_contexto_core.py`): o menu do objeto deixa de ser popup e vira uma casca desenhada no mesmo design da Biblioteca CAFF MOBI — página creme, cartões, laranja/teal — sempre visível no canto superior direito da viewport, minimizada numa barra ou aumentada ao apertar maximizar, com o estado minimizado persistindo entre seleções. Conteúdo mantido por tipo de objeto (armário em L, armário v2, importado, componente e peça), abas Estrutura, Textura e Veio, campos com −/+ e digitação, rolagem e ações como Mover, Fixar e Abrir editor.
- **Caixa de sessão da conta** (`library_panel/`, `texture_library/auth.py`): clicar no botão de conta da Biblioteca não desloga mais — abre uma caixa de sessão no mesmo design, com nome do usuário, status Logado/Deslogado/Aguardando confirmação, usuário, conta e desde quando a sessão existe. Entrar e Sair ficam dentro da caixa; sem sessão, a caixa mostra o estado deslogado e o caminho para entrar. Downloads offline e cancelar downloads também ficam na caixa.
- **Testes**: 6 testes puros novos (`test_menu_conta_129.py`); `blender_129_menu_conta` (17 checks) verde no Blender 5.2 e 5.3; regressão `blender_116_menu_contexto` verde; prova visual em `tests/render_129_prova.py`.

## 1.54.0 — 2026-12-11

### AnnaAi: cliente de IA no addon e janela do Controle Remoto no design da Biblioteca

- **AnnaAi** (`annaai/`): cliente de IA dentro do addon, além do servidor MCP. O usuário pergunta sobre o projeto (a AnnaAi lê paredes, armários, aberturas e materiais da cena) e pede alterações, que ela executa pelas mesmas 14 ferramentas MCP — leitura direto, alteração só depois da confirmação do usuário na tela. Instruções em português, medidas em milímetros, modulação de marcenaria e pré-dimensionamento preliminar com referência ABNT.
- **Plataformas e chave do usuário** (`annaai/provedores.py`, preferências): OpenAI, Anthropic, Google Gemini, OpenRouter, Groq, Ollama local (sem chave) e serviço compatível com endereço próprio. Botão “Entrar na plataforma” abre a página de chaves da conta do usuário; a chave fica mascarada nas preferências do addon, neste computador — nunca no projeto nem em log. Sem chave, a tela explica como conectar, sem erro cru.
- **Motor** (`annaai/cliente.py`): mesma interface do litellm (`completion(model="provedor/modelo", messages, tools)`) com biblioteca padrão. Embutir o litellm foi medido e recusado: 60 rodas e ~94 MB por plataforma (litellm 1.113.2 + dependências, 17 compiladas) num pacote de ~167 MB. Se o usuário tiver `pip install litellm` no Python do Blender, a AnnaAi usa o litellm de verdade como motor.
- **Janela refeita** (`annaai/janela.py`, `layout.py`, `desenho.py`): a janela do MCP não abre mais um Editor de Imagens com o centro vazio e o painel encostado na direita com textos cortados — é uma tela própria no design da Biblioteca CAFF MOBI (página creme, cartões, laranja/teal), com as abas Controle Remoto e AnnaAi, rolagem, digitação e colar (Ctrl+V). Ícone da AnnaAi no cabeçalho da View3D e botões na guia MCP da lateral.
- **Correção** (`mcp_remote.py`, `mcp_server/`): “Preferências do addon indisponíveis” com o addon instalado como extensão — a busca usava o nome fixo `caffmob_draw` em vez do nome real do pacote.
- **Testes**: 31 testes puros novos (cliente, agente, layout); `blender_128_annaai` verde no 5.2 e no 5.3 (conversa de ponta a ponta com modelo mockado, parede criada só depois do confirmar); `blender_115` sem regressão; `check_api.py` em 743 arquivos.

## 1.53.1 — 2026-12-11

### Correção das novidades da tela inicial

- **Novidades da tela inicial** (`onboarding/state.py`): as boas-vindas estavam paradas na 1.51.0 e não mostravam as atualizações da 1.52.0 e da 1.53.0 para quem abre ou instala o addon. A correção entrou na master depois da publicação da 1.53.0; como o pacote publicado é imutável, ela sai nesta 1.53.1, com as novidades da 1.52.0 e da 1.53.0 na tela inicial.

## 1.53.0 — 2026-12-11

### Importador .promob completo: ferragens e texturas, armário curvo, novas portas, conversão v2 e geladeira 454 L

- **Ferragens no lugar** (`promob/ops.py`, matrizes): objetos ocultos agora usam `hide_set` e o fim do `montar()` avalia os ocultos, então a matriz de mundo é gravada — fim das 72/72 dobradiças na origem. O operador `caffmob.promob_reparar_matrizes` conserta arquivos já importados.
- **Texturas associadas** (`promob/mapeamento_texturas.py`, `promob_mapeamento.json`): resolução por nome com mapa curado e mapa do usuário; parede sem resolução vira branco 100% e o painel lista as não resolvidas com sugestão e botões “Resolver todas” / “Associar”.
- **Biblioteca e menu do objeto** (`promob/ops.py`, `aggregates/`): `caffmob.promob_salvar_na_biblioteca` salva o armário importado na categoria Armários; o menu ganha o tipo IMPORTADO com Salvar na Biblioteca, Reparar matrizes e Tipo de porta.
- **Portas novas** (`armario_v2/build.py`, `spec.py`, `ui/diagrama_abertura.py`): troca rápida entre giro, basculante 102°, correr, vidro (com perfil e cor) e sem porta; sanfonada, camarão, escamoteável e pivotante com malha própria; diagrama 2D de abertura ao vivo.
- **Armário curvo e conversão paramétrica** (`armario_v2/cantos.py`, `promob/converter_para_v2.py`): presets `inferiores_curvo_600` e `sup_baixo_curvo_600` geram o canto curvo com porta em setor anular e prateleira em prisma; a raiz importada vira armário v2 com medidas, portas e gavetas, e o original vai para “Importado · original” oculto — o que não é armário é recusado.
- **Camadas ocultas e itens embutidos** (`object_library/`, `aggregates/leaf.py`): `.promob` com camada desligada importa sem `hide_viewport` e a matriz sobrevive a salvar/reabrir; 9 itens embutidos (geladeira, micro-ondas, forno, coifa, cooktop 5 bocas, lixeira simples e dupla, nicho e nicho de canto); geladeira 454 L reconstruída em 700 × 700 × 1850 mm; corrediça importada ganha tipo e comprimento do nome.
- **Testes**: 41 testes puros; `blender_071`, `114`, `126` (31 checks) e `127` com `exit=0` no Blender 5.2.2; `check_api.py` em 733 arquivos.

## 1.52.0 — 2026-12-10

### Editor de ÁREA, janela Sol e Céu com gerenciamento de cores, 4º gizmo e correções de parede

- **Editor de ÁREA** (`walls2d/area_editor/`): janela 2D própria para desenhar regiões na parede, com vértices e arestas arrastáveis, dados da aresta ao vivo e OK que guarda a região e desenha o contorno na face, sem duplicar.
- **Sol e Céu em janela** (`sol_ceu.py`, `ui/`): o ícone do cabeçalho abre uma janela própria (Image Editor, aba Sol e Céu); a janela e o painel expõem o gerenciamento de cores real da cena — Mostrar, Visualizar, Aparência, Exposição, Gama, Curvas, Balanço dos tons brancos e Sequenciador.
- **MCP e marca** (`mcp_remote.py`, textos da UI): a janela do MCP foca a aba com retry por timer; nome e descrições da marca Promob saem da UI, dos textos e dos comentários, mantendo o importador e os identificadores internos (incluindo “Importar projeto .Promob”).
- **Armário em L** (`armario_v2/overlay.py`, `ops_placement.py`, `drawers/construtor.py`): o contorno vermelho desconta o offset do origin; quarta seta X− na face esquerda, cada seta X mexendo só no seu lado; régua frontal do gaveteiro fecha o vão entre a primeira frente e o tampo.
- **Editor de Paredes** (`walls2d/`): OK não trava mais com porta/parede sem modificador de geometria; abertura estática mantém a espessura e entra em `static_openings`, com aviso em português; mitras pulam paredes estáticas e o piso/teto usa o pé-direito do projeto.
- **Correção pré-existente** (`overlay.unregister`): `is_registered` não existe em GizmoGroup no Blender 5.2; o unregister passou a tolerar.
- **Testes**: 18 testes puros (modelo AREA, varredura Promob e segurança); `blender_015`, `071`, `115`, `124` (517 linhas) e `125` com `exit=0` no Blender 5.2.2; `check_api.py` em 730 arquivos.

## 1.51.1 — 2026-12-09

### Menu fixo e minimizado, textura em qualquer objeto, veio por papel e UV+Flat por padrão

- **Menu do objeto** (`ui/menu_contexto.py`): posição inicial fixa no canto superior direito (lado do painel N), minimizado persistente (preferência do addon + cena) e abertura para qualquer armário v2 — gaveteiro, balcão, aéreo e torre, não só o L.
- **Textura em qualquer objeto** (`customize/finish.py`, `customize/ops_finish.py`, `object_library/retexture.py`, `cladding/material.py`): sem papéis de acabamento, o menu pergunta “Deseja inserir papéis de acabamento? SIM/NÃO” em vez de recusar; INTERNO/EXTERNO/PORTAS só aparecem com estrutura de papéis, senão fica só “Peça selecionada”.
- **Veio por papel** (`texture_library/grain.py`, `grain_core.py`, `grain_detect.py`, `ops_grain.py`, `bump.py`): padrão funcional — porta e lateral VERTICAL, bases HORIZONTAL, frente de gaveta HORIZONTAL, rodapé/vista no maior comprimento; ajuste manual nos metadados sobrevive à regeneração; rotação no menu (botão direito) e no inspetor; `GRAIN_LOCK` no otimizador; detecção de veio por gradiente na importação com normalização canônica para 0° e sincronia UV 3D vs corte (`ANGULO_VEIO`).
- **UV por padrão** (`armario_v2/build.py`, `galeria_v2.py`, `uv_core.py`): cada peça nasce com o próprio layer `UVMap` (UV em metros); malha sem layer ganha um ao receber textura. Material de textura em UV + Flat + Repeat, e o relevo segue a projeção da cor. Exceção documentada: o revestimento de parede continua em caixa.
- **Testes**: 34 testes puros; `blender_116_menu_contexto` (52 checks), `blender_120_textura_l`, `blender_122_veio` (36) e `blender_123_textura_qualquer_objeto` (25) com `exit=0` no Blender 5.2.2; `check_api.py` em 722 arquivos.

## 1.51.0 — 2026-12-09

### Gizmos do L sem encolher o braço oposto, menu junto ao objeto, origin móvel, aba Textura e correções do editor 2D

- **Gizmos do armário em L** (`armario_v2/overlay.py`, `ops_placement.py`): arrastar um gizmo até o limite travava o braço oposto em 250 mm; agora o gizmo trava na medida (X: B+150, Y: A+150, mínimo 400 mm), a seta para no limite e volta sem salto; setas maiores (0,12 → 0,20 m) e base da seta de profundidade na aresta superior traseira.
- **Menu do objeto acompanha o objeto** (`ui/menu_contexto.py`): o diálogo abria no mouse e ficava parado; agora abre junto ao objeto e reabre na posição nova ao fim do Mover.
- **Origin móvel** (`armario_v2/ops_origem.py`, `props.py`, `build.py`): o origin ficava no centro da caixa, no vão morto do L; agora o deslocamento fica guardado no spec (`origem_dx_mm/dy_mm/dz_mm`) e sobrevive à regeneração; definir por clique na viewport (snap de 50 mm aos cantos), quina interna, canto da parede, Cursor 3D ou redefinir; escalar e mover pivotam no origin, com seleção por componente ligada.
- **Aba Textura no Menu do objeto** (`ui/menu_contexto.py`, `customize/finish.py`): a janela do Menu do objeto ganha duas abas — Estrutura (tudo que mostrava) e Textura (grade, busca, Toda a peça / Somente a face, Aplicar). Aplicar textura dizia sucesso e nada mudava porque o acabamento não reconhecia o L (raiz não é módulo, escolha nunca gravada em `parte.material`); agora o dono é a raiz do L, portas são frente e prateleira interna, e aplicar grava de verdade e sobrevive ao rebuild.
- **Editor 2D corrigido** (`armario_v2/validar.py`, `preview.py`, `panel_window.py`, `window.py`, `live.py`, `drawers/construtor.py`, `library_panel/draw.py`, `data/units.py`): GEO-001 falso positivo do rodapé isentado (só o pz0 < −1 da base); régua da planta usa a profundidade real (607,56 mm); diagonal fantasma some (recorte de orelhas); faixa do rodapé recortada à moldura; sumiço do rodapé corrigido (a base nunca tem a remoção adotada e a adotada antes é desfeita); vão da Gavetas vem do spec v2 (570 × 670 × 602 mm); Lista de Peças mostra a face de corte com a profundidade; precisão unificada (máx. 2 decimais, vírgula) e nomes longos com dica no hover.
- **Testes**: `blender_118_gizmos_l`, `blender_119_origem_l`, `blender_120_textura_l` e `blender_121_fix_editor_2d_geo` com `exit=0` no Blender 5.2 e 5.3; testes de manifesto com `exit=0`; `check_api.py` sem símbolo desconhecido.

## 1.50.0 — 2026-12-09

### Biblioteca com subcategorias, presets 4K + MCP remoto, menu do objeto no clique e correções do Gerar

- **Biblioteca reorganizada** (`library_panel/subcategorias.py`, `categories_core.py`, `layout_core.py`, `objetos_core.py`): armários agrupados por subcategoria (Inferiores, Altos, Ilhas, Superiores Baixos/Médios/Altos); os 23 armários que só existiam na Biblioteca entram na subcategoria certa, partição disjunta e completa dos 92. A Galeria e o painel Inserir foram excluídos e tudo migrou para a Biblioteca: busca, Módulo Rápido, Importar modelo, Meus módulos, Objetos, Portas e “Acrescentar à biblioteca”, com arraste e follow ao vivo. O motor `galeria_v2.py` e o conversor `galeria.py` ficam para cenas antigas.
- **Presets 4K e Sol/Céu** (`render_presets.py`, `sol_ceu.py`): 6 presets Cycles 4K com os valores da pesquisa de 2026-12-09 (LOW 64/0,05 a CINEMATIC 1024/0,01, OIDN, AgX/None/−0,3), seletor no diálogo de Renderização; painel Sol e Céu com hora do dia, presets Manhã/Meio-dia/Golden Hour/Pôr do sol/Nublado e luz Sun coerente com o céu.
- **Controle Remoto do MCP** (`mcp_remote.py`, `mcp_server/servidor.py`, `viewport_icons.py`): janela nova com toggle do MCP, porta, conexões ativas, 14 ferramentas e prompt direto Python/JSON; `conexoes_ativas()` exposta; ícones Sol/Céu e Controle Remoto no cabeçalho da View3D.
- **Menu do objeto ao clicar** (`ui/menu_contexto.py`, `ui/context_menu.py`): clicar num armário em L ou componente abre o menu com os campos do objeto e as ações Mover, Fixar e as demais do N-panel, com a mesma fonte de desenho e edição ao vivo; abertura automática via msgbus + timer de 0,15 s, desligável no menu e reabrível pelo botão direito.
- **Correções do Gerar** (`armario_v2/build.py`, `exibicao.py`, `window.py`): slot de material `None` não quebra mais o Gerar e a malha fresca de peça apagada não vira órfã; migração e lote também cobertos.
- **Testes**: 3 testes puros de subcategorias; `blender_012`, `031`, `112`, `115`, `116` e `117` com `exit=0` no Blender 5.2.2; `check_api.py` em 720 arquivos.

## 1.49.1 — 2026-12-09

### L inserido correto, previews brancos da galeria e Cycles como motor padrão

- **L inserido** (`armario_v2/cantos.py`, `props.py`, `live.py`, `galeria_v2.py`): Medidas A/B re-proporcionais ao mudar W/P (vão morto mínimo de 150 mm) e no insert; snap ao piso/parede de 600 mm na face −Y; o L sempre entra pelo caminho v2; lateral entre as bases e traseira do braço lateral como painel (B−15 mm).
- **Gerar e overlay** (`armario_v2/panel.py`, `overlay.py`): erro do “Gerar” visível no painel principal e o tique não marca a peça como gerada quando falha; spec validado antes de gerar e o overlay não desenha sem peças.
- **Previews brancos** (`armario_v2/previews.py`, `thumbnails/`): os 92 PNGs passam a FLAT + TEXTURE com cavidade, luminância ~194 e câmera do lado das portas (retos a 45°, L direito 225° e esquerdo 135°); balcão de 3 portas corrigido para 3 folhas; cache invalidado por mtime e `regenerar_previews(ids, acabamento='BRANCO')`.
- **Arraste da galeria** (`library_panel/`): o modelo pronto segue o mouse (`galeria_v2.reposicionar`) e a soltura no painel avisa; pressionar o card também arrasta.
- **Motor padrão** (`caffmob_draw/__init__.py`): Cycles vira o motor padrão ao ativar o addon — só o motor, sem trocar o dispositivo.
- **Testes**: `blender_109_galeria_previews` (293 checks), `blender_110_editor_l_live` (65), `blender_111_fix_l_inserido_previews` (78), `blender_113_motor_cycles_padrao` (6) e `blender_114_auditoria_92_preset` (35) com `exit=0` no Blender 5.2.2; `check_api.py` em 716 arquivos.

## 1.49.0 — 2026-12-09

### Editor inline no 3D, previews 3D pré-embutidos da galeria e editor live de armário em L

- **Editor inline no 3D** (`armario_v2/inline.py`, `panel.py`, `panel_window.py`, `window.py`, `ops.py`, `ops_window.py`, `menu.py`): o construtor do armário vive no painel da viewport — sem abrir a janela em tela cheia; a regeneração é ao vivo com debounce e a janela 2D continua existindo para quem prefere ela. Teste novo `blender_108_editor_inline_3d.py` com `exit=0` no Blender 5.2 e 5.3.
- **Previews 3D pré-embutidos** (`armario_v2/thumbnails/`, `library_panel/thumbs_render.py`, `library_panel/draw.py`, `ui/panels.py`, `catalog/render_thumbnails.py`): os 92 armários do catálogo ganham PNG 256×256 com alfa pré-embutidos no pacote — a galeria e a Biblioteca mostram o preview sem gerar nada em runtime. Teste novo `blender_109_galeria_previews.py` com `exit=0` no Blender 5.2 e 5.3; `tests/gerar_previews_galeria.py` regenera os thumbnails.
- **Editor live de armário em L** (`armario_v2/live.py`, `overlay.py`, `props.py`, `panel.py`, `cantos.py`, `build.py`, `preview.py`): edição em tempo real com `update`, clamp não-bloqueante, overlay com cotas e gizmos no viewport e N-Panel em 2 níveis (essencial/avançado). Correção do bug da incoerência largura/profundidade/altura; portas do L sem sobreposição e lateral respeitando a quina. Teste novo `blender_110_editor_l_live.py` com `exit=0` no Blender 5.2 e 5.3.
- **Testes**: `blender_108_editor_inline_3d.py` (48 checks), `blender_109_galeria_previews.py` (288 checks, sob xvfb-run) e `blender_110_editor_l_live.py` (65 checks) com `exit=0` no Blender 5.2 e 5.3; suíte pura 2037 testes sem regressão vs baseline (8 falhas + 3 erros + 5 pulados, identidades idênticas); `check_api.py` limpo (716 arquivos).
- **Limites conhecidos**: headless não renderiza os pixels — os testes provam o estado (geometria, overlay, thumbnails em disco), não a imagem na tela; o clique simulado não entrega no Blender 5.2 sob Xvfb, então arrastar gizmo e clique na régua só fecham ao vivo com Leonardo; a verificação na UI real dele depende da 1.49.0 publicada no MOBI.

## 1.48.0 — 2026-12-08

### Editor em L pelo mockup: modelo W/P/A/B, painel em 4 seções, portas e planta

- **Modelo do L** (`armario_v2/cantos.py`, `spec.py`, `props.py`): o L passa ao modelo do mockup — largura W, profundidade P, Medida A (profundidade do braço frontal) e Medida B (largura do braço esquerdo) independentes, núcleo A×B e vão morto (W−B)×(P−A); o L antigo tem migração.
- **Painel em 4 seções** (`armario_v2/panel_window.py`): seletor de canto/lado, Medida A, Medida B e segunda perna; “Profundidade do braço”; a planta do L aparece no preview.
- **Portas e planta** (`build.py`, `preview.py`, `direcao.py`, `anim.py`): duas portas, uma por braço; preview com planta do L, peças com `vertices` e contorno de seleção em segunda passada; cotas Medida A/B na planta.
- **Posição e arraste** (`armario_v2/posicao.py`, `move_over/ops_move_on_wall.py`, `selection/component_overlay.py`): cota superior derivada, afastamento, ímã de canto de 60 mm e “Encostar no Canto”; cotas ao vivo no arraste.
- **Galeria** (`armario_v2/galeria_v2.py`): os 18 itens L montam pelo construtor v2.
- **Testes**: 81 testes puros; `blender_100_editor_armario_em_l.py` (61 checagens) e `blender_107_editor_l_mockup.py` com `exit=0` no Blender 5.2.2; `check_api.py` em 712 arquivos.

## 1.47.0 — 2026-12-08

### Editor em L, guia MCP, viewport branco/escuro, arraste com fantasma, galeria Peças Soltas e menu da porta

- **Tela inicial não quebra mais** (`onboarding/ops.py`): ao tocar em "Mostrar tela inicial ao abrir", o popup quebrava com `AttributeError: 'EstadoPremium' object has no attribute 'premium'` — `desenhar_menu` passava direto o `EstadoPremium` do disco (`.ativo`) para `ui.resumo`, que espera `EstadoInicial` (`.premium`). Correção só em `ops.py` (3 linhas): `desenhar_menu` converte antes de desenhar com `state.montar_estado`. Teste novo `blender_101_boas_vindas_premium.py` (9 checagens) falha no código antigo com o erro exato e passa no novo em 5.2 e 5.3.
- **Editor de armário em L de verdade** (`armario_v2/cantos.py`, `props.py`, `panel_window.py`, `preview.py`, `library_panel/popover.py`): o "L" era só um truque 2D — `corner_kind='L'` desenhava uma marca na frente e o item caía no construtor antigo, que colava uma caixa retangular como segundo braço. Agora o L é de verdade (duas pernas + núcleo de canto, Medida A/B, diagrama da planta visto de cima, regeneração ao vivo) e os 18 itens L da galeria montam pelo v2. A regra "total = 400 + perna" do vídeo do Promob NÃO fechou no 3º ponto (1000/550 daria núcleo 450) — regra adotada: D fixo, A = largura − D, B = perna − D. Bônus: P2 (peça ocupa o vão inteiro), P5 (rótulo com referência) e P7 (menu reduzido da carcaça) corrigidos junto. Teste novo `blender_100_editor_armario_em_l.py` (61 checagens) com `exit=0` em 5.2 e 5.3.
- **Guia MCP na janela do addon** (`mcp_server/instrucoes.py`, `ui/sidebar_mcp.py`): a "janela do addon" viva é a barra lateral — a guia MCP é a 6ª seção, por último. Porta livre por padrão (9877 quando livre) com o botão "Usar porta livre", e o texto copiável de 4.689 caracteres com as instruções para o agente controlar o addon pela porta. A trava, em PT-BR e em EN: sempre que existir ferramenta do MCP para a tarefa, o agente DEVE usar somente as ferramentas do MCP; se NÃO existir a ferramenta, aí PODE inventar. Teste novo `blender_102_guia_mcp.py` (32 checagens) com `exit=0` em 5.2 e 5.3.
- **Viewport branco/escuro e cor da parede** (`ui/view_mode.py`, `ui/cor_parede.py`, `ui/cor_parede_core.py`): fundo branco por padrão com ou sem Linhas (antes o branco só vinha com o Linhas ligado); preferência nova `fundo_viewport` (CLARO padrão / ESCURO) que vale sobre o fundo salvo no arquivo. A parede mantém a cor própria do material em Solid e Material Preview — BRANCO/CREME, creme sRGB (0.937, 0.945, 0.898), meio da faixa medida no vídeo Promob; piso e teto com material gerenciado "CAFFMob Piso". Ao entrar no modo Textura, as texturas do MOBI ainda pendentes são retomadas. Mudança de semântica deliberada: Linhas desligado não devolve mais o fundo anterior com fundo claro (094 e `test_view_mode` atualizados). Teste novo `blender_103_viewport_branco_escuro_parede.py` (48 checagens) com `exit=0` em 5.2 e 5.3.
- **Arraste na parede com fantasma verde e cotas ao vivo** (`move_over/ops_move_on_wall.py`, `measure/scene_cotas.py`): durante o arraste, o sólido fica na posição original e um fantasma verde em wireframe mostra a pegada no destino, acompanhando o gesto; as 4 cotas (Anterior/Posterior/Inferior/Superior) desenham ao vivo no viewport e atualizam no painel. A altura agora prende no piso **e no teto** (antes só prendia no piso — defeito real, corrigido); botão direito troca de parede sem soltar. Mudança de comportamento intencional: o sólido só vai para o destino ao confirmar (um passo de desfazer). Teste novo `blender_104_arraste_parede_fantasma_cotas.py` (44 checagens) com `exit=0` em 5.2 e 5.3.
- **Galeria Peças Soltas** (`library_panel/loose_core.py`, `models_core.py`): categoria nova com 34 itens em 5 grupos — Tampos (17), Pernas de mesa (2), Prateleiras (2), Portas de armário (3), Componentes (10) — tudo procedural, nenhum modelo externo; a contagem da galeria (113) não muda. Portas de armário como itens próprios: giro única 600×700×18 (90°), giro dupla 1200×700×18 (duas folhas) e deslizante 1200×700×18 (curso ≈ 0,529 m), com folhas de verdade já na inserção, abrindo no toque e entrando no plano de corte como porta. Prateleira com LED acende de verdade. Teste novo `blender_105_galeria_pecas_soltas.py` (294 checagens) com `exit=0` em 5.2 e 5.3.
- **Menu da porta no botão direito** (`armario_v2/menu.py`, `inspection/fronts.py`, `inspection/adapters/library_openings.py`): botão direito numa porta na viewport mostra o menu junto com as opções de hoje — Inverter folha, Abrir/Fechar, Duplicar porta, Excluir — na porta do armário v2 e na porta da biblioteca (solta ou hospedada). Com o modo abrir apertado, um toque só com o botão esquerdo em qualquer parte da porta abre/fecha. Correção junto: a porta da biblioteca hospedada não resolvia para menu nem clique (o flag `IS_ENTRY_DOOR_BP` a excluía por engano). Teste novo `blender_106_menu_porta_opcoes.py` (80 checagens) com `exit=0` em 5.2 e 5.3.
- **Testes**: `blender_100_editor_armario_em_l.py` (61), `blender_101_boas_vindas_premium.py` (9), `blender_102_guia_mcp.py` (32), `blender_103_viewport_branco_escuro_parede.py` (48), `blender_104_arraste_parede_fantasma_cotas.py` (44), `blender_105_galeria_pecas_soltas.py` (294) e `blender_106_menu_porta_opcoes.py` (80) com `exit=0` no Blender 5.2 e 5.3; suíte pura sem regressão em cada frente.
- **Limites conhecidos**: headless não renderiza os pixels — os testes provam o estado (geometria, movimento, LED, shading), não a imagem na tela; a 2ª perna do L não tem prateleiras/divisórias; a prateleira no vão raiz cruza a divisória vertical; a cópia real do texto MCP só se confirma na UI (clipboard headless não devolve leitura); as cotas fixas (Medidas laterais) continuam lendo o sólido, não o destino, durante o arraste; o modal do aéreo não ganhou fantasma; a perna de mesa 60×60×720 e Ø60×720 é hipótese de trabalho (a spec só lista o nome); a porta de correr camarão continua abrindo como giro.

## 1.46.3 — 2026-12-08

### As 5 frentes do vídeo: clicar para abrir, viewport branco, painel N, luzes leves e editor sem peças-fantasma

- **Clicar para abrir porta/janela + deslizante desliza** (`inspection/adapters/library_openings.py`, `inspection/fronts.py`): a porta/janela real da parede já abria no toque; o que não abria era a porta/janela solta da biblioteca — raízes EMPTY sem gaiola, sem pivô e sem frente. Adaptador novo: no primeiro toque a folha vira folha de verdade — correr desliza no trilho, giro gira na dobradiça (esquerda por padrão) — e as ferragens passam a filhas da folha. Tipo confiável de `btm_opening_real.kind` (arquivos antigos guardam `DOOR` mesmo na janela).
- **Viewport branco com arestas pretas engrossadas** (`ui/view_mode.py`, `view_mode_core.py`, `overlays/arestas.py`): com o Linhas ligado, o fundo fica branco em todas as vistas 3D (`background_type = 'VIEWPORT'`, branco) e a aresta preta engrossa (mínimo 2 px, padrão novo 2,0 px, até 3,0 px); o fundo anterior fica guardado e o toggle aplica na hora, sem reiniciar. Linhas desligado: o fundo volta ao que era e nenhuma aresta fica visível.
- **Painel N reorganizado** (`ui/sidebar_sheets.py`, `ui/sidebar_build.py`, `drawers/construtor.py`, `armario_v2/panel_window.py`): Chapas e Peças em aba própria, com os mesmos ids de grupo (estado preservado); Gavetas dentro do construtor de armário, sem mudar como ele funciona; os 36 obstáculos viraram itens visuais da galeria Técnico, com símbolos 2D de planta no padrão NBR 5444/1989 e NBR 14100, tudo procedural e sem modelo externo; Aberturas virou "Aberturas (corte na parede)" com o botão "Abertura (só vão)".
- **Luzes leves** (`operators/walls.py`, `armario_v2/led.py`): "Luzes do Quarto" empilhava outra grade inteira a cada aperto (12 → 24 luzes, 4800 W) e o LED deixava 6 blocos órfãos por Gerar; agora apertar de novo recria a grade em vez de empilhar, o LED nasce sem sombra e o remover apaga os dados órfãos. Contagem por nicho mantida (1 por prateleira) e grade sem teto (espaçamento é escolha do usuário).
- **Editor sem peças-fantasma** (`armario_v2/preview.py`, `window.py`): não há cópia desativada — provado. A causa era o preview desenhar as peças do projeto mesmo sem objeto na cena e o sync só adotar a remoção se já tivesse visto a peça antes. Agora o editor só mostra as peças que estão na cena; trabalho novo da sessão fica protegido e armário nunca gerado desenha tudo.
- **Testes**: `blender_094_viewport_branco_linhas.py` (14 checagens), `blender_095_galeria_tecnico.py`, `blender_096_clicar_abrir_janela_deslizante.py` (25 checagens), `blender_097_editor_sem_fantasma.py` (25 checagens), `blender_098_painel_n.py` (34 checagens) e `blender_099_luzes_leves.py` (17 checagens) com `exit=0` no Blender 5.2 e 5.3; os testes 094 do painel N e das luzes foram renumerados para 098 e 099 no merge (o 094 já era do viewport) e re-rodados.
- **Limites conhecidos**: headless não renderiza os pixels do viewport — o teste prova o estado de shading e a largura, não a imagem na tela; o clique no marco da porta/janela real não abre nada; `blender_047_editor_usuario_simulado` falha em 1 check também no baseline limpo (expectativa anterior à PR #64).

## 1.46.2 — 2026-12-07

### Preview da galeria, porta OFF e menu Portas

- **Preview da galeria sem contaminação** (`library_panel/thumbs_render.py`): cada armário agora renderiza isolado na coleção própria `_caffmob_miniatura` e tudo é descartado no fim; a cena principal não é tocada. Acaba o "T" que aparecia ao rolar a galeria — a coleção `Marcenaria` era reutilizada pelo nome e os armários dos renders anteriores sobreviviam como órfãos (11 → 34 → 49 objetos).
- **Porta OFF esconde de verdade** (`armario_v2/ops_window.py`, `window.py`, `props.py`, `panel_window.py`): o botão alterna a porta de verdade e gera de imediato; OFF tira a porta da cena e da lista de peças do orçamento/plano de corte sem apagar o projeto, e o tipo (giro/deslizante) fica guardado para o ON trazer de volta a mesma porta. Cancelar/ESC ressincroniza o rótulo.
- **OFF/ON não multiplica prateleiras**: o sync ignora o extra do caminho de reserva do Duplicar, e o Duplicar de reserva cria a divisão na estrutura, sem cópia de objeto. Provado: 4 ciclos de OFF/ON mantêm 1 divisão, 2 prateleiras, 2 divisórias.
- **Menu Portas no botão direito** (`armario_v2/menu.py`): submenu "Portas" com um único item — porta fechada mostra "Abrir", aberta mostra "Fechar" — animando com o mecanismo que já existia, sem terceira opção e sem operador novo. A gaveta mantém o item avulso; porta sem curso some do menu.
- **Testes**: `blender_091_miniatura_isolada.py` (25 checagens), `blender_093_porta_off.py` (70 checagens) e `blender_092_menu_portas.py` (34 checagens) com `exit=0` no Blender 5.2 e 5.3.
- **Limites conhecidos**: o catálogo legado (`catalog/render_thumbnails.py`) tem a mesma forma da contaminação do preview e pode ter o mesmo problema; a porta de ambiente da biblioteca ("Porta de giro lisa") não ganhou o submenu "Portas".

## 1.46.1 — 2026-12-06

### Porta da biblioteca na parede e catálogo de texturas limpo

- **Porta da biblioteca grudada na parede** (`openings/ops.py`, `operators/doors_windows.py`, `library_panel/popover.py`): soltar a porta perto de uma parede a hospeda nela, alinhada, com o corte aberto e a direção preservada; o arraste move x e z, com a base presa entre 0 e o pé-direito, snap de 5 mm, TAB para digitar a altura e Esc devolvendo x/z. O aéreo (`move_over/ops_aereo.py`) também sobe e desce, inclusive na troca de parede, com os obstáculos calculados na altura-alvo.
- **Catálogo de texturas sem duplicatas** (`textures/catalog.json`): removidos 145 itens sem sentido — 144 cópias exatas (mesmo sha256, mesmo nome-base, thumb idêntico) e a base `floraplac/texturizado/ok-metallon` (nome de metal com thumb marrom chapada). O catálogo passa de 1209 para 1064 itens; os thumbs órfãos foram removidos junto.
- **Testes**: `blender_090_porta_na_parede.py`, `blender_039_arraste.py`, `blender_049_aereo_na_parede.py` e `blender_texture_grid.py` com `exit=0` no Blender 5.2.2; 7 testes puros de texturas OK; `check_api.py` em 702 arquivos.

## 1.46.0 — 2026-12-06

### Miniaturas 3D, nichos na lista, boas-vindas e hot-reload do pacote

- **Miniaturas 3D reais na lista de armários** (`library_panel/thumbs_render.py`): o modelo é montado pelo mesmo código que o insere e renderizado em Workbench (MatCap, 256 px, PNG com transparência); o cache fica no diretório do usuário, a fila renderiza um por vez e o traço 2D continua como reserva até o PNG existir. Entram também **3 presets de nicho** na lista (nicho 600, nicho LED 600 e 800), com o sistema LED montado.
- **Boas-vindas com novidades** (`onboarding/state.py`, `onboarding/ops.py`): na primeira abertura de cada versão, a tela inicial mostra as novidades e permite seguir para o addon.
- **Hot-reload do pacote inteiro** (`recarregar.py`): o update com o addon habilitado recarrega todos os módulos carregados em duas passadas, em vez da lista manual incompleta; corrige o estado misto 1.44.1/1.45.0 e o `ImportError` de `doors_windows`. As traduções ficam idempotentes no `register`/`unregister`.
- **Arrastar o aéreo grudado na parede** (`move_over/aereo.py`, `ops_aereo.py`): modal com troca de parede, cotas dos quatro cantos, afastamento digitado com unidade e limite por aberturas/obstáculos; Esc volta à posição anterior.
- **Correções do editor**: folha apagada volta ao ligar a porta ou mudar as folhas; inverter troca só o lado e mantém o sentido; duplicata de prateleira fora do editor nasce junto à original; prateleira rodada fora do editor vira divisória em vez de sumir.
- **Testes**: 90 testes puros dos módulos atualizados e 10 ensaios Blender novos/atualizados (`048`–`052`, `085`–`089`) com `exit=0` no Blender 5.2.2; `check_api.py` em 702 arquivos.

## 1.45.0 — 2026-12-06

### Servidor MCP embutido e arraste de porta sem gaps

- **Servidor MCP embutido** (`caffmob_draw/mcp_server/`): opt-in, escuta só em `127.0.0.1:9877`, mensagens JSON terminadas por byte nulo. Expõe `tools/list` e `tools/call` com as ferramentas do addon (paredes, portas, janelas, armário, materiais e texturas) e `execute` para Python fora do addon. Nasce desligado; o toggle “Servidor MCP” e a porta ficam nas preferências, na mesma linha; `unregister()` sempre para o servidor. Nenhum processo externo é necessário.
- **Arrastar porta**: os 7 gaps resolvidos — a porta segue o mouse, Esc devolve a posição, arraste direto, troca de parede com prévia, sem seleção por caixa, Esc restaura a parede anterior e o conjunto fica destacado em laranja durante o modal. O ensaio `blender_039_arraste.py` cobre 41 checagens.
- **Testes novos**: protocolo e ferramentas MCP puros, ensaios Blender do servidor e das ferramentas (27 e 51 checagens) e a transferência de parede plana.

## 1.44.1 — 2026-12-06

### Correção de empacotamento do manifesto

- Remove a seção `[build.generated]` do manifesto de origem; o Blender a recusa no build (`reserved value`). A 1.44.0 não chegou a ser publicada — o conteúdo funcional desta versão é o mesmo da 1.44.0.

## 1.44.0 — 2026-12-05

### Ferragens 031, dobradiça 4-barras, galeria 113/113 e correções de campo

- **Catálogo de ferragens (031)** (`armario_v2/ferragens.py`, `assets/ferragens.json`): 11 modelos de corrediça e dobradiça (reta/curva/supercurva 105/110, 155/165, 95 canto falso, 135, 30/45/±30/±45), soft-close/tip-on, caneco Ø35/Ø26, validação RF03, furação (caneco Ø35 → 12,8 mm; linha 32: 1º furo 37 mm, passo 32 mm) e BOM por modelo. Malhas Hettich (Sensys/Quadro V6) no repo com `NOTICE` CC BY-ND 4.0; `null` mantém o fallback procedural.
- **Dobradiça procedural 4-barras** (`armario_v2/quatro_barras.py`, `anim.py`): cinemática de 4 barras com elos 20,25/16,62/12,65/6,65 mm, 5 peças por dobradiça (placa, copo, braço, elo 2, elo 3), erro ~0,01 mm a 95° (antes ~9 mm no modelo de 2 pinos). A articulada de 3 partes fica no histórico, superada pela 4-barras; Hettich continua rígida. Nenhuma geometria Blum entrou no repo — só as medidas verificadas, por licença.
- **Galeria 113/113 e relevo CNC** (`armario_v2/relevo.py`): 21 itens P3 resolvidos, relevo nas frentes perfiladas com geometria e usinagem (fresa Ø12, rebaixo 5 mm), tampos côncavos, componentes curvo/côncavo, inferiores/superiores côncavos, pedra/metal, Bicolor e Country.
- **Correções de campo**: espessura decimal (`FloatProperty` + migração `VERSAO_ATUAL` 2), Girar/Rotacionar preservam posição e espessura, substituir reto estreito → canto L/CR auto-ajusta com aviso de 5 s, misto com dobradiça relativa não inverte a folha, portas traseiras da ilha espelham o sentido, RN01 2100 mm, LED com `hide_select` a 30 mm da frente e seleção do vão/porta.
- **Testes e limites**: suíte Blender 5.2 sob xvfb **254 PASS / 2 FAIL** (só os dois MOBI sem backend), 4-barras 95 checagens, editor simulado 047 com 77 checagens; compatibilidade 5.3 coberta. Limites conhecidos: armário v2 fora da maquinaria de medidas reais (080), ângulo 110°/165° ainda não alimenta `curso_mm` e os dois ensaios MOBI dependem do backend real.

## 1.43.0 — 2026-12-04

### Abertura de porta no dia a dia: direção nos quatro lados, arraste e seleção do conjunto

- **Direção da folha nos quatro lados** (`openings/direcao.py`, novo): *Dentro/Fora × esquerda/direita* numa janela com os quatro botões, o atual marcado. A direção mora no símbolo de giro (`Is Left` + `Swing Inside`) e a porta é remontada ao aplicar, então folha e arco acompanham; porta sem símbolo ganha um na hora. `caffmob.door_inverter_lado` troca só a dobradiça, no atalho **Ctrl+Shift+I** (o `Ctrl+I` do Blender é *Inverter seleção*), e não no `Ctrl+I`. Menu do botão direito da porta e seção **Aberturas** com as duas ações.
- **Arrastar a porta pela parede** (`caffmob.door_arrastar`, novo): modal com raio do mouse na parede, x preso ao comprimento e em múltiplos de 5 mm, medida no cabeçalho e **Esc** devolvendo a posição. O cortador continuou de mundo (foi o que fez o boolean voltar a cortar) e agora **acompanha** a abertura por um handler em `depsgraph_update_post` com trava de reentrada — o furo não fica mais para trás.
- **Seleção de componente do vão** (`selection/component.py`, `component_select.py`): tocar na porta — ou em qualquer peça dela — seleciona o vão, a folha, as ferragens, o marco, os eixos, a montagem, o símbolo e os textos, com o vão como ativo. O cortador de parede fica de fora (é ajudante de mundo); clicar na parede continua selecionando só a parede.
- **Testes**: `blender_038_direcao.py` (12 conferências), `blender_039_arraste.py` (8) e `blender_040_selecao_vao.py` (11), com 017/036/037 verdes.

## 1.42.0 — 2026-12-04

### Aberturas brancas, galeria de cores e o furo certo na parede

- **Branca por padrão**: porta e janela nascem brancas (`Porta branca laqueada`), não mais madeiradas; o `padrao_de_material()` resolve o acabamento em qualquer caminho, inclusive quando o material escolhido não existe no arquivo.
- **Galeria de cores na seção Aberturas**: branca, madeira, alumínio e blindex; aplica na próxima abertura e nas que estão selecionadas (remontando as aberturas da raiz da biblioteca).
- **Janela a 900 mm do chão** (era 36 polegadas, 914,4 mm); a porta continua a 0 mm.
- **Vão e portal separados**: `Abertura` é só o vão e `Portal` é só o batente; o diálogo de largura/altura/altura do chão vem antes do OK, o primeiro clique trava a prévia e o segundo aplica (ou Enter/Inserir). A prévia desenha o retângulo do furo e duas cotas clicáveis (esquerda e direita).
- **Furo na parede consertado**: o corte passou a usar uma malha cortadora de mundo (`Corte_<uid>`, sem pai — o pai fechava o ciclo parede → boolean → cortador → abertura → parede e o boolean não cortava), com Y de −espessura a +espessura e Z começando em −0,01, para atravessar a parede inteira. A folha e as ferragens recuaram meia espessura para dentro, deixando de ficar 20 mm fora da parede.
- **Limpar furos sem porta** (`caffmob.openings_cleanup`): tira sempre os booleans pendurados e, se pedido, os cortadores sem porta.
- **Medidas do componente** editáveis, **mitra de canto** de parede, e o **piso** deixou de classificar o móvel apoiado nele como piso (BUG-20261204-PISO), o que devolveu colisão, Mover Sobre, redimensionar e espelhar.

## 1.41.0 — 2026-12-03

### Editor de armário v2, janelas próprias e aplicação de textura

- **Menu de 4 s e edição** (`armario_v2/`): seis ações no toque longo, snap de 5 mm, rotação de 90°, redimensionamento parcial, “fixar largura”, duplicação com distância inline e exclusão pelo identificador estável (`origem`).
- **Seleção por componente**: a raiz e a subárvore do módulo ficam destacadas; o contorno dos selecionados é desenhado numa segunda passada, acima das demais peças.
- **Vistas de corte**: frontal obrigatória, planta, direita e esquerda opcionais, com zoom e pan independentes; as vistas ativas são lembradas na sessão.
- **Janela própria da Biblioteca (MAX)**: sai da viewport para uma janela `VIEW_3D`, com fallback para a viewport quando a duplicação não é possível; a viewport principal não é mais coberta.
- **Aplicação de textura em duas etapas**: a Biblioteca desce para `MIN`, uma prévia fantasma acompanha o cursor, o `ray_hit` devolve face/polígono e a face é contornada e rotulada antes do clique aplicar.
- **“Mover sobre” em janela própria**: mesma máquina de janela, com fallback e restauração da posição do painel.
- **Updater**: verificação no startup, barra em slide, hash/tamanho, reinício seguro e o botão **Verificar agora** nas preferências; o diálogo usa **Aceitar/Recusar**.
- **i18n e testes**: catálogo `updater.json`, chaves novas de aplicação/janela e ensaios `blender_029_janela.py`/`blender_029_janelas.py`.

## 1.40.0 — 2026-12-03

### Tela inicial, contribuição premium e atualização em slide

- **Tela inicial no addon** (`onboarding/`): modelos puros para o plano gratuito, o formulário de bug e o emblema premium; o popup nativo abre uma vez por sessão e pode ser reaberto nas preferências.
- **Contribuição e chave premium** (`premium/`): o addon guarda a chave no estado local e valida no núcleo; o botão de contribuir continua visível para usuários premium.
- **Escada e valor livre no gate**: o MOBI lê `contribution-options` do núcleo (0/47/87/320, default 87, faixa livre de R$ 1,00 a R$ 1.000,00) e não mantém uma lista hardcoded; a oferta pública continua sendo o gate antes do arraste.
- **Formulário de bug** (`onboarding/bug_form.py`, `bug_client.py`): campos obrigatórios, envio com timeout e protocolo devolvido pelo MOBI.
- **Checkout público no núcleo** (`caff-business-api`): contribuição guest sem login no hub, Checkout Stripe hospedado com Pix/cartão e webhook idempotente.
- **Gate antes do arraste** (`mobi.caff.digital`): R$ 0,00 libera localmente; valor positivo só libera depois da confirmação do Stripe.
- **Atualização em slide** (`updater/progress.py`): o indicador textual de bytes foi substituído por percentual e barra creme de 0% a 100%, com estado indeterminado e proteção contra zip slip.
- **i18n**: textos novos e pendentes da 029 (updater/move_over) entraram no catálogo pt-BR/en-US.

## 1.39.0 — 2026-12-01

### Auditoria 028/029: conversões, desfazer, câmeras e a interação do editor de armário v2

Rodada de auditoria conduzida na sessão real do Blender 5.2 (MCP, porta 9877) e coberta por ensaios headless.
Cada item foi medido antes de ser corrigido — causa raiz registrada, não deduzida.

- **Submenu "Converter em" completo no botão direito** (`ui/context_menu.py`): o menu listava só o Gaveteiro, porque o
  item do Armário dependia do `poll` de um operador de módulo de biblioteca e a Chapa MDF não existia. Agora são
  **Gaveteiro**, **Armário (passo a passo)**, **Chapa MDF**, **Armário (peça por peça)** e **Armário (Construtor v2)**.
  O gate trocou de `poll` para **classe registrada** (`_registrado`): no popup do menu de contexto o `context.area` é
  `None`, e consultar o `poll` do assistente ali (que exige área `VIEW_3D`) apagava o item inteiro. `hasattr(bpy.ops...)`
  não serve de teste porque a busca de operadores do `bpy.ops` é dinâmica e responde True para qualquer nome.
- **Assistente de conversão na própria vista 3D** (`armario_v2/wizard.py`, novo): "Converter em → Armário (passo a
  passo)" abre um cartão no canto da viewport com o papel da vez, os seis papéis com ✓ nos já marcados e a dica dos
  atalhos. Clique esquerdo marca a malha sob o cursor e avança, **Espaço** pula o papel (armário sem fundo ou sem porta
  é válido), **Enter** converte chamando o mesmo operador da aba do painel e **Esc** cancela. O assistente só escreve a
  marca de papel (`ponte.PROP_PAPEL`); a conversão continua no operador da ponte, que não gera peça nem move nada. Ao
  sair por qualquer caminho, as marcas que ele pôs são limpas e o handler de desenho é removido.
- **Desfazer da conversão devolve as peças** (`armario_v2/ponte.py`): as peças de origem voltavam ocultas e fora do
  corte. Duas causas medidas: (1) o desfazer não devolve `btm_cut_exclude` nem as flags de visibilidade que a conversão
  escreve; (2) o registro de "quem devolver" guardado numa propriedade da cena não sobrevive ao passo que o desfazer
  desfaz — o handler encontrava a lista vazia. Agora a ocultação é pelo **olho** (`hide_set`, fora do desfazer), o estado
  anterior fica no **módulo** (`_ORIGENS`), e o handler `undo_post` + a confirmação no tick seguinte (`_segunda_passada`,
  repete até assentar) devolvem cada peça ao estado de antes. Medido na sessão real: desfazer devolve as 5 peças
  visíveis, `btm_cut_exclude` limpo, registro esvaziado e a contagem de objetos de volta ao valor anterior.
- **Câmera nova na coleção da casa** (`promob/cameras.py`): o add-on criava uma coleção `CAMERAS` paralela e a câmera
  nova caía num grupo vazio, fora de onde a pessoa organiza (no projeto real, `07 | CAMERAS`). `_colecao_da_casa`
  reaproveita a coleção de câmeras existente, `_camada` libera o caminho inteiro (coleção dentro de coleção excluída
  também sumia) e o novo **"Mostrar na lista"** (`caffmob.camera_revelar`) age na coleção em que a câmera realmente vive
  e usa `show_active` para abrir o Outliner até ela.
- **Peça escolhida ↔ divisória** (`armario_v2/props.py`, `armario_v2/build.py`, `armario_v2/window.py`): o `uid` da
  chapa na cena é estrutural (`raiz/PAPEL/índice`) e nunca casava com o `uid` da linha do armário — a cota respondia
  "Selecione uma divisória" mesmo com a peça escolhida. A chapa agora carrega o `origem` (uid da divisão/prateleira que
  a gerou) e o editor usa esse campo; para armários gerados antes dele, a ordem das chapas do mesmo papel faz o papel
  da peça.
- **Janela do editor: sessão órfã e navegação** (`armario_v2/window.py`, `armario_v2/ops_window.py`): fechar a janela
  pelo botão do sistema não devolve evento ao modal, e a sessão ficava pendurada — abrir, fechar, clicar de novo e
  nada acontecer. `janela_existe(context)` confere a área na cena e `descartar_sessao_morta` limpa a sessão órfã.
  O estado de foco de aba e arraste passou a ser por execução, e a janela ganhou **zoom e pan por vista** (roda e botão
  central, independentes entre frontal e corte lateral).
- **Interação do mockup PySide6 portada** (`armario_v2/interacao.py`, novo; `armario_v2/panel_window.py`): snap de
  10 mm, maior vão livre para inserir prateleira, distância até a peça vizinha e commit de cota com margem de 40 mm de
  cada lado. Núcleo puro, importável sem `bpy`, coberto por `tests/test_interacao_armario.py`. A peça escolhida também
  leva para a aba coerente com o papel dela (divisória → Divisões, porta → Portas).
- **Payload v2 do armário** (`armario_v2/parity_core.py`): `payload_v2` escreve o schema do mockup
  (`caff_mob_armario_v2`) em milímetros, com `dimensions_mm`, `vertical_dividers`, `shelves`, `drawer_banks`, `internos` e
  portas. O `payload` antigo (`caffmob.armario.v1`) continua existindo para não quebrar quem já lê o cutlist.
- **Painel lateral recomposto** (`armario_v2/panel.py`): o merge "pegou o remoto" e as linhas de **medidas**
  (`{} × {} × {} mm`), **Peça escolhida** e **Vão ativo** sumiram do painel. Voltaram, junto com o ramo "sem armário na
  cena", que passa a chamar `ponte.desenhar_conversao` de novo.
- **Cotas por aresta no V-Ray Mesh Measure** (`mesh_measure/draw.py`, `mesh_measure/window.py`): as três medidas ficavam
  num rótulo único no centro da caixa, sem dizer a que aresta cada número pertence e por cima da própria peça. Agora
  cada medida fica sobre a sua aresta, deslocada para fora, e a parte escolhida (ou a sob o cursor) ganha destaque com
  traços de extremidade. O snap da medida manual passou a ser **em duas passadas** (vértices da malha e, se nenhum
  estiver perto, os cantos das partes soltas) com o raio **em pixels da tela** — o encaixe acompanha o zoom — e o Ctrl
  mostra a prévia da extremidade que vai receber a medida.
- **Medida digitada na seleção múltipla em um passo de Desfazer** (`ui/object_properties.py`): o campo abria
  `caffmob.target_multi_apply` por um timer; o diálogo precisa de contexto de janela e o timer não tem, então a
  exceção era engolida e **nada acontecia**. A aplicação é direta agora, num `undo_push` só ("Medida na seleção"). O
  operador `caffmob.target_multi_apply` saiu do registro (`target/ops.py`): o transformador paralelo do add-on foi
  descontinuado em favor do nativo (G/R/S).
- **Seleção por componente sem travar** (`selection/component.py`, `selection/component_select.py`): clicar numa peça
  de biblioteca não subia para o controlador (o `Empty` que segura os filhos) porque só as raízes com marca própria
  contavam. `controller_root` reconhece o vazio controlador; e o handler do grafo **não mexe mais na seleção** —
  ele só agenda um timer (`_aplicar`) de intervalo zero, porque mudar a seleção dentro de `depsgraph_update_post`
  reavaliava o grafo no meio da própria avaliação, de onde vinham os travamentos.
- **Chapa MDF a partir da malha** (`geometry_free/ops_create.py`, novo `caffmob.geometry_from_object`): converte a malha
  selecionada em chapa do CAFFMob com MDF claro, no mesmo lugar, com a espessura no eixo mais fino; a malha de origem
  fica, só oculta.

### Provas

Portão puro: **1695 testes, 0 erros, 6 falhas** — as mesmas 6 do baseline da 1.38.0 (5 da Biblioteca: categorias,
cabeçalho e paleta; 1 de POSIX do Windows em `test_sessao_mobi.test_permissao_e_endereco`), reproduzidas em worktree
do tag anterior, fora deste escopo. Portão Blender 5/5: `blender_mobi_operadores`, `blender_smoke`,
`blender_078_openings_and_replace`, `blender_080_medidas_reais`, `blender_080_cotas`. Ensaios extras verdes (exit 0):
`blender_021_mcp_e2e`, `blender_029_conversao_undo_smoke`, `blender_012_convert_smoke`, `blender_017_armario_smoke`,
`blender_027_arestas_multiplos`, `blender_025_place`, `blender_cameras_colecao`, `blender_026_dobradica_lista_conversao_smoke`
(30 OK), `blender_002_smoke`, `blender_010_openings_smoke`, `blender_011_drag_probe`, `blender_009_skp_smoke`,
`blender_010_skp_tree_smoke`, `blender_065_cena_v2`, `blender_065_baixar_v2`. `check_api.py` sem API desconhecida e
`test_i18n_coverage` 3/3.

Três ensaios foram corrigidos **no teste**, sem tocar no pacote: `tests/test_conversao_menu.py` passou a devolver o
`sys.modules` (o isolamento faltava e derrubava 154 testes da suíte), `tests/blender_026_dobradica_lista_conversao_smoke.py`
ganhou o `separator()` no stub de layout e passou a conferir `hide_get()` (a ocultação pelo olho é a mudança
intencional do desfazer), e `tests/blender_065_baixar_v2.py` consome a fila de timers (`drain()`) antes da resposta
atrasada (o timer de normalização da seleção é legítimo desde a 028).

`tests/blender_065_ida_e_volta.py` não roda fora do MOBI de ensaio: por contrato ele exige `CAFFMOB_BASE` em
`127.0.0.1` e `--online-mode`, então fica de fora do portão nesta máquina.

### Como a numeração foi calculada

`1.38.0 + mudança de comportamento (submenu "Converter em" completo, desfazer da conversão, câmera na coleção da casa,
editor com zoom/pan/cotas e interação do mockup) + recurso novo (Chapa MDF pela malha e assistente de conversão na
viewport), sem quebra de formato = 1.39.0` (minor).

## 1.38.0 — 2026-11-29

### Auditoria do editor de armário v2: oito correções e duas decisões de contrato (#164 a #172)

Relato do titular sobre o construtor de armário v2, a conversão, o Mover Sobre, a seleção múltipla e a janela V-Ray.
Cada defeito ficou registrado em `_reversa_bugs/` com reprodução, causa raiz, diff e teste de regressão.

- **Segundo "Criar armário" não duplica mais a raiz (#165):** com a janela do construtor aberta, `caffmob.cabinet_editor`
  recusa **antes** de criar raiz, semear contrato ou sobrescrever o instantâneo do Cancelar, e avisa "A janela do
  construtor já está aberta". O `Criar armário` da Biblioteca devolve o resultado real do operador, não `FINISHED` em
  silêncio. Reproduzido em Blender real: dois cliques, um deles sem seleção, mantêm uma raiz e a mesma sessão.
- **Mover Sobre não move nada ao abrir (#169):** a janela não chama mais a prévia no `invoke`. A abre com o objeto onde
  ele está; encostar, alinhar e o ímã acontecem no primeiro gesto ou no Confirmar. O salto medido era de 1,63 m com
  troca de rotação.
- **V-Ray Mesh Measure volta a ser utilizável (#172):** o modal de navegação é instalado na área da janela (antes ele
  existia e nunca era chamado, então não havia órbita, zoom nem clique de medida); a leitura usa a malha **avaliada**,
  então Espelhar/Array aparecem; a projeção ortográfica usa o mesmo pixels/metro nos dois eixos (sem esticar); e o
  preenchimento respeita a ordem de profundidade em vez de agrupar por cor.
- **Painel N vira lançador + estado (#164):** as sete abas e as ações Montar Caixa/Gerar/Aplicar/Cancelar/Limpar ficam
  **só na janela própria do construtor**. O painel da Vista 3D mostra o botão de abrir, o nome do armário e o contrato
  de chapas. Adendo `023/.../bug-BUG-20261129-V24Y-v001.md`.
- **Seleção múltipla sem a seção paralela (#171):** "Comuns aos selecionados" saiu das propriedades; mover, girar e
  escalar o conjunto é do transformador nativo (G/R/S). `caffmob.target_multi_apply` continua registrado para scripts e
  para a espessura comum. Adendo `027/.../bug-BUG-20261129-UYGV-v001.md`.
- **Conversão de módulo preserva o móvel (#168):** prateleiras (`shelves`) viram prateleiras do vão raiz; as frentes de
  gaveta viram um bloco de gavetas do motor novo; a raiz herda posição, rotação, escala e pai; o material da face da
  chapa é copiado e gravado nas peças, então o próximo Gerar mantém. Se a geração recusa, a raiz criada é apagada e o
  módulo continua visível. Limitação explícita: basculante (FLIP) vira porta de abrir **com aviso**, porque o motor v2
  não tem basculante.
- **Menu Converter em (#166):** o submenu do botão direito oferece "Armário (peça por peça)" quando há peças marcadas.
  A opção Chapa MDF e o assistente de papéis por clique (#167) ficam para feature própria, por decisão do titular.
- **Grudar continua automático (#170):** a RN-STICK-12 é mantida; o salto associado ao Grudar era o #169. Encerrado
  como comportamento especificado, sem mudança de código.
- **Aberto:** #167 (assistente de conversão na viewport, funcionalidade nova) e #173 (adendo dos artefatos da 080 e QA
  visual em sessão gráfica).

Provas: `blender_025_place` com janela real, `blender_017_armario_smoke`, `blender_012_convert_smoke`,
`blender_021_mcp_e2e` 52/52, `blender_026_dobradica_lista_conversao_smoke`, `blender_027_arestas_multiplos`,
`blender_027_medicao_malha`, `blender_027_janelas` (Xvfb), `blender_bug_RQR5_janela_encostar`,
`blender_bug_CKVJ_move_over_dialog`, `blender_003_move_over_smoke`, `blender_067_onda1_tipos`, `test_i18n_coverage` e
`check_api.py` (649 arquivos) verdes. O portão puro segue com as 5 falhas pré-existentes da Biblioteca (categorias,
cabeçalho e paleta), fora deste escopo.

### Como a numeração foi calculada

`1.37.0 + mudança de comportamento em superfícies de interface (painel N vira lançador, seção multi sai, Mover Sobre
não aplica prévia ao abrir), sem quebra de formato = 1.38.0` (minor).

## 1.37.0 — 2026-11-28

### Faixa de medida única e confirmação de cota pelo que foi mostrado (080, A2 + onda B)

- **Uma faixa só na edição de medidas** (`selection/module_resize.py`): a entrada de largura, altura e profundidade
  passa a valer exatamente a faixa documentada — **10 a 10.000 mm** para largura/altura e **5 a 10.000 mm** para
  profundidade — sem o estreitamento pelo `hard_min/hard_max` do gerador, que deixava o BTM preso a 100–3.000 mm.
  O painel e o editor de armário mostram a mesma faixa.
- **Nada de corte silencioso:** o que o gerador não representa continua recusado pela pós-condição, com rollback, e a
  mensagem agora diz o quanto foi pedido, o quanto saiu e as duas faixas. Exemplo: “pedido 3500 mm, produzido
  3000 mm. A faixa aceita é 10 mm a 10000 mm; o gerador declara 100 mm a 3000 mm. Nada foi alterado.”
- **Cota confirmada pelo registro mostrado** (`overlays/cota_token.py`, `side_cotas.py`, `ui/object_properties.py`):
  o popup e o campo de cota conferem identidade e pose completas do item e da referência (matriz 4x4, caixa, escopo,
  pai, cena, altura do teto) antes de mover. Mover, girar, escalar, deformar ou apagar e recriar a referência recusa a
  edição com aviso e sem mover nada; só renomear não invalida. A diferença aplicada sai do que estava na tela, nunca de
  um cálculo novo.
- Sem migração: arquivos antigos abrem iguais, nenhuma propriedade nova é gravada e o token de cota não persiste.
- Provas: `blender_080_medidas_reais` **163 verificações OK**, `blender_080_cotas` **23 verificações OK** (popup e
  campo), `test_080_bake_plan` com `MasterRangeEntryTest`, `test_080_cota_token` 11 testes, `test_i18n_coverage` e
  `check_api.py` (Blender 5.2) verdes. O portão completo segue com 5 falhas puras **pré-existentes** na Biblioteca
  (categorias, cabeçalho e paleta), reproduzidas no master anterior a esta entrega e fora do escopo da 080.

### Como a numeração foi calculada

`1.36.1 + mudança de comportamento na edição dimensional e nova confirmação de cota, sem quebra de formato = 1.37.0`
(minor).

## 1.36.1 — 2026-11-26

### Criar armário abre a janela do construtor (027, correção de entrada)

- `caffmob.cabinet_editor` — o “Criar armário” da Biblioteca, da barra lateral e das propriedades — passou a abrir a
  **janela própria do construtor** depois de criar ou preparar a raiz do armário, em vez de deixar o usuário na vista
  3D. Com a janela já aberta, ou em `--background`/script, o `poll` de `caffmob.armario_v2_window_open` recusa e o
  comportamento antigo continua (construir na vista 3D).
- O botão “Abrir Janela do Construtor” continua no painel, para quando a janela foi fechada por engano.
- Provas: `blender_025_place` **18/18** no Blender 5.2 do Windows (a janela abre ao criar e o Cancelar a fecha,
  voltando a vista 3D para o resto do roteiro), `blender_026_parity` 23/23, `blender_023_fase7` e smoke OK.

### Como a numeração foi calculada

`1.36.0 + correção de caminho de entrada, sem recurso novo = 1.36.1` (patch).

## 1.36.0 — 2026-11-26

### Janela do plano de corte e V-Ray Mesh Measure (027, fases 4 a 8)

- **Plano de corte em janela própria** (`caffmob.cut_plan_window`): o botão da barra lateral abre a janela com a
  chapa, o refilo, as peças coloridas por módulo (nome e medidas), o aproveitamento no rodapé e navegação por roda,
  arraste e setas. Painel lateral com chapas, peças da chapa, resumo, recálculo e as exportações de sempre.
  O cálculo antigo continua alcançável como “Recalcular Plano de Corte”.
- **V-Ray Mesh Measure** (`caffmob.mesh_measure_window`): janela de medição de malha com detecção da malha
  selecionada, conta-gotas na Vista 3D e aviso quando não há seleção.
- **Partes soltas como camadas**, com medidas de cada uma (caixa em mm/cm/m), mostrar/esconder e cor sólida por parte.
- **Câmera orbital** com perspectiva e ortográfica, enquadrar, pan e zoom; **snap** nas extremidades do objeto, das
  partes ou de ambos, com limite em mm.
- **Cinco representações**: Aramado, Linhas Ocultas, Sólido, Raio-X e Material.
- **Medidas manuais** por Ctrl+clique entre extremidades (com snap), unidade **absoluta ou arredondada** em mm/cm/m.
- **Impressão** com folhas A4 retrato/paisagem, A3 paisagem e Carta; **views com badge** (V1, V2, …), tamanho e
  proporção por view.
- Arquivos de referência: `caffmob_draw/cutting/plan_window.py`, `caffmob_draw/cutting/plan_window_core.py`,
  `caffmob_draw/mesh_measure/` (`core.py`, `camera.py`, `scene.py`, `draw.py`, `window.py`).
- Provas: `blender_027_plano_corte` **29/29**, `blender_027_medicao_malha` **81/81**,
  `blender_027_janelas` **18/18** (janela real: as duas janelas abrem, desenham nas cinco representações, montam a
  folha e fecham), `blender_021_mcp_e2e` **52/52**, `blender_026_parity` **23/23**, `blender_025_place` **16/16**,
  `blender_023_fase7`, `blender_005_sidebar_inventory`, smoke, i18n **3/3** (135 chaves novas), `check_api.py` 648
  arquivos. Suíte pura: 1648 testes, 5 falhas pré-existentes em arquivos não tocados.
- Cobre a feature `027-janela-plano-corte-e-medicao-malha` (T001–T014, RF-01 a RF-05b).

### Como a numeração foi calculada

`1.35.0 + 1 recurso novo entregue (plano de corte em janela + V-Ray Mesh Measure, a mesma feature 027) = 1.36.0`
(minor). A 027 estava pausada nas rodadas anteriores e só conta agora, com a matriz 14/14.

## 1.35.0 — 2026-11-26

### Paridade restante do Construtor e padrão completo da Biblioteca (026)

- **Toolbar completa** na janela 023: montagem, limpeza, vistas dividida/frontal/lateral, cotas, portas,
  abrir/fechar tudo, **Apenas Laterais**, plano de corte, export JSON, tema e painel lateral (N restaura).
- **Titlebar** com dimensões, contrato de chapas, export e tema; **sete abas em uma linha horizontal**.
- **Export JSON + cutlist** com schema `caffmob.armario.v1`, spec, peças e grupos agregados; o painel de peças
  exporta o mesmo payload.
- **Menu de contexto** (botão direito) com duplicar, medida, espelhar e apagar. A duplicata grava
  `ajustes.duplicada` e **sobrevive ao Gerar**.
- **Popover de medida** (largura/altura/profundidade) e **arraste de peças** por press→move→release, com ajuste
  dx/dy/dz e limite de 3 px para não confundir com clique.
- **Apenas Laterais** liga as duas laterais, desliga base/fundo e gera somente chapas `LATERAL`.
- **Light/Dark** no preview: as cores das peças passam a ser lidas em tempo de desenho; a Biblioteca ganhou tokens
  Dark e botão de tema.
- **Biblioteca**: categorias do documento (**Armários, Portas, Janelas, Armários autorais**), “Armários” com todo o
  acervo, grade de Blocos **2×3** e alvo de toque mínimo de **44 px** no cabeçalho.
- Provas: `blender_026_parity` **23/23**, `blender_025_place` **16/16**, `blender_023_fase7` **36/36**, UI 012
  **9/9**, card **38/38**, puros **109**, i18n **3/3** (36 chaves novas), `check_api.py` 638 arquivos, smoke OK.
- Auditoria 026 em `_reversa_forward/026-paridade-total-construtor-biblioteca/audit/cross-check.md`: 0/0/0/0.

### Como a numeração foi calculada

`1.34.0 + 1 recurso novo de paridade = 1.35.0` (minor).

## 1.34.0 — 2026-11-26

### Criação e posicionamento do armário v2 (025)

- **Criar armário** abre o Construtor v2 direto na Vista 3D, sem criar a janela própria da 023; a janela continua
  disponível por **Abrir Janela**.
- Depois de **Aplicar** — no painel da Vista 3D e no rodapé da janela 023 — a janela pergunta **“Onde adicionar o
  armário?”** com **Escolher na viewport** e **Cursor 3D**. O aviso é agendado para o popup sobreviver ao operador de
  Aplicar.
- **Escolher** oculta o armário real e mostra uma **caixa de arame** de 8 vértices/12 arestas/0 faces, nas medidas do
  spec, acompanhando o mouse no piso. As setas **cima/baixo/esquerda/direita** viram a frente para 0°/90°/180°/270°,
  **R** soma 90°, o **clique** confirma e **Esc/botão direito** restauram posição, giro e visibilidade.
- **Cursor 3D** posiciona a raiz no cursor preservando o giro; as chapas filhas acompanham. Sem viewport, o modo
  Escolher cai no Cursor 3D.
- **Biblioteca**: a galeria de blocos/texturas passa a usar a paleta **Light** do mockup (`#FFFBF5` janela,
  `#FFF8EC` sidebar, `#F5EFE3` card, `#2B1A0E` tinta, `#B45309` primário, `#0E7C74` teal), mantendo abas, busca,
  grade, seleção e filtros.
- Provas: `tests/blender_025_place.py` **16/16** na janela real; `test_placement_025` + `test_library_style_025`
  **7/7**; card **38/38**, UI 012 **9/9**, puros **36**, puros amplos **54**, i18n **3/3** (28 chaves novas nos
  catálogos `armario_v2.json`/`library.json`), smoke 017 OK, `check_api.py` sem API desconhecida.

### Como a numeração foi calculada

`1.33.3 + 1 recurso novo = 1.34.0` (minor, fluxo de criação/posicionamento e aparência da galeria).

## 1.33.3 — 2026-11-26

### Editor de Armário (ensaio 004)

- `tests/blender_004_cabinet_editor_smoke.py` deixou de abrir o editor 2D removido em 021/T027 e passou a provar o
  contrato atual do Construtor v2: guarda do móvel legado, abertura do armário vazio, Montar Caixa, Aplicar e
  Cancelar. O ensaio voltou a **11/11, exit 0** na janela real.
- O card da Biblioteca segue **38/38** e `tests/blender_012_library_ui.py` segue **9/9**; puros e `check_api.py`
  verdes. O A004 do 021 não tem mais ensaio de GUI vermelho.

### Como a numeração foi calculada

`1.33.2 + 1 correção = 1.33.3` (patch, sem recurso novo).

## 1.33.2 — 2026-11-26

### Biblioteca (ensaios de GUI)

- `tests/blender_012_library_ui.py` atualizado ao fluxo atual: a coluna inclui Dormitório e "Criar armário" abre o
  Construtor de Armários v2 (021), deixando o armário ativo, em vez do diálogo antigo; o ensaio voltou a 9/9.
- `tests/blender_biblioteca_detalhe.py` ganhou a recusa específica da chapa máxima, com um padrão temporário de
  600 × 1000 mm: 1200 × 2700 × 900 mm é recusado com mensagem de chapa e nenhuma peça é criada; a prova do card ficou
  38/38, exit 0.
- A captura do card aberto (`biblioteca_detalhe.png`) foi regerada com 550 × 800 × 500 mm em Dormitório.

### Como a numeração foi calculada

`1.33.1 + 1 correção = 1.33.2` (patch, sem recurso novo).

## 1.33.1 — 2026-11-26

### Construtor de Armário v2 (021, T033)

- O painel lateral usava `icon='MOD_LENGTHWISE'`, removido no Blender 5.2; a caixa "Travessas" levantava `TypeError`
  e o painel não terminava de desenhar. Trocado por `MOD_LENGTH` (`armario_v2/panel.py`).
- As sete abas passam a uma grade de 2 colunas (4 linhas), e o título/atalhos e "Montagem"/"Vão ativo" ficam em
  linhas separadas: os rótulos completos do mockup aparecem na largura padrão da barra lateral, sem "Estr..." ou
  "Const...".
- `tests/blender_021_panel_visual.py` captura o painel numa janela real; a comparação com o mockup está em
  `_reversa_forward/021-plano-corte-camadas-gaveteiro/visual-parity.md`.

### Como a numeração foi calculada

`1.33.0 + 1 correção = 1.33.1` (patch, sem recurso novo).

## 1.33.0 — 2026-11-26

### Biblioteca

- Card branco de detalhe do módulo antes de inserir: clicar num módulo da grade abre um card claro com o nome, o
  ambiente, largura, altura e profundidade pré-preenchidos pelo catálogo e pelos padrões do Padrão de Dimensões, mais o
  seletor de ambiente (Cozinha, Banheiro, Dormitório, Sala, Home office) e os botões Inserir e Cancelar
  (`library_panel/detail_core.py`, `library_panel/ops_detail.py`, `library_panel/draw.py`, `library_panel/props.py`).
- Confirmar passa as medidas e o ambiente escolhidos para `caffmob.library_insert_model`, que agora aceita
  `width_mm`/`height_mm`/`depth_mm` e os repassa ao construtor de armários; módulos de preset sem variação continuam
  usando os valores do JSON (`library_panel/popover.py`).
- Arrastar o módulo cujo card está aberto leva as mesmas medidas e o ambiente definidos nele; sem card, o arraste
  mantém o comportamento anterior, com os valores do catálogo (`library_panel/ops_drag.py`, `library_panel/ops_click.py`).
- Validação contra o Padrão de Dimensões: máximos do módulo, faces de chapa (largura × altura, largura × profundidade,
  altura × profundidade) contra a chapa máxima do fornecedor e espessura da lateral. Medida inválida é recusada com
  mensagem no card e nada é criado; o filtro de acervo por ambiente e a galeria do Editor de Armário V2 continuam
  intactos.

### Como a numeração foi calculada

`1.32.0 + 1 feature entregue = 1.33.0`, mantendo a convenção do repositório de uma minor por entrega.

## 1.32.0 — 2026-11-25

Primeiro incremento desde a 1.27.0 (2026-11-23). Entre uma e outra entraram cinco features com código no pacote, sem
que a versão do manifesto acompanhasse — o que este lançamento corrige.

### Entrou desde a 1.27.0

- **020 — Conversão em armário:** leitura da seleção como um móvel, papéis por peça (laterais, bases, fundo e porta),
  armário v2 no envelope das peças, origem não destrutiva e geração sob demanda (`armario_v2/ponte.py`,
  `armario_v2/converter.py`).
- **021 — Plano de corte e camadas:** plano de corte em camadas, coleções de cena organizadas e conversão em gaveteiro
  (`cutting/`, `data/layers.py`).
- **022 — Frente do Mover Sobre:** a frente do objeto passa a ser considerada no encoste e no movimento.
- **023 — Janela do Construtor de Armários:** janela própria com preview frontal e corte lateral, painel de 7 abas,
  fila de pedidos com um passo de desfazer e edição do armário v2 (`armario_v2/window.py`, `canvas2d/`).
- **024 — Materiais, UV e preferência de exibição:** textura MDF clara empacotada, UV por face com veio, preferência
  de exibição por armário e aviso de migração (`armario_v2/mdf_core.py`, `face_uv_core.py`, `exibicao.py`).

### Biblioteca

- Acervo por ambiente: o catálogo de modelos e presets declara `environments` e a grade da Biblioteca mostra só o que
  pertence à categoria aberta (`library_panel/models_core.py`, `library_panel/draw.py`,
  `data/library_models.json`).
- Categoria fixa **Dormitório** (linha `DOR`), que faltava para o acervo de dormitório ficar acessível sem criar
  categoria manual (`library_panel/categories_core.py`).
- Módulos de dormitório, banheiro, sala e escritório no catálogo: roupeiro, cômoda, gabinete e espelheira de banheiro,
  buffet e estante de sala, armário de arquivo.

### Como a numeração foi calculada

`1.27.0 + 5 features entregues (020, 021, 022, 023, 024) = 1.32.0`, mantendo a convenção do repositório de uma minor
por entrega. A 019 (`redimensionar-e-colisao`) continua pausada, com apenas `requirements.md`, e não entra na conta.

## 1.27.0 — 2026-11-23

Textura por UV, veio em graus e conta-gotas por parte (feature 018).
