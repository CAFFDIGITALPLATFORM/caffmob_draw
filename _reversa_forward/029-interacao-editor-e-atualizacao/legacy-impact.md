# Legacy Impact: Interação do editor de armário v2 (onda 1)

> Identificador: `029-interacao-editor-e-atualizacao`
> Data: `2026-12-02` · revisão `2026-12-03`
> Política de edição do legado na execução: `allowLegacyEdits: true` com `allowedPaths` `["***", "caffmob_draw/*",
> "tests/*"]` — liberação irrestrita na prática.
> Escopo acumulado: **onda 1** (T001–T022), **onda 2** (T023–T041) e a revisão de 2026-12-03 (T032–T034, T038–T040, T042–T045).

## 1. Arquivos afetados

| Arquivo afetado | Componente | Tipo | Severidade | Justificativa |
|-----------------|------------|------|------------|---------------|
| `tests/_fixtures_029.py` | Harness da feature | componente-novo | LOW | Spec de três níveis, fábricas de `Divisao` e comparador de grade de 5 mm para as duas ondas (T001) |
| `_reversa_forward/029-interacao-editor-e-atualizacao/investigation.md` | Documentação da feature | regra-alterada | LOW | Seção 8 registra as citações do RAG para `UILayout`, desenho por `gpu.shader` e o desenho dentro de `IMAGE_EDITOR` (T002) |
| `tests/test_029_identidade.py` | Harness do núcleo v2 | componente-novo | LOW | Casamento por `origem`, fallback pela ordem das chapas do mesmo papel e recusa nomeada (T003) |
| `tests/test_029_vaos_edicao.py` | Harness do núcleo v2 | componente-novo | LOW | Mover, redimensionar, trocar eixo, fixar largura e duplicar com distância, na grade de 5 mm (T004) |
| `tests/test_029_vistas.py` | Harness da janela | componente-novo | LOW | Frontal obrigatória, atalho SPLIT/FRONTAL, zoom e pan por vista e layout em grade (T005) |
| `caffmob_draw/armario_v2/vaos.py` | Núcleo do construtor v2 | regra-nova | MEDIUM | `mover`, `redimensionar`, `fixar_largura`, `trocar_eixo`, `resolver_por_origem`, `GRADE` e `ESPESSURA_MINIMA`; a edição passa a existir no núcleo puro, em mm (T006–T010) |
| `caffmob_draw/armario_v2/vaos.py` | Núcleo do construtor v2 | delta-de-contrato-externo | LOW | `duplicar(distancia=None)`: sem o argumento, mantém o contrato da 017 (meio do maior vão livre); com distância, usa a cópia com folga mínima (T009) |
| `caffmob_draw/armario_v2/interacao.py` | Núcleo da janela | regra-alterada | MEDIUM | `PASSO` vai de 10 mm para 5 mm; entram `layout_em_grade`, `vista_no_ponto` e o estado puro de vistas, zoom e pan (T011) |
| `tests/test_interacao_armario.py` | Harness da janela | regra-alterada | LOW | Expectativas alinhadas ao passo de 5 mm (snap 13,7 → 15 e 16 → 15; cotas 655 e 815) (T011) |
| `caffmob_draw/armario_v2/window.py` | Janela do armário v2 | regra-alterada | HIGH | A sessão resolve a peça por `parte.origem` (não mais pela ordem das chapas) e ganha vistas, menu, edição e recusa de seleção obsoleta (T012, T014, T016–T018, T020) |
| `caffmob_draw/armario_v2/menu.py` | Menu do armário v2 | regra-alterada | HIGH | A exclusão usa o `uid` resolvido por `origem` e a mensagem vira "Seleção desatualizada…"; o menu de toque longo com seis ações, layout e hit test passa a ser desenhado por `gpu` (T013, T017) |
| `caffmob_draw/armario_v2/preview.py` | Desenho da janela | regra-alterada | MEDIUM | `desenhar_preview` desenha N vistas em grade, com rótulo e zoom/pan próprios por vista (T015) |
| `caffmob_draw/armario_v2/ops_window.py` | Modal da janela | regra-alterada | HIGH | Toque longo de 4 s, clique fora fechando o menu, números/RET/ESC, zoom e pan pelas coordenadas da região e os operadores `BTM_OT_ArmarioV2WindowRotacionar` e `BTM_OT_ArmarioV2WindowFixarLargura` (T016–T019) |
| `caffmob_draw/selection/component_select.py` | Seleção por componente | regra-nova | MEDIUM | `expandir_componente` inscreve os descendentes do componente na seleção da janela (T020) |
| `caffmob_draw/data/translations/armario_v2.json` | Tradução | delta-de-dados | LOW | 26 chaves novas (seis ações, modos inline, recusas e nomes das vistas), 406 entradas no total, sem chave repetida noutro catálogo (T021) |
| `tests/blender_029_janela.py` | Ensaio no Blender | componente-novo | MEDIUM | Ensaio headless do ensaio da janela: identidade, exclusão por `uid`, menu de 4 s com seis ações, quatro vistas, mover/cancelar e seleção por componente (T022) |

