---
schema_version: 1
id: BUG-20261130-G7VI
display_number: 46
title: Painel N desenha o construtor inteiro e duplica a janela do editor
status: resolved
phase: patching
severity: medium
priority: P2
created: 2026-11-30
updated: 2026-11-30

origin:
  type: manual-report
  external_ref: "relato do usuário, item 1 da auditoria de 2026-11-30"

area: interface
module: cabinet_editor
feature: 028-painel-janela-e-conversoes
labels: [painel, duplicacao, ergonomia]

visibility: normal
security_suspected: false

reproduction:
  classification: deterministic
  rate: "1/1"
  suspected_triggers: ["N → CAFFMob Draw com um armário v2 selecionado"]

blocking: []

traceability:
  specs: ["_reversa_forward/017-construtor-armario-v2/requirements.md", "_reversa_forward/023-janela-mockup-construtor/requirements.md"]
  affected_code:
    - "caffmob_draw/armario_v2/panel.py"
    - "tests/blender_021_mcp_e2e.py"
  root_cause:
    state: confirmed
    hypothesis: >-
      A 023 levou o construtor para uma janela própria, mas o painel da barra lateral continuou desenhando as sete abas,
      as coleções (divisórias, gavetas, internos), os campos de caixa e o rodapé Aplicar/Cancelar. Duas superfícies para
      a mesma ferramenta: a barra lateral ficava ilegível e cada mudança precisava ser feita em dois lugares.

evidence:
  - ref: "tests/blender_021_mcp_e2e.py"
    observation: "antes: 47/52 com as cinco asserções do painel cheio; depois: 52/52 contra o contrato de porta de entrada"

fix:
  summary: >-
    `draw_painel` ficou com resumo (título, medidas, estado da chapa, peça escolhida, vão ativo) e **um** botão que
    abre a janela. As funções de desenho do construtor saíram do painel; `ABAS` reexporta `window.ABAS`.
  files:
    - "caffmob_draw/armario_v2/panel.py"
    - "tests/blender_021_mcp_e2e.py"
  tests:
    - "tests/blender_021_mcp_e2e.py (52/52)"
    - "tests/blender_017_armario_smoke.py (OK)"
