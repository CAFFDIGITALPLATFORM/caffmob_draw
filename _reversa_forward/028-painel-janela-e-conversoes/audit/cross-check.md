# Cross-check — 028 Painel, janela e conversões

**Data:** 2026-12-01 (terceira passada; HEAD `d4972d4c`, release 1.39.0) ·
**Feature:** `028-painel-janela-e-conversoes`
**Artefatos analisados:** [requirements.md](../requirements.md) · [roadmap.md](../roadmap.md) ·
[actions.md](../actions.md) · [debugger.md](../debugger.md)
**Evidência:** [sessão real de 2026-11-30](evidence/prova-sessao-real-2026-11-30.txt) ·
[assistente de ponta a ponta](evidence/prova-assistente-armario-2026-11-30.txt) ·
capturas `01_assistente_papel_da_vez.png` … `04_depois_do_enter_convertido.png` (mesma pasta).

> Esta passada não confia no commit da rodada anterior: compara os três artefatos com o **HEAD**, que recebeu a 029
> depois do último cross-check. O comportamento da 028 continua de pé; o que envelheceu foram trechos das decisões,
> das ações e das provas citadas.

## Resumo

| Severidade | Abertos |
| :--- | :--- |
| CRITICAL | 0 |
| HIGH | 4 |
| MEDIUM | 2 |
| LOW | 6 |
| Resolvidos nesta feature | 2 (A001, A003) |

## Achados