## 2. Diff conceitual por componente

**Núcleo do construtor v2 (`vaos.py`).** Antes, a árvore de vãos só nascia e duplicava: não havia como mover uma peça
existente, mudar o papel do vão nem fixar largura. Agora a mesma árvore imutável ganha cinco operações puras em mm, todas
com snap de 5 mm, parada no limite do vão e folga mínima de 80 mm mais a espessura. Fixar largura tem dois ramos: a
prateleira estica a espessura até encostar, a divisória apenas desloca até a menor folga zerar. `resolver_por_origem`
devolve a linha pelo `uid` gravado em `parte.origem`, cai na ordem das chapas do mesmo papel quando o campo está vazio e
nomeia a recusa quando nada casa — é a base da identidade da 029. `duplicar` continua aceitando o uso antigo: sem
`distancia`, o comportamento é o da 017.

**Janela (`window.py`, `preview.py`, `ops_window.py`, `menu.py`).** A sessão guardou a forma da 023 (uma vista, um zoom,
um pan) e passou a ter `vistas_ativas` com a frontal obrigatória, zoom e pan por vista, atalho `vista` SPLIT/FRONTAL,
`rects` de cada vista desenhada, o estado do menu de toque longo e um único `edicao` corrente. O desenho deixou de ser
uma vista só: `desenhar_preview` pinta N vistas em grade, cada uma com seu rótulo e seu enquadramento. O modal troca o
despacho direto por uma máquina: PRESS arma o toque de 4 s, o timer abre o menu, o clique no item inicia Mover,
Redimensionar, Duplicar, Rotacionar, Fixar largura ou Medida, e cada gesto recalcula a partir da base do gesto (sem
acumular) e fecha com um único passo de desfazer. A soltura que abriu o menu é ignorada, e clique fora fecha sem tocar no
armário.

**Identidade e seleção (`vaos.resolver_por_origem`, `window`, `menu`, `component_select`).** `objetos_da_selecao` e
`divisao_da_peca` deixaram de casar a chapa pela posição na lista e passaram a casar por `parte.origem`; quando a peça
não tem linha correspondente, a mensagem é "Seleção desatualizada: a peça não corresponde mais à estrutura do armário",
não mais "Nenhuma peça encontrada". A seleção por componente passou a inscrever os descendentes e mantém o item clicado
ativo.

**Texto (`armario_v2.json`).** Todas as mensagens novas da onda 1 (seis ações, modos inline, recusas e nomes das vistas)
entraram no catálogo da área, nas duas línguas; a chave `Planta baixa` foi reaproveitada do catálogo existente em vez de
repetida, porque o teste de cobertura recusa msgid em dois arquivos.

