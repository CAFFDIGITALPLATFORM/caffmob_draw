# Cross-check — 028 Painel, janela e conversões

**Data:** 2026-11-30 · **Feature:** `028-painel-janela-e-conversoes`
**Artefatos analisados:** [requirements.md](../requirements.md) · [roadmap.md](../roadmap.md) ·
[actions.md](../actions.md) · [debugger.md](../debugger.md)

## Resumo

| Severidade | Quantidade |
| :--- | :--- |
| CRITICAL | 0 |
| HIGH | 0 |
| MEDIUM | 3 |
| LOW | 3 |

## Achados

| ID | Severidade | Eixo | Descrição | Onde está |
| :--- | :--- | :--- | :--- | :--- |
| A001 | ~~MEDIUM~~ **RESOLVIDO** | Cobertura | RF-04 (assistente) só tinha prova de **máquina de estados**. Provado em sessão gráfica real (2026-11-30): cartão desenhado e clique por `_pick`/`ray_cast`. Ver "Rodada de prova" abaixo. | actions.md T004 · requirements.md RF-04 |
| A002 | MEDIUM **ABERTO** | Cobertura | RF-06 promete "sem travar", e a prova é a promoção de seleção — não há medição de tempo de quadro com a seleção por componente ligada numa cena grande. A causa (escrita no grafo durante a avaliação) foi removida; o efeito não foi cronometrado. A rodada de prova não chegou a medir (a sessão gráfica caiu). | requirements.md RF-06 · debugger.md §4 |
| A003 | MEDIUM **ABERTO** | Consistência | `BTM_OT_TargetMultiApply` (`caffmob.target_multi_apply`) continua registrado e não é mais chamado pelo painel. Mantido por ser API publicada e coberta por `blender_027_arestas_multiplos` e `blender_067_onda1_tipos`, mas fica sem uso no produto — a escolha entre remover (mexendo nos dois ensaios) e religar num ponto de entrada é do titular. | roadmap.md D-07 |
| A004 | LOW | Sanidade | `wizard.PAPEIS` repete os seis papéis de `converter.PAPEIS`/`ponte` numa quarta lista. Hoje as quatro concordam; uma mudança de papel exige tocar em todas. | armario_v2/wizard.py |
| A005 | LOW | Cobertura | `outliner.show_active` do **Mostrar na lista** não roda em headless nem no ensaio de câmeras (não há área de Outliner); o caminho foi pulado, não provado. | promob/cameras.py |
| A006 | LOW | Consistência | A suíte pura tem 6 falhas pré-existentes (paleta da biblioteca, categorias, cabeçalho da biblioteca, permissão POSIX) que não pertencem à 028 e seguem abertas; o relatório do debugger as atribui ao `HEAD` com prova em worktree. | debugger.md · "Placar medido" |

## Rodada de prova na sessão real (2026-11-30)

O add-on corrigido foi instalado sobre a extensão da sessão aberta (`mobi_caff_digital/caffmob_draw`) e recarregado por
`addon_disable` + limpeza de `sys.modules` + `addon_enable`. Nada foi salvo; a cena do usuário voltou a 2 440 objetos
com toda peça temporária (`ZZ_TESTE_028_*`, `Armário convertido`, coleção `ZZ_TESTE_028_COL`) removida.

| Item | O que foi provado | Como |
| :--- | :--- | :--- |
| 1 (A001) | Cartão do assistente desenhado na vista, legível | capturas `evidence/01_assistente_papel_da_vez.png`, `02_assistente_quadro_fresco.png`, `02_zoom_cartao.png`, `03_assistente_card_corrigido.png`, `03_zoom_cartao.png`, `04_depois_do_enter_convertido.png` |
| 2 | Abrir → fechar por `wm.window_close` → `janela_existe: false` → `poll` volta a `true` → reabrir, 4 ciclos, `area_ptr` novo | sessão real |
| 3 | `_disponivel` true para Gaveteiro/Armário/Chapa; menu desenha as 3 conversões; `convert_to_drawer` e `geometry_from_object` em `{'FINISHED'}` | sessão real |
| 4 | `invoke` `RUNNING_MODAL` → SPACE → clique por `_pick` marca `base_inf` → Esc `CANCELLED` sem resíduo; Enter com medidas reprovadas `CANCELLED` sem exceção; Enter válido `FINISHED` com root "Armário convertido", `btm_marcados` das 3 peças e marcas limpas | sessão real |

