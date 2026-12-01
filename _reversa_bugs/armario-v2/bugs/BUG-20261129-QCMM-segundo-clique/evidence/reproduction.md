# Reprodução - Segundo Criar armário não abre nem avisa e pode separar a raiz da sessão da raiz ativa

Ambiente: Blender 5.2.2 local sob `xvfb-run`, `--factory-startup`, addon 1.37.0 (`a7cc56ca`). Sem `/mcp-blender` nesta sessão.

## Comando / sonda

```
sonda embutida em tests/blender_025_place.py (execução isolada, sem alterar o arquivo)
```

## Saída

```
SONDA_PRIMEIRA janelas 2 raiz Armário v2 sessao Armário v2
SONDA_SEGUNDO_MESMO_ALVO {'FINISHED'} janelas 2 raizes 1
SONDA_TERCEIRO_SEM_SELECAO {'FINISHED'} janelas 2 raizes 2 sessao Armário v2 ativo Armário v2.001
```
