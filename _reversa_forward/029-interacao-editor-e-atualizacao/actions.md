# Actions: Interação do editor de armário v2, vistas, janelas flutuantes e atualização

> Identificador: `029-interacao-editor-e-atualizacao`
> Data: `2026-12-02`
> Roadmap: `_reversa_forward/029-interacao-editor-e-atualizacao/roadmap.md`

## Resumo

| Métrica | Valor |
|---------|-------|
| Total de ações | 41 |
| Paralelizáveis (`[//]`) | 11 |
| Maior cadeia de dependência | 11 |

A entrega está partida em **duas ondas**, como pedido no roadmap §8: a onda 1 fecha interação, exclusão e vistas; a
onda 2 é um **bloco separado** para janelas flutuantes, texturas e updater. Os IDs são sequenciais e atravessam as
ondas: `T001`–`T022` são da onda 1, `T023`–`T041` da onda 2. Nenhum ID é reciclado.

A regra de corte de cada ação: o cálculo puro (`vaos.py`, `interacao.py`, `updater/index.py`) é provado em teste
unitário; a janela e os handlers só traduzem evento em chamada e desenho.

## Cobertura RF → ações

| RF | Ações | RF | Ações |
|----|-------|----|-------|
| RF-01 | T014, T015, T017 | RF-11 | T030, T031 |
| RF-02 | T016, T017 | RF-12 | T032 |
| RF-03 | T006, T011, T018 | RF-13 | T033 |
| RF-04 | T007, T019 | RF-14 | T034 |
| RF-05 | T006, T011, T018 | RF-15 | T023, T026, T037 |
| RF-06 | T008, T019 | RF-16 | T027, T035 |
| RF-07 | T009, T018 | RF-17 | T036, T037 |
| RF-08 | T010, T012, T013 | RF-18 | T025, T028 |
| RF-09 | T020 | RF-19 | T021, T039 |
| RF-10 | T005, T014, T015 | RF-20 | T038 |

---

# Onda 1 — interação, exclusão e vistas

Portão de entrada: nenhum (é a primeira onda).
Portão de saída: T022 verde, `ruff check caffmob_draw/armario_v2 caffmob_draw/selection`, `check_api.py` e a suíte pura
`python -m unittest discover -s tests -p "test_029_*.py"`.

## Fase 1, Preparação

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confidência | Status |
|----|-----------|--------------|-------------|--------------|-------------|--------|
| T001 | Criar fixtures da 029 com spec de armário de três níveis, fábrica de `Divisao` por papel e comparador de grade de 5 mm, reutilizáveis pelas duas ondas | - | `[//]` | `tests/_fixtures_029.py` | 🟢 | `[X]` |
| T002 | Conferir no RAG as assinaturas de `UILayout`, `bpy.types.Menu` e do desenho por `gpu.shader` usadas por um menu dentro da área `IMAGE_EDITOR`, registrando as citações em `investigation.md` | - | `[//]` | `_reversa_forward/029-interacao-editor-e-atualizacao/investigation.md` | 🟢 | `[X]` |

## Fase 2, Testes

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confidência | Status |
|----|-----------|--------------|-------------|--------------|-------------|--------|
| T003 | Escrever o teste de identidade: `resolver_por_origem` casa `parte.origem` com `divisao.uid`, cai na ordem das chapas do mesmo papel quando `origem` está vazio e nomeia a recusa quando nada casa | T001 | `[//]` | `tests/test_029_identidade.py` | 🟢 | `[X]` |
| T004 | Escrever o teste do núcleo de edição cobrindo mover, redimensionar, trocar eixo, fixar largura e duplicar com distância: grade de 5 mm, parada no limite do vão, folga mínima de 80 mm + espessura e recusa com filhas incompatíveis | T001 | `[//]` | `tests/test_029_vaos_edicao.py` | 🟢 | `[X]` |
| T005 | Escrever o teste das vistas: frontal sempre em `vistas_ativas`, atalho `vista` SPLIT/FRONTAL, zoom e pan independentes por vista e layout em grade que respeita `canvas2d.window.visible_width` | T001 | `[//]` | `tests/test_029_vistas.py` | 🟢 | `[X]` |

