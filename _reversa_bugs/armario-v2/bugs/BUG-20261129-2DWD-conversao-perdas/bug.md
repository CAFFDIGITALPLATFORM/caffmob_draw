---
schema_version: 1
id: BUG-20261129-2DWD
display_number: 168
title: "Conversão de armário v1 perde peças e não preserva FLIP, material, veio, rotação nem pai"
status: resolved
phase: delivering
severity: high
priority: P1
created: 2026-11-29
updated: 2026-11-29

origin:
  type: manual-report
  external_ref: "reversa-audit 080-edicao-medidas-reais / relato do titular 2026-11-29"

area: modulos
module: armario_v2
feature: 020-converter-em-armario
labels: ["reversa-audit-080", "relato-titular"]

change_risk:
  classification: alta
  reasons: ["perda de geometria e de vínculo do usuário", "contraria RF-04/RF-05 da 020", "mexe na ponte v1 para v2"]

visibility: normal
security_suspected: false

reproduction:
  classification: deterministic
  rate: "1/1 (smoke existente relata perdas)"
  suspected_triggers: []

blocking: []

relationships:
  []

traceability:
  specs: ["_reversa_forward/020-converter-em-armario/requirements.md"]
  affected_code: ["caffmob_draw/armario_v2/ponte.py", "caffmob_draw/armario_v2/build.py", "tests/blender_012_convert_smoke.py"]
  root_cause:
    state: confirmed
    hypothesis: "A ponte foi entregue como primeira versão e o smoke aceita \"com perdas\" em vez de comparar o inventário; a raiz é criada antes da validação e não há rollback."
    causal_path:
      - "ponte.py:211-233 cria a raiz antes de gerar e não a remove na recusa"
      - "mapeamento v1→v2 não cobre prateleiras/gavetas/frentes"
      - "nenhuma cópia de material, veio, FLIP, rotação ou pai"
      - "tests/blender_012_convert_smoke.py aceita o texto \"com perdas\""
    evidence:
      - ref: "evidence/reproduction.md"
        observation: "saída do blender_012_convert_smoke: 1 com perdas: Gaveteiro 3 Gavetas"
    code_refs:
      - {file: caffmob_draw/armario_v2/ponte.py, symbol: BTM_OT_ArmarioV2GerarDoModulo, commit: a7cc56ca}
  reproduction_tests: ["tests/blender_017_armario_smoke.py"]
  regression_tests: ["tests/blender_017_armario_smoke.py", "tests/blender_012_convert_smoke.py"]

spec_verdict: spec-correta
change_set:
  - id: CHG-001
    kind: code
    artifact: caffmob_draw/armario_v2/ponte.py
    purpose: "prateleiras e gavetas viram peças do motor novo; transformação, pai e material da caixa preservados; raiz removida na recusa; basculante declarada"
    diff: _reversa_bugs/armario-v2/bugs/BUG-20261129-2DWD-conversao-perdas/fix/CHG-001.diff
  - id: CHG-002
    kind: test
    artifact: tests/blender_017_armario_smoke.py
    purpose: "giro, material e prateleira preservados na conversão do módulo"
    diff: _reversa_bugs/armario-v2/bugs/BUG-20261129-2DWD-conversao-perdas/fix/CHG-002.diff
  - id: CHG-003
    kind: test
    artifact: tests/blender_012_convert_smoke.py
    purpose: "o relatório de perdas deixa de ser aceito no escuro: só as 3 gavetas do Gaveteiro, sem perda silenciosa"
    diff: _reversa_bugs/armario-v2/bugs/BUG-20261129-2DWD-conversao-perdas/fix/CHG-003.diff
closure:
  policy: local-software
  satisfied: true
resolution_kind: fixed
---

# Conversão de armário v1 perde peças e não preserva FLIP, material, veio, rotação nem pai

## Summary

A ponte v1 para v2 converte só parte do móvel: o próprio smoke relata "1 com perdas: Gaveteiro 3 Gavetas", e prateleiras, gavetas e frentes não sobrevivem; FLIP, material, veio, rotação e pai também não são preservados.

## Expected Behavior

A conversão preserva peças, FLIP, material/veio, rotação e parentesco, mantém as origens ocultas em um passo de desfazer e recusa sem deixar raiz residual.

Spec efetiva: `_reversa_forward/020-converter-em-armario/requirements.md` RF-04, RF-05, RN-02 e RN-06

## Actual Behavior

`ponte.py` cria a raiz antes de gerar e não a remove na recusa; o mapeamento de v1 só cobre parte dos componentes; o smoke `blender_012_convert_smoke` termina OK apesar de declarar perdas.

## Steps to Reproduce

Converter um armário v1 com prateleiras, gavetas e frentes; conferir peças geradas, material/veio, rotação, pai e o que sobra quando a conversão é recusada.

## Evidence

- `evidence/static-analysis.md`: referências de código, testes e histórico usados neste registro.
- Relato bruto: `../../intake/relato-20261129-1400.md`.

## Suspected Area

- `"caffmob_draw/armario_v2/ponte.py"
- "caffmob_draw/armario_v2/build.py"
- "tests/blender_012_convert_smoke.py"

## Acceptance Criteria

Converter v1 preserva inventário de peças, material/veio, FLIP, rotação e pai; recusa não deixa raiz; o teste compara o inventário e falha se houver perda.

## Traceability

- Specs: `_reversa_forward/020-converter-em-armario/requirements.md` RF-04, RF-05, RN-02 e RN-06
- Código afetado: `caffmob_draw/armario_v2/ponte.py`, `caffmob_draw/armario_v2/build.py`, `tests/blender_012_convert_smoke.py`
- Causa raiz: supported - A ponte foi entregue como primeira versão e o smoke aceita "com perdas" em vez de comparar o inventário; a raiz é criada antes da validação e não há rollback.
- Relações propostas: nenhuma relação proposta

## Resolution

Na ponte módulo → armário v2: `btm_cabinet.shelves` vira prateleiras horizontais igualmente espaçadas no vão raiz; as frentes de gaveta lidas pelo adaptador viram um bloco de gavetas do motor novo; a raiz nova herda `matrix_world`, pai e `matrix_parent_inverse`; o material da face da chapa (Geometry Nodes `Top Surface`, com fallback ao slot de malha) é copiado para as chapas e gravado em `btm_armario_parte.material`, então o próximo Gerar mantém. Se a geração recusa, a raiz criada na chamada é apagada e o módulo continua visível. Limitação explícita: o motor v2 não tem basculante — FLIP vira porta de abrir à esquerda **com aviso**; o veio segue a regra do papel. No caminho 012 (herdado → módulo) o smoke agora exige que a única perda declarada seja a contagem exata de gavetas. Provas: `blender_017_armario_smoke` e `blender_012_convert_smoke` OK.

## Agent Notes

Item 5 do relato. O smoke atual mascarava a perda ao aceitar "com perdas"; ele precisa virar oráculo de igualdade. A conversão de v2 (peça por peça) é outro caminho e está no bug 167.
