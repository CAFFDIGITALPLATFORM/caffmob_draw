# Cross-check — 030 contribuição/premium e pedido do titular sobre a 029

> Identificador da feature ativa: `030-contribuicao-premium-e-tela-inicial`
> Data: `2026-12-03` · revisão pós-deploy
> Documentos analisados:
> - [`requirements.md`](../requirements.md)
> - [`roadmap.md`](../roadmap.md)
> - [`actions.md`](../actions.md)
> - [`interfaces/stripe-contribution.md`](../interfaces/stripe-contribution.md)
> - `_reversa_sdd/architecture.md#Integrações e distribuição`
> - `_reversa_sdd/domain.md#Glossário adicional`
> - [`029/requirements.md`](../../029-interacao-editor-e-atualizacao/requirements.md), [`029/roadmap.md`](../../029-interacao-editor-e-atualizacao/roadmap.md) e [`029/actions.md`](../../029-interacao-editor-e-atualizacao/actions.md), para o pedido do titular
> - `novo_arm_building/CAFF_MOB_Construtor_Armarios_Blender_5_2/caff_construtor_armarios_blender_5_2/{elicitacao_requisitos_caff_mob_pyside6_adendo.md,analise_requisitos_caff_mob.md,mockup_construtor_armarios.py}`

## Resumo

| Escopo | CRITICAL | HIGH | MEDIUM | LOW |
|---|---:|---:|---:|---:|
| 030 (feature ativa) | 0 | 0 | 0 | 0 |
| 029 (pedido do titular) | 0 | 5 | 1 | 2 |
| **Total** | **0** | **5** | **1** | **2** |

**Veredito:** a 030 está consistente, com 42/42 ações concluídas e publicada em `f77a6730a`; os três achados da auditoria anterior foram resolvidos. O pedido do titular, porém, descreve a **029**: cinco ações continuam abertas e há duas regressões de campo. Não é caso de novo `/reversa-requirements` — os requisitos já existem na 029; o caminho é clarify/coding/debugger.

## Findings

