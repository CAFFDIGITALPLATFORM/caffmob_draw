# Evidência estática - Segundo Criar armário não abre nem avisa e pode separar a raiz da sessão da raiz ativa

Auditoria `reversa-audit` da feature 080 em 2026-11-29, sobre o addon CAFFMob Draw 1.37.0 (`a7cc56ca`).

## Referências

- `caffmob_draw/armario_v2/ops.py`
- `caffmob_draw/armario_v2/ops_window.py`
- `caffmob_draw/library_panel/ops_cabinet.py`
- `caffmob_draw/armario_v2/window.py`

- Specs: `_reversa_forward/025-criacao-posicionamento-armario/requirements.md`, `_reversa_forward/080-edicao-medidas-reais/requirements.md`

## Limite

Leitura de código e de artefatos. Não mede pixels nem substitui a reprodução gráfica quando o sintoma é visual.
