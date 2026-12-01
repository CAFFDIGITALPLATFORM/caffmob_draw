# Reprodução - Conversão de armário v1 perde peças e não preserva FLIP, material, veio, rotação nem pai

Ambiente: Blender 5.2.2 local sob `xvfb-run`, `--factory-startup`, addon 1.37.0 (`a7cc56ca`). Sem `/mcp-blender` nesta sessão.

## Comando / sonda

```
blender --background --factory-startup --python-exit-code 1 --python tests/blender_012_convert_smoke.py
```

## Saída

```
blender_012_convert_smoke: OK (1 com perdas: Gaveteiro 3 Gavetas)
```
