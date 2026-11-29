---
schema_version: 1
id: BUG-20261129-QCMM
display_number: 165
title: "Segundo Criar armário não abre nem avisa e pode separar a raiz da sessão da raiz ativa"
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
module: armario_v2
feature: 080-edicao-medidas-reais
labels: ["reversa-audit-080", "relato-titular"]

change_risk:
  classification: media
  reasons: ["altera seleção, snapshot e raiz antes da guarda do singleton", "reproduzido em Blender real"]

visibility: normal
security_suspected: false

reproduction:
  classification: deterministic
  rate: "2/2 sondas em Blender 5.2.2"
  suspected_triggers: []

blocking: []

relationships:
  []

traceability:
  specs: ["_reversa_forward/025-criacao-posicionamento-armario/requirements.md", "_reversa_forward/080-edicao-medidas-reais/requirements.md"]
  affected_code: ["caffmob_draw/armario_v2/ops.py", "caffmob_draw/armario_v2/ops_window.py", "caffmob_draw/library_panel/ops_cabinet.py", "caffmob_draw/armario_v2/window.py"]
  root_cause:
    state: confirmed
    hypothesis: "A guarda de janela única está no `poll` do operador de janela, mas a entrada `cabinet_editor` faz trabalho antes dela e não propaga a recusa; a sessão não é a fonte de verdade dos operadores enfileirados."
    causal_path:
      - "ops.py:360-380 cria raiz, semeia contrato e sobrescreve snapshot antes do singleton"
      - "ops_window.py:82-89 recusa a segunda janela"
      - "library_panel/ops_cabinet.py:41-47 ignora o resultado"
      - "panel_window.py:38-45 mostra s.armario_root"
      - "ops.py:268-270,328-333 resolvem a raiz pela seleção ativa"
    evidence:
      - ref: "evidence/reproduction.md"
        observation: "SONDA_SEGUNDO_MESMO_ALVO e SONDA_TERCEIRO_SEM_SELECAO em Blender real"
    code_refs:
      - {file: caffmob_draw/armario_v2/ops.py, symbol: BTM_OT_ArmarioV2Abrir, commit: a7cc56ca}
      - {file: caffmob_draw/armario_v2/ops_window.py, symbol: BTM_OT_ArmarioV2WindowOpen, commit: a7cc56ca}
  reproduction_tests: ["tests/blender_025_place.py"]
  regression_tests: ["tests/blender_025_place.py", "tests/blender_017_armario_smoke.py"]

spec_verdict: spec-correta
change_set:
  - id: CHG-001
    kind: code
    artifact: caffmob_draw/armario_v2/ops.py
    purpose: "guarda de sessão antes de qualquer escrita: recusa com aviso, sem raiz nem snapshot novo"
    diff: _reversa_bugs/armario-v2/bugs/BUG-20261129-QCMM-segundo-clique/fix/CHG-001.diff
  - id: CHG-002
    kind: code
    artifact: caffmob_draw/library_panel/ops_cabinet.py
    purpose: "Criar armário propaga a recusa em vez de devolver FINISHED"
    diff: _reversa_bugs/armario-v2/bugs/BUG-20261129-QCMM-segundo-clique/fix/CHG-002.diff
  - id: CHG-003
    kind: test
    artifact: tests/blender_025_place.py
    purpose: "segundo clique sem seleção: CANCELLED, uma raiz, mesma sessão e mesmo snapshot"
    diff: _reversa_bugs/armario-v2/bugs/BUG-20261129-QCMM-segundo-clique/fix/CHG-003.diff
closure:
  policy: local-software
  satisfied: true
resolution_kind: fixed
---

# Segundo Criar armário não abre nem avisa e pode separar a raiz da sessão da raiz ativa

## Summary

Com a janela aberta, o segundo clique em Criar armário devolve FINISHED sem abrir, focar ou avisar; com a seleção vazia ele cria outra raiz enquanto a sessão continua na primeira.

## Expected Behavior

O segundo clique deve ter semântica definida: reutilizar/focar a janela existente ou recusar com aviso, sem alterar snapshot, seleção ou criar raiz; comandos da janela nunca podem atingir outro armário.

Spec efetiva: `_reversa_forward/025-criacao-posicionamento-armario/requirements.md` (criação/posicionamento) e `_reversa_forward/080-edicao-medidas-reais/requirements.md`; a repetição do clique não tem requisito

## Actual Behavior

`BTM_OT_ArmarioV2Abrir.execute` cria/seleciona raiz, semeia contrato, sobrescreve `armario.snapshot` e grava `aberto = False` antes de consultar o `poll` do singleton; o chamador da Biblioteca ignora o resultado e devolve FINISHED. Com a seleção vazia, cria `Armário v2.001` e deixa a sessão em `Armário v2`; os operadores da fila resolvem a raiz pela seleção ativa.

## Steps to Reproduce

1. Criar armário (primeira janela abre). 2. Clicar Criar armário de novo. 3. Limpar a seleção e clicar outra vez. Observar janelas, raízes e a raiz da sessão.

## Evidence

- `evidence/static-analysis.md`: referências de código, testes e histórico usados neste registro.
- Relato bruto: `../../intake/relato-20261129-1400.md`.

## Suspected Area

- `"caffmob_draw/armario_v2/ops.py"
- "caffmob_draw/armario_v2/ops_window.py"
- "caffmob_draw/library_panel/ops_cabinet.py"
- "caffmob_draw/armario_v2/window.py"

## Acceptance Criteria

Segundo clique com a janela aberta não cria raiz, não altera snapshot e foca ou avisa; com a seleção vazia nenhum comando da janela atinge outra raiz; teste de GUI cobre abrir, segundo clique, cancelar e reabrir.

## Traceability

- Specs: `_reversa_forward/025-criacao-posicionamento-armario/requirements.md` (criação/posicionamento) e `_reversa_forward/080-edicao-medidas-reais/requirements.md`; a repetição do clique não tem requisito
- Código afetado: `caffmob_draw/armario_v2/ops.py`, `caffmob_draw/armario_v2/ops_window.py`, `caffmob_draw/library_panel/ops_cabinet.py`, `caffmob_draw/armario_v2/window.py`
- Causa raiz: confirmed - A guarda de janela única está no `poll` do operador de janela, mas a entrada `cabinet_editor` faz trabalho antes dela e não propaga a recusa; a sessão não é a fonte de verdade dos operadores enfileirados.
- Relações propostas: nenhuma relação proposta

## Resolution

`BTM_OT_ArmarioV2Abrir.execute` confere `window.janela_existe()` antes de criar raiz, semear contrato ou gravar snapshot; com a janela aberta devolve CANCELLED com a mensagem "A janela do construtor já está aberta". O `Criar armário` da biblioteca devolve o resultado do operador em vez de FINISHED fixo. Prova com janela real: `blender_025_place` OK (o segundo clique, sem seleção, mantém uma raiz, a mesma sessão e o mesmo snapshot).

## Agent Notes

Item 2 do relato. Reproduzido: `SONDA_SEGUNDO_MESMO_ALVO {'FINISHED'} janelas 2 raizes 1`; `SONDA_TERCEIRO_SEM_SELECAO {'FINISHED'} ... raizes 2 ... sessao Armário v2 ativo Armário v2.001`. O travamento permanente após Cancelar/OK não foi confirmado; a lacuna real é o X do sistema e a reabertura durante o fechamento assíncrono.