## Fase 3, Núcleo

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confidência | Status |
|----|-----------|--------------|-------------|--------------|-------------|--------|
| T006 | Implementar `mover` e `redimensionar` puros em mm, sem tocar em `bpy`: snap de 5 mm, deslocamento dentro do vão e parada na borda | T004 | - | `caffmob_draw/armario_v2/vaos.py` | 🟢 | `[X]` |
| T007 | Implementar `trocar_eixo`: retirar a peça do vão de origem, reinseri-la no vão que contém o centro, adotar `posicao` e `espessura` do papel de destino, repartir o vão e recusar quando houver filhas incompatíveis | T006 | - | `caffmob_draw/armario_v2/vaos.py` | 🟢 | `[X]` |
| T008 | Implementar `fixar_largura` com os dois ramos de D-05: prateleira estica até o limite com o lado oposto ancorado; divisória apenas desloca até zerar a folga, mantendo a espessura | T006 | - | `caffmob_draw/armario_v2/vaos.py` | 🟢 | `[X]` |
| T009 | Estender `vaos.duplicar` com `distancia=0.0`, aplicando snap de 5 mm e mantendo a recusa de folga mínima de 80 mm + espessura | T006 | - | `caffmob_draw/armario_v2/vaos.py` | 🟢 | `[X]` |
| T010 | Implementar `resolver_por_origem` como função pura sobre descritores de chapa: casamento por `origem`, fallback pela ordem das chapas do mesmo papel e recusa nomeada | T009 | - | `caffmob_draw/armario_v2/vaos.py` | 🟢 | `[X]` |
| T011 | Trocar `PASSO` de 10 mm para 5 mm e ajustar `snap`, `distancias_adjacentes` e `posicao_com_distancia` ao novo passo, mantendo a margem | T004 | `[//]` | `caffmob_draw/armario_v2/interacao.py` | 🟢 | `[X]` |

## Fase 4, Integração

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confidência | Status |
|----|-----------|--------------|-------------|--------------|-------------|--------|
| T012 | Fazer `objetos_da_selecao` resolver a linha por `parte.origem` via `vaos.resolver_por_origem` e devolver a recusa específica quando a peça não tiver linha correspondente | T010 | - | `caffmob_draw/armario_v2/window.py` | 🟢 | `[X]` |
| T013 | Fazer `divisao_da_peca` e `BTM_OT_ArmarioV2Excluir` usarem o uid resolvido por `origem`, trocando "Nenhuma peça encontrada" por uma mensagem de seleção obsoleta | T012 | - | `caffmob_draw/armario_v2/menu.py` | 🟢 | `[X]` |
| T014 | Acrescentar à `JanelaSessao` `vistas_ativas` (frontal obrigatória), zoom e pan por vista e o atalho `vista` SPLIT/FRONTAL, sem quebrar o comportamento do ensaio 023 | T005, T012 | - | `caffmob_draw/armario_v2/window.py` | 🟢 | `[X]` |
| T015 | Reescrever `desenhar_preview` para N vistas a partir de `sessao.vistas_ativas`, em grade que respeita `visible_width`, com rótulo e zoom/pan próprios por vista | T014 | - | `caffmob_draw/armario_v2/preview.py` | 🟢 | `[X]` |
| T016 | Implementar a máquina do toque longo de 4 s (`menu` e `edicao` de `data-delta.md` §3), com reinício no `invoke` e no fechamento e guarda que impede ativar item na soltura que abriu o menu | T002, T014 | - | `caffmob_draw/armario_v2/window.py` | 🟢 | `[X]` |
| T017 | Desenhar o menu de toque longo na área da janela com as seis ações (Duplicar, Medida do armário, Rotacionar, Redimensionar, Fixar largura, Mover) e hit test ancorado no ponto do toque | T013, T016 | - | `caffmob_draw/armario_v2/menu.py` | 🟢 | `[X]` |
| T018 | Ligar Mover, Redimensionar e Duplicar ao núcleo pela janela: arraste com snap de 5 mm, número inline editável e, na duplicação, distância começando em zero | T006, T011, T016 | - | `caffmob_draw/armario_v2/window.py` | 🟢 | `[X]` |
| T019 | Ligar Rotacionar e Fixar largura aos operadores, num único passo de Desfazer, mostrando a recusa do núcleo como aviso do operador | T007, T008, T016 | - | `caffmob_draw/armario_v2/ops_window.py` | 🟢 | `[X]` |
| T020 | Fazer a seleção por componente inscrever os descendentes em `sessao.selecionados`, contornar todos no desenho e executar a ação uma única vez pelo uid da raiz | T012 | - | `caffmob_draw/selection/component_select.py` | 🟢 | `[X]` |

