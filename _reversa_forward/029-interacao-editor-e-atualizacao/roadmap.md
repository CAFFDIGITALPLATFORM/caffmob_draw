# Roadmap: Interação do editor de armário v2, vistas, janelas flutuantes e atualização

> Identificador: `029-interacao-editor-e-atualizacao`
> Data: `2026-12-02` · revisão `2026-12-03`
> Requirements: `_reversa_forward/029-interacao-editor-e-atualizacao/requirements.md`
> Confidência: 🟢 CONFIRMADO, 🟡 INFERIDO, 🔴 LACUNA

## 1. Resumo da abordagem

A 029 é um delta sobre o construtor v2 já existente (`armario_v2`: `spec.py`, `vaos.py`, `build.py`, `preview.py`,
`window.py`), não uma reescrita. A entrega vai em **duas ondas**, porque o relato mistura um defeito que trava a
edição (exclusão falsa) com um canal de distribuição novo (updater), e nada obriga os dois ao mesmo deploy.

A **onda 1** fecha o editor: identidade estável da peça (`parte.origem`, que o `build.py` já grava), gesto único de
toque longo com o menu de seis ações na janela, núcleo puro de edição em `vaos.py`/`interacao.py` com grade de 5 mm
e parada no limite, e o preview desenhando as vistas de corte opcionais a partir da sessão. A **onda 2** tira
"Mover sobre" e a Biblioteca de dentro da viewport (janela própria pela mesma máquina do editor de armário),
minimiza a Biblioteca durante o arraste, contorna o alvo da textura e acrescenta o módulo `updater/` com verificação
no startup, download com barra desenhada, verificação de hash e reinício do Blender.

A regra que atravessa as duas ondas: **cálculo puro sem `bpy`** (`vaos.py`, `interacao.py`, `updater/index.py`) prova
o contrato em teste unitário; a janela e os handlers só desenham e traduzem evento em chamada.

## 2. Princípios aplicados

`.reversa/principles.md` **não existe** neste projeto (verificado em 2026-12-02), então não há princípio formal para
avaliar. Valem as regras de projeto de `CLAUDE.md`, que a feature observa:

| Regra de projeto (`CLAUDE.md`) | Como a feature se relaciona | Status |
|--------------------------------|------------------------------|--------|
| Diferença de versão do Blender só em `compat.py` | O updater e as janelas não testam `bpy.app.version` fora de `compat.py` | respeita |
| `bpy.props` por atributo, nunca por `obj["..."]` | `parte.origem` e os campos de sessão são lidos por atributo | respeita |
| Operador que altera dados tem `{'REGISTER','UNDO'}` | Mover, rotacionar, redimensionar, fixar largura, duplicar e excluir entram na fila do modal que já grava `UNDO` | respeita |
| Todo `draw_handler_add`/`modal_handler_add` tem remoção em todos os caminhos | A janela "Mover sobre" migra para janela própria e o overlay do arraste é removido ao soltar, ao cancelar e em `unregister` | respeita |
| Sem threads tocando `bpy`; resultado aplicado na thread principal | O download roda em thread e entrega por `bpy.app.timers` | respeita |
| Textos de UI em pt-BR + `data/i18n.py` | Novas strings entram em `translations/armario_v2.json`, `move_over.json`, `library.json` e num `updater.json` novo | respeita |
| Referência da API conferida no RAG, não de memória | A execução começa por `rag_search.py` dos símbolos novos (`screen.area_dupli`, `wm.quit_blender`, `gpu.shader`, `UILayout`) | respeita |

## 3. Decisões técnicas