## 3. Preservadas

- RN-CABINET_EDITOR-01 — cada confirmação da janela continua gravando **um** passo de desfazer; Cancelar devolve o
  armário ao estado da abertura (`window.encerrar_edicao`).
- RN-CABINET_EDITOR-11 e RN-CABINET_EDITOR-12 — divisões continuam filhas diretas da raiz e os caminhos de vão seguem em
  cadeia `s0`, `s0.b`…; a edição nova só regrava a coleção pelo caminho existente.
- RN-SELECTION-09 e RN-SELECTION-10 — Alt + clique isenta a peça, o interruptor "Seleção por componente" continua salvo
  no arquivo e ligado por padrão; a 029 só acrescenta os descendentes à seleção da janela.
- RN-CANVAS2D-01 e RN-CANVAS2D-02 — o zoom continua ancorado no ponto sob o cursor e sem teto, agora por vista.
- RN-CANVAS2D-08 — a janela do armário continua um Image Editor sem imagem, com painel lateral próprio.
- Regra da 017: duplicar mantém o mínimo de 80 mm mais a espessura; sem `distancia`, o ponto de partida continua sendo o
  meio do maior vão livre (teste `test_017_vaos` verde).
- W008 da 017 (i18n) — todo texto novo tem `pt_BR` e `en_US` e cada msgid pertence a um arquivo só
  (`test_i18n_coverage` verde, 3 casos).

## 4. Modificadas

- Passo de snap: a grade de 10 mm da janela virou **5 mm** em `interacao.PASSO` e no núcleo; as expectativas de
  `test_interacao_armario.py` acompanharam (T011).
- Contrato de `vaos.duplicar`: ganhou `distancia` opcional (T009). Uso antigo preservado, uso novo com folga mínima.
- Mensagem de exclusão sem linha correspondente: "Nenhuma peça encontrada" → "Seleção desatualizada: a peça não
  corresponde mais à estrutura do armário" (T013).
- `JanelaSessao`: uma vista/um zoom/um pan → `vistas_ativas`, `zoom_por_vista`, `pan_por_vista`, `vistas_rects`, `menu`
  e `edicao` (T014, T016).
- `desenhar_preview`: uma vista → N vistas em grade, respeitando `canvas2d.window.visible_width` (T015).
- Modal da janela: despacho direto → máquina de toque longo de 4 s, menu de seis ações e edição com número inline
  (T016–T019).
- `objetos_da_selecao` e `divisao_da_peca`: casamento por posição na lista → casamento por `parte.origem`, com recusa
  nomeada (T012, T013).

## 5. Onda 2 (2026-12-02 e revisão 2026-12-03)

Onda 2 executada até T029 e depois T035–T037/T041 em 2026-12-02; a revisão de 2026-12-03 fechou T030–T034, T038–T040 e T042–T045.

