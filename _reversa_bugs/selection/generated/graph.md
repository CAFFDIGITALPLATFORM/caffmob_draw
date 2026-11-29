<!-- GENERATED, DO NOT EDIT: regenerado por /reversa-debugger-graph em 2026-11-29T14:05:01+00:00 a partir de 5 bugs -->

# Grafo · selection

```mermaid
graph LR
  BUG_20261011_7DHT["#12 X/Delete numa parede faz os filhos não gru…"]
  BUG_20261011_TUWO["#13 Apagar parede sem 'Apagar também os agrega…"]
  BUG_20261011_CHWX["#125 Redimensionar janela BTM sempre falha com …"]
  BUG_20261124_2C8T["#160 Redimensionar módulo das 5 famílias não ad…"]
  BUG_20261129_UYGV["#171 Seleção múltipla cria transformador parale…"]
  BUG_20261011_7DHT -->|related-to| BUG_20261011_TUWO
```

## Clusters

- `caffmob_draw/aggregates/ops_aggregate.py`: 2 bugs (BUG-20261011-7DHT, BUG-20261011-TUWO)
- `caffmob_draw/selection/component.py`: 2 bugs (BUG-20261011-7DHT, BUG-20261011-TUWO)

Leitura: 2 bugs convergem em `caffmob_draw/selection/component.py`, o maior ponto de convergência do contexto. Nenhum bug aberto neste contexto: o cluster mostra onde as correções se acumularam.

## Impact score

Heurística de triagem (não substitui priority/severity): causados ×3, bloqueados ×2, regressões ×4, relacionados ×1 (no máximo 3 no total), só arestas supported/confirmed.

| # | ID | score |
|---|---|---|
| 13 | BUG-20261011-TUWO | 1 |
