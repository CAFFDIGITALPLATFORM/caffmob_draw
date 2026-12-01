---
schema_version: 1
id: BUG-20261129-JIV3
display_number: 169
title: "Mover Sobre muda a posição do objeto ao abrir, antes de qualquer gesto"
status: resolved
phase: delivering
severity: high
priority: P1
created: 2026-11-29
updated: 2026-11-29

origin:
  type: manual-report
  external_ref: "reversa-audit 080-edicao-medidas-reais / relato do titular 2026-11-29"

area: interface
module: move_over
feature: 080-edicao-medidas-reais
labels: ["reversa-audit-080", "relato-titular"]

change_risk:
  classification: media
  reasons: ["altera matriz e pai no invoke", "há teste que exige o salto na abertura"]

visibility: normal
security_suspected: false

reproduction:
  classification: deterministic
  rate: "1/1 em Blender 5.2.2"
  suspected_triggers: []

blocking: []

relationships:
  []

traceability:
  specs: ["_reversa_forward/080-edicao-medidas-reais/requirements.md", "_reversa_forward/025-criacao-posicionamento-armario/requirements.md"]
  affected_code: ["caffmob_draw/move_over/ops_dialog.py", "caffmob_draw/move_over/scene.py", "tests/blender_bug_RQR5_janela_encostar.py"]
  root_cause:
    state: confirmed
    hypothesis: "A prévia foi ligada ao invoke para a janela abrir já encostada, transformando uma visualização em mutação imediata."
    causal_path:
      - "ops_dialog.py:101 chama self.mo.preview() no invoke"
      - "ops_dialog.py:128 chama _apply() em _init_encostar"
      - "scene.py:286-291 reparenta e grava matrix_world"
      - "tests/blender_bug_RQR5_janela_encostar.py:88-91 exige \"abre já encostado\""
    evidence:
      - ref: "evidence/reproduction.md"
        observation: "loc_antes (3,0,0,0) → loc_depois (1,3708,0,788,-0,5); matriz_delta 1,629; pai inalterado"
    code_refs:
      - {file: caffmob_draw/move_over/ops_dialog.py, symbol: BTM_OT_MoveOverDialog.invoke, commit: a7cc56ca}
      - {file: caffmob_draw/move_over/scene.py, symbol: Scene.preview, commit: a7cc56ca}
  reproduction_tests: ["tests/blender_bug_RQR5_janela_encostar.py"]
  regression_tests: ["tests/blender_bug_RQR5_janela_encostar.py", "tests/blender_bug_CKVJ_move_over_dialog.py", "tests/blender_003_move_over_smoke.py"]

spec_verdict: spec-correta
change_set:
  - id: CHG-001
    kind: code
    artifact: caffmob_draw/move_over/ops_dialog.py
    purpose: "invoke sem preview() e sem _apply(): abrir não move A"
    diff: _reversa_bugs/move_over/bugs/BUG-20261129-JIV3-mover-sobre-salto/fix/CHG-001.diff
  - id: CHG-002
    kind: test
    artifact: tests/blender_bug_RQR5_janela_encostar.py
    purpose: "a abertura mantém A na caixa original; o encaixe acontece ao escolher o lado"
    diff: _reversa_bugs/move_over/bugs/BUG-20261129-JIV3-mover-sobre-salto/fix/CHG-002.diff
closure:
  policy: local-software
  satisfied: true
resolution_kind: fixed
---

# Mover Sobre muda a posição do objeto ao abrir, antes de qualquer gesto

## Summary

O `invoke` do Mover Sobre aplica a prévia: a matriz do objeto muda e o pai é reparentado antes de o usuário arrastar, digitar ou confirmar.

## Expected Behavior

Abrir o Mover Sobre não altera posição, rotação nem pai; a mutação só acontece em gesto explícito ou na confirmação, e Esc devolve tudo.

Spec efetiva: `_reversa_forward/080-edicao-medidas-reais/requirements.md` exclui Mover Sobre do escopo (linha 51); o comportamento "abre já encostado" está fixado em teste, não em requisito

## Actual Behavior

`preview()` é chamado no `invoke` e `_apply()` dentro de `_init_encostar`; `scene.preview()` reparenta o objeto na parede e grava `matrix_world`. A sonda mediu delta de matriz 1,63 sem nenhum evento.

## Steps to Reproduce

Capturar `matrix_world` e `parent`; chamar `caffmob.move_over_dialog` com INVOKE_DEFAULT; medir de novo sem enviar eventos.

## Evidence

- `evidence/static-analysis.md`: referências de código, testes e histórico usados neste registro.
- Relato bruto: `../../intake/relato-20261129-1400.md`.

## Suspected Area

- `"caffmob_draw/move_over/ops_dialog.py"
- "caffmob_draw/move_over/scene.py"
- "tests/blender_bug_RQR5_janela_encostar.py"

## Acceptance Criteria

Abrir o modal não altera a matriz nem o pai; a prévia só aparece após gesto; o teste RQR5 é reescrito para medir o encaixe depois do gesto.

## Traceability

- Specs: `_reversa_forward/080-edicao-medidas-reais/requirements.md` exclui Mover Sobre do escopo (linha 51); o comportamento "abre já encostado" está fixado em teste, não em requisito
- Código afetado: `caffmob_draw/move_over/ops_dialog.py`, `caffmob_draw/move_over/scene.py`, `tests/blender_bug_RQR5_janela_encostar.py`
- Causa raiz: confirmed - A prévia foi ligada ao invoke para a janela abrir já encostada, transformando uma visualização em mutação imediata.
- Relações propostas: nenhuma relação proposta

## Resolution

O `invoke` não chama mais `mo.preview()` (que assumia a rotação de B e reparentava) nem `_apply()` no quadro inicial: a janela abre com A onde está, e o encaixe acontece no primeiro gesto explícito (lado, arraste, alinhamento) ou no Encostar. O comportamento de encostar em si não mudou. Provas: `blender_bug_RQR5_janela_encostar`, `blender_bug_CKVJ_move_over_dialog` e `blender_003_move_over_smoke` OK.

## Agent Notes

Item 6 do relato, primeira parte. Reproduzido com `SONDA_MOVER_INVOKE {'RUNNING_MODAL'}`. O teste existente exige o comportamento defeituoso e precisa ser atualizado junto.