| ID | Onda | Decisão | Justificativa | Alternativas descartadas | Confidência |
|----|------|---------|---------------|--------------------------|-------------|
| D-01 | 1 | A peça de cena passa a resolver a linha do armário por `parte.origem` (campo já gravado em `build.py`), e não por nome nem por contagem de índice; a primeira exclusão de uma divisória recém-gerada na vista frontal é o caso de aceite mínimo e não pode responder "Nenhuma peça encontrada" | `window.objetos_da_selecao` filtra `root.children` por `obj.name` e `menu.divisao_da_peca` conta chapas por posição; os dois erram quando a ordem muda e produzem "não encontrada" com a peça selecionada | (a) manter a contagem e corrigir a borda; (b) usar `btm_armario_parte.uid` (é estrutural, `raiz/PAPEL/índice`) | 🟢 |
| D-02 | 1 | O menu de toque longo é desenhado na **área da janela** (`armario_v2/window.py`), com o limiar de 4 s no `modal` que já existe; sai do `VIEW3D_MT_object_context_menu` a responsabilidade de ser o caminho de descoberta | A janela não recebe o menu de contexto da vista 3D: mora numa área `IMAGE_EDITOR`, com região `WINDOW` própria | (a) popup de operador (`invoke_popup`) — não ancora no ponto e fecha com o primeiro clique; (b) menu nativo da vista 3D — não existe na área da janela | 🟢 |
| D-03 | 1 | O núcleo de edição vira funções puras em `vaos.py` e `interacao.py`: `mover`, `trocar_eixo`, `fixar_largura`, `duplicar_com_distancia`, `redimensionar`, todas em mm, grade de 5 mm e limites do vão | `vaos.py` já tem `duplicar`/`remover` puros e `interacao.py` já tem `snap`/`posicao_com_distancia`; ampliar o mesmo estilo mantém o teste fora do Blender | (a) implementar direto no modal; (b) duplicar a lógica na janela | 🟢 |
| D-04 | 1 | Rotacionar 90° = `trocar_eixo`: a peça sai do vão atual, entra no vão que contém o centro, `posicao` e `espessura` vêm do papel de destino e o vão é repartido de novo; se não couber ou se a repartição colidir com filhas, recusa | É o único giro com sentido no modelo (`Divisao.eixo` é o papel); a árvore de `vaos.py` já sabe repartir um vão | (a) girar só o veio; (b) transformar a malha da peça (quebra a ligação com a divisão e o Gerar sobrescreve) | 🟢 |
| D-05 | 1 | Fixar largura tem duas implementações no núcleo: prateleira estica o comprimento até o limite com o lado oposto ancorado; divisória só desloca até zerar a folga | A espessura da divisória é medida da chapa (`espessura_divisoria`), não um comprimento esticável; esticar viraria painel | (a) uma implementação única; (b) tratar "largura" como vão digitado | 🟢 |
| D-06 | 1 | `preview.desenhar_preview` passa a desenhar **N vistas** a partir de `sessao.vistas_ativas` (frontal sempre; planta, direita e esquerda opcionais), com `zoom_*`/`pan_*` por vista e layout em grade que respeita `canvas2d.window.visible_width` | Hoje há `sessao.vista ∈ {SPLIT, FRONTAL, LATERAL}` com uma única lateral e `zoom_frontal`/`zoom_lateral` fixos; a sessão já guarda zoom e pan por vista | (a) uma área por vista (`area_dupli` × 4) — quatro janelas para desenhar o mesmo armário; (b) manter SPLIT e só trocar o que é desenhado à direita | 🟢 |
| D-07 | 1 | Duplicar entra em modo de arraste com a distância inline começando em 0; `vaos.duplicar` ganha `distancia` e mantém a recusa de folga mínima (80 mm + espessura) | O requisito pede o número começando do zero; a recusa já existe e é regra de domínio da 017 | (a) deslocamento fixo no meio do maior vão (comportamento atual); (b) digitar a distância num diálogo | 🟢 |
| D-08 | 1 | Seleção por componente marca os descendentes da subárvore do módulo (não as peças da mesma vista) no conjunto de seleção da sessão e o desenho contorna todos; a ação roda uma vez pelo uid da raiz | `selection/component_select.py` já promove a raiz; falta o destaque e a ação atômica | (a) selecionar de fato cada filho no Blender (alt+clique passa a ser ambíguo); (b) destacar só a raiz | 🟢 |
| D-09 | 2 | "Mover sobre" e a Biblioteca (modo MAX) migram para **janela própria** por `canvas2d.window.open_window` — a mesma máquina do editor de armário e do Editor de Paredes — e guardam posição por `WindowManager`; a revisão de 2026-12-03 confirma a Biblioteca fora da viewport e o gesto de textura em duas etapas (D-15) | Hoje `move_over/ops_dialog.py` desenha em `SpaceView3D.draw_handler_add(..., 'WINDOW', 'POST_PIXEL')` e clampa em `region.width`/`region.height`: é fisicamente preso à viewport. `open_window` duplica a área numa janela do sistema e troca o tipo | (a) aumentar o painel dentro da região (não resolve o requisito); (b) janela sempre-no-topo do SO (fora do escopo declarado) | 🟡 |
| D-10 | 2 | Durante a aplicação de textura, `btm_library.mode` vai para `MIN` e volta ao valor anterior ao aplicar, cancelar ou `unregister` | O modo de aplicação já é modal (`caffmob.library_drag`) e o painel já tem os modos MIN/OPEN/MAX | (a) mover o painel automaticamente (imprevisível); (b) esconder o painel inteiro | 🟢 |
| D-11 | 2 | O contorno do alvo usa o `ray_hit` que já existe no arraste, devolvendo também a face atingida; um overlay `POST_PIXEL` desenha a borda da face, o rótulo curto com o nome do objeto/face (recusa em outra cor) e a prévia fantasma da textura, e tudo some ao aplicar ou cancelar | O ray-cast e o `gpu`/`hb_gpu_draw` já são usados no módulo; não é preciso malha nova nem modificador | (a) `bmesh` wireframe em objeto temporário; (b) só mudar a cor do objeto todo | 🟡 |
| D-12 | 2 | Módulo novo `caffmob_draw/updater/`: `index.py` puro (ler o índice, comparar versões, escolher o pacote da plataforma), `download.py` (thread + fila), `install.py` (extrair, conferir sha256, guardar a versão anterior), `ui.py` (diálogo com Aceitar/Recusar, barra e botão **Verificar agora** nas preferências), `restart.py` (Reiniciar agora/Depois) | A verificação é leitura de JSON e comparação de versão: puro e testável. O download não pode tocar `bpy` | (a) baixar e instalar dentro do `modal` da janela; (b) usar `wm.progress_*` | 🟡 |
| D-13 | 2 | A barra de download é desenhada pelo próprio add-on (`canvas2d.draw`, com estados indeterminado e determinado), não pelo `wm.progress_*` | O `wm.progress_*` desenha a barra genérica do Blender, sem cancelar e sem os estados pedidos | (a) `wm.progress_begin/update`; (b) só texto "baixando…" | 🟢 |
| D-14 | 2 | A instalação extrai o pacote em `bpy.utils.user_resource('EXTENSIONS')` (pasta de usuário), nunca dentro do pacote em uso, e pede reinício | `bpy.utils.extension_path_user` já é a convenção do projeto para dados do usuário; escrever no pacote carregado pode falhar por permissão e corromper a instalação em uso | (a) sobrescrever a pasta do add-on; (b) `sys.modules` + `importlib.reload` sem reiniciar | 🟡 |
| D-15 | 2 | A Biblioteca MAX é uma janela própria; como o Blender 5.2 não tem drag-and-drop entre janelas em Python, o gesto de textura vira duas etapas: escolher a textura na janela flutuante, que minimiza, e aplicar na viewport com um modal que mostra uma prévia fantasma, contorna a face e exibe o rótulo com o nome do objeto; o resultado é o mesmo (aplicar só no alvo contornado) | A investigação §9 provou que o modal só recebe eventos da própria janela e que o keymap/ray-cast exigem `VIEW_3D`; manter o arraste direto entre janelas exigiria código em C. A opção A (MAX na viewport) foi revista pelo titular em 2026-12-03 | (a) manter o MAX na viewport (recusada em 2026-12-03); (b) janela própria só para exibir, sem aplicar textura (recusada); (c) arraste direto entre janelas (inviável em Python) | 🟡 |

