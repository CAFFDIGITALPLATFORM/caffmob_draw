# Evidência estática - Mover Sobre muda a posição do objeto ao abrir, antes de qualquer gesto

Auditoria `reversa-audit` da feature 080 em 2026-11-29, sobre o addon CAFFMob Draw 1.37.0 (`a7cc56ca`).

## Referências

- `caffmob_draw/move_over/ops_dialog.py`
- `caffmob_draw/move_over/scene.py`
- `tests/blender_bug_RQR5_janela_encostar.py`

- Specs: `_reversa_forward/080-edicao-medidas-reais/requirements.md`, `_reversa_forward/025-criacao-posicionamento-armario/requirements.md`

## Limite

Leitura de código e de artefatos. Não mede pixels nem substitui a reprodução gráfica quando o sintoma é visual.
