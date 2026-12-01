# Análise aprofundada — Construtor de Armários CAFF MOB

**Fontes analisadas**

- `mockup_construtor_armarios.html` — protótipo HTML5/SVG, 2.939 linhas.
- `caff_mob_elicitacao_requisitos_construtor_armarios.md` — elicitação v2.0, 122 linhas.
- `__init__.py` — addon Blender 5.2.0, 1.071 linhas.
- `blender_manifest.toml` — extensão Blender 5.2.0.

## 1. Conclusão executiva

O HTML não é somente um mockup visual. Ele implementa um editor paramétrico 2D com estado centralizado, cálculo dimensional, validação de chapas, edição inline, inserção de componentes, menu contextual, simulação de abertura e exportação de payload JSON. O documento de elicitação transforma esse protótipo em um contrato de produto e de integração com o addon Blender. O `__init__.py` implementa boa parte da geração geométrica e da animação no Blender, mas ainda não há paridade completa entre o estado rico do HTML e as propriedades do addon.

A versão Python criada anteriormente deve ser classificada como **protótipo visual/funcional parcial**, não como equivalente ao HTML. Ela reproduz o layout inicial, alguns toggles, montagem rápida e edição das cotas gerais, mas não possui o modelo de dados completo nem o comportamento de seleção, arraste, vãos, gavetas, portas e validação do HTML.

## 2. Modelo mental correto do sistema

O sistema possui quatro responsabilidades que precisam permanecer separadas:

1. **Contrato do Addon Host** — fornece limites de chapa, espessuras padrão, montagem padrão e orientações.
2. **Editor paramétrico** — mantém o estado do armário em milímetros e recalcula vãos, profundidades úteis, peças e conflitos.
3. **Preview/interação** — mostra elevação frontal e corte lateral, permitindo seleção, arraste, cotas e menus.
4. **Gerador Blender** — converte o estado para metros (`mm / 1000`), cria objetos, materiais, parentesco e animações.

O JSON `caff_mob_armario_v2` deve ser o contrato de intercâmbio entre as camadas. A implementação ideal não deve duplicar regras de geometria em vários lugares: o cálculo de limites internos, vãos, recuos e validação deve existir em um núcleo de domínio compartilhado ou ser reproduzido com testes de equivalência.

## 3. Elicitação de requisitos — leitura por prioridade

### 3.1 Contrato de integração — requisitos INT

**INT-01 — Espessuras.** O host fornece `6`, `15`, `18` e `25 mm` para laterais, bases, divisórias, prateleiras, fundo e gavetas. O HTML mantém esses defaults em `state.hostContract.defaultThickness`; o addon expõe os mesmos valores como `EnumProperty`.

**INT-02 — Chapa máxima.** O contrato fornece comprimento e largura máximos. O HTML usa `max(w,h) <= maxL` e `min(w,h) <= maxW`. O addon replica a mesma regra em `validate_part_against_sheet`.

**INT-03 — Bloqueio.** O documento exige alerta contínuo e `bloquear_extrapolacao`. O HTML atualmente alerta, mas não possui no `state.hostContract` uma flag equivalente ao bloqueio; ele apenas abre o plano de corte e mostra badge. O addon possui `bloquear_extrapolacao` e cancela a geração quando ativo. Essa é uma diferença real entre protótipo e contrato.

**INT-04/05 — Montagem e orientações.** O HTML implementa `LATERAL_PASSANTE`/`BASE_PASSANTE`, `EM_PE`/`DEITADA`; o addon recebe esses valores via `apply_host_contract` e os utiliza na geração.

**INT-06 — JSON.** O HTML gera `schema: caff_mob_armario_v2`, `blender_target: 5.2.0` e serializa contrato, dimensões, estrutura, espessuras, fundos, divisórias, prateleiras, gavetas, internos e portas. O addon atual não apresenta um importador bidirecional correspondente; o documento coloca isso como melhoria P0.

### 3.2 Regras geométricas essenciais

