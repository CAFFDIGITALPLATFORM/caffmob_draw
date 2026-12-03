# Investigation — 029 interação do editor, janelas e atualização

> Data: `2026-12-02` · revisão `2026-12-03`
> Requirements: `_reversa_forward/029-interacao-editor-e-atualizacao/requirements.md`
> Objetivo: registrar as alternativas avaliadas para os cinco pontos onde a solução não estava óbvia.

## 1. Janela flutuante fora da viewport

**Problema.** `move_over/ops_dialog.py` desenha em `bpy.types.SpaceView3D.draw_handler_add(self._draw, (), 'WINDOW',
'POST_PIXEL')` e calcula o retângulo em `_layout(context)` a partir de `context.region`: `x = max(8, (region.width -
width) / 2.0)` e, quando arrastada, `x = max(8, min(origin[0], region.width - width - 8))`. O `min`/`max` contra
`region.width` é o que prende a janela: nenhuma coordenada pode sair do retângulo da região. O requisito (RF-11,
RF-12) pede arrastar para fora da área 3D View.

| Alternativa | Como funciona | Por que foi aceita ou descartada |
|---|---|---|
| Painel maior dentro da mesma região | Só mudar escala e limites | Descartada: o requisito é sair da viewport; a matemática do clamp continua a mesma |
| Popup de operador (`invoke_popup`, `dialog`) | Desenha `UILayout` numa caixa flutuante do Blender | Descartada: não ancora no ponto do toque, não hospeda vistas desenhadas com `gpu`, fecha com o primeiro clique |
| `Space`/área própria do add-on | Tela customizada | Descartada: exige `SpaceType` registrada em C, fora do alcance de extensão em Python |
| Duplicar a área numa janela do sistema e trocar o tipo | `bpy.ops.screen.area_dupli` + `area.type = 'IMAGE_EDITOR'` | **Aceita**: é exatamente o que `canvas2d/window.py#open_window` já faz para o Editor de Paredes e para o construtor v2, com fallback para a área atual quando a janela nova não pode ser criada |
| Janela sempre-no-topo do SO | `wm.window_new` com flags nativas | Descartada no `requirements.md` (fora de escopo por decisão) |

**Consequência aceita.** O desenho passa a medir `region` da janela nova, e o clamp de arraste muda de "dentro da
região" para "dentro da tela do sistema", com a posição guardada no `WindowManager`. O `MoveOver` (`move_over/scene.py`)
e o guarda de colisão não mudam: só a superfície de desenho e a captura de evento.

## 2. Gesto: toque longo de 4 s com menu, e "Mover" como item

**Problema.** Dois limiares no mesmo alvo (4 s menu, 5 s movimento) produzem ambiguidade — o menu abriria antes. A
decisão do titular na sessão de clarify (D-01) foi: **um gesto só**, o menu abre ao deixar pressionado e o movimento
é um item dele.

| Alternativa | Por que foi aceita ou descartada |
|---|---|
| Menu na soltura entre 4 s e 5 s; movimento aos 5 s (opção "c") | Descartada pelo titular: o movimento deixa de ser um gesto próprio |
| Menu abre aos 4 s com o botão pressionado; movimento é item do menu | **Aceita**: um limiar só, descoberta das seis ações no mesmo lugar |
| Alça/borda para mover e corpo para o menu | Descartada: exige alça descobrível e o mockup não a tem |

**Detalhe que a decisão obriga a resolver.** Se o menu abre com o botão ainda pressionado e ancorado no ponto da
pressão, a soltura cai **dentro** do menu e ativaria o item sob o cursor. Por isso RN-04 exige: a soltura que
encerra a pressão longa não ativa item nenhum; a escolha só acontece num novo clique/toque. É a diferença entre um
menu usável e um "Duplicar" acidental a cada tentativa de mover.

