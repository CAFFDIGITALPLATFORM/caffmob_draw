# Elicitação de Requisitos v2 — Catálogo de Ferragens (Corrediças e Dobradiças)

> Feature `_reversa_forward/031-catalogo-ferragens`, branch `feat/031-catalogo-ferragens`.
> Revisão da elicitação v1 enviada pelo usuário. Corrige os erros da v1, registra as
> divergências contra o código existente e documenta a regra de licenciamento dos
> modelos 3D dos fabricantes. Textos de UI e comentários novos em português.

## 1. Visão geral

O Painel de Propriedades da Caixa (armário v2) passa a oferecer ferragens reais de
mercado. A troca de uma ferragem recalcula o plano de corte (RF02), reposiciona as
instâncias 3D e atualiza o mapa de furação; combinações impossíveis são bloqueadas
com mensagem (RF03). Nada nesta feature depende de arquivos baixados de fabricantes:
os modelos STEP/DWG de Blum/Hettich **não estão no repositório** e a implementação
usa malhas próprias simplificadas ou o conjunto de reserva procedural quando o
arquivo do asset não existe (§7).

## 2. Correções à v1 (com fontes)

| Afirmação da v1 | Correção v2 | Fonte |
| --- | --- | --- |
| Telescópica H45 genérica, sem carga | **FGVTN H45: 40 kg/par, comprimentos 250–550 mm** (passo 50 mm) | PDF técnico FGVTN (fgvtn.com.br) |
| Telescópica pesada "26 a 38 mm" como regra | 26 mm é a folga do modelo base; **38 mm é o máximo de um fabricante** (ex.: FGVTN TT90). O catálogo guarda `folga` e `folga_max`, não um intervalo como regra | Catálogo do fabricante de cada modelo |
| Oculta genérica "10 a 12 mm" | **10 mm** (Hettich Quadro, lateral 15/16 mm) e **12 mm** (Blum TANDEM/MOVENTO) — o valor depende do sistema, não de uma faixa livre | Blum TANDEM/MOVENTO; Hettich Quadro V6 |
| Legrabox: "vão − 42 mm" como regra | **Exemplo de um perfil.** O desconto do fundo/contra-frente é a espessura exata do perfil metálico de cada fabricante/modelo; a v2 guarda o valor **por perfil** (`folga` do modelo LEGRABOX/MERIVOBOX) e a elicitação não generaliza o 42 mm | Documentação Blum Legrabox/Merivobox (tabela por perfil) |
| Dobradiça 155° como única "abertura zero" | **155° (Blum CLIP top) e 165° (Hettich Sensys 8657i, abertura zero)** são as duas referências de mercado | Blum CLIP top 155°; Hettich Sensys 8657i |
| Sensys sem referência de artigo | **Sensys 8645i art. 9071205 (reta, caneco Ø35, profundidade do caneco 12,8 mm, TH 52)** e **9071206 (curva)** | Catálogo Hettich Sensys |
| Blum MOVENTO sem carga | **MOVENTO 40 kg e 60 kg** (duas classes de carga); TANDEM é a linha anterior, mantida no catálogo | Catálogo Blum MOVENTO/TANDEM |

## 3. Requisitos funcionais

- **RF01 — Seleção contextual por componente.** Se há gavetas, o painel mostra
  sistema de corrediça, comprimento nominal e carga; se há portas de giro, mostra
  tipo de dobradiça, ângulo, tecnologia e caneco. Sem gavetas, o seletor de
  corrediça não aparece; sem porta de giro, o de dobradiça não aparece.
- **RF02 — Atualização paramétrica em tempo real.** A troca recalcula a largura da
  caixa da gaveta (`L_vão − folga`), o comprimento nominal, a quantidade de
  dobradiças e o mapa de furação.
- **RF03 — Validação ativa.**
  - Corrediça com comprimento maior que `P_interna − 15 mm` é bloqueada com
    mensagem (RN02).
  - Gaveta interna atrás de porta de giro exige dobradiça de **155°/165°**
    (abertura zero); outro ângulo gera aviso/exigência no painel.
  - Dobradiça supercurva (embutida) exige folga perimetral de **2–3 mm**.
  - Abertura por toque (push-to-open) em gaveta com largura **> 600 mm** exige
    barra de sincronização.

## 4. Catálogo de corrediças (implementado em `corredica.MODELOS`)

Códigos legados `TELESCOPICA`, `OCULTA` e `SLIM` são mantidos como aliases
retrocompatíveis — arquivos existentes usam esses códigos.

| Código | Modelo | Folga total | Comprimentos (mm) | Carga | Laterais MDF |
| --- | --- | --- | --- | --- | --- |
| `TELESCOPICA` | Telescópica 45 mm (legado) | 25,4 mm | 300–550 | 45 kg | sim |
| `TELESCOPICA_H45` | FGVTN H45 | 25,4 mm | 250–550 | 40 kg/par | sim |
| `TELESCOPICA_PESADA` | H50–H53 / FGVTN TT90 | 26 mm (máx. 38) | 300–600 | 90 kg | sim |
| `OCULTA` | Oculta (legado) | 12,0 mm | 270–550 | 50 kg | sim |
| `OCULTA_TANDEM` | Blum TANDEM / MOVENTO | 12,0 mm | 270–550 | 60 kg | sim |
| `OCULTA_QUADRO` | Hettich Quadro V6 | 10,0 mm | 300–550 | 30 kg | sim |
| `OCULTA_TOQUE` | Oculta push-to-open | 12,0 mm | 300–550 | 50 kg | sim |
| `SLIM` | Lateral metálica slim (legado) | 2,0 mm | 270–500 | 70 kg | não |
| `LEGRABOX` | Blum Legrabox | 42 mm (por perfil) | 270–550 | 40 kg | não |
| `MERIVOBOX` | Blum Merivobox | 42 mm (por perfil) | 270–550 | 40 kg | não |
| `ROLDANA` | Roldana epóxi (econômica) | 25,0 mm | 250–550 | 25 kg | sim |