O núcleo geométrico do HTML está em `getInnerBounds`, `getBays` e `computeCutlist`.

- `left` desconta a espessura da lateral esquerda somente se ela estiver ativa.
- `right` desconta a lateral direita somente se ativa.
- `bottom` soma rodapé e base inferior ativa.
- `top` desconta base superior ativa.
- `backDepth` desconta espessura do fundo e, quando encaixado, o recuo traseiro.
- Quando porta deslizante está ativa com base `DENTRO`, `slidingRecede = trackDepth`; a profundidade útil interna passa a ser `depth - backDepth - slidingRecede`, com piso mínimo de 80 mm.
- As peças externas — laterais, base inferior e base superior — não recuam com a porta deslizante.

A montagem determina dimensões de corte:

- **Lateral passante:** bases entre laterais; `baseW = width - espessura_lateral_esq - espessura_lateral_dir`.
- **Base passante:** bases cobrem a largura total; laterais perdem altura equivalente às bases e ao rodapé.

O addon replica essas regras na geração, inclusive a exceção de recuo das peças externas e a conversão para metros.

### 3.3 Interação do HTML que deve ser preservada

O protótipo tem um fluxo de interação mais rico do que a aparência sugere:

- seleção de vão clicando no retângulo do vão;
- seleção de peças clicando em divisórias, prateleiras, gavetas e portas;
- arraste horizontal de divisórias e vertical de prateleiras;
- snap por `state.passo`, padrão 10 mm;
- edição de largura, altura e distâncias adjacentes clicando nas cotas;
- inspetor contextual inferior com `+passo`, `-passo`, espessura, duplicação e exclusão;
- botão direito e long-press de aproximadamente 520 ms;
- Delete/Backspace para apagar a seleção;
- duplicação somente quando existe folga mínima de 80 mm mais a espessura da peça;
- inserção automática de prateleira no maior espaço vertical livre;
- inserção múltipla por matriz 5×5;
- alternância de portas e gavetas abertas/fechadas.

A edição inline não se limita às cotas gerais. Para uma divisória, o HTML calcula distância esquerda/direita entre referências adjacentes. Para uma prateleira, calcula distância inferior/superior. Ao confirmar o valor, reposiciona a peça dentro dos limites, preservando no mínimo 40 mm de margem no algoritmo de commit.

### 3.4 Gavetas e ferragem

O catálogo possui 10 modelos de frente, com combinação de `s/ CF` e `c/ CF` e estilos `reta`, `normal`, `vidro`, `gola` e `cava`.

O addon Blender implementa a estrutura da gaveta em objetos separados: frente, laterais, traseira, fundo e contra-frente opcional. O HTML mostra uma representação 2D e calcula lista de corte, mas não importa o OBJ no navegador.

No Blender, `attach_drawer_slide_3d` tenta importar `assets/slide-st48-0200-0.obj`. Se não encontrar ou falhar, cria fallback geométrico. O parentesco está modelado corretamente:

- `_1`: trilho externo, curso 0%, parente da estrutura;
- `_2`: trilho interno, curso 100%, parente da gaveta;
- `_3` e `_4`: gaiolas de esferas, curso 50%, parente da estrutura.

A animação usa interpolação cúbica ease-in-out e 18 passos temporizados. Isso é uma regra de domínio, não apenas um efeito visual.

### 3.5 Portas

Portas de abrir e portas deslizantes são mutuamente exclusivas tanto no HTML quanto no addon. A porta de abrir alterna pivôs esquerdo/direito e gira 95 graus. A porta deslizante suporta MDF amadeirado, vidro e alumínio; usa 2–4 folhas, sobreposição e trilhos dentro ou na frente.

A regra crítica é:

- `DENTRO`: trilhos ocupam profundidade interna e recuam divisórias, prateleiras, gavetas e contra-frente.
- `FRENTE`: trilhos ficam fora da caixa e não alteram componentes internos.

## 4. Rastreabilidade HTML → Requisito → Addon