## 4. Premissas

Nenhuma. Os três marcadores `[DÚVIDA]` do `requirements.md` (D-01 a D-03) foram fechados na sessão de
`/reversa-clarify` de 2026-12-02 e viraram RN-04, RN-05, RN-07 e RN-09 — não há decisão desta feature apoiada em
dúvida aberta.

Revisão de 2026-12-03: as oito decisões das duas rodadas de clarify foram incorporadas — 4 s + menu, Biblioteca MAX flutuante, componente como subárvore, exclusão de divisória recém-gerada, rótulos Aceitar/Recusar, Verificar agora, prévia fantasma e rótulo da face. Não há `[DÚVIDA]`.

## 5. Delta arquitetural

| Componente | Arquivo de origem no legado | Tipo de mudança | Resumo |
|------------|------------------------------|-----------------|--------|
| Editor de armário v2 — sessão | `_reversa_sdd/addenda/017-construtor-armario-v2.md#Vigência`; `caffmob_draw/armario_v2/window.py` | regra-alterada | `JanelaSessao` ganha `vistas_ativas`, zoom/pan por vista, menu aberto e modo de edição |
| Árvore de vãos | `caffmob_draw/armario_v2/vaos.py` | regra-alterada | Entram `mover`, `trocar_eixo`, `fixar_largura`, `redimensionar` e `duplicar_com_distancia`, todos puros, em grade de 5 mm |
| Interação e cotas | `caffmob_draw/armario_v2/interacao.py` | regra-alterada | Passo de 10 mm → 5 mm no commit e no arraste; margem mantida |
| Menu contextual | `caffmob_draw/armario_v2/menu.py` | regra-alterada | Deixa de contar chapas por índice (usa `origem`); o menu de toque longo nasce na janela, não no `VIEW3D_MT_object_context_menu` |
| Preview | `caffmob_draw/armario_v2/preview.py` | regra-alterada | De duas vistas fixas para N vistas de corte, frontal obrigatória |
| Identidade da peça | `caffmob_draw/armario_v2/build.py`; `props.py#BTM_PG_ArmarioParte` | contrato-reutilizado | `origem` passa a ser a chave de ligação; `uid` segue estrutural |
| Seleção por componente | `caffmob_draw/selection/component_select.py` | regra-alterada | Destaque dos descendentes e ação única pela raiz |
| "Mover sobre" | `caffmob_draw/move_over/ops_dialog.py` | componente-migrado | Painel na região → janela própria (`canvas2d.window.open_window`) |
| Biblioteca | `caffmob_draw/library_panel/draw.py`, `ops_drag.py` | regra-alterada | Modo MAX em janela própria; MIN durante a aplicação; prévia fantasma, contorno e rótulo do alvo |
| Updater | n/a (não existe no legado) | componente-novo | `caffmob_draw/updater/` + preferências + `load_post` |
| Registro | `caffmob_draw/__init__.py` | contrato-alterado | Registra o módulo novo, as preferências e desfaz tudo em `unregister` |

