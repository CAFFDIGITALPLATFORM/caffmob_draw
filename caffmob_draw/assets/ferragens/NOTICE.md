# Malhas de ferragens Hettich — atribuição

Os arquivos `.obj` e `.glb` desta pasta são modelos do fabricante **Hettich**,
baixados via 3Dfindit/CADENAS e convertidos para malha (cadquery-ocp + trimesh +
fast-simplification) em 2026-12-04. Licença: **CC BY-ND 4.0**
(Creative Commons Atribuição-SemDerivações 4.0 Internacional) — ver o texto
integral em `../LICENSES/CC-BY-ND-4.0.txt` e
https://creativecommons.org/licenses/by-nd/4.0/.

| Arquivo | Modelo | Artigo Hettich |
| --- | --- | --- |
| `sensys_8645i_reta_110.obj` / `.glb` | Sensys 8645i reta 110°, TH 52 | 9071205 |
| `sensys_8645i_curva_110.obj` / `.glb` | Sensys 8645i curva 110° (meia-cobertura), TH 52 | 9071206 |
| `sensys_8657i_165_abertura_zero.obj` / `.glb` | Sensys 8657i 165° (abertura zero; dobradiça + calço num único sólido) | 9099540 |
| `quadro_v6_oculta_450.obj` / `.glb` | Quadro V6 oculta 450 mm (par montado, 241 mm de largura) | 72175 |
| `quadro_v6_oculta_250.obj` / `.glb` | Quadro V6 oculta 250 mm (par montado, 241 mm de largura) | 9135981 |
| `quadro_v6_oculta_450_esquerda.obj` / `_direita.obj` | Quadro V6 450 mm, lado esquerdo / direito (par dividido) | 72175 |
| `quadro_v6_oculta_250_esquerda.obj` / `_direita.obj` | Quadro V6 250 mm, lado esquerdo / direito (par dividido) | 9135981 |

## Condições de uso

- **Atribuição obrigatória:** ao redistribuir estes arquivos, mantenha este
  aviso e o crédito à Hettich.
- **Sem derivações:** a licença BY-ND não permite compartilhar material
  adaptado. A conversão STEP → malha simplificada e a divisão do par da
  Quadro por lado são modificações técnicas feitas para o uso no addon;
  os arquivos aqui são a versão distribuída, não crie outra derivação
  a partir deles para redistribuir.
- **Entrada no repositório:** estes arquivos entraram neste repositório
  (GPL-3.0) por decisão expressa do titular do projeto em 2026-12-05.
  A licença CC BY-ND 4.0 deles não se confunde com a GPL do código: o
  código do addon continua GPL-3.0 e as malhas desta pasta continuam
  CC BY-ND 4.0.

## Limitações conhecidas

- As dobradiças têm 2900 triângulos (malha fechada, origem no centro da
  boca do caneco Ø35). A 9099540 (165°) veio como dobradiça + calço
  fundidos num único sólido.
- A Quadro V6 ficou **acima do teto de 3000 triângulos** (8318 no nominal
  450, 8372 no 250; ~4100–4200 por lado): a simplificação tem um piso
  topológico (furos de fixação dos trilhos) e descer dele abre a malha.
  Só há malha medida nos nominais 250 e 450 mm; os demais usam o
  fallback procedural. A malha de cada lado é um objeto só (trilho fixo +
  trilho da gaveta + gaiola fundidos): na animação, o conjunto inteiro
  fica parado.
- O `.glb` é a mesma malha em outro formato (o addon carrega o `.obj`);
  os eixos são os mesmos do OBJ.
- A dobradiça genérica Ø35 (`.skp`) e a telescópica genérica 18" (`.dae`)
  baixadas do 3D Warehouse **não** estão nesta pasta (a primeira não foi
  convertida aqui; a segunda o Blender importa direto).