| Área | HTML | Requisito | Addon Blender | Situação |
|---|---|---|---|---|
| Estado inicial vazio | `state.structure` todo falso | RF-01 | Propriedades todo falso | Implementado nos três |
| Dimensões | `width/height/depth` | RF-02 | `FloatProperty` com limites | Implementado |
| Montagem | `getInnerBounds`, `computeCutlist` | RF-05 | `CAFF_OT_gerar` | Implementado |
| Fundo | `backConfig` e recuo | RF-07 | `fundo_fixacao`, `fundo_recuo` | Implementado |
| Acabamentos PBR | tokens visuais no HTML | RF-08 | `make_pbr_material`, bevel 0,8 mm | Addon implementa; HTML não edita acabamento |
| Preview frontal/lateral | `renderFrontSVG`, `renderSideSVG` | RF-10 | Não há viewport 2D equivalente | Parcial |
| HUD | `renderInlineHud` | RF-11 | Painel Blender tradicional | Parcial |
| Hotspots | `edge-toggle` | RF-12 | Não há hotspot nativo | HTML implementado |
| Inspetor inline | `renderInlineInspector` | RF-13 | Menu/painel parcial | Parcial |
| Arraste/snap | Pointer Events + `snapMm` | RF-14 | Propriedades e duplicação, sem gizmos | Lacuna P0 |
| Cotas adjacentes | `drawClickableCota` | RF-15 | Sem gizmos/cotas nativas | Lacuna P0 |
| Contexto | menu HTML + menu Blender | RF-17/RF-32 | `VIEW3D_MT_object_context_menu` | Implementado em parte |
| Gavetas 10 modelos | `DRAWER_MODELS` | RF-24 | `DRAWER_MODEL_ITEMS` | Implementado |
| OBJ ST48 | preview abstrato | RF-27 | importação + fallback | Implementado |
| JSON | `buildBlenderPayload` | INT-06 | sem importador | Exportação parcial / importação ausente |
| Plano de corte | `computeCutlist` | RF-35 | validação no operador | HTML implementado; Blender sem modal equivalente |

## 5. Lacunas críticas encontradas

### P0 — Paridade de estado

O HTML trabalha com arrays ricos de objetos: cada divisória tem `id`, posição, espessura, recuos e tipo; cada prateleira tem vão, posição, espessura e recuos; gavetas têm modelo e estado individual. O addon atual usa contagens simples (`div_verticais`, `prateleiras`) e gera divisórias/prateleiras uniformemente distribuídas. Portanto, ele não consegue reconstruir uma configuração HTML com posições arbitrárias, tipos diferentes ou modelos individuais sem ampliar o modelo de propriedades.

### P0 — Árvore de vãos

O modelo atual é plano: divisórias formam vãos, prateleiras são distribuídas por todos os vãos. O próprio documento identifica que o próximo passo é uma árvore BSP/split-tree. Sem essa estrutura, não é possível representar corretamente uma divisão somente acima ou abaixo de uma prateleira.

### P0 — Importação JSON

Há exportação no HTML, mas não há no addon uma operação equivalente a `caff.importar_json_armario`. O caminho correto é validar schema, normalizar defaults do host, recriar ids/ordem, verificar limites e então gerar a cena.

### P1 — Validação de chapas

O HTML mostra badge e lista de violações. O addon cancela somente se `bloquear_extrapolacao` estiver ativo. Para paridade, o contrato deve expor essa flag também no HTML e o botão `OK (Gerar Blender)` deve impedir geração quando necessário.

### P1 — Acabamento

O addon possui quatro paletas e micro-bisel de 0,8 mm; o HTML não expõe a seleção de acabamento na aba Estrutura. Isso significa que o mockup visual não cobre uma propriedade necessária ao resultado 3D.

### P1 — Internos

O documento exige Cabideiro, Calceiro, Sapateira e Maleiro. O HTML cadastra todos os quatro, mas o addon atual declara e desenha somente `cabideiro`. Há lacuna clara entre elicitação e implementação Blender.

