# Evidência estática - Conversão de armário v1 perde peças e não preserva FLIP, material, veio, rotação nem pai

Auditoria `reversa-audit` da feature 080 em 2026-11-29, sobre o addon CAFFMob Draw 1.37.0 (`a7cc56ca`).

## Referências

- `caffmob_draw/armario_v2/ponte.py`
- `caffmob_draw/armario_v2/build.py`
- `tests/blender_012_convert_smoke.py`

- Specs: `_reversa_forward/020-converter-em-armario/requirements.md`

## Limite

Leitura de código e de artefatos. Não mede pixels nem substitui a reprodução gráfica quando o sintoma é visual.
