# Evidência estática - Seleção múltipla cria transformador paralelo "Comuns aos selecionados" e aplica sem atomicidade

Auditoria `reversa-audit` da feature 080 em 2026-11-29, sobre o addon CAFFMob Draw 1.37.0 (`a7cc56ca`).

## Referências

- `caffmob_draw/target/adapters/other.py`
- `caffmob_draw/target/multi_apply.py`
- `caffmob_draw/target/module_resize.py`

- Specs: `_reversa_forward/027-janela-plano-corte-e-medicao-malha/requirements.md`

## Limite

Leitura de código e de artefatos. Não mede pixels nem substitui a reprodução gráfica quando o sintoma é visual.