### P1 — Gavetas

O HTML possui subcategorias, afastadores, separador e configuração individual; o addon possui a maior parte das propriedades, mas a geração ainda não mostra uma lógica de colisão automática com portas de abrir. O documento coloca essa detecção no roadmap.

### P2 — Histórico e produtividade

Undo/redo sem depender apenas do histórico do navegador, seleção múltipla, presets e templates ainda não existem no HTML nem no addon. São melhorias de produtividade, não pré-requisitos para a primeira paridade.

## 6. Inconsistências e decisões que precisam ser fechadas

1. O documento diz profundidade máxima de `1500 mm`, enquanto o HTML aceita `1200 mm` em `inD` e o addon aceita `1500 mm`. Deve prevalecer o contrato do documento: 1500 mm.
2. O HTML calcula o plano de corte para internos e portas, mas a flag de bloqueio de extrapolação está somente no addon. Deve ser adicionada ao contrato do mockup.
3. A descrição diz “acabamentos” como requisito funcional, mas o HTML não tem controle de acabamento. Inserir na aba Estrutura ou declarar explicitamente que acabamento pertence apenas ao Blender.
4. O requisito de contra-frente da gaveta depende do modelo `c/ CF`; o HTML simula a frente, mas o payload deve transportar o modelo individual sem perda.
5. A sobreposição da porta deslizante existe no estado e no addon, mas não aparece como campo no painel HTML de deslizantes. Deve ser exposta.
6. O addon tem `div_verticais` e `prateleiras` como contagens, enquanto o HTML tem posições livres. O payload precisa ser a fonte de verdade ou o addon deve ganhar coleções de peças.

## 7. Modelo de domínio recomendado para a próxima versão Python

A implementação Python não deve continuar usando apenas listas de números (`self.dividers`, `self.shelves`). O mínimo recomendado é:

```python
state = {
    "host_contract": {...},
    "dimensions_mm": {"width": 1000, "height": 2400, "depth": 510},
    "assembly": "LATERAL_PASSANTE",
    "structure": {...},
    "thickness": {...},
    "back_config": {...},
    "vertical_dividers": [
        {"id": "vdiv_1", "x": 500, "thickness": 15,
         "recuo_frontal": 0, "recuo_traseiro": 0, "tipo": "movel_s_recuo"}
    ],
    "shelves": [...],
    "drawer_banks": [...],
    "internos": [...],
    "hinged_doors": {...},
    "sliding_doors": {...},
}
```

Sobre esse estado devem existir funções puras testáveis:

- `get_inner_bounds(state)`;
- `get_bays(state)`;
- `compute_cutlist(state)`;
- `validate_against_sheet(state)`;
- `duplicate_in_free_span(state, selected)`;
- `build_blender_payload(state)`;
- `apply_blender_payload(state, payload)`.

A UI Python deve apenas editar o estado e chamar renderização; não deve possuir fórmulas diferentes das usadas no exportador.

## 8. Plano recomendado de implementação

### Fase 1 — núcleo e paridade de dados

1. Portar o `state` completo do HTML para Python.
2. Portar `getInnerBounds`, `getBays` e `computeCutlist` como funções puras.
3. Implementar host contract com limites e `bloquear_extrapolacao`.
4. Implementar exportação e importação do schema `caff_mob_armario_v2`.
5. Criar testes de montagem lateral/base passante e recuo DENTRO/FRENTE.

### Fase 2 — interação 2D

1. Seleção de vãos e peças.
2. Drag/snap de divisórias e prateleiras.
3. Inspetor contextual.
4. Cotas adjacentes clicáveis.
5. Menu de contexto, Delete e duplicação.
6. Matriz 5×5 e modelos individuais de gavetas.

### Fase 3 — paridade de produto

1. Portas de abrir com exclusividade mútua.
2. Porta deslizante completa, incluindo sobreposição.
3. Internos completos.
4. Plano de corte tabular com destaque de violações.
5. Acabamentos e opções de material.
6. Histórico undo/redo.

