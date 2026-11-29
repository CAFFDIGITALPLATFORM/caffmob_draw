<!-- GENERATED, DO NOT EDIT: regenerado por /reversa-debugger-graph em 2026-11-29T14:08:34+00:00 a partir de 6 bugs -->

# Grafo · armario-v2

```mermaid
graph LR
  BUG_20261129_V24Y["#164 Painel N mantém o editor completo do armár…"]
  BUG_20261129_QCMM["#165 Segundo Criar armário não abre nem avisa e…"]
  BUG_20261129_G5GH["#166 Submenu Converter em só oferece Gaveteiro …"]
  BUG_20261129_VCZR["#167 Conversão em armário não tem assistente de…"]
  BUG_20261129_2DWD["#168 Conversão de armário v1 perde peças e não …"]
  BUG_20261129_2JYA["#173 Artefatos da 080 declaram pronto com contr…"]
```

## Clusters

- `caffmob_draw/armario_v2/ponte.py`: 3 bugs (BUG-20261129-G5GH, BUG-20261129-VCZR, BUG-20261129-2DWD)
- `caffmob_draw/ui/context_menu.py`: 2 bugs (BUG-20261129-G5GH, BUG-20261129-VCZR)

Leitura: 3 bugs convergem em `caffmob_draw/armario_v2/ponte.py`, o maior ponto de convergência do contexto. 2 bug(s) aberto(s) neste contexto.

## Impact score

Heurística de triagem (não substitui priority/severity): causados ×3, bloqueados ×2, regressões ×4, relacionados ×1 (no máximo 3 no total), só arestas supported/confirmed.

| # | ID | score |
|---|---|---|