Alternativa de implementação considerada: capturar `PRESS` com timer e `RELEASE` com um `flag` de "soltura
inicial". É o que se faz no enum, com estado em `JanelaSessao` (não em variável de módulo, que sobreviveria à
janela anterior — defeito já corrigido na 028).

## 3. Rotação de 90° no modelo do v2

**Problema.** `Divisao` guarda `uid`, `eixo` (`VERTICAL`/`HORIZONTAL`), `vao`, `posicao`, `tipo`, `espessura`,
`recuo_tras`, `recuo_frente`. O "papel" da peça **é** o `eixo`; a `posicao` é medida no eixo da peça dentro do vão.

| Alternativa | Por que foi aceita ou descartada |
|---|---|
| Trocar o `eixo` e reencaixar no vão do centro | **Aceita** (D-02 do clarify): é o único giro com sentido físico — a peça longa em X passa a longa em Z |
| Girar só o veio (`grain_angle`) | Descartada nesta feature: é produção, não geometria; fica como endurecimento futuro |
| Girar a malha da peça e largar a divisão | Descartada: o `Gerar` recria a peça a partir da spec e apagaria o giro; a lista de corte perderia a origem |
| Trocar espessura por profundidade (seção transversal) | Descartada: o modelo tem uma `espessura` só e o encaixe não mudaria |

**Risco dominante.** Repartir a árvore é a operação mais cara de `vaos.py`: a peça muda de vão e o vão de destino
passa a ter duas filhas. Peças que já existiam dentro do vão de destino podem ficar sem lugar. Mitigação: recusar o
giro quando a repartição não for limpa, provar em teste puro com árvore de três níveis e só depois ligar ao menu.

## 4. Exclusão falsa: por que "não encontrada" com a peça selecionada

Duas rotas de resolução convivem hoje:

- `window.objetos_da_selecao(root, s)` monta `nomes = {item['nome'] ...}` e filtra `root.children` comparando
  `filho.name in nomes`. Nome de objeto no Blender recebe sufixo `.001` em duplicata e muda quando a peça é regerada;
  quando nenhum nome casa, o lote volta vazio e `aplicar_lote` levanta "Nenhuma peça selecionada".
- `menu.divisao_da_peca(raiz, obj)` conta quantas chapas de divisão vieram antes da peça em `build.pecas` e indexa
  `armario.divisoes` — funciona só enquanto a ordem de geração for exatamente a ordem da coleção.
- `window.uid_selecionado(s)` já documenta o caminho certo: "A ligação certa é o campo `origem` (029)".

`BTM_PG_ArmarioParte.origem` **já existe** (`props.py`, com comentário `(029)`) e o `build.py` já grava
`origem_uid=divisao.uid` em cada chapa gerada. Ou seja: o dado está lá desde a 017/026 e o editor não o usa.

| Alternativa | Por que foi aceita ou descartada |
|---|---|
| Resolver por `parte.origem` com fallback pela ordem das chapas do mesmo papel | **Aceita**: cobre armário gerado antes do campo existir, sem migração |
| Só corrigir os nomes (prefixo estável) | Descartada: continua frágil a duplicata e a regeração |
| Índice por posição na coleção | Descartada: quebra quando o usuário apaga uma peça do meio |

## 5. Vistas de corte no preview

Hoje `preview.desenhar_preview` lê `sessao.vista` com três valores (`SPLIT`, `FRONTAL`, `LATERAL`), desenha a
elevação frontal em X×Z e **um** corte lateral em Y×Z, com `zoom_frontal`/`pan_frontal` e `zoom_lateral`/`pan_lateral`.
O requisito pede frontal fixa + planta baixa + corte direito + corte esquerdo.

| Alternativa | Por que foi aceita ou descartada |
|---|---|
| `vistas_ativas` na sessão + grade no mesmo desenho | **Aceita**: um handler só por área, um clique por `hits` (o desenho já devolve a lista de retângulos clicáveis), zoom/pan por vista como já é feito |
| Uma área (janela) por vista | Descartada: quatro janelas do sistema para o mesmo armário, e o requisito manda o layout refluir sem cobrir o painel |
| Manter `SPLIT` e trocar só a direita | Descartada: só permite duas vistas |

