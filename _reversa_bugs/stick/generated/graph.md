<!-- GENERATED, DO NOT EDIT: regenerado por /reversa-debugger-graph em 2026-11-29T14:05:01+00:00 a partir de 9 bugs -->

# Grafo · stick

```mermaid
graph LR
  BUG_20261011_VVEJ["#51 Checagem de descendente em link.release nu…"]
  BUG_20261011_XPD2["#52 Vínculo de grudar órfão quando o pai é tro…"]
  BUG_20261011_XF4S["#53 Índice de hospedeiros desatualizado ao apa…"]
  BUG_20261011_73SM["#54 Item desgrudado de parede é regrudado na c…"]
  BUG_20261011_EE4E["#55 Grudar disponível em tipos diferentes conf…"]
  BUG_20261011_I3I3["#56 Orientação em relação à face perdida depoi…"]
  BUG_20261011_TNY3["#57 Erro silencioso em settle.run descarta o l…"]
  BUG_20261011_JKLK["#58 FACE_LABELS sem tradução…"]
  BUG_20261129_VQ4U["#170 Grudar age sozinho ao assentar e pode ser …"]
  BUG_20261011_VVEJ -->|related-to| BUG_20261011_ZKQ7
  BUG_20261011_73SM -->|related-to| BUG_20261011_XPD2
  BUG_20261011_JKLK -->|related-to| BUG_20261011_35HE
```

## Clusters

- `caffmob_draw/stick/link.py`: 5 bugs (BUG-20261011-VVEJ, BUG-20261011-XPD2, BUG-20261011-XF4S, BUG-20261011-73SM, BUG-20261129-VQ4U)
- `caffmob_draw/stick/magnet.py`: 2 bugs (BUG-20261011-XF4S, BUG-20261129-VQ4U)
- `caffmob_draw/stick/settle.py`: 3 bugs (BUG-20261011-73SM, BUG-20261011-TNY3, BUG-20261129-VQ4U)

Leitura: 5 bugs convergem em `caffmob_draw/stick/link.py`, o maior ponto de convergência do contexto. Nenhum bug aberto neste contexto: o cluster mostra onde as correções se acumularam.

## Impact score

Heurística de triagem (não substitui priority/severity): causados ×3, bloqueados ×2, regressões ×4, relacionados ×1 (no máximo 3 no total), só arestas supported/confirmed.

| # | ID | score |
|---|---|---|
| — | BUG-20261011-ZKQ7 | 1 |