**Arquivos que a execução vai tocar** (rascunho de `legacy-impact.md`): `armario_v2/{vaos,interacao,menu,preview,window,ops_window,props}.py`,
`selection/component_select.py`, `move_over/{ops_dialog,__init__}.py`, `library_panel/{draw,ops_drag,layout_core}.py`,
`updater/*`, `data/i18n.py` + `data/translations/{armario_v2,move_over,library,updater}.json`, `__init__.py`.

## 6. Delta no modelo de dados

- `BTM_PG_ArmarioParte.origem` já existe e já é preenchido no `Gerar`; a mudança é **de uso**, não de schema.
- A sessão da janela (transiente, não vai para o `.blend`) troca `vista` único por `vistas_ativas` + zoom/pan por
  vista, e guarda posição das janelas flutuantes no `WindowManager`.
- O updater guarda estado em `WindowManager` (dispensar por sessão) e nas preferências (verificar no startup).
- Detalhe completo, campo por campo, em `data-delta.md`.

## 7. Delta de contratos externos

| Contrato | Tipo | Arquivo de detalhe |
|----------|------|--------------------|
| Índice de extensões do MOBI (`index.json` + `.zip` por plataforma) | HTTPS GET (arquivo JSON e binário) | `interfaces/mobi-index.md` |

Não há outro contrato externo: o editor continua offline (`elicitacao_requisitos_caff_mob_pyside6_adendo.md#RNF-PY-02`)
e a verificação de atualização é a única chamada de rede do startup.

## 8. Plano de migração e ondas

Não há migração de dados: `origem` vazio em armário gerado antes desta feature cai no caminho de compatibilidade que
`window.uid_selecionado` já usa (ordem das chapas do mesmo papel). O que existe é **ordem de entrega**.

### Cobertura dos requisitos por onda