| ID | Severidade | Eixo | Descrição | Onde está |
| :--- | :--- | :--- | :--- | :--- |
| A001 | ~~MEDIUM~~ **RESOLVIDO** | Cobertura | RF-04 (assistente) provado na sessão gráfica real: cartão desenhado, clique por `_pick`, Espaço/Esc/Enter e conversão completa. As capturas e o log estão na evidência. | `actions.md` T004 · `evidence/01…04_*.png` |
| A002 | MEDIUM **ABERTO** | Cobertura | RF-06 promete "sem travar". O caminho do componente não trava mais, mas o custo do conjunto continua: **14 handlers de `depsgraph_update_post` somam ~14 ms por atualização** numa cena de 2 446 objetos (18,9 ms com eles, 4,7 ms sem nenhum). A leitura da sessão aberta confirma que os 14 são do próprio `caffmob_draw` — não de terceiros. Não há culpado único; a dívida é de arquitetura. | `requirements.md` RF-06 · `selection/component_select.py` · `debugger.md` §4 |
| A003 | ~~MEDIUM~~ **RESOLVIDO** | Consistência | `BTM_OT_TargetMultiApply` (`caffmob.target_multi_apply`) foi removido em `0e75d73a`; os ensaios 027/067 passaram a exercitar `target.multi_apply.apply` + um `undo_push`. O comentário de `tests/blender_027_arestas_multiplos.py:83` ficou para trás e ainda diz que o operador continua — ver A008. | `roadmap.md` D-07 · `target/ops.py` |
| A004 | LOW | Consistência | `wizard.PAPEIS` repete os seis papéis de `converter.PAPEIS` e os rótulos de `ponte.ROTULOS_DOS_PAPEIS` numa terceira lista. Hoje as três concordam; uma mudança de papel exige tocar em todas. | `armario_v2/wizard.py:26` · `converter.py:14` · `ponte.py:359` |
| A005 | LOW | Cobertura | `outliner.show_active` do **Mostrar na lista** não tem prova automatizada: o ensaio de câmeras roda sem área de Outliner. A sessão real **provou** o caminho (item 8 da segunda rodada), mas o ensaio continua pulando. | `promob/cameras.py:418-426` · evidência item 8 |
| A006 | LOW | Consistência | A suíte pura tem **5 falhas pré-existentes** no HEAD (paleta da biblioteca, três de categorias, cabeçalho da biblioteca), todas alheias à 028. A sexta citada antes (permissão POSIX) passou; o total cresceu para 1 695 ensaios com os testes da 029. | `debugger.md` "Placar medido" · suíte em `d4972d4c` |
| A007 | **HIGH** | Consistência | D-01 afirma que `panel.py` perdeu as funções de desenho e que `ABAS` é reexportação de `window.ABAS`. No HEAD as sete abas e os desenhos (`_estrutura`, `_divisoes`, `_gavetas`, `_internos`, `_portas`, `_deslizantes`, `_fundos`, `_cabecalho`, `_acoes`) voltaram e `ABAS` é um dicionário de funções. O commit da 028 os havia removido; o merge `0a2ec7c3` trouxe o `panel.py` remoto e a recomposição de `c945350c` os manteve de propósito, "sem remover código morto". | `roadmap.md` D-01 · `armario_v2/panel.py:214-377` |
| A008 | **HIGH** | Consistência | D-07 diz que o operador `caffmob.target_multi_apply` "continua registrado (API publicada e ensaios)". Ele não existe mais — foi removido na própria 028 (A003), e RF-07 pede "sem transformador paralelo no add-on". A decisão contradiz o requisito e o código; o comentário de 027:83 repete a afirmação velha. | `roadmap.md` D-07 · `requirements.md` RF-07 · `tests/blender_027_arestas_multiplos.py:83` |
| A009 | **HIGH** | Consistência | D-03 e T003 descrevem `_disponivel(idname)`, que faz o `poll` dentro de `try`. O código usa `_registrado(idname)`, que só pergunta se a classe existe; o `poll` durante o desenho foi **justamente o defeito** que a 029 corrigiu (no popup não há área e o "Armário" sumia). O identificador citado não existe. | `roadmap.md` D-03 · `actions.md` T003 · `ui/context_menu.py:51-72` |
| A010 | **HIGH** | Legado | A regra 🟢 **RN-22 da 017** diz que o construtor vive no painel da vista 3D, com as sete abas e o inspetor. RF-01 e D-01 mudam isso para uma janela própria, mas a revisão não está registrada em requisito: `requirements.md` não cita RN-22 nem a 017. O cross-check anterior afirmou que estava "registrada em requisito"; a busca no arquivo não confirma. | `requirements.md` RF-01 · `roadmap.md` D-01 · `_reversa_forward/017-construtor-armario-v2/requirements.md#RN-22` |
| A011 | MEDIUM | Cobertura | `probe_028.py`, citado como prova por T003, T004, T005 e T010, **quebra no HEAD** na linha 101: `AttributeError: module 'caffmob_draw.ui.context_menu' has no attribute '_disponivel'`. As conferências 1 e 2 (janela e componente) passam; as de menu, assistente e cotas não chegam a rodar. O ensaio puro da 029 cobre menu e assistente, mas `actions.md` não o cita. | `actions.md` T003/T004/T005/T010 · `probe_028.py:101` |
| A012 | LOW | Cobertura | O submenu hoje oferece até cinco itens: os três da RF-03 mais **Armário (peça por peça)** e **Armário (Construtor v2)**. D-03 fala em "três conversões" e só prevê o caminho do módulo; a conversão peça por peça (BUG-20261129-G5GH) não aparece nos artefatos da 028. A RF-03 continua satisfeita (os três estão lá). | `requirements.md` RF-03 · `roadmap.md` D-03 · `ui/context_menu.py:96-105` |
| A013 | LOW | Cobertura | O desfazer de verdade (`bpy.ops.ed.undo`) não roda em `--background`: os ensaios 029/067 provam o `undo_push` e o handler, não o passo de desfazer. A sessão real registrou o `undo_push`, mas o ensaio 067 gráfico segue pendente. | `requirements.md` RN-02 · `tests/blender_029_conversao_undo_smoke.py` · `tests/_janela_067.py` |
| A014 | LOW | Consistência | Os placares envelheceram: o ensaio 021 está em **54/54** (não 52), as câmeras em **33/33** (não 27), a suíte em **1 695** com 5 falhas (não 1 649 com 6) e o `ruff` no HEAD tem **4 erros** (não "limpo"). Três erros já existiam no commit da 028; o quarto (`panel.py:141 F841`) nasceu do código morto recolocado pela 029. | `actions.md` T001/T011/T012 · `debugger.md` "Placar medido" |

## Impacto dos achados HIGH e MEDIUM

