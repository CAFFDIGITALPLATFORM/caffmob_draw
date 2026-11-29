# Evidência estática - Grudar age sozinho ao assentar e pode ser o que move o objeto ao abrir o Mover Sobre

Auditoria `reversa-audit` da feature 080 em 2026-11-29, sobre o addon CAFFMob Draw 1.37.0 (`a7cc56ca`).

## Referências

- `caffmob_draw/stick/settle.py`
- `caffmob_draw/stick/magnet.py`
- `caffmob_draw/stick/link.py`

- Specs: `_reversa_sdd/domain.md#rn-stick-12`, `_reversa_sdd/domain.md#rn-stick-16`

## Limite

Leitura de código e de artefatos. Não mede pixels nem substitui a reprodução gráfica quando o sintoma é visual.