Cargas e comprimentos dos modelos novos seguem os catálogos citados no §2; onde o
catálogo do fabricante não foi verificado nesta conversa, o valor está marcado
como "a confirmar" no código-fonte do modelo (`referencia`).

## 5. Catálogo de dobradiças (implementado em `dobradica.py`)

- **Tipo (recobrimento):** reta (total, ~14–18 mm), curva (parcial, ~7–9 mm),
  supercurva (embutida, folga perimetral 2–3 mm).
- **Ângulo:** 105°/110° (padrão), **155°/165°** (abertura zero, obrigatória com
  gaveta interna atrás de porta), 95° (canto falso), 135°/165° (canto em L,
  bi-fold), 30°/45°/−30°/−45° (chanfrados).
- **Tecnologia:** soft-close (amortecimento integrado) ou tip-on (sem mola, com
  pulsador).
- **Caneco:** Ø35 mm (profundidade **12,8 mm**, Sensys 8645i) ou Ø26 mm
  (perfil de alumínio; profundidade não verificada — não inventada, ver §6).
- **Fixação:** click (engate rápido) ou slide-on.

## 6. Regras de negócio

- **RN01 — Quantidade de dobradiças por altura da porta.** Elicitação v1:
  2 até 900 mm, 3 até 1600 mm, **4 até 2100 mm**, 5 acima de 2100 mm.
  **DIVERGÊNCIA:** o repositório usa **4 até 2000 mm e 5 acima de 2000 mm**
  (`dobradica.quantidade`, testado pela paridade 026). A v2 **mantém o limiar do
  repo (2000 mm)**; nenhum teste existente prova o 2100 mm. Leonardo decide se
  muda a regra — a divergência fica registrada aqui e no docstring.
- **RN02 — Comprimento da corrediça.** O addon escolhe a maior corrediça padrão
  com `C ≤ P_interna − 15 mm` (folga traseira de segurança).
  **DIVERGÊNCIA:** o `comprimento_nominal()` anterior não aplicava os 15 mm
  (`C ≤ P_interna`). A v2 corrige: `comprimento_nominal()` passa a aplicar a
  folga e `validar_corredica()` bloqueia o comprimento manual que a viole.
- **RN03 — Furação.** Caneco Ø35 mm com profundidade 12,8 mm; caneco Ø26 mm
  sem profundidade verificada (o mapa grava só o diâmetro). Corrediças usam a
  linha 32 mm (primeiro furo a 37 mm da frente, passo 32 mm).

## 7. Licença e pipeline de assets 3D — IMPORTANTE

- Modelos STEP/DWG/OBJ baixados dos portais de Blum, Hettich e FGVTN são
  **proprietários**: não podem ser commitados neste repositório (GPL) nem
  redistribuídos no `.zip` do addon.
- O addon aceita assets baixados **localmente pelo usuário** (pasta do usuário
  da extensão) ou usa **malhas simplificadas próprias** / o conjunto de reserva
  procedural. O registro `caffmob_draw/assets/ferragens.json` mapeia código do
  modelo → arquivo em `assets/hinges/` ou `assets/slides/`; arquivo ausente
  (`null` no registro) significa fallback procedural e **nunca falha** a geração.
- Pipeline recomendado para quem baixa o STEP do fabricante:
  1. STEP → FreeCAD / CAD Assistant → OBJ ou GLB.
  2. Importar no Blender, Decimate / Limited Dissolve até **< 3.000 triângulos**
     por ferragem, mantendo furos de referência e proporções exatas.
  3. Origem no ponto de contato com a madeira: **centro do caneco Ø35** para
     dobradiças; **face de encosto frontal** para corrediças.
  4. Salvar como asset local do usuário (não versionar) e apontar no registro.
- **Pendente:** malhas reais dos fabricantes — download via navegador do usuário
  em curso em paralelo, não aguardado por esta feature; nenhum modelo foi
  baixado nem commitado aqui.

## 8. Arquivos desta feature

- `caffmob_draw/armario_v2/corredica.py` — modelos expandidos, RN02 (−15 mm),
  `validar_corredica()`, `codigo_bom()`.
- `caffmob_draw/armario_v2/dobradica.py` — tipo/ângulo/tecnologia/caneco/fixação,
  `codigo_bom()`, `validar_dobradica()`; `quantidade()` mantém o limiar 2000 mm.
- `caffmob_draw/armario_v2/spec.py` + `props.py` — campos novos da dobradiça.
- `caffmob_draw/armario_v2/panel.py` + `panel_window.py` — seletores contextuais.
- `caffmob_draw/cutting/drilling.py` — caneco Ø35/Ø26 e linha 32 mm.
- `caffmob_draw/cutting/hardware.py` — BOM por modelo, genérico como fallback.
- `caffmob_draw/assets/ferragens.json` + `caffmob_draw/armario_v2/assets_ferragens.py`
  — registro de assets com fallback.
- `tests/test_031_catalogo_ferragens.py` — testes puros do catálogo.