**A007 — o painel voltou a ter duas implementações no mesmo arquivo.** O `draw_painel` continua enxuto (RF-01 de pé:
021 em 54/54 e a evidência do item 1), mas as funções antigas do editor ficaram no arquivo e o `ABAS` voltou a ser um
dicionário local. Quem implementar a partir de D-01 acredita que o código antigo não existe mais; a próxima alteração
pode religá-lo sem perceber. O `F841` de `panel.py:141` é só o sintoma visível. A direção é uma de duas, decisão do
titular: remover o código morto (preferível, era o que a 028 tinha feito) ou registrar em D-01 que ele ficou de
propósito na resolução do merge. Isso é edição de código/decisão, não deste relatório.

**A008 — a decisão manda manter um operador que o requisito proíbe.** D-07 descreve o `caffmob.target_multi_apply`
como "API publicada" viva; o operador foi removido e os ensaios usam o módulo. Além de fantasma, o texto contraria
RF-07 ("sem transformador paralelo no add-on"). Um leitor que siga D-07 recria o diálogo que a 028 tirou do caminho.
A direção é reescrever D-07 (e a prova de T008) pelo `/reversa-clarify`; o comentário de 027:83 é edição manual.

**A009 — a decisão descreve o mecanismo que a 029 precisou abandonar.** D-03 e T003 citam `_disponivel` e o `poll`
dentro de `try`; o código usa `_registrado` porque perguntar o `poll` durante o desenho escondia o "Armário" dentro do
popup. O requisito RF-03 (o menu desenha mesmo com módulo não registrado) continua atendido; o que não confere é o
nome e o critério. A direção é atualizar D-03 e T003 para `_registrado` e para a regra nova (item sempre listado,
desabilitado quando o `poll` não se aplica), pelo `/reversa-clarify`.

**A010 — a revisão de uma regra 🟢 não está registrada onde a regra mora.** RN-22 da 017 é explícita: o construtor
vive no painel da vista. A 028 o leva para uma janela e deixa o painel como porta de entrada. A decisão é deliberada
(D-01), mas `requirements.md` não a registra nem cita a 017; quem cruzar os dois documentos vê duas verdades. A
direção é acrescentar um requisito de revisão ("RN-22 da 017 revista: construtor na janela, painel como lançador") e
citar a regra em D-01, pelo `/reversa-clarify`. Não é para reverter o produto.

**A011 — a prova citada por quatro ações não roda mais.** O `probe_028` era a única prova nomeada de T003, T004, T005
e T010; no HEAD ele aborta no menu, antes de conferir assistente e cotas. O ensaio puro da 029 (`test_conversao_menu`)
cobre menu e máquina de estados e passa, e os ensaios 027 cobrem a medição; o que falta é a citação correta. A direção
é atualizar o `probe_028` para `_registrado` (ou trocar a prova em `actions.md` pelo ensaio novo). Edição de teste,
fora dos três artefatos.

**A002 — o número do travamento existe, a dívida não foi paga.** O handler do componente custa quase nada e não
escreve mais no grafo; o peso é o conjunto de 14 varreduras independentes por atualização. A direção registrada é um
despachante único com marcas de sujeira — trabalho de arquitetura, não de auditoria. Enquanto isso, RF-06 está
atendida no que promete (não escrever no grafo durante a avaliação), mas "não travar" numa cena grande segue sem
prova de fluidez.

## Verificado e OK

**Cobertura**

- RF-01 → D-01 → T001: o `draw_painel` do HEAD mostra medidas, peça escolhida, vão ativo e o botão da janela, sem
  campos do editor; `blender_021_mcp_e2e` 54/54 (duas asserções novas da 029) e evidência item 1. A consequência de
  arquivo de D-01 é o A007.
- RF-02 → D-02 → T002: `janela_existe` consulta a área viva, `descartar_sessao_morta` limpa a órfã e o `poll` passa o
  contexto; `blender_023_janela_open` OK e três ciclos abrir/fechar/reabrir na sessão real.
- RF-03 → D-03 → T003/T005: o menu desenha Gaveteiro, Armário (passo a passo) e Chapa MDF; `_registrado` não derruba
  o desenho com módulo ausente; os ensaios puros da 029 (menu, spec e componente) somam 24 e passam. O texto de D-03 é A009;
  a prova citada é A011.
- RF-04 → D-04 → T004: assistente no viewport, seis papéis, Espaço/Esc/Enter e conversão completa na sessão real; o
  ensaio puro cobre a máquina de estados e o `poll` sem área.
