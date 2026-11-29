---
schema_version: 1
id: BUG-20261129-V24Y
display_number: 164
title: "Painel N mantém o editor completo do armário v2 e repete Montar Caixa/Limpar"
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
  reasons: ["mexe no registro de painéis e em decisões das features 017 e 023", "sem dado persistido"]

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
  specs: ["_reversa_forward/023-janela-mockup-construtor/roadmap.md", "_reversa_forward/080-edicao-medidas-reais/requirements.md", "_reversa_forward/023-janela-mockup-construtor/addenda/bug-BUG-20261129-V24Y-v001.md"]
  affected_code: ["caffmob_draw/armario_v2/panel.py", "caffmob_draw/armario_v2/panel_window.py", "caffmob_draw/armario_v2/__init__.py"]
  root_cause:
    state: confirmed
    hypothesis: "As duas superfícies v2 foram registradas juntas e o corpo do painel N acumulou uma barra de ferramentas sem remover o bloco de ações antigo."
    causal_path:
      - "armario_v2/__init__.py:32-33 registra panel e panel_window"
      - "panel.py:448-477 registra BTM_PT_ArmarioV2 em VIEW_3D/UI"
      - "panel.py:435-445 chama _cabecalho e _acoes no mesmo draw"
      - "panel.py:162-165 e 391-394 emitem Montar Caixa/Limpar duas vezes"
      - "panel_window.py:145-154,173-176,233-244 desenham Montar Caixa em três caminhos"
    evidence:
      - ref: "evidence/static-analysis.md"
        observation: "contagem estática dos operadores desenhados e das classes registradas"
    code_refs:
      - {file: caffmob_draw/armario_v2/panel.py, symbol: BTM_PT_ArmarioV2, commit: a7cc56ca}
      - {file: caffmob_draw/armario_v2/panel_window.py, symbol: BTM_PT_Win*, commit: a7cc56ca}
  reproduction_tests: ["tests/blender_021_mcp_e2e.py"]
  regression_tests: ["tests/blender_021_mcp_e2e.py", "tests/blender_017_armario_smoke.py"]

spec_verdict: spec-desatualizada
change_set:
  - id: CHG-001
    kind: code
    artifact: caffmob_draw/armario_v2/panel.py
    purpose: "painel N vira lançador + estado; abas e ações de edição saem"
    diff: _reversa_bugs/armario-v2/bugs/BUG-20261129-V24Y-painel-duplicado/fix/CHG-001.diff
  - id: CHG-002
    kind: test
    artifact: tests/blender_021_mcp_e2e.py
    purpose: "oráculo do painel: só o lançador, sem edição"
    diff: _reversa_bugs/armario-v2/bugs/BUG-20261129-V24Y-painel-duplicado/fix/CHG-002.diff
  - id: CHG-003
    kind: spec
    artifact: _reversa_forward/023-janela-mockup-construtor/addenda/bug-BUG-20261129-V24Y-v001.md
    purpose: "adendo: janela é a única superfície de edição"
    diff: _reversa_bugs/armario-v2/bugs/BUG-20261129-V24Y-painel-duplicado/fix/CHG-003.diff
closure:
  policy: local-software
  satisfied: true
resolution_kind: fixed
---

# Painel N mantém o editor completo do armário v2 e repete Montar Caixa/Limpar

## Summary

O editor v2 aparece ao mesmo tempo na Vista 3D (painel N > CAFFMob Draw) e na janela própria. No painel N, Montar Caixa e Limpar são desenhados duas vezes no mesmo corpo.

## Expected Behavior

A ferramenta de edição do armário v2 existe apenas dentro da janela do editor; a ferramenta mãe em N não oferece o editor completo nem repete comandos.

Spec efetiva: `_reversa_forward/023-janela-mockup-construtor/roadmap.md` (decisão anterior de manter o painel da Vista 3D) e `_reversa_forward/080-edicao-medidas-reais/requirements.md` (escopo da feature auditada); regra nova ainda não especificada

## Actual Behavior

`panel.py` registra `BTM_PT_ArmarioV2` em VIEW_3D/UI sem exigir a sessão da janela; `draw_painel` chama `_cabecalho` e `_acoes`, e ambos desenham Montar Caixa e Limpar; a janela também repete Montar Caixa em três caminhos e Exportar/Tema em dois.

## Steps to Reproduce

Com uma raiz v2 na cena, abrir N > CAFFMob Draw com a janela do construtor aberta. Contar os operadores desenhados no painel e comparar com a janela.

## Evidence

- `evidence/static-analysis.md`: referências de código, testes e histórico usados neste registro.
- Relato bruto: `../../intake/relato-20261129-1400.md`.

## Suspected Area

- `"caffmob_draw/armario_v2/panel.py"
- "caffmob_draw/armario_v2/panel_window.py"
- "caffmob_draw/armario_v2/__init__.py"

## Acceptance Criteria

Com uma sessão de janela aberta, N > CAFFMob Draw não desenha o editor completo e Montar Caixa/Limpar aparecem uma única vez em cada superfície; um teste conta ocorrências por ID de operador.

## Traceability

- Specs: `_reversa_forward/023-janela-mockup-construtor/roadmap.md` (decisão anterior de manter o painel da Vista 3D) e `_reversa_forward/080-edicao-medidas-reais/requirements.md` (escopo da feature auditada); regra nova ainda não especificada
- Código afetado: `caffmob_draw/armario_v2/panel.py`, `caffmob_draw/armario_v2/panel_window.py`, `caffmob_draw/armario_v2/__init__.py`
- Causa raiz: supported - As duas superfícies v2 foram registradas juntas e o corpo do painel N acumulou uma barra de ferramentas sem remover o bloco de ações antigo.
- Relações propostas: nenhuma relação proposta

## Resolution

O corpo do painel N foi substituído pelo lançador e pelo estado (nome do armário, contrato de chapas, aviso de construção antiga); a conversão de módulo de biblioteca selecionado continua. As sete abas e as ações Montar Caixa/Gerar/Aplicar/Cancelar/Limpar ficam só na janela própria. Adendo v001 registra a decisão do titular. Provas: `blender_021_mcp_e2e` 52/52 e `blender_017_armario_smoke` OK.

## Agent Notes

Item 1 do relato. "Bagunçado" como avaliação visual não foi medido; a duplicidade de operadores é estática. O requisito "somente na janela" conflita com a decisão da 023 e com `tests/blender_017_armario_smoke.py`, que exige o painel N registrado: exige atualização de requisito e teste. `feature: 080` porque o relato entrou no replanejamento dela.