| ID | Severidade | Eixo | Descrição | Onde está |
|----|------------|------|-----------|-----------|
| B001 | HIGH | Consistência | O pedido de mover com toque de 5 s contradiz a RN-05 da 029, que eliminou o gesto de 5 s e definiu Mover como item do menu de 4 s | `029/requirements.md` RN-04/RN-05 x mensagem do titular de 2026-12-03 |
| B002 | HIGH | Cobertura / Decisão | T032 manda manter o modo MAX da Biblioteca na viewport, enquanto RF-12/RN-14 exigem janela de texturas flutuante e arrastável para fora da 3D View | `029/roadmap.md` D-09; `029/actions.md` T032; `029/requirements.md` RF-12/RN-14 |
| B003 | HIGH | Sanidade do actions | T033 (minimizar a janela durante o arraste) e T034 (contorno da face-alvo) continuam `[ ]`; o `ray_hit` atual devolve só objeto e ponto, sem face/polígono | `029/actions.md` T033/T034; `caffmob_draw/library_panel/ops_drag.py#ray_hit` |
| B004 | HIGH | Execução / Regressão | O titular relata que excluir uma divisória selecionada ainda responde “Nenhuma peça encontrada”, apesar de RF-08/RN-11 e T012/T013 estarem `[X]` | `029/requirements.md` RF-08/RN-11; `caffmob_draw/armario_v2/window.py#objetos_da_selecao` e `#aplicar_lote`; `armario_v2/menu.py#BTM_OT_ArmarioV2Excluir`; relato do titular |
| B005 | HIGH | Execução / Regressão | A seleção por componente sobe para a raiz, mas `expandir_componente` destaca os hits da mesma vista, não a subárvore do componente; o titular relata que os filhos não aparecem corretamente | `029/requirements.md` RF-09/RN-12; `caffmob_draw/selection/component_select.py#expandir_componente`; relato do titular |
| B006 | MEDIUM | Sanidade do actions | T038 (memória de vistas/posição das janelas), T039 (i18n do updater/arraste/janelas) e T040 (ensaio de janelas) continuam abertas | `029/actions.md` T038/T039/T040 |
| B007 | LOW | Consistência | O titular pede “Sim/Não” e opção de reiniciar; os requisitos usam “aceitar/recusar” e “Reiniciar agora/Depois”. Não é contradição funcional, mas o rótulo precisa ser confirmado | `029/requirements.md` RF-15/RF-17; `030/requirements.md` RN-15/RN-17 |
| B008 | LOW | Documentação | O pedido usa um caminho Windows; os três arquivos existem no Linux e a 029 já os cita por caminho relativo. Não há `C:\` nos artefatos da 030 nem da 029 | Mensagem do titular; `029/requirements.md` §2 |

## B001 — 5 s para mover x menu de 4 s

A RN-05 da 029 foi reescrita em 2026-12-02 para eliminar o gesto separado de 5 s: o menu abre aos 4 s e **Mover** é um dos seis itens. O pedido agora descreve “deixar apertado por 5 s” para mover. Se isso for implementado como um segundo limiar no mesmo alvo, o usuário não terá como distinguir o menu do movimento e o contrato de toque longo fica ambíguo. A direção é `/reversa-clarify` para decidir se o pedido substitui a RN-05 (novo limiar de 5 s) ou se Mover continua no menu de 4 s; só depois `/reversa-coding`.

## B002 — Biblioteca MAX presa na viewport

A RF-12 e a RN-14 pedem que a janela principal de texturas seja flutuante e arrastável para fora da área 3D View. O D-09 do roadmap manda migrar a Biblioteca (modo MAX) para janela própria, mas a T032 diz explicitamente “manter o modo MAX da Biblioteca na viewport”. É a contradição mais direta do conjunto e a causa provável do relato de que a janela continua presa e cobre botões. A direção é `/reversa-clarify` para decidir qual contrato prevalece; se RF-12 prevalece, a T032 precisa ser reescrita e implementada em `/reversa-coding`.

## B003 — Minimização e contorno ainda abertos

RF-13 e RF-14 são Must e dependem de T033/T034, ambas `[ ]`. O código atual de `ops_drag.ray_hit` devolve apenas `(objeto, ponto)`; não há face/polígono para desenhar o contorno, e a minimização automática da Biblioteca durante o arraste não está ligada. O efeito é exatamente o relatado: a janela atrapalha o arraste e o usuário não vê qual superfície receberá a textura. A direção é `/reversa-coding` com escopo T033–T034, incluindo ensaio no Blender.

## B004 — Exclusão de divisória ainda falhando

A RF-08/RN-11 exigem exclusão pelo identificador estável e proíbem “Nenhuma peça encontrada” quando há peça selecionada. O titular relata que o erro persiste. A leitura de `window.py` mostra que `objetos_da_selecao` resolve a peça por `origem`, mas `aplicar_lote` ainda levanta “Nenhuma peça selecionada” quando a resolução não casa — o que produz o mesmo sintoma de campo. A direção é `/reversa-debugger` para reproduzir com a divisória exata e registrar o bug; depois `/reversa-coding` para corrigir a resolução e cobrir com teste de regressão.

## B005 — Seleção por componente não destaca a subárvore

A RN-12/RF-09 pedem que clicar em qualquer parte do componente selecione a raiz e destaque **todos os descendentes**. `expandir_componente` hoje devolve todos os hits da mesma vista, não a subárvore do componente; isso pode destacar peças demais ou de menos e explica o relato de que os filhos não aparecem corretamente. A direção é `/reversa-debugger` para fixar o significado de “componente” no armário v2 (subárvore do módulo ou conjunto da vista) e `/reversa-coding` para ajustar o destaque e a ação atômica.

## Achados anteriores da 030

| ID | Status | Evidência |
|----|--------|-----------|
| A001 — valor livre ausente | Resolvido | T037–T041 implementaram o campo livre, a validação no cliente e no núcleo e o teste de R$ 150,00; produção recusa R$ 0,99 e R$ 1.000,01 |
| A002 — página de planos | Resolvido por decisão | RN-09 e D-14 confirmam o gate como única superfície pública; não há página separada de planos |
| A003 — valores duplicados | Resolvido | `contribution-options` é a fonte única; T040/T041 removem a lista hardcoded do gate |

## Itens verificados que passaram

### 030 — cobertura e consistência

- Todos os 17 RFs têm ação correspondente; RF-16/RF-17 estão mapeados em T037–T041.
- RN-18/RN-19, D-13/D-14, `interfaces/stripe-contribution.md`, `onboarding.md` e `data-delta.md` usam o mesmo contrato `contribution-options`.
- Os cenários Gherkin de valor livre e de escada vinda do núcleo estão cobertos por T039–T041 e pelos testes do núcleo/MOBI.
- Dependências de T001–T042 apontam para IDs existentes; não há ciclo; nenhum par `[//]` compartilha arquivo alvo.
- 42/42 ações estão `[X]`.
- Deploy confirmado em `f77a6730a`; `caff-business-api` e `caff-mobi` saudáveis; endpoint público e gate validados em produção.
- O gate lê a escada/default do contrato e não mantém lista hardcoded.
- Nenhum `C:\` nos artefatos da 030.

### 029 — requisitos já existentes

- RN-04..RN-13 / RF-02..RF-10 (menu de 4 s, rotação, redimensionamento, fixar largura, mover, duplicar, exclusão, seleção e vistas) têm ações T015–T022, todas `[X]`; a ressalva é a regressão de campo B004/B005.
- RN-14..RN-19 / RF-11..RF-18 (janelas, texturas e updater) têm ações T030–T037/T041; T030/T031/T035/T036/T037/T041 estão `[X]` e T033/T034/T038/T039/T040 estão `[ ]`.
- Os três documentos de elicitação existem no caminho Linux e a 029 já os referencia por caminho relativo em §2.

## Caminhos Windows → Linux

Prefixo Windows informado:

`C:\Users\RYZEN\Documents\BlenderToMob2\novo_arm_building\CAFF_MOB_Construtor_Armarios_Blender_5_2\caff_construtor_armarios_blender_5_2\`

Prefixo Linux correspondente (pasta mãe do projeto):

`/home/dev/workspace/caffmob_draw/novo_arm_building/CAFF_MOB_Construtor_Armarios_Blender_5_2/caff_construtor_armarios_blender_5_2/`

Caminho relativo recomendado nos documentos (portátil):

`novo_arm_building/CAFF_MOB_Construtor_Armarios_Blender_5_2/caff_construtor_armarios_blender_5_2/`

| Arquivo citado | Caminho Linux |
|---|---|
| `elicitacao_requisitos_caff_mob_pyside6_adendo.md` | `/home/dev/workspace/caffmob_draw/novo_arm_building/CAFF_MOB_Construtor_Armarios_Blender_5_2/caff_construtor_armarios_blender_5_2/elicitacao_requisitos_caff_mob_pyside6_adendo.md` |
| `analise_requisitos_caff_mob.md` | `/home/dev/workspace/caffmob_draw/novo_arm_building/CAFF_MOB_Construtor_Armarios_Blender_5_2/caff_construtor_armarios_blender_5_2/analise_requisitos_caff_mob.md` |
| `mockup_construtor_armarios.py` | `/home/dev/workspace/caffmob_draw/novo_arm_building/CAFF_MOB_Construtor_Armarios_Blender_5_2/caff_construtor_armarios_blender_5_2/mockup_construtor_armarios.py` |

Não foi encontrado `C:\` nos artefatos da 030 nem da 029; a 029 já usa o caminho relativo. A substituição é uma normalização de referência, não uma correção de conteúdo. Nenhum arquivo de requisitos, roadmap ou actions foi alterado por esta auditoria.

## Próximo passo

1. `/reversa-clarify` na 029 para B001 e B002: decidir 4 s x 5 s e T032 x RF-12.
2. `/reversa-debugger` para B004 e B005: reproduzir a exclusão e a seleção por componente com o armário real.
3. `/reversa-coding` na 029 com escopo T033, T034, T038, T039 e T040.
4. Só depois avaliar `/reversa-requirements` se o titular quiser uma feature nova; hoje os requisitos do editor já existem na 029 e um novo documento duplicaria o contrato.

Nenhum dos três artefatos da feature foi alterado; apenas este relatório foi reescrito.