**Compatibilidade.** A toolbar atual (`sessao.vista`) vira atalho: `SPLIT` = frontal + direita, `FRONTAL` = só
frontal. O ensaio `blender_023_janela_open` continua valendo.

## 6. Barra de download e instalação

| Alternativa | Por que foi aceita ou descartada |
|---|---|
| `wm.progress_begin/update/end` | Descartada: desenha a barra genérica do Blender, sem estados e sem cancelar (RF-16 pede barra própria) |
| Barra desenhada em `canvas2d.draw` na janela do updater | **Aceita** (D-13): indeterminada até o tamanho ser conhecido, determinada de 0 a 100% depois, com bytes e botão de cancelar |
| Instalar sobrescrevendo a pasta em uso | Descartada: permissão e corrupção da instalação ativa (D-14) |
| Instalar em `bpy.utils.user_resource('EXTENSIONS')` e pedir reinício | **Aceita**: pasta do usuário, a mesma convenção de `extension_path_user`; o add-on em execução não é recarregado |
| `importlib.reload` sem reiniciar | Descartada: módulos com `bpy.types` registrados e handlers ativos não sobrevivem a reload confiável |

**Threading.** O projeto proíbe thread tocando `bpy`. O download usa `urllib.request` numa thread e entrega
progresso e resultado por `bpy.app.timers` na thread principal, como o `reflow_handler` e o `component_select` já
fazem.

## 7. Fontes consultadas

- `caffmob_draw/canvas2d/window.py` (`open_window`, `prepare`, `close_later`, `window_alive`) — mecanismo de janela
  própria do projeto, verificado neste levantamento.
- `caffmob_draw/move_over/ops_dialog.py#_layout` — clamp que prende a janela à região.
- `caffmob_draw/library_panel/{draw.py,ops_drag.py}` — modos MIN/OPEN/MAX, `ray_hit` e o modal de arraste.
- `caffmob_draw/armario_v2/{vaos.py,interacao.py,preview.py,window.py,menu.py,build.py,props.py}`.
- `_reversa_sdd/architecture.md#Re-extração 2026-10-10` (§Limites e organização, §Persistência e unidades).
- `_reversa_sdd/addenda/017-construtor-armario-v2.md`, `_reversa_sdd/addenda/biblioteca-acervo-detalhe-arraste.md`.
- `.agents/skills/publicar-addon-mobi/references/runbook-mobi.md#3` e `#4` — formato do índice e do hash que o
  updater tem de conferir.
- API do Blender: conferir com `python3 docs/rag/tools/rag_search.py --symbol <símbolo>` antes de codificar
  (`bpy.ops.screen.area_dupli`, `bpy.types.SpaceView3D.draw_handler_add`, `bpy.app.timers.register`,
  `bpy.ops.wm.quit_blender`, `bpy.app.binary_path`, `bpy.utils.user_resource`). Nenhuma assinatura foi dada como
  certa por memória neste documento: são candidatas a confirmar na execução, conforme a regra do projeto.

## 8. Conferência de API da execução (T002, onda 1)

Assinaturas conferidas no RAG em `2026-12-02`, antes de codificar o menu e o desenho da janela:

