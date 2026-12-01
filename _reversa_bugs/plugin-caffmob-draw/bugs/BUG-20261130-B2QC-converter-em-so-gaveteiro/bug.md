---
schema_version: 1
id: BUG-20261130-B2QC
display_number: 41
title: Submenu "Converter em" só mostra Gaveteiro e nunca Armário/Chapa
status: resolved
phase: patching
severity: high
priority: P1
created: 2026-11-30
updated: 2026-11-30

origin:
  type: manual-report
  external_ref: "relato do usuário, itens 3 e 5 da auditoria de 2026-11-30"

area: interface
module: ui
feature: 028-painel-janela-e-conversoes
labels: [menu, conversao]

visibility: normal
security_suspected: false

reproduction:
  classification: deterministic
  rate: "1/1"
  suspected_triggers: ["botão direito sobre uma peça solta do armário v2"]

blocking: []

traceability:
  specs: ["_reversa_forward/021-plano-corte-camadas-gaveteiro/requirements.md"]
  affected_code:
    - "caffmob_draw/ui/context_menu.py"
    - "caffmob_draw/geometry_free/ops_create.py"
    - "caffmob_draw/armario_v2/wizard.py"
  root_cause:
    state: confirmed
    hypothesis: >-
      O item "Armário (Construtor v2)" era o `armario_v2_gerar_do_modulo`, cujo `poll` exige módulo de biblioteca; uma
      peça solta reprovava e o item desaparecia. "Chapa MDF" não existia no menu. Além disso o desenho usava
      `hasattr(bpy.ops.caffmob, nome)`, que é sempre verdadeiro na busca dinâmica do `bpy.ops`: com o módulo do
      operador não registrado, o `poll` levantava e derrubava o menu inteiro.

evidence:
  - ref: "_reversa_bugs/plugin-caffmob-draw/inspections/2026-11-30-auditoria-028/probe_028.py"
    observation: "menu desenha sem exceção e lista Gaveteiro, Armário (passo a passo) e Chapa MDF"

fix:
  summary: >-
    `context_menu._disponivel(idname)` consulta o `poll` dentro de `try`; o submenu lista as três conversões e o
    caminho direto do módulo aparece separado. Nova conversão de malha em chapa MDF
    (`caffmob.geometry_from_object`) e novo assistente de armário (`caffmob.armario_v2_converter_assistente`).
  files:
    - "caffmob_draw/ui/context_menu.py"
    - "caffmob_draw/geometry_free/ops_create.py"
    - "caffmob_draw/armario_v2/wizard.py"
  tests:
    - "probe_028 (três itens no submenu)"