- RF-05 → D-05 → T006: `controller_root` sobe a peça para o `Empty` controlador e o deixa ativo; `test_component_core`
  (14 ensaios) e item 5 da sessão real.
- RF-06 → D-06 → T007: `depsgraph_update_post` só agenda; `_aplicar` seleciona fora da avaliação; o caminho do timer
  foi exercitado no item 5. O custo do conjunto é A002.
- RF-07 → D-07 → T008: o campo da seleção múltipla chama `target.multi_apply.apply` direto, com um `undo_push`; 15/15/18
  viram 18 nas três na sessão real e no ensaio 067 (23 OK, o desfazer pulado em fundo). O texto de D-07 é A008.
- RF-08/RF-09 → D-08 → T009/T010: `pick_point` acha o canto da caixa sem vértice (cilindro), o snap de 20 mm pega o
  canto e há três cotas por parte; `blender_027_medicao_malha` OK e `blender_027_arestas_multiplos` OK.
- RF-10 → D-09 → T011: `_camada` libera o caminho inteiro da coleção e `camera_revelar` seleciona, ativa e desoculta;
  `blender_cameras_colecao` 33/33 e item 8 da sessão real.
- Cenários Gherkin: os cinco (reabrir, converter pelo assistente, componente com `Empty`, medida em dois objetos,
  extremidade marcada) têm ação e decisão correspondentes; nenhum ficou sem cobertura.

**Consistência**

- Identificadores citados que existem no HEAD: `janela_existe`, `descartar_sessao_morta`, `controller_root`, `_aplicar`,
  `_request_multi_apply`, `pick_point`, `box_corners`, `_part_dimensions`, `_edge_measure`, `snap_preview`, `_camada`,
  `camera_revelar`, `_registrado`.
- Identificadores fantasmas: `_disponivel` (A009) e `target_multi_apply` como operador (A008).
- Vocabulário estável entre os três documentos: "assistente", "passo a passo", "chapa MDF", "controlador" e "vazio
  controlador" usados no mesmo sentido; "Empty" e "vazio" são o mesmo objeto do Blender, não dois conceitos.
- `interfaces/` não existe nesta feature; não há contrato externo a conferir.

**Coerência com o legado**

- RN-02 da 020 (peças originais não são apagadas) preservada: a conversão marca, oculta e exclui do corte, e o
  handler de `undo_post` devolve as peças; `blender_029_conversao_undo_smoke` OK.
- RN-21/RN-23 da 017 preservadas: o móvel da construção antiga continua só com o aviso; a conversão não mexe nele.
- RN-22 da 017 é a exceção deliberada da 028 e está sem registro em requisito (A010). O `domain.md` não repete a regra
  do construtor; a referência é a 017.
- O `Empty` controlador entra na precedência de `component_root` sem remover as raízes com marca própria nem o grupo
  livre; a separação da malha continua possível por Alt + clique e modo de edição.

**Sanidade das ações**

- Nenhum par `[//]` declarado e nenhum arquivo alvo compartilhado entre as ações; T002 (`window.py`/`ops_window.py`),
  T003 (`context_menu.py`), T004 (`wizard.py`), T006 (`component.py`), T008 (`object_properties.py`) e T010 (`draw.py`)
  tocam arquivos distintos.
- A única dependência de conteúdo é T012 ← T001 (o ensaio 021 afirma o painel). Não há ciclo.
- `actions.md` não usa as colunas "Dependências"/"Paralelismo" do template; a checagem acima é por conteúdo e por
  arquivo alvo, não por grafo declarado.

## Rodada de 2026-12-01 (HEAD `d4972d4c`)

O que foi executado nesta passada, sem salvar a cena do usuário:

