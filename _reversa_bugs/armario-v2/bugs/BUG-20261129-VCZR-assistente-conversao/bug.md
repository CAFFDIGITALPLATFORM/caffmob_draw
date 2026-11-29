---
schema_version: 1
id: BUG-20261129-VCZR
display_number: 167
title: "Conversão em armário não tem assistente de papéis por clique na viewport"
status: open
phase: triaging
severity: high
priority: P1
created: 2026-11-29
updated: 2026-11-29

origin:
  type: manual-report
  external_ref: "reversa-audit 080-edicao-medidas-reais / relato do titular 2026-11-29"

area: interface
module: armario_v2
feature: 020-converter-em-armario
labels: ["reversa-audit-080", "relato-titular"]

change_risk:
  classification: alta
  reasons: ["exige interação modal nova na viewport", "contraria o desenho atual de painel lateral", "RN-03 verde já aprovada"]

visibility: normal
security_suspected: false

reproduction:
  classification: deterministic
  rate: "1/1 (leitura de código)"
  suspected_triggers: []

blocking: ["funcionalidade nova: assistente de papéis por clique na viewport (e a opção Chapa MDF do #166) entram em feature própria, por decisão do titular em 2026-11-29"]

relationships:
  []

traceability:
  specs: ["_reversa_forward/020-converter-em-armario/requirements.md"]
  affected_code: ["caffmob_draw/armario_v2/ponte.py", "caffmob_draw/ui/context_menu.py"]
  root_cause:
    state: confirmed
    hypothesis: "A conversão foi implementada como formulário de propriedades, não como o diálogo modal por clique que a RN-03 descreve."
    causal_path:
      - "020/requirements.md:60-63 (RN-03) exige clique na viewport com destaque"
      - "ponte.py:382-460 implementa marcar papel por propriedade"
      - "ponte.py:516-528 desenha a conversão no painel"
      - "nenhum operador modal de conversão registrado"
    evidence:
      - ref: "evidence/static-analysis.md"
        observation: "inventário de operadores e handlers da ponte"
    code_refs:
      - {file: caffmob_draw/armario_v2/ponte.py, symbol: BTM_OT_ArmarioV2ConverterPecas, commit: a7cc56ca}
  reproduction_tests: []
  regression_tests: ["tests/blender_012_convert_smoke.py"]

spec_verdict: null
change_set: []
---

# Conversão em armário não tem assistente de papéis por clique na viewport

## Summary

A RN-03 da 020 exige apontar cada papel clicando a peça na viewport dentro de um diálogo, com destaque sob o cursor. O código só oferece marcar papel e converter em painel de propriedades; não há operador modal nem realce na viewport.

## Expected Behavior

Ao escolher Converter em armário, abrir um assistente no viewport que pede cada papel (fundo, laterais, bases, porta), destaca a peça sob o cursor e converte ao confirmar.

Spec efetiva: `_reversa_forward/020-converter-em-armario/requirements.md` RN-03 e RF-02

## Actual Behavior

`BTM_OT_ArmarioV2MarcarPapel` e `BTM_OT_ArmarioV2ConverterPecas` operam por botões de painel. Nenhum modal de conversão, handler de desenho ou destaque de peça sob o cursor foi encontrado.

## Steps to Reproduce

Selecionar peças e procurar a conversão em armário. Observar que a atribuição de papéis acontece no painel, sem assistente na viewport.

## Evidence

- `evidence/static-analysis.md`: referências de código, testes e histórico usados neste registro.
- Relato bruto: `../../intake/relato-20261129-1400.md`.

## Suspected Area

- `"caffmob_draw/armario_v2/ponte.py"
- "caffmob_draw/ui/context_menu.py"

## Acceptance Criteria

Existe um assistente modal que percorre os papéis, destaca a peça sob o cursor e converte ao confirmar, com Esc restaurando a cena; teste de GUI cobre o fluxo.

## Traceability

- Specs: `_reversa_forward/020-converter-em-armario/requirements.md` RN-03 e RF-02
- Código afetado: `caffmob_draw/armario_v2/ponte.py`, `caffmob_draw/ui/context_menu.py`
- Causa raiz: confirmed - A conversão foi implementada como formulário de propriedades, não como o diálogo modal por clique que a RN-03 descreve.
- Relações propostas: nenhuma relação proposta

## Resolution

Pendente. A correção é do `/reversa-debugger-fix`, com os gates do `control_mode: gated`.

## Agent Notes

Item 4 do relato. É requisito verde já aprovado e não implementado: o veredito de spec tende a `spec-correta`, mas a interação é entrega nova e deve entrar em feature própria, não num patch de bug.