| RF | Onda | Decisão que entrega |
|----|------|---------------------|
| RF-01 | 1 | D-02, D-06 — a janela nativa segue sendo a única superfície; menu e vistas vivem nela |
| RF-02 | 1 | D-02 — menu de toque longo com seis ações na área da janela |
| RF-03 | 1 | D-03, D-02 — núcleo puro de movimento + modo de edição da sessão |
| RF-04 | 1 | D-04 — rotação por troca de eixo com reencaixe |
| RF-05 | 1 | D-03 — redimensionamento pela extremidade livre |
| RF-06 | 1 | D-05 — fixar largura por papel (prateleira estica, divisória desloca) |
| RF-07 | 1 | D-07 — duplicação com distância inline |
| RF-08 | 1 | D-01 — exclusão por `origem`, inclusive na primeira divisória recém-gerada |
| RF-09 | 1 | D-08 — destaque da subárvore do módulo e ação única |
| RF-10 | 1 | D-06 — N vistas de corte com a frontal fixa |
| RF-11 | 2 | D-09 — "Mover sobre" em janela própria |
| RF-12 | 2 | D-09, D-15 — Biblioteca (MAX) em janela própria; seleção na janela e aplicação na viewport |
| RF-13 | 2 | D-10, D-15 — minimização e prévia fantasma ao entrar no modo de aplicação |
| RF-14 | 2 | D-11, D-15 — contorno, rótulo e aplicação no alvo |
| RF-15 | 2 | D-12 — verificação no startup e botão Verificar agora (índice puro) |
| RF-16 | 2 | D-12, D-13 — download em thread com barra desenhada |
| RF-17 | 2 | D-12, D-14 — reinício após instalar |
| RF-18 | 2 | D-12, D-14 — fonte oficial, hash e backup |
| RF-19 | 1 e 2 | Mensagens de recusa em todas as ações das duas ondas |
| RF-20 | 2 | D-06, D-09 — memória de vistas e posições de janela |

### Onda 1 — interação, exclusão e vistas

Portão da onda: `ruff check caffmob_draw/armario_v2 caffmob_draw/selection` + `check_api.py` + suíte pura + ensaio de
janela no Blender.

1. `D-01` — resolver a linha por `origem` em `window.objetos_da_selecao` e em `menu.divisao_da_peca`; excluir com
   seleção obsoleta dá mensagem específica. **Primeiro**, porque é o defeito que trava a edição.
2. `D-03` — núcleo puro em `vaos.py`/`interacao.py` (mover, redimensionar, fixar largura, duplicar com distância,
   trocar eixo) com testes unitários antes de qualquer desenho.
3. `D-02` — máquina do toque longo na `JanelaSessao` + menu desenhado na janela com as seis ações, incluindo a
   proteção de soltura.
4. `D-04`, `D-05`, `D-07` — ligar Rotacionar, Fixar largura e Duplicar com distância inline às funções do passo 2.
5. `D-06` — vistas de corte na sessão e no `preview` (frontal fixa; planta/direita/esquerda), zoom e pan por vista.
6. `D-08` — destaque dos descendentes na seleção por componente e ação única.

### Onda 2 — janelas, texturas e updater

Portão da onda: o da onda 1 + ensaio de janelas + ensaio do updater contra um índice falso local.

7. `D-09`/`D-15` — "Mover sobre" e o modo MAX da Biblioteca em janela própria, com posição lembrada e
   "restaurar posição"; a aplicação de textura usa duas etapas com prévia fantasma (D-15).
8. `D-10` — minimização da Biblioteca durante a aplicação, com restauração em todos os caminhos de saída.
9. `D-11` — contorno, rótulo da face e prévia fantasma no alvo, com marca de recusa.
10. `D-12`/`D-13`/`D-14` — `updater/index.py` (puro) e testes com índice falso antes da rede; depois download,
    barra desenhada, verificação de hash, backup, reinício e botão **Verificar agora** nas preferências.
11. `RF-19`/`RF-20` — mensagens de recusa em todas as ações e memória de vistas/posições.

### Delta de execução 2026-12-03

- **T032** deve ser reescrita: a Biblioteca MAX vai para janela própria (D-09); a redação antiga, que mantinha o MAX na viewport, fica superada.
- **T042** deve ser ampliada: aplicação em duas etapas com prévia fantasma; T034 ganha o rótulo com o nome da face/objeto.
- **T033/T034** continuam necessárias: a minimização, a prévia fantasma, o contorno e o rótulo agora valem para a janela flutuante e para o modo de aplicação na viewport.
- **T038/T039/T040** continuam necessárias: posição da janela, i18n e ensaio do gesto em duas etapas com prévia fantasma.
- **T045 (nova)** — botão **Verificar agora** nas preferências, reutilizando a checagem do startup e o diálogo existente.
- **T012/T013** ganham cobertura de regressão para a primeira exclusão de uma divisória recém-gerada na vista frontal.
- **T020** deve destacar a subárvore do módulo, não todas as peças da vista.
- **Nenhum gesto de 5 s**: o menu de 4 s e Mover como item permanecem (RN-05).

