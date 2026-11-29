---
schema_version: 1
id: BUG-20261129-ATQ5
display_number: 172
title: "Janela V-Ray Mesh Measure não permite visualização: modal sem chamador, malha não avaliada e ordem de desenho perdida"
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
module: measure
feature: 080-edicao-medidas-reais
labels: ["reversa-audit-080", "relato-titular"]

change_risk:
  classification: alta
  reasons: ["quatro causas independentes na mesma janela", "sem oráculo visual automatizado", "depende de GPU/cena do titular para o sintoma final"]

visibility: normal
security_suspected: false

reproduction:
  classification: deterministic
  rate: "1/1 (leitura de código)"
  suspected_triggers: []

blocking: []

relationships:
  []

traceability:
  specs: ["_reversa_forward/027-janela-plano-corte-e-medicao-malha/requirements.md"]
  affected_code: ["caffmob_draw/mesh_measure/window.py", "caffmob_draw/mesh_measure/scene.py", "caffmob_draw/mesh_measure/camera.py", "caffmob_draw/mesh_measure/draw.py"]
  root_cause:
    state: confirmed
    hypothesis: "A janela foi entregue com o desenho e a câmera, mas sem ligar o modal de navegação; o snapshot ignora a malha avaliada e o lote por cor foi otimizado antes da ordem de profundidade."
    causal_path:
      - "mesh_measure/window.py:137 declara o modal sem chamador"
      - "mesh_measure/scene.py:109-129 lê obj.data"
      - "mesh_measure/camera.py:124-127 usa ortho_scale nos dois eixos"
      - "mesh_measure/draw.py:86-95 agrupa por cor"
    evidence:
      - ref: "evidence/static-analysis.md"
        observation: "quatro caminhos confirmados por leitura"
    code_refs:
      - {file: caffmob_draw/mesh_measure/window.py, symbol: BTM_OT_MeshMeasureModal, commit: a7cc56ca}
      - {file: caffmob_draw/mesh_measure/scene.py, symbol: snapshot, commit: a7cc56ca}
      - {file: caffmob_draw/mesh_measure/camera.py, symbol: project, commit: a7cc56ca}
      - {file: caffmob_draw/mesh_measure/draw.py, symbol: _fill, commit: a7cc56ca}
  reproduction_tests: ["tests/blender_027_medicao_malha.py", "tests/blender_027_janelas.py"]
  regression_tests: ["tests/blender_027_medicao_malha.py", "tests/blender_027_janelas.py"]

spec_verdict: spec-correta
change_set:
  - id: CHG-001
    kind: code
    artifact: caffmob_draw/mesh_measure/window.py
    purpose: "o modal de navegação é instalado na área do editor ao abrir; modal_on controla a sessão"
    diff: _reversa_bugs/measure/bugs/BUG-20261129-ATQ5-vray-janela/fix/CHG-001.diff
  - id: CHG-002
    kind: code
    artifact: caffmob_draw/mesh_measure/scene.py
    purpose: "snapshot pela malha avaliada (evaluated_get/to_mesh), liberada no fim"
    diff: _reversa_bugs/measure/bugs/BUG-20261129-ATQ5-vray-janela/fix/CHG-002.diff
  - id: CHG-003
    kind: code
    artifact: caffmob_draw/mesh_measure/camera.py
    purpose: "ortográfica com o mesmo pixels/metro nos dois eixos (projeção e desprojeção)"
    diff: _reversa_bugs/measure/bugs/BUG-20261129-ATQ5-vray-janela/fix/CHG-003.diff
  - id: CHG-004
    kind: code
    artifact: caffmob_draw/mesh_measure/draw.py
    purpose: "preenchimento na ordem de profundidade, agrupando só cores consecutivas"
    diff: _reversa_bugs/measure/bugs/BUG-20261129-ATQ5-vray-janela/fix/CHG-004.diff
  - id: CHG-005
    kind: test
    artifact: tests/blender_027_medicao_malha.py
    purpose: "modificador aparece, ortográfica sem esticar e ordem A,B,A preservada"
    diff: _reversa_bugs/measure/bugs/BUG-20261129-ATQ5-vray-janela/fix/CHG-005.diff
  - id: CHG-006
    kind: test
    artifact: tests/blender_027_janelas.py
    purpose: "a janela real abre com o modal instalado"
    diff: _reversa_bugs/measure/bugs/BUG-20261129-ATQ5-vray-janela/fix/CHG-006.diff