## Fase 5, Polimento

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confidência | Status |
|----|-----------|--------------|-------------|--------------|-------------|--------|
| T021 | Acrescentar as chaves novas de i18n (seis ações, modos inline, recusas, nomes das vistas) e usá-las nas mensagens em vez de literais | T017, T018, T019 | - | `caffmob_draw/data/translations/armario_v2.json` | 🟢 | `[X]` |
| T022 | Escrever o ensaio de janela cobrindo exclusão de peça selecionada, menu de 4 s com as seis ações, quatro vistas e desfazer, e rodá-lo com `--python-exit-code 1` | T015, T018, T019, T020, T021 | - | `tests/blender_029_janela.py` | 🟡 | `[X]` |

---

# Onda 2 — janelas, texturas e updater

Bloco separado: começa **somente** depois do portão da onda 1 (T022 verde e suíte pura limpa). Compartilha com a
onda 1 apenas `armario_v2/window.py` (T038), `data/translations/armario_v2.json` (T039) e o registro global (T037).

Portão de saída: ensaio de janelas (T040) e ensaio do updater contra índice falso (T041) verdes, além do portão da
onda 1.

## Fase 1, Preparação

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confidência | Status |
|----|-----------|--------------|-------------|--------------|-------------|--------|
| T023 | Executar o `curl` do runbook §5 com User-Agent do Blender e gravar a resposta real como fixture, com variantes sem a plataforma local e com hash divergente | - | `[//]` | `tests/fixtures/mobi_index_029.json` | 🟡 | `[X]` |

## Fase 2, Testes

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confidência | Status |
|----|-----------|--------------|-------------|--------------|-------------|--------|
| T024 | Escrever o teste do índice: comparação semântica de versão (só maior interessa), as seis combinações de plataforma, resolução de `archive_url` relativa, filtro por `id` e por `blender_version_min` | T023 | `[//]` | `tests/test_029_updater_indice.py` | 🟢 | `[X]` |
| T025 | Escrever o teste da instalação: sha256 e tamanho conferidos, zip sem `blender_manifest.toml` na raiz recusado e backup da versão anterior em diretório temporário | T023 | `[//]` | `tests/test_029_updater_instalacao.py` | 🟢 | `[X]` |

## Fase 3, Núcleo

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confidência | Status |
|----|-----------|--------------|-------------|--------------|-------------|--------|
| T026 | Criar o módulo puro do índice: `GET` com User-Agent `Blender/<versão> (<OS> <arch>; cycle=release)`, timeout de 3 s, parse, comparação de versão e escolha do pacote da plataforma | T024 | - | `caffmob_draw/updater/index.py` | 🟡 | `[X]` |
| T027 | Criar o download em thread com fila, `Content-Length` para a barra determinada, cancelamento e descarte do parcial, sem `bpy` fora da entrega por `bpy.app.timers` | T026 | - | `caffmob_draw/updater/download.py` | 🟡 | `[X]` |
| T028 | Criar a instalação: extrair o zip, conferir sha256 e tamanho, guardar a versão anterior e gravar em `bpy.utils.user_resource('EXTENSIONS')`, nunca no pacote em uso | T025, T027 | - | `caffmob_draw/updater/install.py` | 🟡 | `[X]` |
| T029 | Criar as preferências (`verificar_no_startup`, `canal`, `ultima_verificacao`) e o estado de sessão `WindowManager.btm_updater` de `data-delta.md` §5 | T026 | - | `caffmob_draw/updater/props.py` | 🟡 | `[X]` |