### Fase 4 — integração Blender

1. Importador JSON.
2. Coleções de peças com ids estáveis.
3. Gizmos 3D e cotas nativas.
4. Context menu dinâmico e animação.
5. Testes headless via `blender --background --python`.

## 9. Critérios de aceite para declarar paridade

A implementação só deve ser chamada de equivalente ao HTML quando conseguir:

- iniciar vazio;
- editar largura, altura e profundidade dentro dos limites;
- alternar peças pelas abas, HUD e hotspots;
- criar e selecionar vãos;
- arrastar divisórias/prateleiras com snap;
- editar cotas gerais e cotas adjacentes;
- duplicar ou impedir duplicação conforme folga;
- criar gavetas com 10 modelos e personalização individual;
- configurar separador e corrediça;
- alternar porta de abrir/deslizante sem coexistência;
- refletir DENTRO/FRENTE no corte lateral e no cálculo de profundidade;
- validar todas as peças contra a chapa máxima;
- gerar JSON completo e reimportá-lo sem perda;
- gerar no Blender dimensões em metros, escala aplicada, micro-bisel e parentesco de animação;
- exibir o menu contextual Abrir/Fechar com o rótulo oposto ao estado atual.

## 10. Classificação de confiança

- **CONFIRMADO:** regras e comportamentos diretamente observados no HTML, no documento e no `__init__.py`.
- **INFERIDO:** necessidade de núcleo de domínio compartilhado e modelo de estado hierárquico para atingir paridade sustentável.
- **LACUNA:** acabamento no mockup, importação JSON no addon, quatro tipos de internos no Blender, bloqueio de extrapolação exposto no HTML, sobreposição exposta no painel e paridade de posições arbitrárias.

## 11. Atualização da implementação Python — PySide6

Em 1º de dezembro de 2026, o mockup Python foi migrado da interface Tkinter para PySide6/Qt Widgets. A mudança foi feita para atender ao requisito de edição de medidas diretamente sobre a própria cota. O desenho utiliza `QGraphicsScene` e `QGraphicsView`; os campos de edição usam `QGraphicsProxyWidget` com `QLineEdit`, sem abrir uma janela separada.

As correções de interação solicitadas foram incorporadas ao editor:

- zoom independente na vista frontal e no corte lateral pela roda do mouse;
- pan pelo botão central do mouse;
- composição das vistas em `QSplitter`, eliminando o layout com grandes áreas vazias;
- seleção de divisórias, prateleiras e gaveteiros por ID, com realce, status e mudança para a aba correspondente;
- exclusão por botão, Delete e Backspace, com mensagem explícita quando não há seleção;
- régua vertical editável da altura e cota horizontal editável da largura;
- edição inline das cotas adjacentes de divisórias e prateleiras;
- inserção de prateleira no maior espaço vertical livre do vão ativo;
- abas funcionais para Estrutura, Divisões, Gavetas, Internos, Portas, Deslizantes e Fundos;
- preservação do payload `caff_mob_armario_v2` e das dimensões em milímetros.

O arquivo `elicitacao_requisitos_caff_mob_pyside6_adendo.md` registra esses requisitos como RF-PY-01 a RF-PY-12 e os requisitos não funcionais RNF-PY-01 a RNF-PY-04. O adendo também diferencia o que está implementado do que continua parcial, principalmente o inspetor ancorado exatamente no ponto de toque, catálogos completos, undo/redo, importação JSON no Blender e paridade integral com todos os recursos do HTML.

### 11.1 Estado real de aceite

A versão atual deve ser classificada como **editor PySide6 funcional com núcleo paramétrico e correções de interação**, e não como paridade total do HTML. Zoom, pan, seleção, exclusão, cotas inline, régua vertical, adição de prateleira e abas foram validados por compilação e teste headless. A classificação de paridade total continua condicionada aos critérios da seção 9 e às pendências listadas no adendo.