| Arquivo afetado | Componente | Tipo | Severidade | Justificativa |
|-----------------|------------|------|------------|---------------|
| `tests/fixtures/mobi_index_029.json` (+ variantes) | Updater | componente-novo | LOW | Índice real do MOBI gravado em 2026-12-02 (5 itens, 1.39.0) e as variantes sem plataforma e com hash divergente (T023) |
| `caffmob_draw/updater/index.py` | Updater | componente-novo | HIGH | `GET` com `User-Agent` do Blender, timeout de 3 s, parse, comparação semântica e escolha do pacote; puro no que dá (T026) |
| `caffmob_draw/updater/download.py` | Updater | componente-novo | MEDIUM | Thread com `Content-Length`, cancelamento, parcial descartado e entrega por `bpy.app.timers` (T027) |
| `caffmob_draw/updater/install.py` | Updater | componente-novo | HIGH | Tamanho, sha256, manifesto na raiz, mesmo `id`, backup e troca no `EXTENSIONS` do usuário (T028) |
| `caffmob_draw/updater/props.py` | Updater | componente-novo | MEDIUM | Preferências (`verificar_no_startup`, `canal`, `ultima_verificacao`) e `WindowManager.btm_updater` (T029) |
| `caffmob_draw/updater/ui.py` | Updater | componente-novo | MEDIUM | Diálogo Aceitar/Recusar e barra desenhada por `canvas2d.draw`, sem `wm.progress_*` (T035) |
| `caffmob_draw/updater/restart.py` | Updater | componente-novo | HIGH | Salvar, relançar com o arquivo e fechar; falha no relançamento mantém o Blender aberto com instrução (T036) |
| `caffmob_draw/updater/__init__.py`, `caffmob_draw/__init__.py` | Registro do add-on | regra-nova | MEDIUM | Registro do pacote e verificação única por sessão disparada por `load_post` e por timer de registro, em thread (T037) |
| `tests/test_029_updater_indice.py`, `tests/test_029_updater_instalacao.py`, `tests/blender_029_updater.py` | Harness | componente-novo | LOW | 29 testes puros e 21 verificações contra índice falso local (T024, T025, T041) |
| `caffmob_draw/armario_v2/vaos.py` | Núcleo do construtor v2 | regra-alterada | HIGH | Coluna de largura zero mantém o nome reservado: a peça do vão vizinho não some mais (achado da sessão gráfica) |
| `caffmob_draw/armario_v2/window.py` | Janela do armário v2 | regra-alterada | HIGH | `armario_root` re-resolvido pelo nome depois de desfazer — a janela sobrevive ao Ctrl+Z |
| `caffmob_draw/armario_v2/menu.py`, `data/translations/armario_v2.json` | Menu e tradução | regra-alterada | LOW | Campo inline ancorado na peça; chave "Rotacionar" acrescentada (407 entradas) |

Preservadas: as regras 🟢 da onda 1 (grade de 5 mm, vistas com frontal obrigatória, exclusão por `origem`, passo único
de desfazer por gesto, `duplicar` sem distância igual à 017). Modificada: a varredura da árvore de vãos passou a
reservar nomes de colunas/faixas vazias — muda o resultado de `build.pecas` quando uma divisória encosta na parede.

## 6. Revisão 2026-12-03 — janela da Biblioteca, aplicação em duas etapas e updater manual