## Fase 4, Integração

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confidência | Status |
|----|-----------|--------------|-------------|--------------|-------------|--------|
| T030 | Levar o diálogo de "Mover sobre" para janela própria via `canvas2d.window.open_window`, com fallback para a área atual e remoção do handler no fechamento | - | - | `caffmob_draw/move_over/ops_dialog.py` | 🟡 | `[X]` |
| T031 | Ajustar o registro do módulo para a janela nova, desfazendo tudo em `unregister` sem deixar handler órfão | T030 | - | `caffmob_draw/move_over/__init__.py` | 🟡 | `[X]` |
| T032 | Manter o modo MAX da Biblioteca na viewport e posicioná-lo na maior área livre fora do HUD, no tamanho inicial (opção A do titular; preserva o arraste para a cena) | - | - | `caffmob_draw/library_panel/draw.py` | 🟢 | `[X]` |
| T033 | Baixar `btm_library.mode` para `MIN` no início do arraste e restaurar o valor anterior em soltar, cancelar e `unregister` | - | - | `caffmob_draw/library_panel/ops_drag.py` | 🟢 | `[ ]` |
| T034 | Fazer `ray_hit` devolver também a face e o polígono atingidos, e desenhar o contorno do alvo por overlay `POST_PIXEL` (recusa em outra cor), removido ao soltar | T033 | - | `caffmob_draw/library_panel/ops_drag.py` | 🟡 | `[ ]` |
| T035 | Criar o diálogo Sim/Não do startup e a barra desenhada por `canvas2d.draw`, com estados indeterminado e determinado e sem `wm.progress_*` | T028, T029 | `[//]` | `caffmob_draw/updater/ui.py` | 🟡 | `[X]` |
| T036 | Criar o reinício: salvar com confirmação, reiniciar por `wm.quit_blender` com relançamento e, se falhar, manter o Blender aberto com instrução manual | T028 | `[//]` | `caffmob_draw/updater/restart.py` | 🟡 | `[X]` |
| T037 | Registrar o módulo `updater` no add-on e disparar a verificação única por sessão após `load_post`, em thread, com falha registrada no console e sem bloquear o startup | T035, T036 | - | `caffmob_draw/__init__.py` | 🟡 | `[X]` |
| T038 | Guardar no `WindowManager` as vistas ativas e a posição das janelas flutuantes, restaurando-as ao reabrir sem gravar nada no `.blend` | T030 | - | `caffmob_draw/armario_v2/window.py` | 🟢 | `[ ]` |

## Fase 5, Polimento

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confidência | Status |
|----|-----------|--------------|-------------|--------------|-------------|--------|
| T039 | Criar o catálogo do updater e acrescentar as chaves de arraste e janela aos catálogos existentes, em vez de literais no código | T034, T035, T036 | - | `caffmob_draw/data/translations/updater.json` | 🟢 | `[ ]` |
| T040 | Escrever o ensaio de janelas: "Mover sobre" em janela própria com posição lembrada, MAX da Biblioteca na viewport na maior área livre, minimização durante o arraste e contorno apenas no alvo válido | T034, T038 | - | `tests/blender_029_janelas.py` | 🟡 | `[ ]` |
| T041 | Escrever o ensaio do updater contra índice falso local: verificação, download, hash divergente, versão igual e pacote de outro `id` recusados, sem oferecer reinício | T037 | - | `tests/blender_029_updater.py` | 🟡 | `[X]` |

---

## Como reconferir

Onda 1:

```bash
ruff check caffmob_draw/armario_v2 caffmob_draw/selection
python docs/rag/tools/check_api.py
python -m unittest discover -s tests -p "test_029_*.py"
blender --background --factory-startup --python-exit-code 1 --python tests/blender_029_janela.py
```

Onda 2 (soma as da onda 1):

```bash
python -m unittest discover -s tests -p "test_029_updater_*.py"
blender --background --factory-startup --python-exit-code 1 --python tests/blender_029_janelas.py
blender --background --factory-startup --python-exit-code 1 --python tests/blender_029_updater.py
```

## Notas de execução

<!-- Reservado para /reversa-coding. -->

### Rodada de 2026-12-02 (onda 2, até T032 + T035–T037 + T041)

