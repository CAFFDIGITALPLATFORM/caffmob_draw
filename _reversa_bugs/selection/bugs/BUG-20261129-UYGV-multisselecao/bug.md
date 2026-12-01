---
schema_version: 1
id: BUG-20261129-UYGV
display_number: 171
title: "Seleção múltipla cria transformador paralelo \"Comuns aos selecionados\" e aplica sem atomicidade"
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
module: target
feature: 080-edicao-medidas-reais
labels: ["reversa-audit-080", "relato-titular"]

change_risk:
  classification: alta
  reasons: ["duplica o transformador nativo", "aplicação parcial deixa a seleção inconsistente", "contraria RF-04 da 027"]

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
  specs: ["_reversa_forward/027-janela-plano-corte-e-medicao-malha/requirements.md", "_reversa_forward/027-janela-plano-corte-e-medicao-malha/addenda/bug-BUG-20261129-UYGV-v001.md"]
  affected_code: ["caffmob_draw/target/adapters/other.py", "caffmob_draw/target/multi_apply.py", "caffmob_draw/target/module_resize.py"]
  root_cause:
    state: confirmed
    hypothesis: "A seção multi foi criada para dar edição em lote sem depender do transformador nativo, mas não há transação nem critério de igualdade de medidas."
    causal_path:
      - "target/adapters/other.py:43-50 cria \"Comuns aos selecionados\""
      - "target/multi_apply.py:56-84 aplica por objeto e devolve sucesso parcial"
      - "target/module_resize.py:109-115 recusa duplicados com malha compartilhada"
    evidence:
      - ref: "evidence/static-analysis.md"
        observation: "seção multi e laço de aplicação sem rollback"
    code_refs:
      - {file: caffmob_draw/target/adapters/other.py, symbol: sections, commit: a7cc56ca}
      - {file: caffmob_draw/target/multi_apply.py, symbol: apply, commit: a7cc56ca}
  reproduction_tests: ["tests/blender_027_arestas_multiplos.py"]
  regression_tests: ["tests/blender_027_arestas_multiplos.py", "tests/blender_067_onda1_tipos.py"]

spec_verdict: spec-desatualizada
change_set:
  - id: CHG-001
    kind: code
    artifact: caffmob_draw/target/adapters/other.py
    purpose: "seção Comuns aos selecionados removida; orientação para o transformador nativo"
    diff: _reversa_bugs/selection/bugs/BUG-20261129-UYGV-multisselecao/fix/CHG-001.diff
  - id: CHG-002
    kind: test
    artifact: tests/blender_027_arestas_multiplos.py
    purpose: "seleção múltipla sem campos multi_*; espessura comum continua pelo operador"
    diff: _reversa_bugs/selection/bugs/BUG-20261129-UYGV-multisselecao/fix/CHG-002.diff
  - id: CHG-003
    kind: spec
    artifact: _reversa_forward/027-janela-plano-corte-e-medicao-malha/addenda/bug-BUG-20261129-UYGV-v001.md
    purpose: "adendo: RF-04 superada"
    diff: _reversa_bugs/selection/bugs/BUG-20261129-UYGV-multisselecao/fix/CHG-003.diff
closure:
  policy: local-software
  satisfied: true
resolution_kind: fixed
---

# Seleção múltipla cria transformador paralelo "Comuns aos selecionados" e aplica sem atomicidade

## Summary

Com dois ou mais itens, o painel cria uma seção própria de largura/altura/profundidade/espessura. A aplicação percorre os objetos e ignora ou falha em parte deles, sem desfazer o que já aplicou.

## Expected Behavior

Manter o transformador nativo do Blender para múltiplos objetos da mesma medida; o addon não cria um transformador paralelo que às vezes não transforma ou transforma errado.

Spec efetiva: `_reversa_forward/027-janela-plano-corte-e-medicao-malha/requirements.md` RF-04 criou a seção multi; a regra nova do titular a substitui pelo transformador nativo

## Actual Behavior

`other.py` devolve a seção `multiple` com quatro campos; `multi_apply.apply` escreve campo a campo, conta ignorados e falhas e devolve sucesso parcial; duplicados com malha compartilhada são recusados pelo resize.

## Steps to Reproduce

Selecionar dois módulos da mesma medida, editar um campo da seção "Comuns aos selecionados" e conferir os dois objetos e o passo de desfazer.

## Evidence

- `evidence/static-analysis.md`: referências de código, testes e histórico usados neste registro.
- Relato bruto: `../../intake/relato-20261129-1400.md`.

## Suspected Area

- `"caffmob_draw/target/adapters/other.py"
- "caffmob_draw/target/multi_apply.py"
- "caffmob_draw/target/module_resize.py"

## Acceptance Criteria

A seção paralela sai do painel; a seleção múltipla usa o transformador nativo; se restar alguma edição em lote, ela é atômica e recusa com aviso quando as medidas diferem.

## Traceability

- Specs: `_reversa_forward/027-janela-plano-corte-e-medicao-malha/requirements.md` RF-04 criou a seção multi; a regra nova do titular a substitui pelo transformador nativo
- Código afetado: `caffmob_draw/target/adapters/other.py`, `caffmob_draw/target/multi_apply.py`, `caffmob_draw/target/module_resize.py`
- Causa raiz: confirmed - A seção multi foi criada para dar edição em lote sem depender do transformador nativo, mas não há transação nem critério de igualdade de medidas.
- Relações propostas: nenhuma relação proposta

## Resolution

A seção paralela saiu do adaptador de seleção múltipla: restam a nota que aponta para G/R/S, o acabamento e as cotas. O operador `caffmob.target_multi_apply` e as propriedades `multi_*` continuam registrados (scripts e espessura comum), mas não são mais apresentados na interface. Adendo v001 registra a superação do RF-04. Provas: `blender_027_arestas_multiplos` e `blender_067_onda1_tipos` OK.

## Agent Notes

Item 7 do relato. Remover a seção exige superar RF-04 da 027, não criar outro transformador. A recusa de duplicados com malha compartilhada é comportamento separado e pode continuar.
