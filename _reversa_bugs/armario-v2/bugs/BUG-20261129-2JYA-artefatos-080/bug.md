---
schema_version: 1
id: BUG-20261129-2JYA
display_number: 173
title: "Artefatos da 080 declaram pronto com contradição de regra e QA visual não executado"
status: open
phase: triaging
severity: medium
priority: P2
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
  classification: baixa
  reasons: ["documentação, sem código de produção", "afeta a confiança do próximo ciclo"]

visibility: normal
security_suspected: false

reproduction:
  classification: deterministic
  rate: "1/1 (leitura de artefatos)"
  suspected_triggers: []

blocking: ["corrigir domain.md e os artefatos da 080 exige adendo aprovado pelo titular; QA visual segue pendente de sessão gráfica"]

relationships:
  []

traceability:
  specs: ["_reversa_forward/080-edicao-medidas-reais/requirements.md", "_reversa_sdd/addenda/080-edicao-medidas-reais.md", "_reversa_sdd/domain.md#rn-cabinet_editor-03"]
  affected_code: ["_reversa_forward/080-edicao-medidas-reais/requirements.md", "_reversa_forward/080-edicao-medidas-reais/roadmap.md", "_reversa_forward/080-edicao-medidas-reais/actions.md", "_reversa_sdd/addenda/080-edicao-medidas-reais.md"]
  root_cause:
    state: confirmed
    hypothesis: "A feature fechou com revisão textual parcial: o adendo alterou a entrega mas não a regra do domínio, e o QA visual foi aceito por ensaio headless."
    causal_path:
      - "requirements.md: RN-05 sem estreitamento × CA-04 com estreitamento"
      - "roadmap.md: D-13 pendente com ações concluídas"
      - "actions.md: QA visual concluído com ensaio headless"
      - "domain.md:288 mantém RN-CABINET_EDITOR-03 com faixa da biblioteca"
    evidence:
      - ref: "evidence/static-analysis.md"
        observation: "citações e contradições dos artefatos"
    code_refs:

  reproduction_tests: []
  regression_tests: []

spec_verdict: null
change_set: []
---

# Artefatos da 080 declaram pronto com contradição de regra e QA visual não executado

## Summary

A 080 mistura RN-05 sem estreitamento com CA-04 que exige estreitamento, marca D-13 como pendente com ações concluídas, declara QA visual concluído com ensaio headless e cita T001–T028 sem linhas históricas versionadas; o domain.md mantém RN-CABINET_EDITOR-03 com "faixa da biblioteca", contrariando o adendo.

## Expected Behavior

Requisitos, decisões, ações, adendo e domain.md contam a mesma história, e cada critério marcado como concluído tem evidência reproduzível.

Spec efetiva: `_reversa_forward/080-edicao-medidas-reais/requirements.md`, `_reversa_sdd/addenda/080-edicao-medidas-reais.md` e `_reversa_sdd/domain.md#rn-cabinet_editor-03`

## Actual Behavior

As contradições listadas permanecem nos artefatos; o QA visual foi marcado com ensaio headless e o adendo não corrigiu a regra do domínio.

## Steps to Reproduce

Ler requirements.md, roadmap.md, actions.md, o adendo 080 e domain.md e comparar RN-05, CA-04, D-13 e o status de QA.

## Evidence

- `evidence/static-analysis.md`: referências de código, testes e histórico usados neste registro.
- Relato bruto: `../../intake/relato-20261129-1400.md`.

## Suspected Area

- `"_reversa_forward/080-edicao-medidas-reais/requirements.md"
- "_reversa_forward/080-edicao-medidas-reais/roadmap.md"
- "_reversa_forward/080-edicao-medidas-reais/actions.md"
- "_reversa_sdd/addenda/080-edicao-medidas-reais.md"

## Acceptance Criteria

RN-05 e CA-04 dizem a mesma coisa, D-13 reflete o estado real, QA visual tem evidência gráfica e o domain.md é corrigido por adendo.

## Traceability

- Specs: `_reversa_forward/080-edicao-medidas-reais/requirements.md`, `_reversa_sdd/addenda/080-edicao-medidas-reais.md` e `_reversa_sdd/domain.md#rn-cabinet_editor-03`
- Código afetado: `_reversa_forward/080-edicao-medidas-reais/requirements.md`, `_reversa_forward/080-edicao-medidas-reais/roadmap.md`, `_reversa_forward/080-edicao-medidas-reais/actions.md`, `_reversa_sdd/addenda/080-edicao-medidas-reais.md`
- Causa raiz: confirmed - A feature fechou com revisão textual parcial: o adendo alterou a entrega mas não a regra do domínio, e o QA visual foi aceito por ensaio headless.
- Relações propostas: nenhuma relação proposta

## Resolution

Pendente. A correção é do `/reversa-debugger-fix`, com os gates do `control_mode: gated`.

## Agent Notes

Achado documental da auditoria. Não altera `domain.md` nem os artefatos da 080 neste registro: a correção exige adendo aprovado pelo titular.
