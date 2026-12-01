---
schema_version: 1
id: BUG-20261130-F6UH
display_number: 45
title: Câmera do gerenciador não aparece na lista (Outliner)
status: resolved
phase: patching
severity: medium
priority: P2
created: 2026-11-30
updated: 2026-11-30

origin:
  type: manual-report
  external_ref: "relato do usuário, item 9 da auditoria de 2026-11-30"

area: interface
module: ui
feature: 028-painel-janela-e-conversoes
labels: [cameras, outliner]

visibility: normal
security_suspected: false

reproduction:
  classification: deterministic
  rate: "1/1"
  suspected_triggers: ["criar ou importar câmera com a coleção CAMERAS excluída do view layer"]

blocking: []

traceability:
  specs: ["_reversa_sdd/architecture.md"]
  affected_code:
    - "caffmob_draw/promob/cameras.py"
  root_cause:
    state: confirmed
    hypothesis: >-
      A coleção `CAMERAS` era ligada à cena, mas a camada dela no view layer não era conferida: coleção excluída (ou
      oculta) deixa a câmera existindo e invisível na lista, sem caminho óbvio para o usuário achar.

evidence:
  - ref: "tests/blender_cameras_colecao.py"
    observation: "27 OK, 0 FALHA (as câmeras seguem indo para a coleção)"

fix:
  summary: >-
    `_camada(context, colecao)` devolve a LayerCollection da coleção com `exclude` e `hide_viewport` desligados e é
    chamada na criação da coleção. Novo operador `caffmob.camera_revelar` (botão **Mostrar na lista**) seleciona a
    câmera, deixa ativa, desoculta e chama `outliner.show_active` nas áreas de Outliner abertas.
  files:
    - "caffmob_draw/promob/cameras.py"
  tests:
    - "tests/blender_cameras_colecao.py"
