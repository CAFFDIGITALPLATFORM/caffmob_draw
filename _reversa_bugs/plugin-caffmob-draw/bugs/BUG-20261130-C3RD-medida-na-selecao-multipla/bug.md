---
schema_version: 1
id: BUG-20261130-C3RD
display_number: 42
title: Medida digitada na seleção múltipla nunca aplica ou aplica em um só
status: resolved
phase: patching
severity: high
priority: P1
created: 2026-11-30
updated: 2026-11-30

origin:
  type: manual-report
  external_ref: "relato do usuário, item 7 da auditoria de 2026-11-30"

area: interface
module: ui
feature: 028-painel-janela-e-conversoes
labels: [selecao-multipla, transformacao, timer]

visibility: normal
security_suspected: false

reproduction:
  classification: deterministic
  rate: "1/1"
  suspected_triggers: ["dois ou mais objetos selecionados com a mesma medida", "digitar no campo da seleção múltipla"]

blocking: []

traceability:
  specs: ["_reversa_forward/027-janela-plano-corte-e-medicao-malha/requirements.md"]
  affected_code:
    - "caffmob_draw/ui/object_properties.py"
  root_cause:
    state: confirmed
    hypothesis: >-
      Com a preferência "aplicar em todos" ligada, o setter do campo agendava
      `bpy.ops.caffmob.target_multi_apply('INVOKE_DEFAULT', ...)` num timer. O `invoke` abre `invoke_props_dialog`, que
      precisa de contexto de janela; no timer não há, o `RuntimeError` subia e era engolido por `except Exception:
      pass`. Resultado: nada acontecia. Com a preferência desligada o caminho aplicava só o ativo — daí o "às vezes
      transforma errado".

evidence:
  - ref: "caffmob_draw/ui/object_properties.py (antes da 028)"
    observation: "bpy.app.timers.register(lambda: _open_multi_dialog(...)) e _open_multi_dialog com except Exception: pass"

fix:
  summary: >-
    `_request_multi_apply` aplica direto por `target.multi_apply.apply` na seleção (ou só no ativo, com a preferência
    desligada), grava um passo de Desfazer e mostra a recusa no campo de erro. Diálogo e timer saíram do caminho; o
    painel não cria transformador paralelo ao do Blender.
  files:
    - "caffmob_draw/ui/object_properties.py"
  tests:
    - "suíte pura (unittest discover)"