| Símbolo usado na onda 1 | Prova no RAG | Uso nesta feature |
|---|---|---|
| `bpy.types.Menu` | `docs/rag/blender-api/corpus/bpy.types.Menu.md#bpy.types.Menu` — "class bpy.types.Menu(bpy_struct) — Editor menu containing buttons"; o arquivo traz o `Basic Menu Example` com `draw(self, context)` | Continua no menu de contexto da vista 3D (`BTM_MT_ArmarioV2WindowContext` e `VIEW3D_MT_object_context_menu`); o menu de toque longo da janela **não** usa `Menu`, porque a área é `IMAGE_EDITOR` e o popup fecha no primeiro clique (D-02) |
| `bpy.types.UILayout` | `docs/rag/blender-api/corpus/bpy.types.UILayout.md#bpy.types.UILayout` — "User interface layout in a panel or header" | Só nos menus nativos (`layout.operator`, `layout.separator`) já existentes; o menu de 4 s é desenhado por `gpu`, sem `UILayout` |
| `gpu.shader.from_builtin` | `docs/rag/blender-api/corpus/gpu.shader.md#gpu.shader.from_builtin` — `from_builtin(shader_name, *, config='DEFAULT')`, com o `mat4 ModelViewProjectionMatrix` lido do `gpu.matrix` | Desenho do menu de toque longo e do valor inline, com `UNIFORM_COLOR` como em `preview._retangulo` |
| `blf.size(fontid, size)` / `blf.draw(fontid, texto)` | `docs/rag/project/02_padroes_blender_5_2.md#Receitas verificadas` (linhas 113 e 116) — sem argumento `dpi` na 5.2 | Rótulos do menu e o número editável da peça |
| `gpu_extras.batch.batch_for_shader` | `docs/rag/project/02_padroes_blender_5_2.md#Receitas verificadas` | Mesmo caminho de lote único por retângulo do preview |

Conclusão: nenhuma assinatura nova fora do que o projeto já usa em `preview.py`; o menu de 4 s fica no `draw_handler`
da janela (`WINDOW`/`POST_PIXEL`), como D-02 decidiu.

## 9. Onda 2 — Biblioteca MAX: por que a janela própria foi recusada (2026-12-02)

> **Superada em 2026-12-03:** o titular reviu a opção A. A Biblioteca MAX volta a ser janela própria; o arraste direto entre janelas continua inviável, então o gesto passa a ser em duas etapas. Ver §10.

O T030 mostrou a saída para o "Mover sobre": um modal do Blender só recebe eventos da janela em que foi lançado, então
o diálogo é **reaberto** dentro da janela duplicada (`temp_override`) e é essa instância que captura mouse e Esc. A
mesma receita não serve para a Biblioteca no modo MAX, porque o gesto exigido é um arrasto **entre janelas**:

| Restrição | Onde está | Consequência |
|---|---|---|
| O modal só recebe eventos da sua janela | `bpy.types.WindowManager.modal_handler_add` | Um arraste iniciado na janela da Biblioteca não acompanha o mouse quando ele sai para a viewport |
| O keymap da Biblioteca é do tipo `VIEW_3D` | `library_panel/ops_click.py#_registrar_keymap` (`keymaps.new(name='3D View', space_type='VIEW_3D')`) | Numa área `IMAGE_EDITOR` nenhum clique, hover ou Esc da Biblioteca dispara |
| O ray-cast do arraste exige `RegionView3D` | `library_panel/ops_drag.py#ray_hit` (`context.region_data`) | Não existe viewport 3D na janela do painel, e o alvo está na outra janela |
| Não há drag-and-drop entre janelas em Python | RAG 5.2: `bpy.types.FileHandler` (arquivos) e `bpy.ops.ui.drop_material` (slots de material) | O alvo de soltar teria de ser criado em C |

Alternativas avaliadas:

- **A (aceita)** — manter o painel MAX na viewport e reduzir a cobertura: preserva o arraste atual, que funciona, e
  resolve a dor original (o painel cobre os botões) sem travar a máquina de janelas.
- **B (recusada)** — MAX em janela própria só para exibir: o painel aparece, mas o arraste para a cena fica
  impossível; serve para navegar o catálogo, não para a feature.
- **C (recusada)** — duplicar a área mantendo `VIEW_3D` na janela nova: o keymap e o ray-cast passam a existir lá
  dentro, mas o alvo do arraste (o modelo) continua na outra janela — o mesmo bloqueio, só com mais código.