| Arquivo afetado | Componente | Tipo | Severidade | Justificativa |
|-----------------|------------|------|------------|---------------|
| `caffmob_draw/canvas2d/window.py` | Janela 2D | regra-nova | MEDIUM | `open_view3d_window` duplica a área 3D mantendo `VIEW_3D`, para a Biblioteca MAX usar o mesmo keymap/operadores |
| `caffmob_draw/library_panel/window.py` | Biblioteca | componente-novo | HIGH | Abre/fecha a janela própria, fallback para a viewport, reset de janela morta e ponteiros 64-bit em string |
| `caffmob_draw/library_panel/props.py` | Biblioteca | delta-de-dados | LOW | Campos de sessão `window_ptr`, `area_ptr`, `restore_area_type`, `window_x/y/width/height` |
| `caffmob_draw/library_panel/draw.py` | Biblioteca | regra-alterada | HIGH | O MAX desenha só na área da janela própria; a viewport principal não repete o painel; janela morta volta para OPEN |
| `caffmob_draw/library_panel/ops_click.py` | Biblioteca | regra-alterada | HIGH | MAXIMIZE/categoria abrem a janela; fechar/minimizar/Esc/clique fora fecham e devolvem o modo |
| `caffmob_draw/library_panel/ops_drag.py` | Aplicação de textura | regra-alterada | HIGH | `MIN` durante a aplicação e restauração; `ray_hit` devolve polígono; prévia fantasma, contorno e rótulo |
| `caffmob_draw/armario_v2/preview.py` | Preview | regra-alterada | MEDIUM | Contorno da seleção em segunda passada (não fica sob a porta) e `componente` nos hits |
| `caffmob_draw/selection/component_select.py` | Seleção | regra-alterada | MEDIUM | Agrupa por `modulo` quando o hit traz o campo; fallback para a subárvore da vista |
| `caffmob_draw/armario_v2/props.py` | Sessão | delta-de-dados | LOW | `WindowManager.btm_armario_sessao.vistas_ativas` |
| `caffmob_draw/armario_v2/window.py` | Sessão | regra-alterada | MEDIUM | Persiste e restaura as vistas ativas no `WindowManager` |
| `caffmob_draw/__init__.py` | Preferências | regra-alterada | MEDIUM | Caixa de atualizações com o botão **Verificar agora** |
| `caffmob_draw/updater/ui.py` | Updater | regra-reutilizada | LOW | O operador `caffmob.updater_check` já existia; agora aparece nas preferências |
| `caffmob_draw/data/translations/updater.json` | Tradução | componente-novo | LOW | “Atualizações” e “Verificar agora” em pt-BR/en-US |
| `caffmob_draw/data/translations/library.json` | Tradução | delta-de-dados | LOW | “Clique sobre a peça…”, “Aplicar em: {}” e “Alvo inválido” |
| `tests/blender_029_janelas.py` | Ensaio | componente-novo | LOW | Estado da janela/fallback, vistas, `ray_hit` com polígono, módulo e operador manual |
| `tests/blender_029_janela.py` | Ensaio | regra-alterada | LOW | Divisória recém-gerada e subárvore da seleção |
| `tests/blender_014_drag_smoke.py` | Ensaio | regra-alterada | LOW | `ray_hit` passa a devolver três valores |

**Biblioteca MAX (`library_panel/window.py`, `draw.py`, `ops_click.py`).** O MAX deixou de ser um retângulo desenhado
por cima da viewport principal: ele abre uma janela própria de `VIEW_3D` (a mesma do fluxo de `screen.area_dupli`),
mantendo o keymap `3D View`, o `RegionView3D`, o clique e o arraste existentes. A viewport principal não repete o
painel enquanto a janela está viva; se a duplicação falhar, o MAX continua na viewport como fallback. Os ponteiros
de janela/área são guardados como string porque um ponteiro de 64 bits não cabe no `IntProperty`.

**Aplicação de textura (`ops_drag.py`).** O gesto virou duas etapas: ao escolher a textura, a Biblioteca desce para
`MIN`, a janela flutuante some e o modal desenha a prévia fantasma no cursor; o `ray_hit` devolve também o polígono,
o contorno e o rótulo com o nome do objeto/face aparecem só no alvo válido; a soltura aplica e o `Esc` cancela,
restaurando o painel. O arraste direto entre janelas continua inviável em Python; o resultado (aplicar só na face
contornada) é preservado.

**Seleção (`preview.py`, `component_select.py`).** O contorno dos selecionados passou a ser desenhado numa segunda
passada, depois de todas as peças, para não ser coberto pela porta ou por outra peça seguinte. O agrupamento usa
`modulo` quando o hit traz o campo; sem ele, mantém a subárvore da vista.

**Sessão e updater (`armario_v2/props.py`, `window.py`, `__init__.py`).** As vistas ativas são gravadas em
`WindowManager.btm_armario_sessao` e restauradas na sessão seguinte; o retângulo da Biblioteca continua em
`btm_library.rect`. A verificação manual ganhou o botão **Verificar agora** nas preferências, reutilizando o
operador e o diálogo existentes.

Preservadas: W005/W006 (identidade por `origem`), W007 (menu de 4 s), W008 (vistas com frontal obrigatória),
W009 (um passo de desfazer por gesto), W011 (subárvore da seleção) e W012 (i18n). Modificadas: a superfície do MAX,
o gesto de textura (direto → duas etapas), a ordem do contorno da seleção e a persistência das vistas.
