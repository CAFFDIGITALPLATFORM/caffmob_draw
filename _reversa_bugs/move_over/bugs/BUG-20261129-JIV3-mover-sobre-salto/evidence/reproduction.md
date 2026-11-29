# Reprodução - Mover Sobre muda a posição do objeto ao abrir, antes de qualquer gesto

Ambiente: Blender 5.2.2 local sob `xvfb-run`, `--factory-startup`, addon 1.37.0 (`a7cc56ca`). Sem `/mcp-blender` nesta sessão.

## Comando / sonda

```
bpy.ops.caffmob.move_over_dialog('INVOKE_DEFAULT', a_name='A', b_name='B', skip_front=True) com matriz e pai capturados antes e depois
```

## Saída

```
SONDA_MOVER_INVOKE {'RUNNING_MODAL'} loc_antes (3.0, 0.0, 0.0) loc_depois (1.3708, 0.788, -0.5) matriz_delta 1.629234790802002 pai_antes None pai_depois None ativo_antes A ativo_depois B
```
