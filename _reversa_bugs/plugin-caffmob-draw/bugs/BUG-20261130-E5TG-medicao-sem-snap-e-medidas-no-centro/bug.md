---
schema_version: 1
id: BUG-20261130-E5TG
display_number: 44
title: Medição de malha sem encaixe nas extremidades e medidas centralizadas
status: resolved
phase: patching
severity: medium
priority: P2
created: 2026-11-30
updated: 2026-11-30

origin:
  type: manual-report
  external_ref: "relato do usuário, item 8 da auditoria de 2026-11-30"

area: producao
module: measure
feature: 028-painel-janela-e-conversoes
labels: [medicao, snap, cotas]

visibility: normal
security_suspected: false

reproduction:
  classification: deterministic
  rate: "1/1"
  suspected_triggers: ["Ctrl + clique na janela V-Ray Mesh Measure", "peça com malha densa"]

blocking: []

traceability:
  specs: ["_reversa_forward/027-janela-plano-corte-e-medicao-malha/requirements.md"]
  affected_code:
    - "caffmob_draw/mesh_measure/window.py"
    - "caffmob_draw/mesh_measure/draw.py"
    - "caffmob_draw/mesh_measure/scene.py"
  root_cause:
    state: confirmed
    hypothesis: >-
      `pick_point` só aceitava vértice da malha dentro de `PICK_PX`: a extremidade da peça (canto da caixa) nunca era
      achada e, no meio de um triângulo, o clique não fazia nada — sem retorno visual. As medidas de cada parte saíam
      num único rótulo "W × H × D" no centro da caixa, sem dizer a que aresta cada número pertence e cobrindo a peça.

evidence:
  - ref: "probe_028 (seção 5)"
    observation: "três cotas por parte; largura 600 mm e profundidade 400 mm conferidas"
  - ref: "tests/blender_027_medicao_malha.py e tests/blender_027_arestas_multiplos.py"
    observation: "OK"

fix:
  summary: >-
    `pick_point` faz duas passadas (vértices, depois cantos das caixas das partes com raio 2×) e o encaixe configurado
    continua por cima. `_part_dimensions`/`_edge_measure` desenham largura, altura e profundidade sobre as arestas,
    deslocadas para fora, com destaque na parte escolhida. `Sessao.snap_preview` mostra a extremidade sob o cursor com
    Ctrl.
  files:
    - "caffmob_draw/mesh_measure/window.py"
    - "caffmob_draw/mesh_measure/draw.py"
    - "caffmob_draw/mesh_measure/scene.py"
  tests:
    - "probe_028"
    - "blender_027_medicao_malha"
    - "blender_027_arestas_multiplos"
