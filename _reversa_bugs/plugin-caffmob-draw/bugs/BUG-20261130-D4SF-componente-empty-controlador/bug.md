---
schema_version: 1
id: BUG-20261130-D4SF
display_number: 43
title: Componente com Empty controlador não sobe ao clique e trava o Blender
status: resolved
phase: patching
severity: high
priority: P1
created: 2026-11-30
updated: 2026-11-30

origin:
  type: manual-report
  external_ref: "relato do usuário, item 6 da auditoria de 2026-11-30"

area: interface
module: selection
feature: 028-painel-janela-e-conversoes
labels: [componentes, travamento, depsgraph]

visibility: normal
security_suspected: false

reproduction:
  classification: intermittent
  rate: "varia com o tamanho da cena"
  suspected_triggers: ["seleção por componente ligada", "componentes legados com Empty controlador", "cenas grandes"]

blocking: []

traceability:
  specs: ["_reversa_forward/011-selecao-por-componente/requirements.md"]
  affected_code:
    - "caffmob_draw/selection/component.py"
    - "caffmob_draw/selection/component_select.py"
  root_cause:
    state: confirmed
    hypothesis: >-
      Duas causas. (1) `component_root` só reconhecia raízes com marca própria: um `Empty` controlador sem propriedade
      do add-on (padrão das bibliotecas antigas) não era raiz, então clicar na peça não selecionava o conjunto.
      (2) `on_depsgraph_update` chamava `select_set` dentro de `depsgraph_update_post`, reavaliando o grafo no meio da
      própria avaliação — nas cenas grandes e nos componentes legados isso trava o Blender.

evidence:
  - ref: "probe_028 (seções 2 e 3)"
    observation: >-
      peça filha de Empty controlador sobe ao controlador; `normalize` promove 1 peça, o controlador fica selecionado
      e ativo
  - ref: "tests/test_component_core.py"
    observation: "14/14, incluindo o novo test_vazio_controlador"

fix:
  summary: >-
    Regra 6 de `component_root`: `controller_root(obj)` devolve o `Empty` controlador mais alto. O handler de depsgraph
    só agenda (`_pending`) e `_aplicar` faz a normalização num timer de intervalo zero; `unregister` desagenda.
  files:
    - "caffmob_draw/selection/component.py"
    - "caffmob_draw/selection/component_select.py"
  tests:
    - "tests/test_component_core.py (14/14)"
    - "probe_028"