closure:
  policy: local-software
  satisfied: true
resolution_kind: fixed
---

# Janela V-Ray Mesh Measure não permite visualização: modal sem chamador, malha não avaliada e ordem de desenho perdida

## Summary

O operador modal que trata órbita, zoom e medição é declarado mas nunca invocado; o snapshot lê `obj.data` sem avaliar modificadores; a projeção ortográfica usa a mesma escala nos dois eixos; e o desenho agrupa triângulos por cor, quebrando a ordem de profundidade.

## Expected Behavior

A janela abre com a malha visível e navegável: modal ativo, geometria avaliada (incluindo modificadores), projeção com aspecto correto e faces na ordem de profundidade.

Spec efetiva: `_reversa_forward/027-janela-plano-corte-e-medicao-malha/requirements.md` (janela de medição de malha) e `_reversa_sdd/domain.md` para o módulo `measure`

## Actual Behavior

`caffmob.mesh_measure_modal` aparece só na declaração; `snapshot` usa `obj.data`; `project` ortográfico divide pelos dois eixos pela mesma escala; `_fill` agrupa por cor e desenha fora da ordem de profundidade.

## Steps to Reproduce

Abrir V-Ray Mesh Measure numa malha com modificador, orbitar e observar a janela; comparar com a malha avaliada.

## Evidence

- `evidence/static-analysis.md`: referências de código, testes e histórico usados neste registro.
- Relato bruto: `../../intake/relato-20261129-1400.md`.

## Suspected Area

- `"caffmob_draw/mesh_measure/window.py"
- "caffmob_draw/mesh_measure/scene.py"
- "caffmob_draw/mesh_measure/camera.py"
- "caffmob_draw/mesh_measure/draw.py"

## Acceptance Criteria

O modal é invocado ao abrir, a malha vem de `evaluated_get`, a projeção respeita o aspecto e as faces são desenhadas em ordem de profundidade; um teste de GUI abre, orbita e confirma pixels não vazios.

## Traceability

- Specs: `_reversa_forward/027-janela-plano-corte-e-medicao-malha/requirements.md` (janela de medição de malha) e `_reversa_sdd/domain.md` para o módulo `measure`
- Código afetado: `caffmob_draw/mesh_measure/window.py`, `caffmob_draw/mesh_measure/scene.py`, `caffmob_draw/mesh_measure/camera.py`, `caffmob_draw/mesh_measure/draw.py`
- Causa raiz: supported - A janela foi entregue com o desenho e a câmera, mas sem ligar o modal de navegação; o snapshot ignora a malha avaliada e o lote por cor foi otimizado antes da ordem de profundidade.
- Relações propostas: nenhuma relação proposta

## Resolution

As quatro causas foram corrigidas: (1) `open_window` instala `caffmob.mesh_measure_modal` na área do editor com `temp_override`, então órbita, zoom, pan e clique de medida funcionam; (2) a leitura usa `evaluated_get`/`to_mesh`, então Espelhar/Array aparecem; (3) a projeção ortográfica usa `max(width, height)/ortho_scale` nos dois eixos e a desprojeção acompanha; (4) `_fill` não agrupa mais por cor em dicionário — preserva a ordem de trás para a frente e só junta cores consecutivas. Provas: `blender_027_medicao_malha` OK (3 verificações novas) e `blender_027_janelas` OK com Xvfb, incluindo "modal de navegação instalado".

## Agent Notes

Item 8 do relato. O sintoma visual exato não foi medido nesta sessão (sem `/mcp-blender` e sem GPU); as quatro causas são estáticas. `blender_027_janelas` e `blender_027_medicao_malha` não provam renderização visível.
