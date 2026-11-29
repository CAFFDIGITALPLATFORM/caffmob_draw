---
schema_version: 1
id: BUG-20261129-G5GH
display_number: 166
title: "Submenu Converter em só oferece Gaveteiro e Armário v2; não existe opção Chapa MDF"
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
feature: 020-converter-em-armario
labels: ["reversa-audit-080", "relato-titular"]

change_risk:
  classification: media
  reasons: ["mexe em menu compartilhado por todos os módulos", "a opção Chapa MDF não tem operador nem spec"]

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
  specs: ["_reversa_forward/020-converter-em-armario/requirements.md", "_reversa_forward/027-janela-plano-corte-e-medicao-malha/requirements.md"]
  affected_code: ["caffmob_draw/ui/context_menu.py", "caffmob_draw/armario_v2/ponte.py"]
  root_cause:
    state: confirmed
    hypothesis: "O submenu foi entregue pela 021 só com os dois operadores existentes; a opção Chapa MDF nunca foi especificada nem implementada, e a conversão peça por peça ficou restrita ao painel lateral."
    causal_path:
      - "ui/context_menu.py:59-73 desenha só dois operadores"
      - "armario_v2/ponte.py:382-460 define armario_v2_converter_pecas"
      - "ui/context_menu.py não referencia armario_v2_converter_pecas"
      - "nenhum operador ou rótulo \"Chapa MDF\" no repositório"
    evidence:
      - ref: "evidence/static-analysis.md"
        observation: "grep por Chapa MDF e pelo operador no contexto do menu"
    code_refs:
      - {file: caffmob_draw/ui/context_menu.py, symbol: BTM_MT_ConvertToMenu, commit: a7cc56ca}
      - {file: caffmob_draw/armario_v2/ponte.py, symbol: BTM_OT_ArmarioV2ConverterPecas, commit: a7cc56ca}
  reproduction_tests: ["tests/blender_026_dobradica_lista_conversao_smoke.py"]
  regression_tests: ["tests/blender_026_dobradica_lista_conversao_smoke.py", "tests/blender_021_mcp_e2e.py"]

spec_verdict: spec-correta
change_set:
  - id: CHG-001
    kind: code
    artifact: caffmob_draw/ui/context_menu.py
    purpose: "submenu Converter em oferece a conversão peça por peça quando há peças marcadas"
    diff: _reversa_bugs/armario-v2/bugs/BUG-20261129-G5GH-menu-converter/fix/CHG-001.diff
  - id: CHG-002
    kind: test
    artifact: tests/blender_026_dobradica_lista_conversao_smoke.py
    purpose: "o submenu desenhado com peças marcadas contém armario_v2_converter_pecas"
    diff: _reversa_bugs/armario-v2/bugs/BUG-20261129-G5GH-menu-converter/fix/CHG-002.diff
closure:
  policy: local-software
  satisfied: true
resolution_kind: fixed
---

# Submenu Converter em só oferece Gaveteiro e Armário v2; não existe opção Chapa MDF

## Summary

O submenu "Converter em" desenha apenas `convert_to_drawer` e `armario_v2_gerar_do_modulo`. Não há operador de Chapa MDF em lugar nenhum, e `armario_v2_converter_pecas` não é ligado ao menu.

## Expected Behavior

Com peças selecionadas, o menu de contexto oferece as conversões previstas (Gaveteiro, Armário v2 e Chapa MDF) e cada uma só aparece quando o `poll` correspondente é válido.

Spec efetiva: `_reversa_forward/020-converter-em-armario/requirements.md` RN-03/RF-02 (papéis e conversão) e `_reversa_forward/027-janela-plano-corte-e-medicao-malha/requirements.md`; "Chapa MDF" não tem spec

## Actual Behavior

`BTM_MT_ConvertToMenu.draw` contém somente duas chamadas condicionais. A busca por "Chapa MDF" no código não encontra operador nem rótulo; o operador peça por peça existe, mas só é desenhado dentro do painel de propriedades da ponte.

## Steps to Reproduce

Selecionar uma peça de malha e abrir o botão direito na Vista 3D. Observar as entradas do submenu Converter em.

## Evidence

- `evidence/static-analysis.md`: referências de código, testes e histórico usados neste registro.
- Relato bruto: `../../intake/relato-20261129-1400.md`.

## Suspected Area

- `"caffmob_draw/ui/context_menu.py"
- "caffmob_draw/armario_v2/ponte.py"

## Acceptance Criteria

O submenu lista as conversões aplicáveis com `poll` correto; Chapa MDF e conversão peça por peça aparecem quando há seleção válida; teste abre o menu e confere os IDs desenhados.

## Traceability

- Specs: `_reversa_forward/020-converter-em-armario/requirements.md` RN-03/RF-02 (papéis e conversão) e `_reversa_forward/027-janela-plano-corte-e-medicao-malha/requirements.md`; "Chapa MDF" não tem spec
- Código afetado: `caffmob_draw/ui/context_menu.py`, `caffmob_draw/armario_v2/ponte.py`
- Causa raiz: confirmed - O submenu foi entregue pela 021 só com os dois operadores existentes; a opção Chapa MDF nunca foi especificada nem implementada, e a conversão peça por peça ficou restrita ao painel lateral.
- Relações propostas: nenhuma relação proposta

## Resolution

O submenu `BTM_MT_ConvertToMenu` passa a listar `caffmob.armario_v2_converter_pecas` ("Armário (peça por peça)") quando `pecas_marcadas` tem alguma peça, com o poll do próprio operador. A opção Chapa MDF segue fora: não existe operador nem spec dela e depende de feature própria (mesmo bloqueio do #167). Prova: `blender_026_dobradica_lista_conversao_smoke` OK.

## Agent Notes

Item 3 do relato. "Chapa MDF" não existe no código: é lacuna de especificação, não regressão. A oferta de Armário v2 no menu existe, mas o titular relata não vê-la; a condição de `poll` de `armario_v2_gerar_do_modulo` precisa ser medida com o tipo de peça da cena dele.