Bugs reais encontrados e corrigidos nesta rodada (`caffmob_draw/armario_v2/wizard.py`):

- o cartão era ancorado na borda crua da região e o título e o começo das linhas ficavam sob o cabeçalho e a barra —
  passou a usar `hb_gpu_draw.get_visible_window_bounds` (o padrão do projeto);
- `RuntimeError` de `bpy.ops.caffmob.armario_v2_converter_pecas()` não era tratado e prendia o assistente em "já está
  aberto" — passou a `try/except` com `_encerrar` e `report({'ERROR'})`.

Continua **sem prova na sessão real**: itens 5 (componente legado com `Empty`), 6 (medida na seleção múltipla), 7 (snap
na 2ª passada e cota por aresta do V-Ray), 8 (câmera revelada no Outliner) e 9 (custo dos handlers), além de A002.

## Impacto dos achados MEDIUM

- **A001** — O usuário pode abrir o assistente e descobrir na prática o que não funciona no cartão. A direção é abrir
  T033 (paridade visual/UI em sessão gráfica) para o cartão e para o clique; sem isso, a 028 entrega a lógica e a
  porta de entrada, não a prova visual.
- **A002** — Sem número, "não trava mais" é afirmação de causa, não de efeito. A direção é medir, na cena real do
  usuário, o tempo de uma sequência de cliques com `btm_component_select` ligado antes e depois — não é trabalho de
  código.
- **A003** — Um operador registrado e não usado é dívida de interface (aparece em `bpy.ops`, em menus de busca e no
  `F3`). A direção é decidir entre remover (com o ensaio que o cobre) ou religar num ponto de entrada — decisão do
  titular, registrada no `/reversa-clarify`.

## Verificado e OK

**Cobertura**

- RF-01 → D-01 → T001 → ensaio 021 reescrito (52/52).
- RF-02 → D-02 → T002 → `probe_028` + `blender_023_janela_open`.
- RF-03 → D-03 → T003/T005 → `probe_028` (três itens no submenu, desenho sem exceção).
- RF-05 → D-05 → T006 → `test_component_core` 14/14 + `probe_028`.
- RF-07 → D-07 → T008 → revisão de código (o caminho do timer saiu) + suíte pura.
- RF-08/RF-09 → D-08 → T009/T010 → `probe_028` + ensaios 027.
- RF-10 → D-09 → T011 → `blender_cameras_colecao` 27/27.

**Consistência**

- Os dez itens do relato do usuário aparecem em RF numerados; nenhum item ficou sem requisito.
- Identificadores citados no roadmap (`janela_existe`, `descartar_sessao_morta`, `_disponivel`, `controller_root`,
  `_aplicar`, `_request_multi_apply`, `part_dimensions`, `_edge_measure`, `snap_preview`, `_camada`, `camera_revelar`)
  existem no código entregue.
- Vocabulário estável: "assistente", "passo a passo", "chapa MDF", "controlador" usados com o mesmo sentido nos três
  documentos.

**Coerência com o legado**

- RN-02 da 020 preservado: a conversão continua sem gerar peças nem mover nada; o assistente só grava
  `ponte.PROP_PAPEL`.
- RN-22 da 017 revisada de forma explícita (D-01) e registrada em requisito, não silenciosa.
- Componentes legados continuam convertíveis e separáveis; a regra nova só acrescenta a raiz `Empty` à precedência.

**Sanidade das ações**

- Sem ciclo de dependência: T001→T012 é a única cadeia (o ensaio depende do painel).
- Nenhum par `[//]` compartilha arquivo: T002 (`window.py`/`ops_window.py`) e T003 (`context_menu.py`) não se cruzam.
- T004, T006, T008 e T010 tocam arquivos exclusivos cada uma.

## Aviso

Nenhum dos artefatos analisados (`requirements.md`, `roadmap.md`, `actions.md`, `debugger.md`) foi alterado por este
ciclo. As correções dos achados são do humano, pelo `/reversa-clarify` ou por edição manual.
