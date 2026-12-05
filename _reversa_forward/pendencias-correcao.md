# Pendências de correção — CAFFMob Draw (integracao/031-032-correcoes)

Nota deixada por Leonardo em 2026-12-04 ~21:25 -03: esta lista fica como
**pendência de correção** até que tudo aqui — o que foi citado na conversa
e o que já estava anotado — esteja corrigido. Não dar como resolvido
nenhum item sem prova (teste ou verificação no Blender).

Fonte das listas: auditoria da galeria, relatório do coordenador (9 pacotes),
respostas do Leonardo, e a conversa de 2026-12-04.

## Em andamento (agente em execução, 2026-12-04 ~21:25)

- [ ] Harness de teste simulando uma pessoa no editor de armário
  (eventos sintéticos no modal, cenários ponta a ponta) — relatório deve
  dizer o que passou e o que falhou, sem inventar.
- [ ] Compatibilidade com o Blender 5.3.0 (lançado 2026-11-10; addon declara
  mínimo 5.2.0, tudo testado só no 5.2.0) — rodar as suítes no 5.3,
  corrigir o que quebrar, manter compatibilidade com o 5.2.

## Editor de armário — inconsistências conhecidas (não provadas na UI real)

- [ ] Editor nunca foi testado simulando uma pessoa de verdade: sem clique
  real, sem loop modal vivo, sem timer disparando de verdade, sem long-press.
- [ ] Cancelar reverte edições feitas fora do editor ao estado de abertura.
- [ ] Peça apagada fora do editor é recriada pelo Gerar (não adotada como remoção).
- [ ] Movimento que não cabe no vão é devolvido para dentro pelo Gerar.
- [ ] Duplicata de divisão sem espaço não é adotada (some no próximo Gerar).
- [ ] Preview ignora ajustes `removida`.
- [ ] "Adicionar gaveta" usa o operador de bloco de gavetas, não uma gaveta avulsa.
- [ ] Menu preto às vezes sem Girar (uid vazio — causa não explicada).
- [ ] Edição de propriedade sem callback só é pega pelo check periódico (~1s).

## Bugs pré-existentes (fora do escopo até aqui, 3× reportados)

- [ ] `NameError: VERSAO_ATUAL` em `armario_v2/exibicao.py:96` no `load_post`
  ao abrir qualquer .blend.
- [ ] Janela da biblioteca resolve `detail='DOOR'` enquanto `kind='WINDOW'`.

## Decisões pendentes com o Leonardo

- [ ] Espessura como `FloatProperty` (libera Fixar largura/Redimensionar
  para chapas fora do padrão) — decisão de compatibilidade de .blend.
- [ ] Girar/Rotacionar: move a peça e zera a espessura — é por desenho ou
  deve preservar posição/espessura?
- [ ] LED: manter `hide_viewport=True` (só aparece no render) ou só
  `hide_select=True` (ver a fita acesa modelando)? LED de topo/base a 30mm
  da frente — confirmar 30mm?
- [ ] Portas traseiras da ilha dupla-face: recebem/espelham o
  `porta_sentido` da frente?
- [ ] Com `misto_dobradica` em Borda externa/Junto à divisória, o
  CTRL+SHIFT+I não move mais a porta do misto (a escolha relativa vence
  a global) — comportamento aceito ou deve inverter junto?
- [ ] Push/PR das branches `integracao/031-032-correcoes` e
  `feat/031-catalogo-ferragens` — nada enviado até agora.

## Ferragens (031)

- [ ] RN01: limite de contagem de dobradiças — repo usa 2000mm, elicitação
  dizia 2100mm.
- [ ] RN02: regra −15mm pode encurtar gavetas existentes em um passo nominal
  (ex.: 510mm úteis → 500→450mm).
- [ ] Blum bloqueado (3 modelos: CLIP top BLUMOTION 110°, TANDEM/MOVENTO 450,
  LEGRABOX pure 450) — precisa do login do Leonardo em e-services.blum.com.
- [ ] Dobradiça genérica .skp: conversão precisa de exportação no SketchUp
  ou importador na máquina dele.
- [ ] Copiar as malhas convertidas para `caffmob_draw/assets/` e apontar o
  `ferragens.json` — decisão dele (licença CC BY-ND, uso local).
- [ ] Dobradiça 110°/165° do catálogo não alimenta o `curso_mm` da abertura
  (sempre 95°) — fora do escopo até aqui.

## Galeria — 21 itens P3 pendentes

- [ ] Tampos Côncavo e Côncavo Rec (2) — arco côncavo, geometria nova.
- [ ] Componentes pedra/metal (2), Curvo, Côncavo, Gav Curvo, Gav Côncavo (6).
- [ ] Frentes perfiladas (9): Almofada, Fresada, Fresada 02, Colonial,
  Colonial 02, Colonial 03, Bicolor, Chanfrada, Country — estilos
  registrados, relevo geométrico pendente (decisão aberta: fresa como
  usinagem CNC ou como geometria).
- [ ] Inferiores côncavo (1) + Superiores côncavos (3) — frentes em arco.

## Testes manuais — só o Leonardo pode fazer (headless não cobre)

- [ ] Ctrl+Shift+I real (aberturas + armário).
- [ ] Mouse real: hover/clique no overlay.
- [ ] Diálogo "Escolher direção…" na UI.
- [ ] LED no Eevee Next/Cycles.
- [ ] Sincronização do editor via timer modal na UI real (~1s).
- [ ] Comportamento real de tocar a porta.