| Verificação | Resultado |
| :--- | :--- |
| `blender_021_mcp_e2e.py` | **54/54** (a rodada anterior registrava 52) |
| `blender_023_janela_open.py` | OK |
| `blender_017_reabrir_smoke.py` | OK |
| `blender_027_medicao_malha.py` | OK |
| `blender_027_arestas_multiplos.py` | OK |
| `blender_cameras_colecao.py` | **33/33** (a rodada anterior registrava 27) |
| `blender_029_conversao_undo_smoke.py` | OK (8 conferências; o desfazer real fica para a janela) |
| `probe_028.py` | **FALHA**: 8 OK, depois `AttributeError: _disponivel` na linha 101 — A011 |
| `python3 -m unittest discover -s tests` | **1 695 ensaios, 5 falhas, 5 pulados**, em 245 s — A006 |
| `ruff check` nos diretórios da 028 | **4 erros**: `panel.py:141 F841` (novo, do código morto) + 3 pré-existentes (`drawer_detect_core.py:22`, `target/adapters/__init__.py:8`, `ui/panels.py:347`) — A014 |
| `python3 docs/rag/tools/check_api.py` | 651 arquivos, **nenhum símbolo fora do 5.2** |
| Sessão aberta, leitura sem alteração | **14 handlers** de `depsgraph_update_post`, todos de `caffmob_draw`; 6 de `undo_post` (5 do pacote); cena não foi salva — confirma o A002 |

Os 4 erros de `ruff` não são do texto novo da 028: três já falhavam no commit `6f67ce06` e o quarto é o `F841` da
função `_cabecalho` restaurada pela 029. Nenhum é de linha longa; RN-04 (português, 120 colunas, API 5.2) segue
atendida.

## Rodada de prova de 2026-11-30 (histórico)

Logs completos: [sessão real](evidence/prova-sessao-real-2026-11-30.txt) e
[assistente de ponta a ponta](evidence/prova-assistente-armario-2026-11-30.txt). Nada foi salvo; as peças de teste
(`ZZ_TESTE_028_*`) foram removidas ao fim de cada sonda.

| Item | O que foi provado | Como |
| :--- | :--- | :--- |
| 1 | painel N enxuto: título, medidas, chapa e o botão da janela, sem campos do editor | desenho real com layout que registra chamadas; 6 chamadas, 0 props de editor |
| 2 | abrir → fechar pelo sistema → reabrir, 4 ciclos, `area_ptr` novo e sessão órfã descartada | sessão real; `janela_existe` False e `poll` True depois de fechar |
| 3 | menu "Converter em" com Gaveteiro, Armário (passo a passo) e Chapa MDF | desenho no contexto real da vista; os três com `poll` True |
| 4 | assistente: cartão desenhado, clique por `_pick`, Espaço/Esc/Enter, conversão com raiz `Armário convertido` | capturas `01…04` e log do assistente; 3 peças marcadas, spec 610×720×600, marcas limpas |
| 5 | peça de componente legado sobe para o `Empty` controlador, ativo | sessão real; `normalize` e caminho do timer |
| 6 | campo da seleção múltipla: 15/15/18, digitar 18 escreve nas três, um `undo_push` | sessão real; campo comum depois |
| 7 | duas partes soltas: uma cota por aresta, `pick_point` acha o canto sem vértice e o snap de 20 mm pega | sessão real; 6 rótulos (300/500/20 por parte) |
| 8 | **Mostrar na lista**: câmera selecionada e ativa, camada da coleção sem `exclude`/`hide_viewport`, Outliner presente | sessão real; `{'FINISHED'}` |
| 9 | nada pendurado: sem modal, sem timer do componente, 14 handlers, cena intacta | sessão real, chamada seguinte ao laço de eventos |

Dois defeitos reais do assistente foram corrigidos nessa rodada: o cartão ancorado na borda crua da região (passou a
usar `get_visible_window_bounds`) e o `RuntimeError` que prendia o assistente em "já está aberto". O modal ganhou
timer próprio com `_parar_timer` em todos os caminhos de saída, porque um estado encerrado por outra via deixava o
operador pendurado em `window.modal_operators`.

O ensaio 067 em fundo imprime 23 conferências e uma pulada ("um Desfazer volta as três"); a pulada é o A013.

## Aviso

Nenhum dos artefatos analisados (`requirements.md`, `roadmap.md`, `actions.md`, `debugger.md`) foi alterado por este
ciclo. As correções dos achados são do humano, pelo `/reversa-clarify` ou por edição manual. Este relatório é a única
escrita: substitui o cross-check anterior, preservando os IDs A001–A006 e a evidência das rodadas de 2026-11-30.