**Decisão do titular (2026-12-02): opção A.** O MAX continua na viewport e o comando de maximizar posiciona o painel
na maior área livre, no tamanho inicial, descontando os retângulos do HUD (`grid_core.free_rect`). As opções B e C
foram recusadas porque nenhuma preserva o arraste da Biblioteca para a cena, que é o gesto principal da feature.
T033/T034 (minimização e contorno durante o arraste) seguem na viewport, sem depender da máquina de janelas.

## 10. Revisão 2026-12-03 — janela própria, gesto em duas etapas e seleção

A sessão de `/reversa-clarify` de 2026-12-03 fechou cinco decisões que alteram o plano:

1. **Menu de 4 s + Mover como item.** O pedido de 5 s foi descartado: não há segundo limiar no mesmo alvo.
2. **Biblioteca MAX em janela própria.** A opção A da §9 fica superada. A janela sai da 3D View e lembra a posição.
3. **Componente é a subárvore do módulo.** A seleção por componente destaca a raiz e todos os descendentes reais, não
   todas as peças da mesma vista.
4. **Exclusão de divisória recém-gerada.** O caso mínimo é a primeira exclusão na vista frontal; não pode responder
   "Nenhuma peça encontrada".
5. **Rótulos do updater.** Manter "Aceitar/Recusar" e "Reiniciar agora/Depois".

### 10.1 Por que a aplicação vira duas etapas com prévia fantasma

A §9 provou que o modal só recebe eventos da janela em que foi lançado, que o keymap da Biblioteca é `VIEW_3D` e que
o ray-cast exige `RegionView3D`. Com a Biblioteca em janela própria, o arraste direto entre janelas continua
impossível em Python. A solução é preservar o **resultado** e mudar o **gesto**:

1. O usuário escolhe a textura na janela flutuante e clica em **Aplicar** (ou **Arrastar**).
2. A janela minimiza; um modal nasce na viewport com a textura escolhida, segue o mouse e faz ray-cast da face.
3. A prévia fantasma da textura acompanha o cursor, a face válida é contornada e recebe um rótulo curto com o nome
   do objeto/face; o clique aplica, o Esc cancela e a janela volta ao estado anterior.

Isso mantém RF-13/RF-14 (minimizar, contornar, identificar e aplicar só no alvo) e atende RF-12 (janela fora da 3D
View). A contrapartida é que o gesto deixa de ser um arraste contínuo entre janelas; o onboarding e o ensaio de
janelas devem dizer isso explicitamente.

### 10.2 Impacto no código e nos testes

- `library_panel/draw.py`: o MAX passa a usar `canvas2d.window.open_window`; a posição vai para o `WindowManager`.
- `library_panel/ops_drag.py`: o `ray_hit` devolve face/polígono; o modal de aplicação na viewport desenha a prévia
  fantasma, o contorno e o rótulo da face e aplica no clique; a janela flutuante minimiza ao entrar no modo.
- `selection/component_select.py#expandir_componente`: trocar o filtro por `vista` pela subárvore real do módulo.
- `armario_v2/window.py`/`menu.py`: a exclusão por `origem` precisa cobrir a divisória recém-gerada; teste de
  regressão com a primeira exclusão na frontal.
- `updater/ui.py`: manter "Aceitar/Recusar" e "Reiniciar agora/Depois"; acrescentar o botão **Verificar agora** nas
  preferências, reutilizando a mesma checagem do startup.

### 10.3 Verificação manual e identificação da face

A verificação manual não é um campo persistente: é um operador **Verificar agora** nas preferências que reutiliza o
mesmo índice, o mesmo timeout e o mesmo diálogo do startup. O estado `dispensada_versao` não é limpo por ela; a
checagem manual só força uma nova leitura e mostra o resultado.

O rótulo da face é derivado do objeto/face atingidos pelo `ray_hit` e desenhado junto do contorno. Em alvo inválido,
o contorno e o rótulo não aparecem (ou recebem a marca de recusa), para não prometer uma aplicação que não vai
acontecer.
