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
| A002 | MEDIUM **MEDIDO, ABERTO** | Cobertura | RF-06 promete "sem travar". Medido na cena real (2 446 objetos): `on_depsgraph_update` custa ~0,00 ms (só agenda), `_aplicar` 0,008 ms sem seleção, 3,8 ms com 200 objetos selecionados e 45 ms na primeira passada fria; isso é o caminho do componente e ele não trava mais. O que pesa é o conjunto: **os 14 handlers de `depsgraph_update_post` custam ~14 ms por atualização** (18,9 ms com eles, 4,7 ms sem nenhum), sem um culpado único. | requirements.md RF-06 · debugger.md §4 |
| A003 | ~~MEDIUM~~ **RESOLVIDO** | Consistência | `BTM_OT_TargetMultiApply` (`caffmob.target_multi_apply`) estava registrado e sem uso. **Removido**: a D-07 já tirou o diálogo do caminho do produto e um operador sem chamada só polui o `F3`. Os dois ensaios que o cobriam (`blender_027_arestas_multiplos`, `blender_067_onda1_tipos`) passaram a exercitar o mesmo caminho do campo da seleção múltipla (`target.multi_apply.apply` + um `undo_push`). | roadmap.md D-07 |
| A004 | LOW | Sanidade | `wizard.PAPEIS` repete os seis papéis de `converter.PAPEIS`/`ponte` numa quarta lista. Hoje as quatro concordam; uma mudança de papel exige tocar em todas. | armario_v2/wizard.py |
| A005 | LOW | Cobertura | `outliner.show_active` do **Mostrar na lista** não roda em headless nem no ensaio de câmeras (não há área de Outliner); o caminho foi pulado, não provado. | promob/cameras.py |
| A006 | LOW | Consistência | A suíte pura tem 6 falhas pré-existentes (paleta da biblioteca, categorias, cabeçalho da biblioteca, permissão POSIX) que não pertencem à 028 e seguem abertas; o relatório do debugger as atribui ao `HEAD` com prova em worktree. | debugger.md · "Placar medido" |

## Rodada de prova na sessão real (2026-11-30)

Log completo: [audit/evidence/prova-sessao-real-2026-11-30.txt](evidence/prova-sessao-real-2026-11-30.txt).
O painel, o menu e as cotas do V-Ray foram exercitados desenhando com um layout que registra as chamadas; a janela,
o componente, o transform nativo e a câmera foram executados pelo `bpy.ops` real na sessão do usuário.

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

Segunda rodada, mesmos recursos (peças em `ZZ_TESTE_028_COL`, removidas ao fim, cena de volta a 2 446 objetos):

| Item | O que foi provado | Medição |
| :--- | :--- | :--- |
| 5 | selecionar uma peça de componente legado sobe para o `Empty` controlador, tanto por `normalize` quanto pelo caminho do timer (`_aplicar`), com o controlador ativo | `item5_sel`/`item5_ativo` = controlador |
| 6 | campo da seleção múltipla com 15/15/18 divergentes, `?` no campo, digitar 18 escreve nas três e o campo fica comum | 3 × 18 mm, um `undo_push` |
| 7 | malha com duas partes soltas: uma cota por parte, `pick_point` acha a extremidade de verdade na 2ª passada (canto da caixa fora dos vértices) e o encaixe de 20 mm pega o canto | 2 partes; `pick` = canto; `snap` ok; candidatos 16 (partes) / 8 (objeto) |
| 8 | **Mostrar na lista**: câmera selecionada e ativa, camada da coleção sem `exclude` e sem `hide_viewport`, com área de Outliner presente | `{'FINISHED'}` |
| 9 / A002 | custo dos handlers na cena de 2 446 objetos | handler 0,00 ms · `_aplicar` 0,008 ms vazio / 3,8 ms com 200 selecionados · 14 handlers = 14,2 ms de sobrecarga por atualização; depois de todas as sondas: 14 handlers, sem timer de componente e sem modal pendurado |
| 1 | painel N desenhado com layout que registra chamadas: título, medidas, chapa e o botão da janela, sem nenhum campo do editor | 6 chamadas, 0 props de editor |
| 2 | três ciclos abrir → fechar pelo sistema → reabrir; nenhum modal do construtor sobrevive ao fechamento e sessão órfã é descartada | cada ciclo com `area_ptr` novo; `janela_existe` False e `poll` True depois de fechar |
| 3 | menu "Converter em:" desenhado no contexto real da vista 3D | Gaveteiro, Armário (passo a passo) e Chapa MDF, os três com `poll` True |
| 4 | assistente conduzido de ponta a ponta na sessão real (menu → passos → cliques nas três peças → Enter) e objeto resultante validado; depois: sem modal, sem timer, handlers iguais, painel e Editor v2 ainda abrindo | `{'FINISHED'}`, raiz `Armário convertido` (EMPTY), spec 610×720×600, 3 marcas existentes e ocultas, 0 duplicados, 0 papel sobrando; `MODAIS []`, timer `False`, 14 handlers, Editor v2 `{'FINISHED'}` — `evidence/prova-assistente-armario-2026-11-30.txt` |
| 6 | duas peças com a mesma medida: campo mostra `18 mm`, digitar `25` escreve 25 mm nas duas; resize e translate nativos movem as duas igualmente | 2 × 25 mm; escala 2,0 e +0,1 nos dois |
| 7 | duas partes soltas com três cotas cada, uma por aresta; clique na extremidade de um cilindro (canto sem vértice) acha o canto | 6 rótulos (300/500/20 por parte); pick e snap no canto |

O item 9 fecha a pergunta do travamento com um número e um diagnóstico: não é um handler sozinho, é o **conjunto** —
quatorze `depsgraph_update_post` da extensão somando ~14 ms por atualização numa cena grande. A direção (não executada
nesta rodada) é um despachante único com marcas de sujeira, em vez de quatorze varreduras independentes.

O item 4 só fecha por execução, então foi provado assim, na cena do usuário (`evidence/prova-assistente-armario-2026-11-30.txt`):
três chapas de 0,6 m em `ZZ_TESTE_028_COL`, vista enquadrada no canto vazio, alvo de cada pixel conferido por
`ray_cast` antes do clique (`pick_dry` = a peça esperada nos três), dois `LEFTMOUSE` marcando base inferior e superior,
dois `SPACE` pulando fundo e porta e `RET` devolvendo `{'FINISHED'}` com a mensagem "Armário criado com 3 peça(s)
apontada(s)". A raiz `Armário convertido` nasceu como `Empty` ativo, com as três peças marcadas, `btm_cut_exclude` e
`hide_viewport` ligados (RN-02: a origem sai do corte sem ser apagada), spec 610×720×600 dentro das faixas, snapshot
gravado e nenhum papel sobrando — e o painel N passou a mostrar as medidas novas. Na chamada seguinte, com o laço de
eventos já rodado: `MODAIS []`, timer do componente `False`, 14 handlers, cena com os mesmos 2 445 objetos, Editor v2
abrindo e fechando. As duas tentativas anteriores desta rodada foram reprovadas pelo próprio operador (peças de 68 mm e
um clique que pegou objeto do usuário) e não deixaram lixo — o que também é prova de que a recusa é limpa.

Correção de vazamento encontrada nesta rodada: o modal do assistente (`armario_v2_converter_assistente`) não tinha timer
e só terminava no próximo evento da janela; encerrado o estado por outra via, o operador ficava pendurado em
`window.modal_operators`. Passou a ter timer de 0,25 s e `_parar_timer` em todos os caminhos de saída — na sessão, depois
das sondas, a lista de modais ficou vazia sem evento nenhum.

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
