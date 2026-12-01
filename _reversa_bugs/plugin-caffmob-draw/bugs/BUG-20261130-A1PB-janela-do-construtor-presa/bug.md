---
schema_version: 1
id: BUG-20261130-A1PB
display_number: 40
title: Janela do construtor fica presa em sessão órfã e nunca mais abre
status: resolved
phase: patching
severity: critical
priority: P0
created: 2026-11-30
updated: 2026-11-30

origin:
  type: manual-report
  external_ref: "relato do usuário, item 2 da auditoria de 2026-11-30"

area: interface
module: cabinet_editor
feature: 028-painel-janela-e-conversoes
labels: [regression, estado-de-sessao, janela]

visibility: normal
security_suspected: false

reproduction:
  classification: deterministic
  rate: "1/1"
  suspected_triggers: ["fechar a janela do construtor pelo botão do sistema"]

blocking: []

traceability:
  specs: ["_reversa_forward/023-janela-mockup-construtor/requirements.md"]
  affected_code:
    - "caffmob_draw/armario_v2/window.py"
    - "caffmob_draw/armario_v2/ops_window.py"
  root_cause:
    state: confirmed
    hypothesis: >-
      `window.janela_existe()` respondia só por `area_ptr != 0`. Quando o usuário fecha a janela pelo botão do sistema,
      o Blender não entrega evento ao modal (o timer morre com a janela), então `_end` nunca roda e a sessão fica
      pendurada com o ponteiro da área morta. O `poll` de `caffmob.armario_v2_window_open` recusava para sempre e o
      clique em "Criar armário" / "Abrir armário v2" não fazia nada.

evidence:
  - ref: "_reversa_bugs/plugin-caffmob-draw/inspections/2026-11-30-auditoria-028/probe_028.py"
    observation: "sessao.area_ptr preenchido com area_existe: false; janela_existe() corrigido devolve False e descartar_sessao_morta() limpa"
  - ref: "Blender aberto via MCP, 2026-11-30"
    observation: "antes da correção: antes_poll=false com a sessão órfã; depois de limpar a sessão pelo código antigo: depois_poll=true"

fix:
  summary: >-
    `janela_existe(context)` confere a área na cena (`canvas_window.window_alive`); `descartar_sessao_morta(context)`
    limpa a órfã; o `execute` de abrir descarta antes e o `poll` passa o contexto. O modal reinicia `_tab_pronta` e
    `_drag` no `invoke` (eram atributos de classe e sobreviviam à janela anterior).
  files:
    - "caffmob_draw/armario_v2/window.py"
    - "caffmob_draw/armario_v2/ops_window.py"
  tests:
    - "tests/blender_023_janela_open.py (OK)"
    - "probe_028 (sessão órfã)"