- **Onda 1 conferida em sessão gráfica de verdade** (janela própria, quatro vistas, menu de toque longo desenhado,
  zoom/pan, edição inline e Ctrl+Z). Três defeitos só apareceram aí e foram corrigidos: a sessão guardava o `Object`
  do armário e todo desenho/operador estourava `ReferenceError: StructRNA ... removed` depois de desfazer (agora a
  raiz é re-resolvida por nome); a divisória encostada na parede renomeava a coluna vizinha e **a prateleira sumia do
  armário** (a varredura reserva o nome da coluna de largura zero); a ação "Rotacionar" não tinha tradução e o campo
  inline aparecia no canto da janela em vez de junto da peça.
- **Índice real do MOBI** (2026-12-02): `{"version": "v1", "data": [...]}`, 5 itens, 1.39.0, um por plataforma, pacote
  de ~168 MB. O limite de 64 MiB do documento de interface recusaria o pacote verdadeiro; `MAX_PACOTE` ficou em
  512 MiB e a fixture real cobre o contrato.
- Onda 2 executada: T023–T032 (fixtures, testes, núcleo do updater, janela própria do "Mover sobre" e o MAX da
  Biblioteca na maior área livre), T035–T037 (diálogo/barra, reinício e registro único por sessão) e T041
  (ensaio contra índice falso local, 21 verificações). **Pendentes**: T033, T034, T038, T039 (depende de T034) e T040
  (minimização e contorno durante o arraste, memória de vistas/posições e ensaio de janelas). A passada gráfica com
  clique real segue necessária para T033/T034 e T038/T040.
- Suíte pura completa (2026-12-02): 1765 testes, 6 falhas — cinco já falhavam no `HEAD` (cabeçalho da Biblioteca em
  560 px, três de categorias e a paleta da 021) e a de i18n é o T039 pendente; nenhuma veio da simplificação ou do
  T032.


- A onda 2 toca três arquivos que a onda 1 também toca: `armario_v2/window.py` (T038, memória de vistas e posições),
  `data/translations/armario_v2.json` (T039) e `caffmob_draw/__init__.py` (T037). Fora deles, as ondas são
  independentes e podem ser revisadas separadamente.
- O ensaio da onda 1 (T022) roda com interface: sem sessão gráfica ele cobre só a máquina de estados, como já acontece
  na 028.


### T032 (Biblioteca MAX sem cobrir os botões) — opção A em 2026-12-02

A máquina do T030 abre a janela e **reabre o modal dentro dela**, o que resolve o "Mover sobre", mas não serve para a
Biblioteca MAX: o arraste precisa sair do painel e cair no modelo, e o modal do Blender só recebe eventos da janela em
que foi lançado; o keymap da Biblioteca é `VIEW_3D` e o `ray_hit` exige `RegionView3D` (investigation §9). O titular
decidiu pela **opção A**, recusando B e C:

- **A (aceita)** — o MAX continua na viewport e o comando de maximizar posiciona o painel na **maior área livre**, no
  tamanho inicial, sem cobrir os botões e com folga para arrastar; o arraste atual, que funciona, não muda;
- **B (recusada)** — janela própria só para navegar e aplicar por clique: perderia o arraste para a cena e exigiria
  reescrever RF-12/RF-13/RF-14;
- **C (recusada)** — janela própria como espelho do MAX: duplicaria o painel sem resolver o gesto principal.

Implementação:

- `grid_core.free_rect` calcula a maior área vazia a partir das bordas da região visível e dos retângulos proibidos
  (HUD, navegador fixado, aviso), com o respiro de `GAP` e a margem de `MARGIN`; o resultado respeita `MIN_W`/`MIN_H`
  e devolve `None` quando nada cabe.
- O botão de maximizar zera `btm_library.rect`; `draw.max_rect` usa `free_rect` para escolher a área e `initial_rect`
  para abrir nele no tamanho inicial. Arrastar ou redimensionar grava o retângulo, que volta a valer, e `clamp_rect`
  segue como rede de segurança.
- T033 (minimizar durante o arraste) e T034 (contorno do alvo) deixam de depender da máquina de janelas.

## Histórico de alterações

| Data | Alteração | Autor |
|------|-----------|-------|
| 2026-12-02 | Versão inicial gerada por `/reversa-to-do`, em duas ondas | reversa |
