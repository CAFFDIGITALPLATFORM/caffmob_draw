---
schema_version: 1
id: BUG-20261129-VQ4U
display_number: 170
title: "Grudar age sozinho ao assentar e pode ser o que move o objeto ao abrir o Mover Sobre"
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
module: stick
feature: 080-edicao-medidas-reais
labels: ["reversa-audit-080", "relato-titular"]

change_risk:
  classification: alta
  reasons: ["contraria RN-STICK-12 verde (ímã automático)", "afeta vínculo e desfazer", "exige decisão do titular"]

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
  specs: ["_reversa_sdd/domain.md#rn-stick-12", "_reversa_sdd/domain.md#rn-stick-16"]
  affected_code: ["caffmob_draw/stick/settle.py", "caffmob_draw/stick/magnet.py", "caffmob_draw/stick/link.py"]
  root_cause:
    state: supported
    hypothesis: "O assentamento trata o ímã como sempre ativo; não há distinção entre prévia passiva e vínculo efetivo."
    causal_path:
      - "stick/settle.py:81-83 chama link.link_in_place sem consultar glue"
      - "stick/magnet.py:13-57 classifica o alvo elegível"
      - "não há leitura de preferência de ímã antes do vínculo"
    evidence:
      - ref: "evidence/static-analysis.md"
        observation: "caminho de settle até link_in_place sem condição de ímã"
    code_refs:
      - {file: caffmob_draw/stick/settle.py, symbol: run, commit: a7cc56ca}
      - {file: caffmob_draw/stick/link.py, symbol: link_in_place, commit: a7cc56ca}
  reproduction_tests: []
  regression_tests: ["tests/blender_003_stick_smoke.py"]

spec_verdict: spec-correta
change_set: []
closure:
  policy: local-software
  satisfied: true
resolution_kind: invalid
---

# Grudar age sozinho ao assentar e pode ser o que move o objeto ao abrir o Mover Sobre

## Summary

`settle.run` chama `link_in_place` para qualquer item solto elegível sem consultar o estado de Grudar; o vínculo é criado automaticamente e empurra o movimento para a parede.

## Expected Behavior

Segundo o titular, Grudar deve ser passivo: só vincula quando o usuário pedir. A regra atual do domínio, porém, define ímã automático ao assentar.

Spec efetiva: `_reversa_sdd/domain.md#rn-stick-12` (ímã automático) e `#rn-stick-16` (prévia passiva)

## Actual Behavior

`settle.run` vincula ao hospedeiro e chama `_undo_push("Grudar")` sem ler `btm_stick`/`glue`. A prévia do ímã tem regra própria (RN-STICK-16), mas o assentamento não pergunta se o ímã está ligado.

## Steps to Reproduce

Soltar um módulo a menos de 50 mm de uma face plana e observar o vínculo e o passo de desfazer "Grudar" sem ação explícita.

## Evidence

- `evidence/static-analysis.md`: referências de código, testes e histórico usados neste registro.
- Relato bruto: `../../intake/relato-20261129-1400.md`.

## Suspected Area

- `"caffmob_draw/stick/settle.py"
- "caffmob_draw/stick/magnet.py"
- "caffmob_draw/stick/link.py"

## Acceptance Criteria

Decidido o contrato: ou o vínculo só ocorre com ação explícita, ou o ímã automático é mantido e o relato é reclassificado; em qualquer caso, teste cobre o estado do ímã e o passo de desfazer.

## Traceability

- Specs: `_reversa_sdd/domain.md#rn-stick-12` (ímã automático) e `#rn-stick-16` (prévia passiva)
- Código afetado: `caffmob_draw/stick/settle.py`, `caffmob_draw/stick/magnet.py`, `caffmob_draw/stick/link.py`
- Causa raiz: supported - O assentamento trata o ímã como sempre ativo; não há distinção entre prévia passiva e vínculo efetivo.
- Relações propostas: nenhuma relação proposta

## Resolution

Decisão do titular em 2026-11-29: **a RN-STICK-12 (ímã automático) é mantida** — o Grudar continua agindo no
assentamento, como a especificação manda. Não há defeito a corrigir neste ponto; tornar o Grudar passivo exigiria
mudar a regra, o que foi recusado.

O salto ao abrir o Mover Sobre, que o relato associava ao Grudar, era outra causa (a prévia aplicada no `invoke`) e
foi corrigido no BUG-20261129-JIV3 (#169), sem tocar no ímã.

resolution_kind: **invalid** (comportamento especificado; nenhuma linha de código alterada).

## Agent Notes

Item 6 do relato, segunda parte. BLOQUEADO por decisão do titular: "Grudar passivo" contraria a RN-STICK-12, regra verde. Não corrigir antes do veredito de spec. A intromissão no Mover Sobre pode ser só a prévia (bug 169); a ligação causal entre os dois não foi medida.