## 9. Riscos e mitigações

| Risco | Impacto | Probabilidade | Mitigação |
|-------|---------|---------------|-----------|
| Rotação repartir a árvore e órfãs peças filhas do vão de origem | alto | médio | Recusar quando o vão tiver filhas incompatíveis; provar em teste puro com árvore de três níveis antes da janela |
| `screen.area_dupli` falhar (janela única, `--background`, tela pequena) | médio | médio | `open_window` já cai na área atual e devolve o tipo ao fechar; a janela flutuante precisa do mesmo fallback explícito |
| Perder a posição das janelas ao trocar de workspace | baixo | alto | Guardar por `WindowManager` com "restaurar posição"; nunca gravar no `.blend` |
| Updater instalar pacote de outro add-on ou versão menor | alto | baixo | Conferir `id == caffmob_draw`, versão maior, `archive_size` e `archive_hash`; recusar `blender_version_min` acima da atual |
| Verificação de atualização travar o startup offline | médio | médio | Timeout de 3 s, uma vez por sessão, thread separada e falha silenciosa registrada no console |
| Reinício automático perder alterações do `.blend` | alto | baixo | Só reinicia após salvar com confirmação; se o relançamento falhar, o Blender fica aberto com instrução manual |
| Migrar "Mover sobre" quebrar `ops_drag`/`stick` que dependem do modal | alto | médio | Levar o `MoveOver` (`scene.py`) intacto; só troca a superfície de desenho e a captura de evento |
| Dois desenhos na mesma área da janela (preview + menu + barra) | médio | médio | Um handler só por área, com ordem interna documentada e remoção única em `unregister` |
| Arraste de textura entre janelas não existir em Python | alto | alto | D-15 troca o arraste direto por duas etapas com prévia fantasma (seleção na janela flutuante + aplicação na viewport); o resultado, o contorno e o rótulo são preservados |
| Prévia fantasma pesada ou cobrir o alvo | médio | médio | Desenhar a textura em overlay, sem duplicar malha; contraste e rótulo curto para não esconder a face |

## 10. Critério de pronto

- [ ] Todas as ações do `actions.md` marcadas `[X]`
- [ ] Onda 1: excluir peça selecionada nunca responde "não encontrada" (teste puro + ensaio na janela)
- [ ] Onda 1: mover/rotacionar/redimensionar/fixar/duplicar provados em teste puro **e** na janela real
- [ ] Onda 1: as quatro vistas aparecem e somem; a frontal não pode ser removida
- [ ] Onda 2: "Mover sobre" e a Biblioteca saem da viewport e lembram a posição
- [ ] Onda 2: arraste minimiza a Biblioteca e contorna só o alvo válido
- [ ] Onda 2: updater recusa hash divergente, versão igual/menor e pacote de outro id, contra índice falso
- [ ] A primeira exclusão de uma divisória recém-gerada, na vista frontal, remove a peça sem "Nenhuma peça encontrada"
- [ ] A seleção por componente destaca a subárvore do módulo, não todas as peças da vista
- [ ] A Biblioteca MAX sai da viewport e o gesto de textura em duas etapas aplica só na face contornada, com prévia fantasma e rótulo do objeto/face
- [ ] O botão Verificar agora nas preferências dispara a checagem e mostra versão disponível ou erro
- [ ] O diálogo do updater usa Aceitar/Recusar e Reiniciar agora/Depois
- [ ] `cross-check.md` (se executado) sem CRITICAL nem HIGH
- [ ] `regression-watch.md` gerado
- [ ] Re-extração reversa executada e sem regressão vermelha (recomendado, não obrigatório)

## 11. Histórico de alterações

| Data | Alteração | Autor |
|------|-----------|-------|
| 2026-12-02 | Versão inicial gerada por `/reversa-plan`, em duas ondas | reversa |
| 2026-12-03 | Revisão pós-clarify: D-15 (janela própria + gesto em duas etapas), D-08 (subárvore), D-01 (exclusão recém-gerada), rótulos do updater e delta de execução | reversa |
| 2026-12-03 | 2ª rodada: D-12 (Verificar agora), D-11/D-15 (prévia fantasma e rótulo da face), T045 e critérios atualizados | reversa |
