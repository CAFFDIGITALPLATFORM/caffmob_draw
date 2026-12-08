# Pendências de correção — CAFFMob Draw (integracao/031-032-correcoes)

Nota deixada por Leonardo em 2026-12-04 ~21:25 -03: esta lista fica como
**pendência de correção** até que tudo aqui — o que foi citado na conversa
e o que já estava anotado — esteja corrigido. Não dar como resolvido
nenhum item sem prova (teste ou verificação no Blender).

Fonte das listas: auditoria da galeria, relatório do coordenador (9 pacotes),
respostas do Leonardo, e a conversa de 2026-12-04.

## Concluído (2026-12-04 ~21:48)

- [x] Harness de teste simulando uma pessoa no editor de armário —
  `tests/blender_047_editor_usuario_simulado.py`, 77 checagens PASS
  (commit `1df9bc5`): modal real alimentado com eventos sintéticos,
  fluxo ponta a ponta (clicar só a prateleira, arrastar, duplicar,
  apagar, Portas off/on, Gerar, Cancelar). Vídeo da simulação em
  `_reversa_forward/simulação-editor/simulacao-editor.mp4` (não versionado).
  3 correções encontradas e aplicadas: ESC não regenerava; preview listava
  peça apagada em lote; uid obsoleto resolvia para outra prateleira
  (causa do menu preto sem Girar).
- [x] Compatibilidade com o Blender 5.3.0 — auditado, nenhuma quebra só do
  5.3 (commit `9d9ed9c`, teste `tests/blender_053_compat.py` verde no 5.3
  e no 5.2; `blender_version_min` continua 5.2.0). Suíte Blender no 5.3:
  205 PASS, 46 FAIL — os mesmos 46 falham no 5.2 com erro idêntico.

## Ainda pendente (do que o harness/5.3 revelou)

- [x] 46 falhas da suíte Blender (pré-existentes, iguais no 5.2 e no 5.3):
  subgrupo Geometry Nodes `Left`/`Right` RESOLVIDO (commit `54d884b`,
  2026-12-04 ~23:36): `_update_chain_miters` passava `'Left'`/`'Right'`
  como nome de input, mas o grupo tem `'Left Angle'`/`'Right Angle'` —
  9/13 arquivos passam agora nas duas versões (002, 7DHT, 7SNG, MMVI,
  NQ2L, TLPN, YAVM, YIMY, identity). Restam 4 do mesmo grupo, por outro
  motivo (ver próximo item). 3 aborts por falta de EGL headless;
  `blender_024_migracao` (`VERSAO_ATUAL`); demais falhas funcionais
  variadas.
- [ ] Suíte Blender — lista atual (rodada completa 2026-12-05 ~02:36 -03,
  Blender 5.2.0 headless, 255 arquivos): **238 PASS / 17 FAIL** (era
  205/46 em 251 arquivos na auditoria 5.3). Logs em
  `~/workspace/suite-run-52/logs-52/` (runner em
  `~/workspace/suite-run-52/run_suite.sh`). **Ambiente, não corrigíveis
  em código aqui (7):** EGL sem `libEGL.so.1` (3: `009_library_smoke`,
  `012_groups_smoke`, `024_visual`); PIL ausente no Python do Blender
  (`047_montar_video`); MOBI de ensaio em 127.0.0.1 ausente (2:
  `065_ida_e_volta`, `ensaio_mobi`); timer (`065_enviar_v2`, "Timer não
  terminou" — a premissa da triagem estava errada: não era timer que não
  dispara headless, e sim o `drain()` mockado do teste girando em laço
  fechado sem deixar o tempo passar; RESOLVIDO 2026-12-05 ~09:20 -03, ver
  o fim da seção). **Funcionais (10):** `007_window_smoke` (vão
  cortado e janela centrada na espessura) — RESOLVIDO 2026-12-05 ~06:22 -03 (commit neste
  item): só o teste, desatualizado desde o `3211df7` (BUG-20261204-CORTE) — o teste, nunca tocado
  desde a base `2e435c1` (onde passava, provado em arquivo extraído), esperava o boolean com
  `m.object == cage`, mas o desenho mudou de propósito: a malha da `GeoNodeCage` não corta e o
  boolean passou a apontar para a caixa de malha `Corte_<uid8>` (docstring de
  `boolean_da_abertura`). A sonda provou que o resto conferia (centro Y 0,0750000048, z 1,0) e
  só o `cut` vinha vazio. Correção: a checagem usa a busca canônica `boolean_da_abertura` +
  2 travas novas do desenho atual (o corte é a caixa `Corte_*` com `IS_WALL_CUTTER`,
  `DIFFERENCE`/`EXACT`, e atravessa a espessura: Y −0,160..0,160 na parede de 0..0,150).
  Verde em 5.2 e 5.3 (27 checagens); vizinhos 010/011/066 OK nos dois; `check_api` OK; ruff
  limpo; puros `test_aggregate_limits` + `test_window_core` 11/11; `012` segue com as 2
  falhas dele, sem regressão; `012_cabinet_standard_smoke`
  — RESOLVIDO 2026-12-05 ~06:30 -03 (commit neste item): duas causas
  diferentes. (1) "categoria repetida recusada": bug do teste desde a criação — pedia para recusar criar
  "cozinha", mas "Cozinha" nunca foi categoria (as fixas são Armários/Portas/Janelas/Armários autorais;
  provado na base `2e435c1`, onde a mesma falha já existia). A checagem agora recusa a repetição real
  ("lavanderia" depois de criar "Lavanderia", case-insensível) e a recriação de fixa ("Armários"); a
  docstring de `categories_core.py` dizia que as fixas eram Cozinha/Banheiro/Sala/Home office — corrigida.
  (2) "modelo balcão 2 portas em Banheiro": regressão de produção da 032 — na base passava (o caminho antigo
  gravava os props legados); o caminho v2 (`galeria_v2.inserir`) só escrevia `btm_armario` e deixava
  `btm_cabinet` no padrão (LEFT/COZ/18 mm) — a sonda mediu door_swing=LEFT, thickness=0,018, line=COZ
  quando o preset dizia 2 folhas/800 mm. Correção: `_sincronizar_legado` em `galeria_v2.py` espelha
  medidas, linha e frente nos props legados + `btm_line` (como o `build_module` antigo; SLIDE/BIFOLD vão
  para 'NONE' no legado, sem equivalente no enum). Verde em 5.2 e 5.3; vizinhos 017/042/043 OK nos dois;
  `check_api` OK; ruff limpo; suíte pura 1942 testes, 8 falhas + 3 erros — idênticos ao HEAD limpo via
  `git stash` (i18n, EI4W, library_categories ×3, door_core, smoke_021, packaging, 017_build,
  017_corredica, 029_vaos_edicao);
  `017_reabrir_smoke` — RESOLVIDO 2026-12-05 ~02:42 -03 (commit
  neste item): a causa era de produção, não do teste — o `839eb27`
  adicionou a folga mínima de 20 mm (BUG-20261204-CHOC, correta) mas
  manteve o padrão "meio do vão inteiro" em `vaos.inserir_*`; a 2ª
  prateleira sem posição caía exatamente sobre a 1ª (1185 mm no vão
  interno de 2370 mm) e era recusada com folga −15 mm — na UI real, o
  2º clique em "Inserir prateleira" no mesmo vão era CANCELLED. O
  padrão agora é o meio do maior vão livre (mesma regra do
  `duplicar`, RN-11): 1ª em 1185, 2ª em 592,5, 3ª em 1785, folgas
  577,5/585 mm; sem espaço, continua recusando. Teste puro novo com
  as duas travas (distribuição + recusa em vão de 60 mm).
  `024_exibicao` — RESOLVIDO 2026-12-05 ~06:35 -03 (commit neste
  item): só o teste, desatualizado desde a criação (`2e435c1`, nunca
  tocado desde então) — executava o diálogo com `EXEC_DEFAULT` e
  esperava o cursor 3D desligado, mas o `turn_off_3d_cursor` tem
  `default=False` de propósito: a descrição diz "Keep it OFF so the
  3D Cursor stays visible" porque o addon insere os módulos na posição
  do cursor (`placement.py:58`, `galeria_v2.py:418/466/555`,
  `popover.py:120`, `object_library/ops.py:72`,
  `cabinet_builder.py:107`). A falha era a mesma no HEAD limpo
  (provado via `git stash`). Correção: a checagem agora trava o
  comportamento real — o padrão mantém o cursor visível, e a opção
  marcada (`turn_off_3d_cursor=True`) o desliga. Verde em 5.2 e 5.3
  (25 checagens); vizinhos 024_migracao/textura/prefs/uv OK nos dois;
  `024_visual` não roda headless (sem libEGL — ambiente); `check_api`
  OK; ruff limpo; puros 024 12/12; `026_dobradica_`
  `lista_conversao_smoke` — RESOLVIDO 2026-12-05 ~06:44 -03 (commit neste item; só o teste): a
  checagem esperava a caixa da dobradiça rente à borda da folha (x −485,0; y −525,0), mas a
  malha medida é alinhada pela âncora do caneco, não pela bbox — a sonda provou que a origem do
  objeto é o centro do copo (−462,5; −510,0), a 22,5 mm da borda e no verso da folha, e a caixa
  medida é x −483,75 (placa a 21,25 mm do centro do caneco → 1,25 mm dentro da borda) e y −522,8
  (copo de 12,8 mm numa porta de 15 mm → fundo 2,2 mm atrás da face, sem atravessar). A caixa
  procedural antiga era rente por construção — a checagem media a caixa errada. A falha era a
  mesma no HEAD limpo (provado via `git stash`, valores idênticos). Correção: a checagem agora
  compara com o esperado da regra da âncora (constantes `HETTICH`/`DISTANCIA_CANECO_BORDA_MM`)
  + trava nova de que o copo fica dentro da espessura (não atravessa a face nem sai pela borda).
  Verde em 5.2 e 5.3; vizinhos 031/044/042 OK nos dois; `check_api` OK; ruff com 1 F841
  pré-existente fora do diff (`largura` sem uso em `run_conversao`); suíte pura 1942 testes,
  8 falhas + 3 erros + 5 pulados — idênticos ao baseline;
  `026_parity` — RESOLVIDO 2026-12-05 ~03:06 -03 (commit neste
  item): o teste estava quebrado desde a criação (`2e435c1`, nunca
  tocado desde então) — chamava o export sem `esquema` (padrão V2,
  `caff_mob_armario_v2`, sem `pecas`/`cutlist`) e assertava o payload
  V1; o `KeyError: 'cutlist'` era o C08 lendo a chave inexistente. O
  módulo estava certo (o puro `test_armario_026_parity` cobre o V1).
  Correção: teste passa `esquema='V1'` no C02/C08 + trava nova de
  que o padrão continua V2; de quebra, o botão "Exportar cutlist
  JSON" do painel de peças agora já nasce com `esquema='V1'` (o
  rótulo prometia cutlist e o diálogo abria em V2 — travado por
  checagem nova desenhando o painel). Escondidos atrás do abort no
  C08, caíram juntos: C05 (a 1ª peça é a Base inferior, largura
  cheia — o Duplicar recusa por falta de lugar ao lado,
  BUG-20261204-CHOC, `839eb27`; o alvo agora é uma lateral, provado
  5→6 + gravada + sobrevive ao Gerar), o menu (o `draw` ganhou
  `layout.label` depois do teste — o fake ganhou o método) e o modal
  (eventos falsos sem `alt` e modal falso sem `_pan`/`_tab_pronta`).
  `026_parity` verde em 5.2 e 5.3 (24 checagens); `029`/`043`/`046`/
  `047` verdes no 5.2; `check_api` OK; ruff limpo; suíte pura
  idêntica ao HEAD limpo (1905 testes, 8 falhas + 3 erros);
  `029_janela` — RESOLVIDO 2026-12-05 ~02:37 -03 (commit neste item; era regressão do `e6c7783`:
  o teste esperava `criar_bloco_gavetas`, o menu traz
  `inserir_gaveta`; só o idname nas 2 listas, o resto conferia);
  `066_authored_library` — RESOLVIDO 2026-12-05 ~06:45 -03 (commit neste item; só o teste:
  o painel lista por `sidebar_categories()` (`draw.py:119/339`), que inclui a fixa "Armários
  autorais" — o teste checava `categories.load()[0]`, que só traz as do usuário e nunca contém a
  fixa (a pasta é ignorada por `merge_folders` como conhecida-fixa e o `parse` a recusaria como
  repetida; `load()` já tinha essa semântica na base `2e435c1`). A checagem agora usa o
  `sidebar_categories()` + trava que a categoria é fixa e que `load()` só traz as do usuário.
  Verde em 5.2 e 5.3 (54 OK + reabrir em outra sessão); vizinhos 012/042 OK nos dois;
  `check_api` OK; ruff com os mesmos 4 W293 pré-existentes do arquivo. Achado: sem Xvfb o teste
  aborta no render da miniatura (libEGL ausente — mesma classe dos 3 EGL de ambiente); sob
  `xvfb-run` passa inteiro, e o `009_library_smoke` também passa sob xvfb — o runner da suíte
  poderia rodar sob xvfb para destravar a classe EGL); `071_promob` — RESOLVIDO
  2026-12-05 ~02:51 -03 (commit neste item; só o teste: `alvo_de`
  devolve um Vector, não um objeto — o teste lia `.location.z` em 2
  lugares; o correto é `.z`, como o próprio `cameras.py` faz
  (`alvo.z`) e como o `blender_cameras_colecao.py` trata o alvo
  migrado; zero código de produção);
  `080_medidas_reais` (substituir: gaveteiro mede 0,0 mm reais;
  destino com escala; parâmetro = medida física) — RESOLVIDO 2026-12-05 ~06:50 -03 (commit neste
  item; só o teste): o caso nasceu na base `2e435c1` para a inserção pelo motor antigo e a galeria
  passou a inserir pelo construtor v2 (`839eb27`, 4abfc3b/04ea6a3). A sonda provou as 3 causas: (1) o
  `classify` não reconhece a raiz v2 (sem tag de módulo nem `btm_plane` MODULE) — devolve OTHER e o
  `physical()` lê 0,0 (as `dimensions` do Empty); (2) o teste escrevia `btm_cabinet.width = 0,8` —
  no v2 isso é só o espelho legado, o spec ficava em 450 mm e o "0,65 físico" nunca existiu na cena;
  (3) o substituir v2 preserva o parâmetro do spec e mantém a escala — não assa a escala nem lê a
  medida física (D-11). Correção: o caso monta o armário pelo motor antigo (`build('BTM', ...)`,
  como os demais casos BTM do arquivo), onde a D-11 está implementada — e a lacuna do v2 virou item
  próprio abaixo, em "Bugs pré-existentes" (precisa de decisão: ligar o v2 ao `classify`/
  `module_resize` é feature, não fix — o `read_params`/escrita do BTM chamaria o gerador antigo
  numa raiz v2). Verde em 5.2 e 5.3 (163 OK); vizinhos 079/078/071 OK nos dois; `check_api` OK;
  ruff limpo; suíte pura 1942 testes, 8 falhas + 3 erros + 5 pulados — idênticos ao baseline.
  Com o 080 verde, restam 0 funcionais + 7 de ambiente — e a classe EGL foi destravada com
  `xvfb-run` (2026-12-05 ~08:07 -03, commit neste item). Verificação: `009_library_smoke` e
  `012_groups_smoke` passam sob xvfb no 5.2 e no 5.3 (antes abortavam sem `libEGL.so.1`);
  `024_visual` RESOLVIDO (2026-12-05 ~09:05 -03, commit neste item): a causa NÃO era o
  material liso em si nem o `gerar()` (0,3 s) — sondas com tempo de CPU provaram que o
  Principled de cor CONSTANTE custa ~15x mais por amostra TAA que o mesmo material com
  textura ligada ao Base Color (104,0 s de CPU contra 7,1 s a 64 amostras no render
  amplo, sob EEVEE/llvmpipe) e que o close-up custa ~12x o render amplo na mesma
  amostragem (110,7 s de CPU contra 9,3 s a 64 amostras — a chapa ocupa o quadro
  inteiro). Correção só no teste: `_material_liso()` agora leva a cor média numa
  IMAGEM CHAPADA sRGB ligada ao Base Color (pixels iguais aos da cor constante:
  média difere 0,0005, limite 0,01; rugosidade do liso 0,00005, razão 67x) e
  `taa_render_samples` caiu de 1024 para 32 (a 1024, só os dois close-ups dariam
  ~40 min; a 32 o ruído de TAA segue ~67x abaixo do grão). Verde nos dois:
  20/20 em 5.2 (2m22s) e 20/20 em 5.3 (2m57s), dentro dos 300 s do runner;
  vizinhos 024 (migracao/textura/exibicao/prefs/uv) OK nos dois; `check_api` OK;
  ruff limpo; puros 024 12/12. Suíte completa sob o runner atualizado
  (Blender 5.2.0, 256 arquivos, logs em `~/workspace/suite-run-52/logs-52-xvfb-2/`): **251 PASS /
  5 FAIL** (era 238/17 em 255 arquivos na triagem). PIL instalado (2026-12-05 ~09:15 -03, commit
  neste item): Pillow 13.0.0 no Python embutido dos dois Blenders de teste
  (`5.2/python/bin/python3.13 -m pip install pillow` e o mesmo no 5.3; o Python do sistema já
  tinha PIL 10.2.0, mas o runner roda o teste dentro do Blender — o erro era no Python
  embutido); nota em `~/workspace/blender-test/PIL-INSTALADO.md`. `047_montar_video` verde
  isolado no 5.2 e no 5.3 (exit=0, 27 frames legendados, vídeo montado, página escrita).
  Placar CONFIRMADO 254/2 na rodada completa de 2026-12-05 ~09:35 -03 (Blender 5.2.0, sob
  xvfb-run, 256 arquivos, ~16 min, logs em `~/workspace/suite-run-52/logs-52-xvfb-3/`): só os
  2 MOBI falham (import, sem CAFFMOB_BASE) — o `065_enviar_v2` também saiu da lista. Restam só
  ambiente: MOBI de ensaio ausente (2: `065_ida_e_volta`, `ensaio_mobi`).
  Investigação MOBI 2026-12-05 ~09:12 -03: o "MOBI de ensaio" NÃO é um mock deste repo — é o
  backend real do caff-mobi (TypeScript, `apps/caff-mobi` no `caff_systems`) com MySQL 8.4
  descartável em 127.0.0.1:33364, ligado pelo harness `scripts/mobi/servidor-de-ensaio-064.sh`
  (onboarding da 065: `PRONTO http://127.0.0.1:33384/__ensaio/064`; o 061 monta só a API do
  aparelho). Os 2 testes exigem esse backend de verdade: `CAFFMOB_BASE=http://127.0.0.1:<porta>`
  + fluxo RFC 8628 com aprovação automática do aparelho + CRUD `/api/draw/v1/ambientes` e
  `/api/draw/v1/modelos` com versionamento e 409 + catálogo de texturas + revogação (401); o
  `065_ida_e_volta` exige ainda `T121_PREPARO` (token + ambiente v2 criados pela web, via
  `t121-preparo.mts` contra o banco de ensaio). NÃO dá para ligar nesta máquina: o script do
  harness não existe em nenhum clone aqui (`find` em todo `~/workspace`: zero resultados; o
  clone `caff-systems-investigation/repo` está na branch `feat/signature-post-clubs` e não tem
  `scripts/` nem `apps/caff-mobi/scripts/`), não há docker (o script gerencia o contêiner
  MySQL) nem MySQL instalado (`mysqld`/`mysql` ausentes). O único falso do repo,
  `tests/fake_texture_server.py`, cobre só texturas + auth (063 T058), não ambientes/modelos —
  e inventar um servidor está fora do escopo (não feito). Os 2 testes abortam no import sem
  `CAFFMOB_BASE` (AssertionError, linhas 34 e 19 — logs da última rodada completa). Para
  destravar: trazer o harness do `caff_systems` (branch com `scripts/mobi/`) + docker + MySQL
  8.4 + `node_modules` do caff-mobi — bring-up de backend, item próprio, não desta tarefa.
  Ressalva:
  na 1ª rodada sob xvfb o placar foi 250/6 — o `067_proto_snapshot` falhou (p95 69,75 ms > 50 ms)
  e passou na 2ª rodada (p95 22,83 ms) e sozinho com e sem xvfb (p95 23,43/25,24 ms): pico
  transitório de latência, não lentidão do xvfb (a mediana é a mesma, ~20,5 ms, nas 4 medições).
  Próximo item: nenhum — a suíte funcional está zerada; restam só os 3 de ambiente.**
  `065_enviar_v2` RESOLVIDO 2026-12-05 ~09:20 -03 (commit neste item): só o teste
  (`tests/blender_065_enviar_v2.py`, +14/−1). Correção de premissa da triagem: o
  timer DISPARA — a sonda provou que o callback travado é o `_entregar_verificacao`
  do updater (não do MOBI), chamado 1000 vezes pelo `drain()` mockado, sempre com
  retorno 0.5 s. Ele é um timer de sondagem legítimo: volta 0.5 s até a thread de
  fundo concluir a verificação do startup (medido: `pacote` sai de None em ~1 s,
  `disponivel=False`, rede indisponível; TIMEOUT 3,0 s em `updater/index.py`). Em
  `drain()` o tempo não passava — 1000 invocações em milissegundos, sem fatia para
  a thread — então o callback nunca via o `pacote` e o `drain()` caía em "Timer não
  terminou" no `sucesso(recibo, replay=True)` (linha 250), o primeiro `drain()` após
  o `open_mainfile` — que dispara o `_updater_load_post` e agenda o timer. Em
  produção o comportamento está certo (o timer dispara a cada 0,5 s e termina
  quando a thread conclui); nada foi mexido em `caffmob_draw/`. Correção: o
  `drain()` agora dorme `min(ret, 0,05)` quando o callback pede reagendamento —
  o laço virou uma bomba com tempo real, como o loop de eventos — e o log prova:
  o callback voltou 0.5 s por ~17 voltas (~0,85 s) e retornou None na volta 19.
  Verde no 5.2 e no 5.3 (exit=0, status ok, 43/43 checagens); vizinhos
  `065_baixar_v2` e `065_cena_v2` OK nos dois; `check_api` OK (693 arquivos);
  ruff sem erros novos (8 pré-existentes no arquivo, 9 no HEAD limpo via stash —
  o fix removeu um E701 da versão antiga do `drain()`). Placar CONFIRMADO 254/2 na rodada
  completa de 2026-12-05 ~09:35 -03 (Blender 5.2.0, sob xvfb-run, 256 arquivos, ~16 min,
  logs em `~/workspace/suite-run-52/logs-52-xvfb-3/`): só os 2 MOBI falham no import
  (AssertionError, sem CAFFMOB_BASE — backend real ausente); nenhum outro FAIL, nenhuma
  regressão, nenhum flaky nesta rodada (o 067 passou).
- [x] 4 arquivos que o fix do GN desmascarou (falhavam antes pelo crash,
  agora falhavam por desalinhamento teste × `cut_wall`): `blender_010_openings_smoke`,
  `blender_011_region_smoke`, `blender_066_door_transfer`,
  `blender_011_component_smoke` — RESOLVIDO (commit `ad5f903`,
  2026-12-04 ~23:50). Decisão: o comportamento certo é o do `cut_wall`
  atual (booleano na caixa cortadora `Corte_*`, BUG-20261204-CORTE) e os
  testes estavam desatualizados — prova: o furo é cortado de verdade e a
  porta transfere (010/066 verdes com a checagem pelo cortador). Correções:
  (1) coplanaridade (BUG-20261204-COPLANAR): a caixa tinha o teto exato na
  face de trás da parede e o boolean EXACT deixava o vão cego na face de
  trás — agora a caixa passa 10 mm de cada lado; travado por
  `vao_atravessa` em `_openings_env.py`. (2) novo helper
  `boolean_da_abertura` em `doors_windows.py` (casa por objeto, nome da
  caixa/modificador ou `btm_opening`), usado por `cut_wall` (reaponta
  boolean antigo), transferência, apagar agregado/instalar, migração e
  apagar abertura; cortador órfão removido junto (BUG-20261204-ORFAO).
  (3) `normalized()` do 011_component chamava `on_depsgraph_update`, que
  só agenda timer (nunca dispara em segundo plano) — agora chama
  `normalize` direto. (4) as 3 checagens de seleção do 011_component
  esperavam só a raiz, mas o comportamento pedido pelo cliente (ef37579)
  é selecionar o vão inteiro — expectativas atualizadas; e
  `component.partes` passou a excluir o texto "DOOR"/"WINDOW" escondido
  na vista (não entra na seleção nem no overlay). Os 4 passam no 5.2 e
  no 5.3; vizinhos (037, 038, 039, 040, 041, 042, 043, 044, 045, 046,
  MMVI, YIMY, 7DHT, NQ2L, TU4V, 066_authored_adopt, 066_composite_leaf)
  verdes; suíte pura com as mesmas 8 falhas + 3 erros pré-existentes
  (confirmado no HEAD limpo via git stash). Novo achado pré-existente
  fora do escopo: `blender_066_cladding_transfer` falha no HEAD limpo
  ("mover janela dispara sincronização") — fica pendente abaixo.
- [x] `blender_066_cladding_transfer` (T083) — RESOLVIDO 2026-12-05 ~00:50 -03 (causa raiz tripla, provada
  por sondas 17–45): (1) a caixa de corte tinha a face inferior com normal para dentro (não-variedade) e o
  boolean EXACT colapsava a parede ao mover a janela; (2) o handler `acompanhar_cortes` movia o cortador na
  fase pós-avaliação, mas a malha avaliada da parede que o `on_update` lia era da fase de avaliação (vão
  antigo) — e nada feito na fase de handler agenda outro passe no headless; forçar a avaliação pelo depsgraph
  do contexto dentro do `on_update` derruba o Blender durante mudança estrutural (transferência/criação).
  Correções: face inferior `(0, 3, 2, 1)` + `update_tag` no cortador; assinatura do revestimento inclui pose
  e medidas atuais das aberturas (`prepare`); `acompanhar_cortes` refaz o corte quando a abertura muda de
  tamanho (guarda `btm_cutter_dims`) e remove o cortador órfão quando a abertura é apagada (busca por uid
  `btm_opening_uid`, à prova de renomear — a busca só por nome quebrava o `door_transfer`); `_caixa_de_corte`
  calcula a matriz pelas propriedades atuais (`mãe.matrix_world @ matrix_parent_inverse @ matrix_basis`,
  pois `matrix_world` está velha logo após trocar pai/posição) e guarda o uid no cortador; handler tardio
  `on_update_refresh` (só leitura, só quando o corte mexeu) força a reavaliação da parede para o passe
  seguinte. `dims_do_vao` virou pública (era `_dims_do_vao`, uso único). Verificado: T083 OK no 5.2 e no 5.3
  (6 checks); vizinhos 066 (parede, textura, slope, broken_link, authored_adopt, composite_leaf,
  door_transfer) e aberturas 037–046 verdes; suíte pura 1902 testes com as mesmas 8 falhas + 3 erros
  pré-existentes. `blender_066_cladding_ui` e `066_guard_translate` pulam no headless (precisam de janela);
  `066_authored_library` falha no HEAD limpo também (pré-existente, confirmado via git stash);
  `066_cladding_bench` (T086) e `066_resize_rules` passam com e sem as correções. ruff indisponível nesta
  máquina (`command not found`) — conferido só o limite de 120 colunas nas linhas tocadas.
- [x] Peça apagada fora do editor continua sendo recriada pelo Gerar
  — RESOLVIDO (commit deste item, 2026-12-05): a sincronização adota a remoção. Divisão (prateleira/divisória)
  sai do spec; peça estrutural (lateral, base, fundo, porta) ganha `ajuste.removida` (uid + papel + nome do
  spec). Só adota o que o editor já viu na cena (assinatura anterior) e nunca a peça rodada. Cancelar preserva
  a remoção adotada e reverte só o que o editor fez. Verificado: 046 (2 ensaios novos) + 047 item 4 reescrito
  + 043, no 5.2 e no 5.3; check_api OK; ruff OK; suíte pura relevante 139 testes OK. Limitação conhecida: peça
  apagada ANTES de abrir o editor não é adotada na abertura (sem linha de base) — o Gerar a recria e o usuário
  apaga de novo dentro do editor. Buraco pré-existente, provado por sonda e NÃO corrigido aqui: apagar as DUAS
  prateleiras pelo caminho de dentro do editor deixa 1 de volta após o Gerar — o Blender reutiliza o nome
  livre ("Prateleira") e o ajuste da segunda (nome "Prateleira.001") não casa; mudar `_ajuste_da_peca` para
  uid+papel sem nome faria a cópia apagada apagar a original, então o nome é estrutural. Ver
  `blender_046_editor_sync.py` (`ensaio_remocao_adotada`, `ensaio_remocao_peca_estrutural`).
- [x] Movimento fora do vão: o Gerar clampa o objeto, mas o ajuste continua
  0,3 m (não corrige o ajuste) — RESOLVIDO (commit deste item, 2026-12-05):
  decisão com prova — o Gerar corrige o ajuste ao clampar (o clamp é o único
  ponto onde o deslocamento real muda, e o Gerar roda em todos os caminhos:
  modal, painel, ESC, Cancelar); a sincronização também zera o ajuste velho
  quando o objeto voltou ao lugar (o caso que o docstring já prometia).
  Reproduzido antes: objeto em 0, ajuste em 0,3, e a sincronização seguinte
  não corrigia (`posicoes_adotadas = 0`) — a adoção só escrevia quando o
  objeto estava deslocado de zero. Verificado: repro + 046 (ensaio novo
  `ensaio_clamp_corrige_ajuste`: Z clampado, idempotente, volta a zero fora
  zera o ajuste) + 047 item 2 reescrito + 043, no 5.2 e no 5.3; check_api OK;
  ruff OK; suíte pura 1902 testes com as mesmas 8 falhas + 3 erros
  pré-existentes (confirmado com `git stash`). Limitação conhecida: o ajuste
  absurdo da rede de segurança `_fora_do_armario` (valor legado em mm, peça
  a metros do armário) continua sem correção no Gerar — o objeto volta ao
  cofre, mas o ajuste inválido fica; apagar o ajuste ali seria descartar dado
  do usuário, então ficou fora do escopo.
- [ ] Só testável na UI real por uma pessoa: popup do menu preto (trava o
  Blender headless com segfault), desenho GPU do preview, contorno laranja
  de seleção, hover/clique/long-press de verdade. O vídeo em Cycles não
  substitui a visão do Workbench na UI.

## Editor de armário — inconsistências conhecidas (não provadas na UI real)

- [x] Editor testado simulando uma pessoa: harness 047 com eventos
  sintéticos no modal real, 77 checagens PASS (commit `1df9bc5`). O teste
  com pessoa real na UI continua na seção de testes manuais.
- [x] Cancelar reverte edições feitas fora do editor ao estado de abertura — RESOLVIDO pelo trabalho de adoção (1ee0d56, provado em teste): a adoção atualiza o instantâneo, então o Cancelar preserva a remoção adotada e reverte só o que o editor fez. O que continua revertendo são só as edições sem evidência para adotar (apagada antes de abrir, duplicata sem espaço) — que é o contrato do Cancelar (volta ao estado de abertura + adotadas).
- [x] Peça apagada fora do editor é recriada pelo Gerar (não adotada como remoção) — RESOLVIDO, ver o item
  marcado acima (mesma correção; duplicata desta lista).
- [x] Movimento que não cabe no vão é devolvido para dentro pelo Gerar — RESOLVIDO, ver o item
  marcado acima (mesma correção; duplicata desta lista).
- [x] Duplicata de divisão sem espaço não é adotada (some no próximo Gerar) — RESOLVIDO: a recusa foi mantida
  (adotar sem espaço criaria spec inválido — sobreposição proibida por `vaos._conferir_lugar`; o Gerar
  reconstrói do spec e o Cancelar não conhece a cópia), mas agora é visível antes do Gerar: a sincronização
  devolve as cópias recusadas (`duplicatas_descartadas`, com nomes), o operador manual avisa (WARNING) e o
  preview marca a cópia (contorno vermelho + "sem espaço"). Mover a cópia para onde cabe faz a próxima
  sincronização adotá-la (provado no ensaio 046). De quebra, a principal da correspondência passou a ser a de
  nome mais curto — a cópia renomeada não vira mais a principal nem grava ajuste fantasma.
- [x] Preview ignorava ajustes `removida` — corrigido em `1df9bc5` (peças
  com `ajuste.removida` não entram mais no preview).
- [x] "Adicionar gaveta" usa o operador de bloco de gavetas, não uma gaveta avulsa — RESOLVIDO
  (commit desta tarefa): não existia operador de gaveta avulsa — o menu (vazio e da peça) apontava para o
  operador de bloco (`bloco_quantidade` padrão 4), provado no Blender: 1 clique criava 4 gavetas + 4 frentes.
  Novo operador `caffmob.armario_v2_inserir_gaveta` (1 gaveta + 1 frente, altura do campo novo `gaveta_altura`,
  padrão 200 mm, empilha sobre as do vão, recusa com aviso quando não cabe no vão livre); o menu aponta para
  ele nos dois lugares e a aba Gavetas da janela ganhou o botão "Adicionar gaveta" + campo de altura; o bloco
  continua onde pertence ("Criar bloco de gavetas", painel e aba). Provado: 043/046/047 no 5.2 e no 5.3,
  seção 7 do 047 reescrita (1 clique → 1 gaveta + 1 frente, 2 cliques → 2, recusa sem caber). Ressalva:
  headless, o despacho do operador limpa o objeto ativo — o 2º clique no menu precisa da raiz ativa de novo
  (comportamento idêntico no operador de bloco antigo, pré-existente; o Gerar em si preserva o ativo). Falta
  confirmar na UI real se o 2º clique no menu funciona sem re-selecionar a raiz — ver Testes manuais abaixo.
- [x] Menu preto às vezes sem Girar — causa encontrada e corrigida em
  `1df9bc5` (uid obsoleto resolvia para outra prateleira pelo mapa por nome).
- [x] Edição de propriedade sem callback só é pega pelo check periódico (~1s) — RESOLVIDO
  (commit desta tarefa): a sonda provou que a atribuição via API não gera NENHUMA atualização no
  depsgraph (lista de updates vazia mesmo após `view_layer.update()`), então só o check periódico podia
  vê-la — e ele rodava a cada 10 tiques (~1 s). A assinatura custa 0,2 ms (armário pequeno) a 1,0 ms
  (67 objetos) por chamada, ou seja 2–10 ms/s a 10 Hz: o check passou a rodar a cada tique do timer
  (0,1 s, `TIQUES_PARA_VERIFICAR = 1`). Descartado: callbacks `update=` nas ~187 propriedades (só 1 tem
  hoje) — superfície grande, dispara em toda escrita programática (Gerar, desfazer, carregar). Anti-loop
  intacto: o check só compara; só há escrita quando a assinatura difere. Provado: teste novo
  `ensaio_propriedade_sem_callback` no 046 (6 checagens) + item 1 do 047 reescrito (1º tique, não 10º);
  043/046/047 no 5.2 e no 5.3, check_api OK, ruff limpo, suíte pura 1902 com as mesmas 8 falhas + 3 erros
  pré-existentes.

## Bugs pré-existentes (fora do escopo até aqui, 3× reportados)

- [x] `NameError: VERSAO_ATUAL` em `armario_v2/exibicao.py:96` no `load_post`
  ao abrir qualquer .blend — RESOLVIDO (2026-12-05): a constante nunca tinha sido definida — usada
  desde a criação do arquivo (1b07683) sem declaração em lugar nenhum do repo. Definida
  `VERSAO_ATUAL = 1` em `exibicao.py` (valor que o docstring, a 024_migracao e a 024_visual
  esperam; a 024_visual também lê `exibicao.VERSAO_ATUAL`). Verificado: 024_migracao 10/10 no 5.2
  e no 5.3; sonda de load_post real (salvar .blend com versão 0 e reabrir) 7/7 no 5.2 e no 5.3 —
  a raiz migra para 1 na abertura e é idempotente na segunda; 024_prefs 0 falhas; check_api OK;
  ruff limpo; suíte pura 1902 com as mesmas 8 falhas + 4 erros pré-existentes (o 4º erro,
  `test_zip_tem_manifesto_na_raiz`, falha igual no HEAD limpo via stash — build.py sai 1 neste
  ambiente). Restam pré-existentes na 024: 024_exibicao "operador desligou o cursor 3D" (igual no
  HEAD limpo) e 024_visual sem EGL headless (igual no HEAD limpo).
- [x] Janela da biblioteca resolve `detail='DOOR'` enquanto `kind='WINDOW'` — RESOLVIDO (2026-12-05):
  a abertura da biblioteca gravava o tipo só em `btm_opening_real.kind` (correto) e os dois resolvedores liam
  outros campos: o `classify` marcava toda abertura `OPENING` como WINDOW (a porta da biblioteca também
  classificava como janela) e o `resolver._opening_type` lia `btm_opening.opening_type`, que o popover nunca
  gravava e fica no padrão 'DOOR' — o painel mostrava "Porta" para a janela. Correção na fonte, em 3 pontos:
  novo `selection/classify.recorded_opening_kind` (tipo real quando gravado, senão o `opening_type` do
  cortador da ferramenta de corte), usado pelo `classify` e pelo `_opening_type`; e o popover passa a gravar
  `btm_opening.opening_type` na inserção, para o campo "Tipo de Abertura" do painel nascer certo. Verificado:
  sonda reproduziu antes (janela: kind WINDOW + detail DOOR + seção "Porta"); teste novo
  `blender_067_biblioteca_aberturas` 13/13 no 5.2 e no 5.3; puro `test_target_resolver` 7/7 (o teste novo
  falha 2× sem a correção, provado via stash); vizinhos 036/041/066_door_transfer/078 OK no 5.2,
  067_onda1_selecao OK no xvfb; check_api OK; ruff limpo; suíte pura 1903 com as mesmas 8 falhas + 4 erros
  pré-existentes. Ressalva: arquivo salvo antes da correção BUG-20261204-KIND (tipo real 'NONE') continua
  caindo no `opening_type` padrão 'DOOR' — sem dado para distinguir; e trocar "Tipo de Abertura" no painel de
  uma abertura da biblioteca não muda o tipo resolvido (ele vem do modelo gravado).
- [x] `blender_024_textura` (`AttributeError: textura_padrao` sem `NOME_NO`) — RESOLVIDO (2026-12-05,
  commit deste item): o teste estava desatualizado, não o módulo. Em `2e435c1` havia um só tom (MDF claro),
  constantes planas `NOME_*` e textura para todos os acabamentos; o `839eb27` ("branco padrão", sincronizado
  com a extensão instalada) refez o módulo para tons por acabamento (`TONS`: BRANCO padrão + CLARO) e só
  aplica textura ao acabamento com tom próprio — o MADEIRADO nasce com cor chapada, por desenho (o grão
  branco substituiria a cor madeirada no Base Color). O teste continuava pedindo `NOME_NO`/`NOME_IMAGEM`
  com `materiais('MADEIRADO')` (que nem recebe textura). Correção no teste: acabamento padrão
  (`textura_padrao.PADRAO`) + nomes por tom (`TONS[PADRAO]`), e checagem nova travando que o MADEIRADO
  continua sem textura. O `blender_024_visual.py` tinha a mesma referência obsoleta (`:67` e `:227`): usa
  CLARO (o controle liso é gerado da base clara e o teste checa "tom bege") + `TONS['CLARO']['no']`;
  não roda headless (EGL), então a correção dele foi provada por sonda (nó CLARO com imagem empacotada
  512²), não pelo teste inteiro. Verificado: 024_textura 10/10 no 5.2 e no 5.3; vizinhos 024_migracao,
  024_prefs, 024_uv, 066_cladding_texture OK no 5.2; 024_exibicao com a mesma 1 falha pré-existente
  ("operador desligou o cursor 3D"); check_api OK; ruff limpo; suíte pura 1903 com as mesmas 8 falhas
  + 4 erros pré-existentes.
- [x] Dobradiças da porta traseira (ilha dupla-face) — CORRIGIDO 2026-12-05 ~05:40:
  sonda no 5.2 (ilha 800×2100×560, 2 folhas, ESQUERDA, FORA) antes: braço traseiro Y [2,2, 86,0] mm
  (fora do armário), frente com 8 dobradiças e traseira com 0, `ler_da_folha` da traseira `None`; no caminho
  procedural (RETA 155°) a traseira nascia sem dobradiça nenhuma. Causa: `dobradica.ancora_caneco` usava o
  `y1` da caixa como verso (certo na frente, errado atrás, onde o verso é o `y0`) e `_caixa_hettich`
  espelhava só o X; o `build` nomeava as duas "Dobradiça N da porta M" (a traseira virava ".001") e o
  `anim._dobradicas_da_porta` casava por nome. Correção: `dobradica.pecas(traseira=True)` — âncora no `y0`,
  caixa espelhada em Y (copo na folha, braço no armário), nome "da porta traseira M" e flag `traseira` na
  peça; `build` passa `traseira=True` e usa as variantes de malha `*_TRASEIRA` (Hettich: giro 180° em X
  pela origem; genérica: giro 180° em X pelo centro da caixa, bbox intacta). Depois: frente 4 dobradiças
  Y [−572,8, −489,0] mm, traseira 4 Y [−71,0, 12,8] mm (Hettich) e [−72,8, 15,0] mm (procedural); cada
  dobradiça resolve para a folha dela; `ler_da_folha` da traseira lê DENTRO_ESQ (o sentido efetivo,
  espelhado — o giro dela é +95°); a dobradiça gira no pivô da folha. Verificado: `test_031_malhas_usuario`
  5 testes novos + `blender_044` seção 11 OK no 5.2 e no 5.3; 042/043/031/047/017 OK; 026 com a mesma 1
  falha pré-existente; suíte pura 1941 com as mesmas 8 falhas + 3 erros do baseline (provado via stash).
  Ressalva: com duas ilhas dupla-face no mesmo arquivo, a segunda ganha ".001" nos nomes (unicidade global
  do Blender — vale para qualquer peça repetida, não só dobradiça); o casamento por nome tolera o sufixo,
  então a atribuição continua certa.
- [ ] Armário v2 fora da maquinaria de medidas reais (080): o `classify` não reconhece a raiz v2
  (OTHER — sem tag de módulo nem `btm_plane` MODULE), então `editing.get_dimension` lê 0,0 para
  qualquer armário v2 (as `dimensions` do Empty); o `_resolve_root_and_target` do substituir lê o
  parâmetro do spec (`armario.largura`, 450 mm no balcão 1p) em vez da medida física; e o
  `_apply_v2_replacement` preserva o spec e mantém a escala — não assa a escala nem grava o
  parâmetro como medida física (D-11). Sonda no 5.2 (balcão 1p, escala 0,8125): antes do substituir,
  `physical()` 0,0 mm; depois, gaveteiro com `btm_armario.largura` 450 mm, escala 0,8125 e
  `btm_cabinet.width` 0,8 (espelho legado dessincronizado do spec). Ligar o v2 ao 080 exige
  `classify` + leitura/escrita de parâmetros pelo spec (`btm_armario`) no `module_resize` + alvo
  físico e assamento de escala no substituir v2 — é feature, com blast radius em seleção,
  redimensionar, colisão e Mover Sobre (tudo lê `classify`); precisa de decisão do Leonardo antes
  de implementar. O 079 cobre o substituir v2 sem escala (51/51); o 080 cobre a D-11 no motor
  antigo.

## Decisões pendentes com o Leonardo

- [x] Espessura como `FloatProperty` (libera Fixar largura/Redimensionar
  para chapas fora do padrão) — RESPONDIDO 2026-12-05 ~02:59: sim, foco a partir do 5.2.0.
  IMPLEMENTADO 2026-12-05 ~04:40: campos `_mm` (`FloatProperty`, 6–25 mm) ao lado do enum legado
  (9 do armário + 1 da divisão + 8 do contrato); o enum fica como armazenamento legado e o callback
  `_espessura_mm_changed` mantém os dois sincronizados a cada escrita. Arquivo antigo abre igual: a
  migração (versão 2, `exibicao`) copia o enum para o `_mm` só quando o `_mm` está no default, com foto
  dos enums antes de escrever (a sonda provou que o Blender zera os enums para o default 15.0 ao trocar
  o tipo — sem a foto, só a lateral migrava). `gravar_divisoes` recusa fora de 6–25 mm (`ValueError`),
  então o `fixar_largura` de 270 mm segue recusado e o redimensionar para 20 mm passa a aceitar.
  Testes novos: `blender_042_espessura_float.py` (29 checagens, inclui o `.blend` antigo em
  `tests/fixtures/espessura_antiga.blend`) + `blender_024_migracao.py` (migração + callback); verdes em
  5.2.0 e 5.3.0; suíte pura idêntica ao baseline (1910 testes, 8 falhas + 4 erros pré-existentes).
- [x] Girar/Rotacionar: move a peça e zera a espessura — RESPONDIDO 2026-12-05 ~02:59: preserva
  posição/espessura. IMPLEMENTADO 2026-12-05 ~04:40: `vaos.girar` (menu preto + janela) trocou a posição
  proporcional pela centrada na linha do centro da peça (a divisória vira prateleira no meio da altura do
  vão; a prateleira vira divisória no meio da largura), com a mesma espessura e no mesmo vão; `vaos.trocar_eixo`
  (Rotacionar) passou a manter a espessura da peça em vez da do papel de destino (a RN-07/D-04 original
  tirava posição e espessura do destino). Sonda (vão 970 x 1970 mm): antes, Girar levava a divisória de
  300 mm para prateleira a 610 mm (centro deslocado 367,5 mm) e o Rotacionar zerava 15,5 mm para 15,0 mm;
  depois, Girar leva a prateleira a 980 mm (centro na linha, a menos da grade de 5 mm) e o Rotacionar mantém
  os 15,5 mm. A volta devolve o papel, a espessura e a linha do centro — não a posição exata ao longo do
  eixo, que a prateleira não guarda (ocupa a largura inteira). Testes novos: `GirarTest` + 2 de espessura
  decimal em `test_029_vaos_edicao.py` (32/32) e `ensaio_girar_espessura_decimal` em `blender_043`
  (110 checagens, inclui a divisória de 15,5 x 150 x 770 mm na cena); verdes em 5.2.0 e 5.3.0; vizinhos
  044 (96) e 047 (88) verdes nas duas; suíte pura idêntica ao baseline (1953 testes, as mesmas 10 falhas
  pré-existentes). Ressalva: com outra prateleira no mesmo vão, a divisória girada ocupa só a faixa abaixo
  dela na cena (regra pré-existente da repartição do vão, não mexida).
- [x] LED: manter `hide_viewport=True` (só aparece no render) ou só
  `hide_select=True` (ver a fita acesa modelando)? LED de topo/base a 30mm
  da frente — RESPONDIDO 2026-12-05 ~02:59: só `hide_select=True`; LED de topo/base a 30mm da frente
  CONFIRMADO. IMPLEMENTADO 2026-12-05 ~03:40: coleção `LED_System_<id>` com `hide_viewport=False` +
  `hide_select=True` (coleção e objetos), LED topo/base a 30 mm da frente (antes no meio da profundidade,
  Y −0,250 → −0,470 m no nicho de 500 mm); objetos LED marcados `IS_LED_SYSTEM` para o editor de armário,
  a colisão e os agregados continuarem pulando o sistema (antes pulavam pela coleção oculta).
- [x] Portas traseiras da ilha dupla-face: recebem/espelham o
  `porta_sentido` da frente? — RESPONDIDO 2026-12-05 ~02:59: sim, espelham o sentido da frente.
  IMPLEMENTADO 2026-12-05 ~03:40: novo `direcao.sentido_efetivo` — a traseira (Y ≈ 0) inverte o sentido,
  a frente mantém; aplicado na animação (`anim._deslocamento_de`) e no arco do overlay
  (`component_overlay.arco_da_porta`). Prova por sonda no 5.2 (ilha 800×2100×560, 2 folhas, ESQUERDA):
  antes, com a frente FORA a traseira abria para DENTRO (ponta Y −383,5 mm, dentro do armário); depois,
  frente −95° (ponta −958,5 mm) e traseira +95° (ponta +383,5 mm) — as duas para fora do seu lado; com
  DENTRO, as duas para dentro. O sentido NÃO é gravado na geração: `Folha.sentido` não chega na peça (só
  `curso=95°`), o giro sai das props da raiz — por isso o espelhamento vive na animação/overlay, não no
  `build` (só o comentário da dupla-face foi atualizado). A dobradiça fica na mesma aresta em X nos dois
  lados; só o sentido do giro espelha. Verificado: teste novo no 044 (puro `sentido_efetivo` + seção 9 no
  Blender: frente/traseira FORA, DENTRO, regerar mantém, inverter volta) OK no 5.2 e no 5.3; 042/043 OK
  nos dois; check_api OK; ruff limpo; suíte pura 1909 com as mesmas 8 falhas + 3 erros pré-existentes.
  Ressalva: as dobradiças da traseira continuam com o braço para fora e atribuídas à folha da frente —
  item próprio registrado acima, em "Bugs pré-existentes".
- [x] Com `misto_dobradica` em Borda externa/Junto à divisória, o
  CTRL+SHIFT+I não move mais a porta do misto (a escolha relativa vence
  a global) — RESPONDIDO 2026-12-05 ~02:59: a escolha relativa vence (às vezes é um caso só para um lado).
  IMPLEMENTADO 2026-12-05 ~03:47: a sonda provou que o comportamento NÃO era o decidido — a dobradiça
  efetiva ficava (a relativa vencia), mas o `porta_sentido` virava e o giro invertia o sinal (−95° → +95°
  na EXTERNA, +95° → −95° na DIVISORIA): a porta passava a abrir para dentro. Correção em
  `direcao.inverter`: com o misto em Borda externa/Junto à divisória o inverter não move nada e avisa
  ("A dobradiça da porta do misto está fixada na borda escolhida: o inverter não move a folha"); no
  Padrão inverte como hoje. Travado com a seção 10 no 044 (10 checagens: PADRAO inverte, EXTERNA/
  DIVISORIA não se movem nem na dobradiça nem no giro, operador CANCELLED na EXTERNA). Verificado: 044
  OK no 5.2 e no 5.3; 042 OK nos dois; check_api OK; ruff limpo; suíte pura 044+042: 64 OK.
- [x] Substituir reto estreito→canto L: recusar com aviso ou ajustar sozinho? — RESPONDIDO 2026-12-05
  ~02:59: ajustar sozinho com aviso de 5 segundos. IMPLEMENTADO 2026-12-05 ~03:57: novo
  `replace_core.ajustar_segunda_perna_l` — a segunda perna precisa passar da profundidade (a porta lateral
  teria profundidade `right_width_mm - profundidade` <= 0 e o Gerar recusava); ordem: (1) a largura da cena,
  quando cabe; (2) a segunda perna do próprio modelo do catálogo, quando cabe; (3) profundidade + largura da
  cena (a extensão vira a largura da cena e sempre cabe, `largura >= 100 mm` por `LIMITS_MM`) — não há caso
  impossível no substituir. O plano registra a original em `segunda_perna_original_mm` e o operador avisa
  por 5 s na barra de status (`save_feedback.show`, timer de limpeza) + relatório WARNING. Números provados
  no 5.2: reto 400×560 → canto L vira 900 mm (modelo); reto 400×1000 → 1400 mm (profundidade + largura);
  o caso que cabia (920×560) continua 920 mm, sem ajuste. Verificado: teste puro novo em
  `test_078_replace_core` (6 casos) + seções 6 e 7 no 079 (38 checagens) OK no 5.2 e no 5.3; 078 e 042 OK
  nos dois; check_api OK; ruff limpo exceto o F401 pré-existente em `ops_replace.py:15` (falha igual no
  HEAD limpo via stash); suíte pura 1910 com as mesmas 8 falhas + 4 erros pré-existentes. Ressalva: o
  caso vizinho reto estreito → canto reto (CR) tem recusa própria (vão cego 350 mm >= largura 300 mm) —
  fora desta decisão, fica como item próprio. IMPLEMENTADO 2026-12-05 ~06:07: novo
  `replace_core.ajustar_vao_cego_cr` — o vão cego do modelo (350 mm) só é usado quando cabe
  (`0 < cego < largura`, regra do spec); senão encolhe sozinho para `largura - 300 mm`, então a zona aberta
  fica com 300 mm (a largura do armário de 1 porta mais estreito do catálogo, `aereo_1p_300`) e a folha
  continua uma porta de verdade. O plano registra o cego original em `segunda_perna_original_mm` e o
  operador avisa por 5 s na barra de status (`save_feedback.show`, timer de limpeza) + relatório WARNING,
  com texto próprio do CR. Sem ajuste possível (largura <= 300 mm) a recusa fica como hoje ("Vão cego fora
  da faixa: 350 mm", CANCELLED, armário intacto). Números provados no 5.2: reto 340×560 → CR vira cego
  40 mm (folha 270 mm medida na cena, painel cego 40 mm); reto 300×560 → recusa; o caso que cabia
  (400 mm: 350 < 400, e 920 mm) continua com o cego 350 mm, sem ajuste. Verificado: teste puro novo em
  `test_078_replace_core` (6 casos) + seções 8 e 9 no 079 (51 checagens) OK no 5.2 e no 5.3; 078 e 042 OK
  nos dois; check_api OK; ruff limpo exceto o F401 pré-existente em `ops_replace.py:15` (falha igual no
  HEAD limpo via stash); suíte pura 1942 com as mesmas 8 falhas + 4 erros pré-existentes (lista idêntica
  ao HEAD limpo via stash). Ressalvas: na faixa ajustada (301–350 mm) o vão cego fica com 1–50 mm — um
  filete, mas a porta é real e o spec valida (a alternativa seria alargar o armário, o que quebraria a
  largura preservada do substituir); o ajuste só dispara quando o spec recusaria — com 351–650 mm o cego
  350 mm continua e a folha sai estreita (ex.: 400 mm → folha 20 mm, que não comporta o caneco Ø35),
  comportamento pré-existente, não mexido aqui.
- [x] Push/PR das branches `integracao/031-032-correcoes` e
  `feat/031-catalogo-ferragens` — RESPONDIDO 2026-12-05 ~02:59: sim, enviar; só dar o link.
  FEITO: PRs #49/#50 abertas.

## Ferragens (031)

- [x] RN01: limite de contagem de dobradiças — RESPONDIDO 2026-12-05 ~02:59: vale a elicitação, 2100mm.
  IMPLEMENTADO 2026-12-05 ~03:20: `dobradica.quantidade()` usa 2100 mm (4 até 2100, 5 acima); teste
  `test_031_catalogo_ferragens` atualizado (2001→4, 2100→4, 2101→5); elicitação v2 §6 e §8 alinhadas.
- [x] RN02: regra −15mm pode encurtar gavetas existentes em um passo nominal
  (ex.: 510mm úteis → 500→450mm) — RESPONDIDO 2026-12-05 ~02:59: aceito. Registrado.
- [ ] Blum bloqueado (3 modelos: CLIP top BLUMOTION 110°, TANDEM/MOVENTO 450,
  LEGRABOX pure 450) — precisa do login do Leonardo em e-services.blum.com.
  ATUALIZAÇÃO 2026-12-05 ~10:04: Leonardo fez login no Blum E-SERVICES via Google (e-mail do
  Google 10:04 confirmando o acesso) — os 3 downloads oficiais podem estar destravados agora;
  ao baixar, conferir a licença dos arquivos antes de entrar no repo.
  TENTATIVA 2026-12-05 16:45–16:48: sessão privada tentou baixar — NÃO CONSEGUIU: o navegador
  da sessão privada é só-leitura (sem clique, login ou download) e o portal aparece deslogado
  (sem a sessão leomxdj@gmail.com). Verificado: portal carrega, 5 tiles, sem tile CAD/CAM
  visível deslogado — o CAD provavelmente fica no Product Database após o login; diálogo de
  cookies Usercentrics presente. NADA baixado, nenhuma licença vista. Próximo passo: rodar no
  Chrome do Leonardo (via extensão), onde vive a sessão Google — precisa do OK dele.
  BAIXADO 2026-12-05 17:31–17:37 no Chrome dele (sessão Google ativa): 71B3550 CLIP top 110°
  STEP 1,3 MB; 760H4500S MOVENTO 450 40 kg ZIP 327 KB (2 STEPs, par espelhado esq/dir);
  770C45S0I LEGRABOX pure 450 ZIP 728 KB (9 STEPs). Cópias em
  `~/workspace/ferragens-downloads/blum-oficiais/`. Nenhuma licença exibida nas páginas de
  download; dentro dos STEPs não há texto de licença (só geometria).
  LICENÇA NEGADA 2026-12-05 17:58: Terms of Use do E-SERVICES v05/19 (lidos no portal logado)
  proíbem alterar, reproduzir, editar ou transferir os materiais (inclui dados CAD/CAM);
  licença não-exclusiva, não-transferível, não-sublicenciável, só para publicidade própria,
  revogável; desvio só com aprovação escrita da Blum. NADA entra no repo GPL — só medidas
  de referência, no padrão já usado com o modelo do 3D Warehouse.
  MEDIDO 2026-12-05 17:58 (cadquery/OCCT + trimesh; relatório
  `~/workspace/ferragens-downloads/blum-oficiais/MEDICOES.md`): caneco **Ø35,0/Ø34,8 — é
  Ø35 mesmo** (procedural usava 34,5 — bate); placa 57,0×22,0×3,2 exata; comprimento total
  80,731 exato; profundidade do caneco **12,7 mm** (procedural 13,5 — diverge −0,8 mm);
  braço procedural menor (9,25×12,0 vs ~9,9–15,6×16,76 medido); LEGRABOX lateral 177,7 mm
  de altura vs nominal C 193,0 (−15,3 mm, causa não determinada) e 443,52 mm vs 450 nominal.
  PONTO CENTRAL: a dobradiça real é um **mecanismo de 4 barras** (4 pivôs Ø2,5–3,0 + pino
  do amortecedor Ø2,475; elos 20,25/16,62/12,65/6,65 mm) — NÃO há "pino do caneco" nem
  "pino da placa" para copiar; o pino estimado do caneco está do lado errado (lado da
  placa, onde só há a borda R3). O erro de ~9 mm a 95° é inerente a colapsar um 4-barras
  num braço de 2 pinos e NÃO se corrige trocando constantes.
  DECISÃO 2026-12-05 18:06: Leonardo decidiu IMPLEMENTAR a cinemática do 4-barras com os valores medidos.
  FASE 1 2026-12-05 ~18:22: `quatro_barras.py` resolve o mecanismo (elos 20,25/16,62/12,65/6,65 mm;
  resíduo < 1e-9 em 0/45/95° e em todo o curso; ramo estável) + 8 testes puros; constantes corrigidas
  (copo 12,7 mm, braço 16,76 mm). FASE 2 2026-12-05 18:55: ligado ao `anim.py` (branch
  `feat/dobradica-4-barras`, sem merge/PR): 5 partes por dobradiça (placa+braço parados na lateral, copo
  com a folha, elo 2 e elo 3); calibração no armário (terra ±60°, centro do copo na âncora 22,5 mm, ramo
  pelo sentido em (u, v)); o erro do braço a 95° virou ~0 (era ~9 mm); teste Blender 031 em 5.2 e 5.3
  OK (95 checks cada); BOM continua 1 por dobradiça; Hettich inalterado; `blender_044` atualizado
  (contagem 3→5 partes). PENDENTE: o pedido de autorização escrita à Blum (rascunho em
  `~/workspace/ferragens-downloads/blum-oficiais/pedido-autorizacao-blum.md`, não enviado — destinatário
  a confirmar) e a decisão sobre MOVENTO/LEGRABOX (só medidos, nada no repo).
- [ ] Dobradiça genérica .skp: conversão via conversor online no navegador dele — CONVERTIDA 2026-12-05
  ~03:39 (Innerscene, OBJ+GLB, 11.607 tris; reescalada ×0.1 para 88,6×52,7×27,4 mm), MAS BLOQUEADA para
  entrar no repo: a verificação no Blender 5.2 (2026-12-05 ~06:15) mediu o caneco em **Ø21,3 mm** (cilindro
  real, 610 verts a r 10,64 mm, centro Y 42,1 / Z −14, X 9..19 mm), não Ø35 — e NÃO é erro de escala: a
  escala ×0.1 está certa (placa 52,7 mm, comprimento 88,6 mm, furos Ø~8–9 mm conferem; reescalar ×1,65 para
  o caneco chegar a Ø35 faria a dobradiça ter 146 mm e a placa 87 mm). O modelo do 3D Warehouse ("hinge",
  Men in Black) não é uma dobradiça Ø35 dimensionalmente correta — nenhum cilindro Ø35 existe na malha
  (os verts a r~17,5 mm são arcos soltos, não parede de caneco: cobertura angular 2×60°, sem círculo nas
  seções). Falta: outro modelo genérico Ø35 com caneco real (ou aceitar que a genérica fica no procedural;
  a RETA 110° já tem a Sensys 8645i no repo). Arquivos convertidos em
  `~/workspace/ferragens-downloads/convertidos/dobradica_generica_35.obj` + `.glb` (fora do repo).
- [ ] Dobradiça Blum CLIP top BLUMOTION 110° insert (Jony Flaer, 3D Warehouse) — VERIFICADA 2026-12-05
  ~12:30, **PASS no caneco: Ø34,4–34,8 mm** (tolerância ±1 mm de Ø35) — modelo realista, variante embutida.
  Arquivos em `~/workspace/ferragens-downloads/convertidos/blum_clip_top_110_insert.obj` (2.897.899 bytes,
  após corrigir a linha `mtllib` para o nome limpo)
  + `.mtl` + `.glb` (857.296 bytes); `.skp` original em
  `~/workspace/ferragens-downloads/sketchup/blum_clip_top_110_insert_jony_flaer.skp` (449.198 bytes).
  Escala CORRETA: 45,10 × 80,73 × 57,00 mm medidos no Blender 5.2.0 (importação headless), conferem com a
  página (81×45×57 mm, eixos permutados) — sem o erro 10× do modelo anterior. Caneco medido pelo mesmo
  método do bloqueado (RANSAC por seções): 10 seções Z=-11..-2 → Ø34,37–34,65 (média ~34,5); ajuste 3D do
  cilindro com eixo livre → Ø34,43 (resíduo mediano 0,15 mm, p90 0,34); arco oposto ao braço → Ø34,74–35,19.
  Copo modelado maciço (sem parede interna — não é oco); profundidade ~13,5 mm (boca Z≈0, fundo Z≈-15,2).
  **Eixo do copo inclinado ~12° em relação ao Z do modelo** (centro deriva de X=-3,4 a X=-0,9 entre Z=-11 e
  -2; ajuste 3D com eixo livre bem melhor que eixo fixo em Z: p90 0,34 vs 1,01) — a implementação precisa
  alinhar pelo eixo medido do copo, não pelo Z do arquivo. Partes NÃO separadas no exportado: OBJ tem 1
  grupo de malha (`mesh-0`, 7.992 tris) + 1 grupo de linhas (3.760 segmentos); GLB igual (2 meshes) — o
  visualizador dizia "3 partes", mas não há 3 objetos no arquivo; após weld, 457 fragmentos (as 3 massas são
  identificáveis: copo ~570+478 faces, braço ~928 faces, placa ~506 faces), e separar por partes soltas não
  dá 3 objetos limpos — exige separação manual/heuística no Blender, como previsto no desenho da articulada.
  Triângulos 7.992 — ACIMA do teto de 3.000 (como o par Quadro V6, 8.318); precisa dizimar antes de entrar
  no repo. Não é watertight. Outros cilindros: furos de parafuso da placa Ø3,8 (2×, Y=±22,7 mm, 45,4 mm
  entre si, Z=-14); cilindro Ø~13,1 em (X=-19,75, Y=-1,19) — provável amortecedor BLUMOTION; bosses Ø~8–10
  e Ø19,1 no braço. **Pinos (pino do copo / pino da placa) NÃO medidos** — não foi possível extrair do
  arquivo: malha única fundida, pinos internos ao mecanismo, e a busca RANSAC não achou cilindros pequenos
  com eixo perpendicular ao do copo na junção (só há cilindros de eixo Z); falta medir na separação manual
  das partes. Âncora do caneco não mensurável no modelo sozinho (não há porta — o addon posiciona o copo a
  22,5 mm da borda por construção); dados para a implementação: centro do copo em (X≈-2,2, Y≈-0,3) a
  meia-profundidade (Z≈-6, coords do OBJ), eixo inclinado ~12° de Z em direção a +X; placa 57×22×3,2 mm em
  Z -16..-12,8. Falta para entrar no repo: dizimar para ≤3.000 tris, separar copo/braço/placa, medir os
  pinos, alinhar a origem no centro do copo com o eixo corrigido, registrar em `ferragens.json`. NADA
  copiado para `caffmob_draw/assets/` nesta verificação.
  **LICENÇA — BLOQUEADO 2026-12-05 ~12:35 (não entra no repo):** o modelo é regido pela Trimble
  3D Warehouse General Model License (ToS §7; a página do modelo é JS e não devolveu o campo de
  licença por texto, então vale a licença-padrão — nenhuma licença por modelo foi inventada). A
  licença concede uso limitado, mundial, sem royalties, **não transferível e sem direito de
  sublicenciar**; usos autorizados: criar obras derivadas (dizimar/dividir ✓), incorporar a uma
  obra maior com conteúdo adicional substancial (o addon ✓) e distribuir Modelos/Obras/Derivadas a
  terceiros para fins comerciais. **Mas** o FAQ oficial (help.sketchup.com, atualizado
  2026-08-21) proíbe a transferência como item avulso: "As long as the models you downloaded
  from 3D Warehouse are not transferred or sold as stand-alone items" e classifica como
  "impermissible aggregation" incorporar os modelos num site/publicação para uso de terceiros
  ("You need the approval of each developer"). Entrar no repo publicaria os `.obj`/`.glb` como
  arquivos avulsos, baixáveis sozinhos, num repo GPL-3.0 — transferência avulsa + sublicenciamento
  GPL, ambos fora da licença. **Fase 1 PARADA por instrução da tarefa; nada dizimado/dividido
  para o repo; os arquivos ficam fora do repo em `~/workspace/ferragens-downloads/convertidos/`.**
  Opções para o Leonardo: (a) articular sobre a Sensys 8645i RETA 110° (já no repo, CC BY-ND
  4.0 — dividir a malha fundida e medir os pinos nela); (b) articular procedural em 3 partes com
  as medidas verificadas do Blum (caneco Ø34,5, placa 57×22×3,2, 45,10×80,73×57,00 mm), com os
  pinos estimados, não medidos; (c) pedir aprovação ao autor (Jony Flaer) para redistribuir; (d)
  manter a genérica no fallback procedural rígido.
  **DECISÃO 2026-12-05 ~12:34 (Leonardo, app Android): opção (b) — articular PROCEDURAL em 3 partes.**
- [x] Dobradiça articulada procedural em 3 partes (opção 2, decisão 12:34) — IMPLEMENTADO 2026-12-05
  ~13:14: só o caminho procedural (entradas `null` do registro: RETA_95, RETA_155 e a genérica) vira
  3 partes — placa parada na lateral (curso 0), copo girando com a folha, braço articulando entre os
  dois pinos (nível 2 do desenho: braço rígido fixo no pino da placa, apontando para o pino do copo).
  As malhas Hettich (Sensys/Quadro) continuam rígidas (1 objeto), sem tocar nos arquivos de malha do
  repo; nenhum arquivo do modelo Blum foi copiado para o repo (licença). Medidas: copo Ø34,5 × 13,5 mm
  de profundidade, placa 57×22×3,2 mm, braço 9,25×12 mm, do fundo do copo ao pino da placa (69,73 mm).
  **Pinos ESTIMADOS (não medidos — documentado em `dobradica.py`):** pino do copo a 5,25 mm da borda
  da folha (22,5 − 17,25), na boca do copo; pino da placa no centro da placa. A distância entre os
  pinos varia ao abrir (o pivô da folha fica na face da frente dela e o pino do copo gira num círculo
  de ~16 mm em torno dele): 56,35 mm fechada, 78,8 mm a 95° no pior sentido (ESQUERDA/FORA; 69,4 mm
  no outro) — por isso o braço entra até o fundo do copo e o erro fica todo na junta do copo: ~3,5 mm
  a 47,5° (dentro do copo) e ~9 mm a 95° (documentado, < 10 mm). Verificado: puro
  `test_031_dobradica_articulada` 9/9 + `test_031_catalogo_ferragens` + `test_031_malhas_usuario` +
  `test_044_direcao_armario` (73 testes, OK); `blender_031_dobradica_articulada` 52 checks OK no 5.2
  e no 5.3 (placa parada, copo com a folha, ponta da placa do braço imóvel < 1 mm, traseira espelhada,
  Hettich rígido, BOM 1 por dobradiça); regressão `blender_044` OK no 5.2 e no 5.3 (3 checks da
  traseira procedural atualizados para as 3 partes), `blender_026_parity`, `blender_045`,
  `blender_026_dobradica_lista_conversao_smoke`, `blender_031_malhas_usuario`, `blender_017_reabrir_smoke`,
  `blender_042_galeria_catalogo` OK nas duas versões; `check_api.py` OK (693 arquivos, 0 desconhecidos);
  ruff limpo nos arquivos alterados (28 erros pré-existentes no resto do pacote, confirmados no HEAD
  limpo); suíte pura 1951 testes, 8 falhas + 3 erros pré-existentes (mesmos do HEAD limpo: 3 módulos
  Blender-only sem `bpy` + 8 em bug_EI4W/door_core/i18n/library_categories/packaging/smoke_021).
  Pendente: teste na UI real (decisão 14 — cabe ao Leonardo); o ângulo do catálogo (110°/165°) continua
  sem alimentar o `curso_mm` (95°, item aberto conhecido).
- [x] Copiar as malhas convertidas para `caffmob_draw/assets/` e apontar o
  `ferragens.json` — RESPONDIDO 2026-12-05 ~02:59: entram no repo, com certeza. RESOLVIDO neste commit
  (assets/ferragens/ + NOTICE CC BY-ND 4.0; Quadro por lado, par OBJ+GLB junto).
- [ ] Dobradiça 110°/165° do catálogo não alimenta o `curso_mm` da abertura
  (sempre 95°) — fora do escopo até aqui.

## Galeria — 21 itens P3 — RESOLVIDOS (decisão nº 13, 2026-12-05 ~05:20 -03)

Implementação: relevo na malha da folha + dado de usinagem CNC (`caffmob_draw/armario_v2/relevo.py`),
índice 113/113. Verificação: `test_042_relevo` 26/26 puro; `blender_042_galeria_catalogo` OK no 5.2 e no 5.3
(malha medida na cena + usinagem no BOM); vizinhos 042_overlay_selecao, 043, 044, 047 OK no 5.2 e no 5.3;
check_api OK (693 arquivos); ruff limpo nos arquivos novos/alterados (3 erros pré-existentes em
`panel.py` 145/241 e `models_core.py` 302, confirmados no HEAD limpo); suíte pura 1979 testes, 10 falhas
pré-existentes (mesmas da linha de base). Hipóteses documentadas onde a tabela não dá número: fresa Ø12 mm,
rebaixo 5 mm (tabela 4–6), quadro 60 mm (tabela 45–80), almofada/colonial 70 mm (tabela 50–90), arco 50 mm.

- [x] Tampos Côncavo e Côncavo Rec (2) — arco côncavo R 600 mm no tampo em L (Rec: ombros retos de 100 mm);
  geometria em `pecas_avulsas.py`, pico medido 80,38 mm (cheio) / 34,31 mm (Rec).
- [x] Componentes pedra/metal (2) — Linear e Lateral com material PEDRA (cinza, rugosidade 0,4) ou METAL
  (metálico, rugosidade 0,25), por extenso no operador; material `CHAPA` segue o padrão da peça.
- [x] Componentes Curvo, Côncavo, Gav Curvo, Gav Côncavo (4) — faixa em arco (corda 600 mm, flecha 80 mm,
  R 601,25 mm), 100 mm de altura (300 mm nas de gaveta); curvo projeta +Y, côncavo −Y.
- [x] Frentes perfiladas (9) — Almofada, Fresada, Fresada 02, Colonial, Colonial 02, Colonial 03, Bicolor,
  Chanfrada, Country. Visual: malha do relevo na própria folha (PORTA/FRENTE_GAVETA), pivô da animação
  preservado — planos medidos na cena (ex.: Fresada −560/−555/−542 mm; volume 0,003221 m³ conferido).
  Técnico: usinagem `FRESA_RELEVO` (fresa 12 mm, profundidade 5 mm, quadro e percurso) na peça;
  Bicolor `CORTE_BICOLOR` + linha `MIOLO_BICOLOR` no BOM (miolo com material próprio, recuo 2 mm);
  Country `APLICACAO_RELEVO` + linha `SARRAFO_COUNTRY` (desenho Z/X/DIAGONAL). Colonial 02 arco simples,
  Colonial 03 arco "chapéu de gendarme" (dupla curva). Limitações registradas: relevo só em folha plana
  fina em Y (porta lateral do L e porta oblíqua diagonal ficam planas); chapa da Bicolor conta a folha
  inteira (o miolo é contado à parte); frente de gaveta com relevo não entra no BOM.
- [x] Inferiores côncavo (1) + Superiores côncavos (3) — `inferiores_concavo_900` + `sup_baixo/medio/alto_concavo_600`
  (alturas 400/700/1050 mm), carcaça com arco côncavo (raio 250 mm, travado em `min(largura, right_width) −
  profundidade − 20`, mín. 50 mm) e porta curva em setor anular; porta medida na cena (y_max 0,250 m).

## Arrastar de porta — 7 gaps (GAP-ARRASTE-01…07) — RESOLVIDOS (2026-12-06)

Elicitação: `_reversa_forward/elicitacao-requisitos-completa-cline.md` §3. Branch
`fix/arrastar-porta-gaps` (a partir da master `7647ddba`, 1.44.1), commit `2651d049`,
push feito, sem PR/merge. O arraste agora REUSA o mecanismo da janela (o modal de
colocação `_PlaceWallObjectBase`): raycast → `update_snap` → `hit_location` →
`local.x` (+ snap e detecção de parede) — nada de caminho matemático paralelo; o
helper comum extraído foi `parede_mais_proxima_xy` (`operators/doors_windows.py`),
que o `find_nearest_wall_to_cursor` passou a usar.

- [x] GAP-01 (a porta não seguia o mouse): `_posicao_pelo_mouse` (`openings/ops.py`)
  intersectava o plano x=0 e lia `local.x` (identicamente zero). Agora chama o
  `update_snap` real e lê o `local.x` do impacto (`_x_do_hit`); x preso ao
  comprimento, em múltiplos de 5 mm. Prova: `blender_039_arraste` (a porta vai a
  3,0 m) + ensaio ao vivo MCP (vai a 2,985 m — 1 pixel na vista).
- [x] GAP-02 (o Esc não voltava): guardava o X do Cursor 3D; agora guarda
  `_inicio_x`/`_parede_inicio`/`_espessura_inicio` no `invoke` e restaura no
  cancelamento (`_sair`). Prova: 039 (Esc e botão direito voltam a 1,5 m) + MCP.
- [x] GAP-03 (sem arraste direto pela maçaneta): atalho LEFTMOUSE CLICK_DRAG na
  3D View (`register()` em `openings/ops.py`, com dedup); o `invoke` só entra no
  modal quando o raio acerta a folha (`_acertou_a_folha`), fora dela devolve
  PASS_THROUGH (a seleção por caixa do Blender continua valendo); no arraste o
  PRESS não confirma, só o RELEASE. O G do Blender NÃO foi sequestrado.
  Achado do ensaio ao vivo: `_acertou_a_folha` passava as coordenadas da janela
  (`mouse_x/y`) ao `region_2d_to_origin_3d`, que espera coordenadas da região —
  com a região em y=97 o raio saía ~97 px acima e errava a folha; agora usa
  `mouse_region_x/y` (mesmo commit). Limite honesto: um arraste de caixa que
  comece exatamente sobre a folha de uma porta já selecionada vira arraste de
  porta em vez de seleção por caixa.
- [x] GAP-04 (sem troca de parede): o MOUSEMOVE re-hospeda a abertura na parede
  sob o mouse (`_parede_sob_mouse` + `_trocar_de_parede`: reparent, location.x do
  impacto, Dim Y = espessura da parede nova, `cut_wall` reutiliza a caixa
  `Corte_<uid8>` — o cortador não duplica); o vão da parede antiga fecha (o
  boolean sai); sem parede válida a porta fica onde está; o Esc volta a porta
  para a parede de antes. Prova: 039 (volumes) + MCP.
- [x] GAP-05 (cabeçalho só com a distância do início): mostra as duas distâncias
  (`3000 mm do início | 1200 mm do fim`) e aceita digitar o valor exato durante
  o arraste (PlacementMixin: OFFSET_X padrão, TAB alterna para OFFSET_RIGHT,
  prévia ao vivo, Enter aplica). Prova: 039 (digitação "1500" → 1,5 m; "500" do
  fim → 3,7 m).
- [x] GAP-06 (o modal não tinha teste): `tests/blender_039_arraste.py` alimenta o
  modal real com eventos sintéticos (padrão 047): 49 checagens (8 do handler +
  41 do modal) OK em 5.2.0 e 5.3.0. Prova com git stash: 27 FALHAS no código
  antigo (GAP-01: a porta fica em 1,5; GAP-02: o Esc põe x=0,0; digitação não
  funciona) e 0 no novo.
- [x] GAP-07 (overlay): ao entrar no modal o conjunto fica destacado em laranja
  (`component_overlay.definir_destaque_forcado` + `_destaque_forcado`); sai ao
  confirmar ou cancelar. O visual (desenho por GPU) só se confirma na UI real.
- [x] Ensaio ao vivo via MCP (adendo do Leonardo, 2026-12-06): a skill enviada
  NÃO traz o addon servidor (só SKILL.md) — escrevi um servidor MCP mínimo
  (`_reversa_forward/teste-ui-real/servidor_mcp_minimo.py`, ~60 linhas, TCP
  127.0.0.1:9877, JSON + byte nulo, execução na thread principal por timer; a
  thread do socket nunca toca `bpy`). O ensaio (`ensaio_mcp_arraste.py`,
  `driver_mcp_arraste.py`) sobe o Blender 5.2.0 com janela (Xvfb), registra o
  addon e guia o modal real com o raio de verdade: **20/20 OK em duas voltas**
  (`evidencia_mcp_arraste.json`). Dois bugs o ensaio achou e o commit corrige:
  o das coordenadas da janela (acima) e o do driver que órfã o Blender
  (`terminate()` só no xvfb-run deixava o Blender com a porta 9877 — a volta
  seguinte falava com o Blender velho; agora mata o grupo de processos e
  recusa rodar com a porta ocupada). Limite honesto: o operador do Blender não
  se instancia direto por Python (TypeError provado) — o ensaio usa os métodos
  emprestados (padrão 047/039) com o contexto vivo; só o registo no
  `window_manager` fica por conta de um stub. E NÃO há xdotool aqui — o mouse
  de verdade (mover/clicar/soltar com a mão) continua sendo só o Leonardo.
- [ ] Manual (só o Leonardo, na UI real): mouse de verdade arrastando a porta;
  gesto da maçaneta (CLICK_DRAG sobre a folha); troca de parede soltando sobre
  outra parede; digitação do valor exato + TAB; Esc e botão direito; contorno
  laranja do conjunto ao entrar no modal.

## Servidor MCP embutido (decisão do Leonardo, 2026-12-06)

- [x] Servidor MCP dentro do addon, branch `feat/mcp-server-incluso` (a partir da master `7647ddba`,
  1.44.1), commit `4ce8479c`, push feito, sem PR/merge. Protocolo da skill mcp-blender v2 escrito do zero (licença limpa, GPL-3.0):
  TCP 127.0.0.1, porta padrão 9877, JSON + byte nulo, resposta `{"status": "ok", "result": {},
  "stdout": ""}`. Módulo `caffmob_draw/mcp_server/` (`protocolo.py` puro, `servidor.py`,
  `__init__.py` com o modelo de segurança no docstring).
- [x] DESLIGADO POR PADRÃO (opt-in): toggle "Servidor MCP" + porta nas preferências do addon
  (`Edit → Preferences → Add-ons → CAFFMob Draw`, caixa "Servidor MCP"); liga/desliga no toggle,
  troca de porta reinicia, `unregister()` sempre para o servidor. Execução no thread principal
  (thread daemon do socket + fila + `bpy.app.timers`); erro de um comando vira resposta de erro
  sem derrubar o servidor; helper `recarregar_addon()` (sys.path + reload + register, agendado
  por timer, cliente reconecta depois).
- [x] Testes: puros `tests/test_081_mcp_protocolo.py` (15/15); Blender
  `tests/blender_081_mcp_servidor.py` (27 checagens OK em 5.2.0 e 5.3.0: nasce desligado, só
  escuta em 127.0.0.1, execute cria o cubo e devolve o nome, erro não derruba, tipo desconhecido,
  lote, API, toggle, porta fechada recusa). Ruff limpo; check_api OK.
- [x] Expansão (pedido do Leonardo, 2026-12-06): o servidor ENTENDE o addon — catálogo de 14
  ferramentas em `caffmob_draw/mcp_server/ferramentas.py` (`criar_parede`, `editar_parede`,
  `listar_paredes`, `inserir_porta`, `inserir_janela`, `arrastar_porta`, `inverter_sentido_porta`,
  `listar_aberturas`, `listar_materiais`, `ler_material`, `aplicar_material`, `listar_armarios`,
  `listar_modelos_armario`, `inserir_armario`), cada uma com descrição em PT-BR, esquema JSON e
  handler que chama o código real do addon. Protocolo estendido (mesmo framing JSON + byte nulo):
  `{"type": "tools/list"}` devolve o catálogo + instruções (PT-BR e EN: para qualquer operação do
  addon o cliente USA OBRIGATORIAMENTE as ferramentas; o `execute` só vale para Python fora do
  addon); `{"type": "tools/call", "name": "...", "arguments": {...}}` executa. O `execute`
  continua como está (compatibilidade com a skill mcp-blender).
- [x] Entrega B: o campo da porta fica NA MESMA LINHA do toggle "Servidor MCP" nas preferências
  (uma `row` só); a porta continua só editável com o servidor ligado e a troca com ele ligado
  continua reiniciando o servidor. Prova: teste puro de layout (`test_082`) + funcional no
  Blender (`blender_082`, §10).
- [x] Bug do addon achado pela expansão e corrigido no mesmo commit
  (`caffmob_draw/openings/transfer_core.py`): `destination` lia End Height 0 como altura literal
  do fim da parede e recusava a transferência de porta ("A região é mais alta que a parede") em
  qualquer parede plana criada pelo addon — 0 == plana é a convenção do operador de parede
  (`operators/walls.py`). Agora 0/None é plano; inclinação de verdade continua recusando porta
  alta no fim baixo. Prova: `tests/test_083_transferencia_parede_plana.py` (5/5) + a troca de
  parede do `blender_082`.
- [x] Testes da expansão: puros `tests/test_082_mcp_ferramentas.py` (16/16: registro, esquemas,
  erros, layout da entrega B) + `test_083` (5/5); Blender `tests/blender_082_mcp_ferramentas.py`
  (51 checagens OK em 5.2.0 e 5.3.0: tools/list, parede, porta com vão cortado e folha montada,
  arraste, inversão, troca de parede, janela, materiais, armário, erros claros, toggle/porta).
  Prova com `git stash`: sem a implementação os testes puros falham (2 falhas + 1 erro) e o
  Blender falha desde o `tools/list`. Suíte pura: 1998 testes (1977 + 21 novos), mesmas 13
  falhas pré-existentes do baseline limpo (nomes idênticos), zero regressão. Ruff limpo;
  check_api OK. Commit novo na mesma branch `feat/mcp-server-incluso`, push feito, sem PR/merge.
- [ ] Pendências da expansão (não inventadas nesta rodada): fluxos modais interativos que precisam
  de mouse (colocação/arraste com raycast, "Mover para outra parede" com prévia) ficam fora do
  catálogo; `aplicar_material` no armário v2 recusa com erro claro (o armário v2 não tem papéis
  de acabamento do `customize/finish` — o acabamento dele é outro sistema, por spec/rebuild);
  medidas/cutlist ainda não expostas como ferramenta.
- [ ] Manual (só o Leonardo, na UI real): ligar o toggle nas preferências, conectar um cliente
  MCP de verdade na porta 9877 (ex.: a skill mcp-blender), executar um comando e desligar;
  confirmar que o servidor não liga sozinho ao abrir o Blender.
- [ ] Manual (só o Leonardo, na UI real): confirmar que o campo da porta aparece AO LADO do
  toggle "Servidor MCP" nas preferências; e que um cliente MCP usa as ferramentas do addon
  (ex.: `tools/list` → `criar_parede` → `inserir_porta`) em vez do `execute` cru.

## Testes manuais — só o Leonardo pode fazer (headless não cobre)

RESPONDIDO 2026-12-05 ~02:59: sim, pode ser a qualquer momento — aguardando ele.

- [ ] Ctrl+Shift+I real (aberturas + armário).
- [ ] Mouse real: hover/clique no overlay.
- [ ] Diálogo "Escolher direção…" na UI.
- [ ] LED no Eevee Next/Cycles.
- [ ] Sincronização do editor via timer modal na UI real (~1s).
- [ ] Comportamento real de tocar a porta.
- [ ] "Adicionar gaveta" 2 cliques seguidos no menu, sem re-selecionar a raiz (o poll do operador exige a
  raiz ativa; headless o ativo é limpo pelo despacho do operador — igual no bloco antigo — e o ensaio reativa
  a raiz; confirmar se na UI real o 2º clique funciona direto).

## Editor de armário — branch `fix/editor-porta-aereo` (itens 1–5, 2026-12-06, sem PR/merge)

5 commits, um por item, sobre o master `c3fdd0eb`. Verificação do conjunto: ruff limpo nos arquivos
tocados (27 erros pré-existentes em `caffmob_draw/` fora do escopo); `check_api.py` OK; suíte pura
2012 testes com as mesmas 8 falhas + 3 erros do baseline limpo (provado com `git stash`); testes
Blender novos 048/049/050/051/052 + vizinhos 039/044/046/047 em 5.2 e 5.3.

- [x] Item 1 — folha apagada volta ao ligar a porta ou mudar as folhas (`63936168`). Causa: uid
  posicional (`raiz/PAPEL/índice`) — ao ligar a porta com 2 folhas, a "Porta 1" recriada herdava o uid
  da apagada e o Gerar a apagava na hora. Correção: `ops.restaurar_portas_apagadas` limpa `removida`
  dos ajustes PORTA só na ação explícita (ligar `porta_ativa` ou mudar `porta_folhas`); apagar sem
  mudar continua apagado (1ee0d56 preservado). Teste 048 (20 checks).
- [x] Item 2 — arrastar o aéreo grudado na parede (`addf0f26`). Modal gruda o armário v2 na parede mais
  perto do mouse (inclusive no preview), troca de parede sem soltar, trava/desliza no obstáculo, cabeçalho
  com as 4 cotas, overlay GPU com 4 linhas de cota; sem afastamento por padrão; botão direito em cima do
  armário abre o diálogo de afastamento com parser de unidade ("50" = 50 mm, "50 mm", "5 cm", "0,05 m",
  "0.05 m", "0,5 dm"). Testes 049 (23 checks) + 084 puro (14 testes).
- [x] Item 3 — duplicata de prateleira fora do editor nasce junto à original (`a68719e7`). Causa: a
  cópia no lugar (delta ~0) caía em `vaos.duplicar` sem distância — meio do maior vão livre (642,5 mm,
  "uma mais em cima"). Correção: cópia no lugar nasce junto à original com a folga mínima (20 mm); sem
  lugar, recusa com aviso em vez de teleportar. Teste 050. Efeito colateral corrigido na verificação
  final: o cenário "duplicata sem espaço" do 047 usava prateleiras a 100/200/300 — com a regra nova a
  cópia cabia à esquerda da original (100 mm livres) e era adotada; o cenário passou a usar 50/150/250,
  sem 95 mm livres de nenhum lado (VAO_LIVRE_MINIMO 80 + 15 de espessura), e a intenção (recusa sem
  espaço) fica (commit `77c92bb4`).
- [x] Item 4 — inverter a folha troca só o lado, o sentido se mantém (`8c5225f1`). Causa:
  `direcao.inverter_chave` trocava o lado E o sentido (FORA_ESQ → DENTRO_DIR) — a porta passava a abrir
  para dentro; o inverter das aberturas (`openings/direcao.py`) já trocava só o lado, e o docstring do
  operador diz o mesmo. Correção: `inverter_chave` troca só o lado (FORA_ESQ ↔ FORA_DIR); com ALTERNADA
  não há um lado só para inverter — avisa e não altera nada (antes virava só o sentido). Testes 051
  (29 checks; falha no código antigo com 10 falhas) e 044/test_044 atualizados para a nova semântica.
- [x] Item 5 — prateleira rotacionada e editada fora some (`77c92bb4`). Causa (sonda 052c): a peça
  rodada sai do mapa de chapas legíveis e o sync a via sem principal; `_objeto_da_peca_existe` exigia o
  nome do spec ("Prateleira"), mas a segunda prateleira se chama "Prateleira.001" — a peça parecia
  apagada e o sync adotava a remoção dela (a divisão saía do spec); mesmo sobrevivendo, o giro era
  ignorado e o Gerar desfazia o trabalho. Correção: a existência casa por uid/origem, sem o nome; a
  tábua rodada 90° troca de eixo na sincronização (`_girar_externo`, o Girar/Rotacionar do editor,
  decisão 12: uid, tipo e espessura ficam; posição lida da tábua, na grade de 5 mm, conferida com
  `_conferir_lugar`). O comprimento da divisória é o do modelo (como no Rotacionar): com outra
  prateleira no vão, ela vai até a próxima prateleira; sem outra, atravessa o vão inteiro. A inclinação
  pequena (0,26 rad, 046) não gira, e a peça apagada de verdade continua sendo adotada como remoção.
  Teste 052 (13 checks; falha no código antigo com 10 falhas).

Pendente — só o Leonardo confirma na UI real (mouse de verdade): item 2 (grudar na parede, troca de
parede sem soltar, travar no obstáculo, as 4 cotas no cabeçalho e as linhas de cota do overlay GPU,
botão direito e afastamento); item 4 (Ctrl+Shift+I / botão "Inverter folha" numa porta real, o arco do
overlay apontando para fora depois de inverter); item 5 (rodar a prateleira na viewport, ajustar as
pontas no Edit Mode, abrir o editor e ver a divisória no lugar); item 1 (apagar a folha no editor,
porta off, 2 folhas + porta on, ver as 2 folhas); item 3 (duplicar a prateleira na vista 3D, abrir o
editor, ver a terceira junto à original).

## Update 1.44.1 → 1.45.0 + boas-vindas (2026-12-06, branch fix/editor-porta-aereo, push 4de1c266)
- [x] Erro 1 — `cannot import name 'parede_mais_proxima_xy' from '...operators.doors_windows'` (`46fd1f7d`). Causa: a lista manual de hot-reload do `__init__.py` cobria só 50 dos 700 módulos e tinha 18 nomes errados (ex.: `"doors_windows"` em vez de `operators.doors_windows`); no update com o addon habilitado o `__init__.py` novo era re-executado com os submódulos velhos em `sys.modules` (estado misto provado: V2/V3 com `bl_info (1, 45, 0)` e `doors_windows` sem o nome; V6 com o ImportError exato). Correção: `caffmob_draw/recarregar.py` — `recarregar_submodulos()` varre tudo o que está carregado sob o pacote, em duas passadas (a segunda resolve os `from` que apontaram para irmãos velhos), sem abortar num módulo com erro. Prova depois: V2/V3 `doors_windows` com o nome e versão (1, 46, 0); V4 `reload: OK` + `register: OK`; teste Blender 087 (587 módulos recarregados, 0 falhas, funções recriadas) em 5.2 e 5.3. V5 (`reset_all` + enable) continua falhando — provado ser limitação pré-existente do Blender (o controle com a 1.44.1 pura também falha, `already registered as a subclass 'BTM_PG_Part'`); não é o caminho do update pelas Preferências.
- [x] Erro 2 — `translations message cache already contains some data for addon '...data.i18n'` (`86481f2c`). Causa: `register()` sem `unregister()` correspondente no caminho de reload registrava as traduções duas vezes (reproduzido em V4, `ValueError` exato). Correção: `register()` desregistra antes de registrar e `unregister()` tolera já estar desregistrado. Prova: teste Blender 086 (register 2×, unregister + register, unregister 2×, tudo sem erro) em 5.2 e 5.3.
- [x] Boas-vindas por versão (`4de1c266`). Na primeira abertura do Blender após instalar/atualizar, a tela inicial (030) abre com "Bem-vindo à versão X" + as novidades (seção do CHANGELOG do pacote, ou o resumo embutido em `onboarding/state.py` — o pacote instalado não carrega o CHANGELOG.md da raiz). A versão vista fica na preferência `versao_boas_vindas`; depois de exibida, não repete. Testes: puro 085 (decisão, extração de seção, novidades) e Blender 085 (decisão + gravação + operador registrado) em 5.2 e 5.3.
- Verificação: ruff limpo em `caffmob_draw/`; `check_api.py` OK; suíte pura sem regressão vs baseline limpo (77c92bb4): 8 falhas idênticas nos dois lados (i18n coverage, cabecalho, library categories, door_core, smoke_021, packaging) + 3 erros de loader pré-existentes (017 build/corredica, 029 vaos); os 2 erros de packaging do baseline eram artefato do worktree temporário (passam na worktree principal). Vizinhos 039, 048–052, 081/082 OK em 5.2.

Pendente — só o Leonardo confirma na UI real: atualizar 1.44.1 → 1.45.0 (ou a próxima) pelas Preferências com o addon habilitado e ver que não aparece mais nenhum dos dois erros; abrir o Blender após atualizar e ver as boas-vindas com as novidades da versão.
- [ ] ITEM D — thumbnails 3D reais na lista de armários (prioridade alta; pedido 2026-12-06). Investigar primeiro como as thumbnails são geradas hoje.
- [ ] ITEM E — nichos (feature 032) na lista de armários, com thumbnail 3D real (pedido 2026-12-06).

## Miniaturas 3D + nichos na lista (2026-12-06, branch fix/editor-porta-aereo, push 40f3f28e)
- [x] ITEM D — miniaturas 3D reais na lista de armários (`c4ea55e6`). A grade desenhava a frente em traço 2D (`draw._draw_model_front` + `models_core.thumb_shapes`; todo MODEL/PRESET tinha `thumb_file: ""`). Agora `library_panel/thumbs_render.py` monta o modelo pelo mesmo código que o insere (`galeria_v2.inserir`), numa cena temporária, e renderiza em Workbench (MatCap, 256 px, PNG com transparência) — a mesma técnica de `catalog/render_thumbnails.py`, que só servia o catálogo herdado e nunca era chamada. Leve: um PNG por modelo, gerado uma vez, no cache do usuário (`extension_path_user`, pasta `thumbnails`, fora do pacote); a lista só lê o cache (`thumb_file`) e o que falta entra numa fila (um render por vez, fora do desenho, via timer); o traço 2D fica como reserva até o PNG existir. Prova: teste 088 (balcão 1P, aéreo 2P, torre — PNG 256×256, alfa 44%/49%/18%, 31–65 cores distintas, lista resolve o `thumb_file`) em 5.2 e 5.3. Vizinhos 030, 032, 039, 081, 082 OK em 5.2.
- [x] ITEM E — nichos na lista de armários (`40f3f28e`). Só a ilha vazada com LED existia como nicho no catálogo; o painel deixava virar qualquer armário em nicho, mas não havia preset de nicho na lista. Três presets novos em `data/library_models.json` (nicho_600 sem LED; nicho_led_600 e nicho_led_800 com LED; BASE, sem portas, estrutura `coz_inferior_divisoria`, COZ): entram na lista pelo mesmo caminho dos armários e ganham miniatura 3D pelo pipeline do D (o nicho monta com o sistema LED — perfil, difusor e Area Light). Contagem: 89 → 92 armários (COZ 82 → 85); o índice das 9 abas segue 113 (transcrição da spec, não tocado). Prova: teste 089 (nichos nos modelos COZ e na lista, montam sem portas, LED com difusor+luz, miniatura 256×256 com alfa 51%/51%/62%) em 5.2 e 5.3; teste 042 (puro e Blender) atualizado para 92/85. Limite honesto: o difusor não aparece colorido na miniatura — o render é Workbench MatCap (cinza, como o do catálogo) e a fita fica no rasgo inferior da prateleira, oculta da vista 3/4 de cima; o LED é provado na cena montada, não pela cor do PNG.
- Verificação D+E: ruff limpo nos arquivos novos (o único erro em `draw.py` é um lambda pré-existente, linha 213, não tocado); `check_api.py` OK; suíte pura sem regressão vs o estado com A/B/C (8 falhas + 3 erros idênticos, todos pré-existentes).

Pendente — só o Leonardo confirma na UI real: abrir a biblioteca e ver as miniaturas 3D dos armários (a primeira abertura gera o cache aos poucos, um modelo por vez, com o traço 2D até cada PNG existir); ver os 3 nichos na lista "Armários" e inserir um nicho com LED para conferir o sistema LED na cena.

## Texturas sem sentido — auditoria e remoção (2026-12-06, branch fix/texturas-sem-sentido, base master f113af6c/1.46.0)
- [x] Auditoria do catálogo embarcado (`caffmob_draw/textures/catalog.json` + thumbs): 1209 itens, 12 fabricantes, todos os thumbs presentes no disco, nenhum órfão. PBR (`caffmob_draw/pbr/`, 26 texturas ambientCG CC0) validado sem problemas — não é do Promob e não teve remoção.
- [x] REMOVIDOS 145 itens (1209 → 1064): 144 cópias exatas — mesma coleção, mesmo sha256 do arquivo cheio, mesmo nome-base (só o sufixo " 2"/" 3"/" ok" difere), thumb byte-idêntico ao item mantido — e a base `floraplac/texturizado/ok-metallon` ("ok METALLON": nome de metal, thumb marrom chapada de 1 KB, sem textura nem brilho metálico; a cópia "ok METALLON 2" está entre as 144). Nenhum dos 145 ids era referenciado fora do catálogo/thumbs (grep no repo). Prova visual: thumbs Berneck Alumi (3, metal escovado de verdade), PBR alumínio escovado/anodizado, cobre e metal champagne conferidos por imagem — conteúdo certo, mantidos.
- [x] Testes ajustados só onde cobriam a contagem removida: `test_build_textures` (1209 fixo → sincronia catálogo↔thumbs) e `blender_texture_grid` (1209 fixo e 14 fixo na coleção arauco/colecao-realce → lidos do arquivo). Teste novo `test_090_texturas_sem_duplicata` (4 checks: sem cópia exata, thumbs existem, ok-metallon fora, sem id repetido) — falha no catálogo antigo (2 falhas, prova com git stash). Verificação: ruff limpo nos arquivos novos (os 8 erros em `blender_texture_grid.py` e 2 em `test_build_textures.py` são pré-existentes, provados com stash); `check_api.py` OK; suíte pura sem regressão vs baseline limpo (8 falhas + 3 erros idênticos nos dois lados); Blender 014_image_material, 071_promob e texture_grid OK em 5.2 e 5.3.
- [ ] DUVIDOSAS — não removidas, decisão do Leonardo: (1) 18 nomes com "ok" (artefato de importação, conteúdo conferido certo onde visto — ex.: `ok COTTON` é tecido de verdade, `ok PRETO NATURA` é preto chapado como o nome diz): `berneck/linha-play/frame-ok`, `floraplac/natura/acai-wood2-ok`, `floraplac/soft/ok-cotton` (+ horizontal/vertical), `ok-merino` (+ horiz./vert.), `tesselati-ok` (+ horiz./vert.), `floraplac/texturizado/bra-nor-ok`, `branco-aspro-ok`, `ok-fendi`, `ok-preto-natura`, `floraplac/unique/ok-cement`, `ok-durango`, `ok-oxid-corten` — candidatos a RENOMEAR, não a remover. (2) Variantes legítimas com a mesma imagem (não são duplicata): MDF vs MDP Eucatex, acabamentos chess/matt da mesma cor Arauco, horizontal/vertical Floraplac, e o branco `guararapes/colors/maxi-branco` = `sudati/unicolores/branco` (mesmo branco vendido por duas marcas). (3) `guararapes/comfort/tecido` ("Tecido", branco chapado — nome genérico, conteúdo plausível). (4) `casar()` nunca devolve `aluminio-anodizado` para "Alumínio anodizado" (as palavras dele são só `['anodizado']`) — falha do casamento, não da textura; correção futura é incluir 'aluminio' nas palavras dele.
- Limite honesto: o catálogo é gerado de `fabrica/` (pasta do titular, fora do repo) por `catalog_core.build_catalog` — se regenerar de lá, as duplicatas voltam; a limpeza definitiva é apagar os arquivos `*_2.jpg` no `fabrica/`. Os arquivos cheios (.jpg) não estão no repo (baixados do MOBI); só os thumbs foram conferidos por imagem.

Pendente — só o Leonardo confirma na UI real: abrir a biblioteca de texturas e ver que não há mais "X 2"/"X 3"/"X ok" repetidos nem o "ok METALLON"; e decidir sobre os 18 nomes com "ok" (renomear ou manter).

## Porta da biblioteca na parede — arraste com altura, corte e direção (2026-12-06, branch fix/arrastar-parede-espessura, base master f113af6c/1.46.0)
- Vídeo do Leonardo (NOSSA CASA.blend, 1.45.0, 32 s): a porta "Porta de giro lisa" da biblioteca era solta no piso e terminava flutuando no meio do cômodo, girada, sem corte na parede; a barra de status mostrava as teclas do Move nativo (G). Fluxo provado: **era o G nativo** — a soltura da biblioteca (`library_insert_model`, ramo DOOR/WINDOW em `library_panel/popover.py`) criava uma raiz solta no cursor (sem pai na parede, sem flag, sem `cut_wall`, rotação 0, espessura fixa 0,15), então o poll do `door_arrastar` falhava e o CLICK_DRAG caía no transform nativo. O modal em si só movia X (nunca Z). As 4 queixas reproduzidas headless antes da correção (probe 090, depois apagado).
- [x] Q1 — cima/baixo no arraste: o modal da porta agora move a base em altura com deslocamento da pegada (a porta não pula para a altura do mouse ao agarrar), preso a [0, pé-direito − altura da porta], snap 5 mm; cabeçalho mostra "base NNN mm"; TAB alterna início → fim → base e digitar "400" põe a base a 400 mm (`TypingTarget.OFFSET_Z`, "Altura da base"); Esc restaura x e z. O snap não fura o teto: o arredondamento para cima é travado no limite (o teto pode não cair na grade de 5 mm).
- [x] Q2 — o corte acompanha a porta: soltar porta/janela da biblioteca a até 0,3 m de uma parede hospeda nela (`hospedar_abertura_na_parede` em `operators/doors_windows.py`: pai, x local travado, y=0, z do peitoril, rotação local 0, flag `IS_ENTRY_DOOR_BP`/`IS_WINDOW_BP`, `cut_wall`); a parede perde o volume do vão (2,25 → 2,0 m³ no teste). O modal também hospeda a porta solta ao agarrar quando há parede a 0,3 m; longe de qualquer parede o evento passa adiante e o G nativo continua valendo.
- [x] Q3 — direção da parede: a porta hospedada herda a rotação da parede (local 0, mundo 90° na parede girada); a janela fica na altura do peitoril do modelo.
- [x] Q4 — dentro da espessura: a porta hospedada fica com y local 0 (dentro da espessura da parede hospedeira) e o modal não deixa sair dela — o arraste só muda x e z; `dims_do_vao` agora lê as medidas guardadas da porta (`btm_opening_w`/`btm_opening_h`) e a espessura da parede hospedeira (antes: padrão fixo 0,8 × 0,15 × 2,1 — errado para a porta do vídeo, 800 × 196 × 2157 mm).
- [x] Mesmo defeito no aéreo (o "armário" do vídeo): o arraste do aéreo (`move_over/ops_aereo.py`) também só movia em x — agora move em altura com a mesma pegada e os mesmos limites (teto da cena, não só a altura da parede), inclusive na troca de parede sem soltar; obstáculos calculados na altura-alvo.
- [x] Tooltip zerado: o aviso de medidas dizia "L 0 × A 0 × P 0" porque a raiz da biblioteca é um Empty; `selection/editing.py:get_dimension` agora devolve `dims_do_vao` para porta/janela da biblioteca (0,8 × 2,1 × 0,15 no teste).
- Achado no caminho (corrigido junto): o teto do aéreo vinha do pé-direito da cena (2,4384 m = 8 pés, do contrato semeado), não da altura da parede (2,5 m) — a base máxima do aéreo de 0,8 m é 1,6384 m, não 1,7 m; o teste 049 trava isso. O `guard.clamp` foi provado inocente (permite 1,4 → 1,7 direto).
- Verificação: ruff limpo nos 9 arquivos; `check_api.py` OK (702 arquivos); suíte pura sem regressão vs baseline limpo com git stash (2024 testes, 8 falhas + 4 erros idênticos nos dois lados, todos pré-existentes); teste novo `blender_090_porta_na_parede.py` (36 checagens) OK em 5.2 e 5.3; 039 (49) e 049 (31, com a seção Z nova) OK em 5.2 e 5.3; vizinhos 067/081/082 OK em 5.2 e 5.3. GAP-01…07 da PR #55 intactos (039 verde, sem mudança de comportamento em x).

Pendente — só o Leonardo confirma na UI real: soltar a porta da biblioteca perto de uma parede e ver que ela gruda nela (alinhada, com o corte aberto), arrastar a folha com o mouse de verdade para cima/baixo dentro dos limites, trocar de parede sem soltar, digitar a altura com TAB, Esc, e o contorno laranja (GPU não testável headless); o trade-off do box-select sobre a folha (PR #55) segue valendo.

## Preview da galeria contaminado — RESET por render (2026-12-07, branch fix/galeria-preview-contaminado, base master 62eb8b3e/1.46.1)
- Relato do Leonardo (2026-12-07 09:54 -03): na galeria, os primeiros armários estavam ok, mas ao rolar os previews iam ficando parecendo um "T" — o preview de outro armário dentro dele. Diagnóstico dele (correto): faltava um RESET por armário.
- Causa provada: `galeria_v2.inserir` monta o armário na coleção `Marcenaria`, que `layers._get_or_create_child` reutiliza pelo nome em `bpy.data.collections` — a cena temporária do render era apagada, mas a coleção órfã sobrevivia com os armários dos renders anteriores. Sonda headless: renderizar balcão, torre e aéreo em sequência acumulava 11 → 34 → 49 objetos na `Marcenaria`; o PNG do aéreo saía com alfa 65% (era ~49% sozinho) e mostrava a torre saindo por baixo dele — o "T". A chave do cache (`<modelo_id>.png`) estava certa; a contaminação era na cena do render, não no cache.
- [x] RESET (`library_panel/thumbs_render.py`): `_isolar_armario` move só o armário deste modelo (raiz + descendentes) para uma coleção própria `_caffmob_miniatura` e desvincula a `Marcenaria` compartilhada da cena temporária antes de renderizar; `_descartar_miniatura` apaga no `finally` o armário temporário, a coleção própria e a câmera (só apaga objeto que está exclusivamente na coleção própria — nunca toca em objeto de outra coleção). A cena principal não é alterada: com um balcão nela, o preview da torre sai pixel-idêntico ao sozinho e o balcão segue intacto (11 objetos).
- [x] Teste novo `blender_091_miniatura_isolada.py` (25 checagens): sequência balcão/torre/aéreo (alfa 44/17/49% — os valores sozinhos do 088), `Marcenaria` vazia após cada render, nenhuma peça/câmera órfã, só a cena principal, lista resolve o thumb certo, e o caso da cena principal (PNG idêntico, balcão intacto). OK em 5.2 e 5.3. Prova com git stash: no código antigo o teste falha em 11 pontos (Marcenaria 11→34→49, aéreo alfa 65%, 47 malhas órfãs; na cena principal a Marcenaria crescia 83→106).
- Verificação: ruff limpo nos 2 arquivos (o F401 do `import _blender_env` é o padrão dos testes, marcado com noqa como no 088); `check_api.py` OK (702 arquivos); suíte pura sem regressão vs baseline limpo com git stash (2028 testes, 8 falhas + 3 erros idênticos nos dois lados); vizinho 088 OK em 5.2 e 5.3. Cache preservado: nenhum PNG existente é regenerado à toa; o traço 2D segue como reserva e um render por vez fora do draw (PR #58 intactos).
- Achado no caminho (não corrigido — fora do escopo): `catalog/render_thumbnails.py` tem a mesma forma (cena temporária + remove no `finally`, com o comentário de que os órfãos "se limpam sozinhos", o que não vale para a `Marcenaria` compartilhada) — os thumbs do catálogo legado podem ter a mesma contaminação; fica para uma próxima rodada.
- Achado no caminho (não é bug): na sonda, o PNG da torre renderizada depois do balcão saía pixel-idêntico ao da torre sozinha — o balcão (800×720) fica totalmente ocluso atrás da torre (600×2200) daquele ângulo; a contaminação só aparece quando o modelo anterior é maior/alto que o atual (torre sob o aéreo = "T").

Pendente — só o Leonardo confirma na UI real: rolar a galeria até o fim e ver cada armário com o preview dele (nenhum "T"); os primeiros continuam iguais (cache preservado).

## Botão direito na porta sem "Portas" + Abrir/Fechar animado (2026-12-07, branch fix/menu-direito-porta-abrir-fechar, base master 62eb8b3e/1.46.1)
- Relato do Leonardo (2026-12-07 09:54 -03): ao clicar com o botão direito em cima de uma porta, tem que aparecer a opção "Portas" — NÃO aparecia. Dentro de "Portas": só abrir e fechar (nada de opção separada de animação — a animação faz parte do abrir/fechar). Apertar abrir → o botão muda para fechar e a porta se anima abrindo, e vice-versa. Para mostrar ao cliente e ele ter noção do tipo de porta.
- Causa provada (sondas headless, Blender 5.2.0): o Abrir/Fechar já existia e já animava (`caffmob.armario_v2_alternar` + `anim.alternar`, timer de 16 ms, 18 quadros), mas era um item avulso e chato no gancho v2 (`armario_v2/menu.py::desenhar_menu`); não existia nenhuma entrada "Portas" em lugar nenhum. O rótulo dinâmico já existia e não era usado por ninguém (`anim.rotulo` — "sempre a ação oposta ao estado", RN-10, RF-16). O menu unificado (`ui/context_menu.py`) nunca oferecia FRONTS_OPEN/FRONTS_CLOSE na frente — só `fronts_set_open` no módulo.
- [x] Submenu "Portas" (`caffmob_draw/armario_v2/menu.py`, +37/−5): classe nova `BTM_MT_ArmarioV2Portas` (bl_label "Portas") cujo `draw` resolve o alvo e desenha um único operador `caffmob.armario_v2_alternar` com `text=anim.rotulo(peca)` e ícone TRIA_DOWN (aberta) / TRIA_RIGHT (fechada); `desenhar_menu` troca o item avulso pelo `layout.menu(...)` só quando o papel é PORTA ou FOLHA (constante nova `PAPEIS_PORTA`); a gaveta (FRENTE_GAVETA) mantém o item avulso de antes. Nenhum operador novo — reuso do `anim.alternar` (4-barras via `_deslocamento_de`, deslizante via curso). Porta sem curso (curso_mm = 0) some do menu em vez de fingir que abriu. Docstring do módulo atualizada; classe registrada no `register()`/`unregister()`.
- [x] Teste novo `tests/blender_091_menu_portas.py` (34 checagens): menu registrado; folha de giro fechada traz "Portas" (sem o avulso) e o submenu traz só "Abrir"; abrir anima até o curso (95°, progresso 1) e o rótulo vira "Fechar"; fechar volta a 0° e vira "Abrir"; 4-barras RETA 155° usa a especificação 'quatro_barras' e chega ao curso da folha (95° — o 155° é o máximo da dobradiça, não o curso); folha deslizante desliza 0,400 m e volta; traseira da ilha dupla-face abre espelhada (frente −95°, traseira +95°); gaveta sem "Portas" e com o avulso; sem curso some tudo. OK em 5.2 e 5.3. Probes `_probe_menu_porta.py` / `_probe2_menu_porta.py` apagados antes do commit.
- Verificação: ruff limpo nos 2 arquivos; `check_api.py` OK (702 arquivos, nenhum símbolo desconhecido); suíte pura sem regressão vs baseline limpo com git stash (2028 testes: com a mudança 8 falhas + 3 erros; baseline 8 falhas + 4 erros — o erro a mais no baseline é `test_zip_tem_manifesto_na_raiz`, flaky de empacotamento, que passou com a mudança; as 8 falhas são as mesmas nos dois lados, pré-existentes).
- Achado no caminho (não corrigido — fora do escopo, precisa de decisão): a porta de ambiente da biblioteca ("Porta de giro lisa", `library_insert_model`) não tem MENU_ID (só o operador de colocação grava `MENU_ID`, em `operators/doors_windows.py:1168-1169`) e nenhum adaptador de Front a resolve — `room_door_leaf.is_room_door` exige `IS_ENTRY_DOOR_BP` + símbolo `GeoNodeDoorSwing`; `aggregate_leaf.is_leaf` exige `btm_aggregate` com kind LEAF + pivô. Por isso nem "Abrir tudo" a abre, e o menu "Door Commands" (`ui/menus.py:162`, rótulo em inglês) só aparece para portas com MENU_ID e não tem Abrir/Fechar (só slider de ângulo + botões 0°/45°/90° instantâneos via `caffmob.door_set_angle`). O "Portas" desta tarefa cobre só o armário v2.
- Aviso de numeração: este teste também é 091 — a sessão da galeria já usou `blender_091_miniatura_isolada.py` (PR #63, merge `23782399`); os arquivos são diferentes e não conflitam no Git, mas a numeração duplicada precisa de decisão no merge. Aviso de base: a master andou durante esta tarefa (PR #63 mergeada 2026-12-07 10:08 -03, merge `23782399`); esta branch ficou na `62eb8b3e` e precisa de rebase antes do merge.

Pendente — só o Leonardo confirma na UI real: botão direito com o mouse em cima da porta do armário → "Portas" → "Abrir" (a porta anima abrindo e o item vira "Fechar") → "Fechar" (anima fechando e vira "Abrir").

## Porta OFF no editor não desativa a porta + OFF/ON multiplica prateleiras (2026-12-07, branch fix/porta-off-esconde-duplica-prateleira, base master 23782399/1.46.1)
- Relato do Leonardo (2026-12-07 09:51 -03): no editor de armário, apertar "Portas: Off" + Aplicar + sair deixava a porta no armário. OFF tem que desativar a porta automaticamente — ESCONDER ela: não pode aparecer na lista de peças do orçamento para ir para o plano de corte, e tem que ficar ESCONDIDA (não excluída — excluir é clicar na porta e apagar). ON tem que trazer a porta de volta. E apertar OFF e depois ON parecia MULTIPLICAR o número de prateleiras.
- Defeito (a) REPRODUZIDO (sonda 1, 2026-12-07): o botão só virava `sessao.mostrar_portas` (preview, `preview.py:484`); OFF + Aplicar + sair deixava a porta na cena (PORTA: 1) e no `build.pecas` (pecas_PORTA=1).
- Defeito (b) REPRODUZIDO, mecanismo provado (sonda 3, 2026-12-07): divisão vertical duplicada pelo caminho de reserva (cópia de objeto + `registrar_duplicata` → `ajuste.duplicada`) + ciclos Gerar+sync: divisões 3→4→5 (novas em 335 mm e 265 mm), cena DIVISORIA 2→3→4; para quando o vão enche (descart=1). Causa: o Gerar recria a cópia a cada vez e o sync a adota como divisão nova a cada ciclo. O toggle da porta é só a ocasião (o usuário gera para aplicar). As duas causas são DIFERENTES — (a) é o botão que só mexia no preview; (b) é a adoção da duplicata no sync.
- [x] Correção (a) (`caffmob_draw/armario_v2/props.py`, `window.py`, `ops_window.py`, `panel_window.py`): o botão alterna a porta de verdade (`window.alternar_porta`) e gera de imediato; nova `EnumProperty porta_off_tipo` (NENHUMA/GIRO/DESLIZANTE) no grupo do armário (fora do Spec, como a marca d'água) para o ON restaurar o mesmo tipo; `portas_do_armario` vale também com porta desligada pelo botão; `mostrar_portas` espelha o estado real; Cancelar/ESC ressincroniza o rótulo (`window.ressincronizar_porta`). Se o Gerar recusar, o toggle é desfeito para o botão não mentir. OFF nunca escreve `removida` — apagar continua ação separada.
- [x] Correção (b): em `window._adotar_edicoes_externas`, ramo de extras de divisão — se o ajuste da principal tem `duplicada=True` (leitura sem criar, `build._ajuste_da_peca`), o extra não é adotado como divisão nova; no Duplicar de reserva (`ops_window.py`): se o objeto é divisão (origem casa com divisão), cria a divisão via `vaos.duplicar(..., distancia=0.0)` em vez de cópia + `ajuste.duplicada`. A adoção de cópia feita fora sem ajuste continua valendo (1ee0d56).
- [x] Não quebrado: folha apagada de verdade continua apagada até a ação explícita (63936168) — ligar a porta é a ação explícita que a restaura; adoção de remoção externa (1ee0d56) continua valendo; toggle "Portas" do construtor de janela (hide-only) não é o mesmo fluxo e não foi tocado.
- [x] Teste novo `tests/blender_093_porta_off.py` (70 checagens): OFF tira a porta de giro da cena e do orçamento (PORTA 1→0) com 2 prateleiras intactas e nenhum `removida`; ON traz de volta igual; OFF + Cancelar volta porta + rótulo On; deslizante OFF/ON (2 folhas, papel FOLHA, marca DESLIZANTE, sem ligar a de giro); folha apagada fica fora até o ON restaurar; 4 ciclos Gerar+sync com duplicata de divisão não multiplicam (1 divisão vertical, 2 prateleiras, 2 divisórias na cena); cópia fora sem ajuste ainda é adotada; Duplicar de reserva cria a divisão no spec (400→415 mm) sem `ajuste.duplicada`. OK em 5.2 e 5.3. `blender_048` e `blender_050` OK. Renumerado 091→093: o 091 já era o `blender_091_miniatura_isolada.py` da PR #63 e o 092 o `blender_092_menu_portas.py`.
- Verificação: ruff limpo nos 5 arquivos (o `ruff check caffmob_draw tests` inteiro tem 170 erros pré-existentes em arquivos não tocados; `caffmob_draw/` sozinho tem 27, também pré-existentes); `check_api.py` OK (702 arquivos, nenhum símbolo desconhecido); suíte pura sem regressão vs baseline limpo com git stash (2028 testes, 8 falhas + 4 erros nos dois lados, listas idênticas — i18n, categorias da biblioteca, door core, packaging, smoke; pré-existentes).
- Commit `463c38d3` (branch `fix/porta-off-esconde-duplica-prateleira`, base master `23782399` após rebase da `62eb8b3e`), push feito, SEM PR, SEM merge. Sondas em `/tmp/probe_porta_off*.py` (descartáveis).

Pendente — só o Leonardo confirma na UI real: no editor, com o mouse, apertar "Portas: Off" + Aplicar + sair (a porta some da cena e da lista de peças do orçamento) e depois "On" (a porta volta igual); OFF/ON repetidos não mudam o número de prateleiras.

## Clicar para abrir porta/janela + deslizante desliza (2026-12-08, branch fix/clicar-abrir-porta-janela-deslizante, base master 6426aa32/1.46.2)
- Relato do Leonardo (2026-12-08 09:33 -03, vídeo GEISE): ao ativar "Abrir portas e gavetas" e tocar em uma porta, ela deve ABRIR; o mesmo deve acontecer com uma JANELA. E a porta DESLIZANTE deve ter a animação CORRETA.
- Causa provada (sondas headless, Blender 5.2.0): a janela/porta REAL da parede (feature 010) já abria no toque (folha de correr desliza 0,535 m sem girar; porta de giro abre 90°) e a folha deslizante do armário v2 também (0,400 m, 0°). O que não abria era a porta/janela DA BIBLIOTECA SOLTA na cena: a "Janela de correr 2 folhas" e a "Porta de giro lisa" do GEISE são raízes EMPTY com `btm_plane.object_kind == 'OPENING'` e as peças montadas por `openings/build.py`, sem gaiola, sem montagem real e sem pivô — nenhum adaptador as resolvia e o toque não fazia nada.
- [x] Adaptador novo `inspection/adapters/library_openings.py` (registrado em `inspection/fronts.py`, antes de `aggregate_leaf`): no primeiro toque, a folha vira uma folha de verdade (`aggregates/leaf.make_leaf`, como o `sync` faz na montagem real) — a de correr desliza no trilho (`SLIDE`, curso de `window_core.travel`/`door_core.door_travel`) e a de giro gira na dobradiça (`SWING`, dobradiça à esquerda — a biblioteca não grava o lado); as ferragens da folha passam a filhas dela, para a maçaneta andar junto. Depois da conversão, a frente é a `AggregateLeafFront` de sempre. `find_fronts` só lista as folhas já convertidas — a leitura não converte nada, só o toque.
- [x] Tipo confiável: o tipo vem de `btm_opening_real.kind`, não de `btm_opening.opening_type` — arquivos antigos (BUG-20261204-KIND) guardam 'DOOR' nele mesmo na janela (a janela do GEISE: `opening_type='DOOR'`, `kind='WINDOW'`, modelo 'janela_correr_2f' — sem isso ela girava 90° em vez de deslizar). Sem modelo gravado, a janela usa a de correr padrão (como o `sync`).
- [x] Clique no marco: abre a folha quando há uma só (porta de giro lisa); com 2+ folhas não abre nada (o marco não sabe qual folha abrir). O clique nas ferragens abre a folha delas.
- [x] Teste novo `tests/blender_096_clicar_abrir_janela_deslizante.py` (25 checagens): janela da biblioteca correr 2f (toque desliza 0,535 m, 0°; segundo toque fecha; ferragens andam junto; marco não abre); porta giro lisa (abre 90°, marco abre a folha única); porta correr 2f (desliza 0,721 m); folha deslizante v2 (0,400 m, 0°); cena real GEISE (janela desliza 0,533 m, porta abre 90°). OK em 5.2 e 5.3. Vizinhos 092 e 045 OK nos dois. Renumerado 094→096: o 094 já estava tomado por outros três testes em worktrees paralelas (painel N, luzes, viewport).
- Verificação: ruff limpo nos 3 arquivos; `check_api.py` OK (703 arquivos); suíte pura sem regressão vs baseline limpo com git stash (2028 testes: com a mudança 8 falhas + 3 erros; baseline 8 falhas + 4 erros — o erro a mais no baseline é `test_zip_tem_manifesto_na_raiz`, flaky de /tmp cheio, que passa com o /tmp limpo).
- Achados no caminho (não corrigidos — fora do escopo): o clique no MARCO da porta/janela REAL (feature 010) também não abre nada (nenhum adaptador resolve o grupo FRAME); o "Abrir tudo" só inclui a folha da biblioteca depois do primeiro toque (a leitura não converte); a porta de correr camarão (`porta_correr_camarao`) não está em `door_core.is_sliding` e abre como giro, igual ao `sync`.
- Incidente de processo (2026-12-08): o `git stash -u` para o baseline sumiu do `refs/stash` compartilhado — um subagente irmão deu `git stash pop` e aplicou a minha stash no worktree dele (`caffmob-draw-viewport`, branch `fix/viewport-branco-linhas`); recuperei meus 3 arquivos de lá por cópia (leitura) e renumerei o teste 094→096. O worktree do viewport ainda tem cópias dos meus arquivos (não commitados) — limpar antes de commitar lá.
## Viewport branco com arestas pretas engrossadas quando o Linhas está ligado (2026-12-08, branch fix/viewport-branco-linhas, base master 6426aa32/1.46.2)
- Relato do Leonardo (2026-12-08 09:33 -03): quando o addon é ativado, deve ter opção para deixar o viewport padrão com cor BRANCA e as arestas de cada objeto com as LINHAS ENGROSSADAS na cor PRETA, APENAS quando a opção "Linhas" (ao lado de "Textura") estiver ATIVADA; e SEM arestas grossas (e sem nenhuma aresta visível) quando a opção "linha" estiver DESATIVADA.
- Estado anterior: o toggle `Scene.btm_view_lines` já existia e as arestas pretas já eram desenhadas pelo overlay GPU (`overlays/arestas.py`, `POLYLINE_UNIFORM_COLOR`), mas com espessura padrão 0,2 px (fina) e sem tocar no fundo do viewport (ficava no tema escuro). O mecanismo certo do Blender é `View3DShading.background_type = 'VIEWPORT'` + `background_color = (1, 1, 1)`.
- [x] Correção (`caffmob_draw/ui/view_mode.py`, `view_mode_core.py`): `apply()` salva o fundo anterior da vista (`btm_view_prev_bg_type`, `btm_view_prev_bg_color`, novas props na cena) e, com o Linhas ligado, põe o fundo branco em todas as vistas 3D; desligado, devolve o fundo anterior (THEME quando nunca houve outro, ou o VIEWPORT personalizado). O toggle aplica na hora, sem reiniciar; o `load_post` reaplica ao abrir o arquivo.
- [x] Correção (`caffmob_draw/overlays/arestas.py`, `caffmob_draw/__init__.py`): a aresta do Linhas sai engrossada — mínimo de 2 px (`LARGURA_MINIMA_LINHAS`, `largura_linhas()`), preta; a preferência `espessura_aresta` passa a ter padrão 2,0 px (era 0,2) e engrossa até 3,0 px. Com o Linhas desligado o overlay não desenha nada e o wireframe do Blender continua desligado — nenhuma aresta visível.
- [x] Teste novo `tests/blender_094_viewport_branco_linhas.py` (14 checagens): Linhas ligado → fundo branco em todas as vistas, fundo anterior guardado, wireframe desligado, handler registrado; trocar Sólido/Textura mantém o branco; Linhas desligado → fundo anterior devolvido (THEME e VIEWPORT vermelho) e nenhuma aresta; barra lateral desenha o controle. OK em 5.2 e 5.3. `tests/test_view_mode.py` com 2 casos novos (7/7); `blender_027_arestas_multiplos.py` atualizado para o padrão 2,0 px e OK nos dois; `blender_010_view_mode_smoke` OK nos dois.
- Verificação: ruff limpo nos 7 arquivos; `check_api.py` OK (702 arquivos); suíte pura sem regressão vs baseline limpo (2028 testes, 8 falhas + 4 erros nos dois lados, listas idênticas — i18n, categorias da biblioteca, door core, packaging, smoke; pré-existentes).
- Commit `89a8cb7d` (branch `fix/viewport-branco-linhas`, base master `6426aa32`), push feito, SEM PR, SEM merge.
- Aviso de numeração: este teste também é 094 — os agentes paralelos do mesmo dia também usaram 094 (`blender_094_clicar_abrir_janela_deslizante.py`, `blender_094_editor_sem_fantasma.py`, `blender_099_luzes_leves.py`, `blender_098_painel_n.py`); os arquivos são diferentes e não conflitam no Git, mas a numeração duplicada precisa de decisão no merge. Aviso de colisão de worktree: durante esta tarefa o worktree original (`~/workspace/caffmob-draw-viewport`) foi invadido pelo agente paralelo (reset apagou as edições não commitadas); o trabalho foi refeito do zero no worktree `~/workspace/caffmob-draw-viewport-linhas` e commitado antes de qualquer `git stash`. O worktree antigo ficou intocado, com os arquivos não commitados do agente do clicar-abrir (`inspection/fronts.py`, `inspection/adapters/library_openings.py`, `tests/blender_094_clicar_abrir_janela_deslizante.py`).
- Limite honesto: headless não renderiza os pixels do viewport — o teste prova o estado de shading (fundo branco, wireframe desligado) e a largura que o overlay usa (≥ 2 px); o branco com as arestas pretas grossas na tela só o Leonardo confirma.

Pendente — só o Leonardo confirma na UI real: ligar o Linhas e ver o viewport branco com as arestas pretas engrossadas; desligar e ver que some toda aresta e o fundo volta.
## Reorganização do painel N — Chapas em aba própria, Gavetas no construtor, Obstáculos na galeria Técnica, Aberturas como corte na parede (2026-12-08, branch fix/painel-n-reorganizacao, base master 6426aa32/1.46.2)
- Relato do Leonardo (2026-12-08 09:33 -03, vídeo): ao apertar N, o painel CAFFMob Draw tem MUITA informação e ferramentas que podem ser inúteis. 4 movimentos: (1) Chapas e Peças em categoria separada da janela do addon; (2) Gavetas no Construtor de Armário, sem mudar como ele é feito; (3) Obstáculos é desnecessário — os itens vão para a galeria como itens visuais, na categoria TÉCNICA, com gráficos de arquitetos/engenharia e visual para projetistas; (4) Aberturas não é utilizado, mas a ideia é útil — tem que ter estrita conexão com abrir corte de parede e funcionar como tal.
- [x] Item 1 (`ui/sidebar_sheets.py` novo, `ui/__init__.py`, `ui/sidebar_build.py`): painel `BTM_PT_Sheets`, `bl_category = "Chapas e Peças"`, `HIDE_HEADER`, desenha o grupo `'build_sheets'` + `'geometry'` com os MESMOS ids (estado aberto/fechado preservado); grupo removido do Construir. O EnvironmentBuilder também perdeu "Inserir Obstáculo", "Placa" e "Caixa" da seção "Mobiliário & Iluminação" (mesma aba); "Luzes do Quarto" mantido (escopo da frente de luzes).
- [x] Item 2 (`drawers/construtor.py`, `armario_v2/panel_window.py`): `construtor.draw()` ganhou `raiz` (módulo dos vãos; sem ela, o objeto ativo, como antes) e `escolher_espaco=False` (o seletor com o mouse só roda na vista 3D e a janela do construtor é Image Editor — o vão se escolhe na lista de vãos com Inserir). A aba Gavetas do construtor ganhou a seção "Construtor de gavetas" após "Adicionar gaveta". Blocos e gaveta avulsa intocados; grupo `'drawers'` removido do painel N. Nenhuma mudança de comportamento do construtor.
- [x] Item 3 (subagente, commit `ec465055`, cherry-pick `9bb793cb`): categoria fixa "Técnico" depois de "Armários autorais" (`library_panel/categories_core.py`); 36 itens de obstáculo como entradas `kind='TECHNICAL'`, id `"BLK:TECHNICAL:<TIPO>"`, nomes em português (`technical_core.py`); símbolos 2D de planta em `models_core.technical_thumb_shapes` no padrão NBR 5444/1989 (círculo = ponto de luz/interruptor/teto; triângulo = tomada; quadrado = piso) e NBR 14100/IT-04 (detector, sprinkler, acionador); inserção define `scene.hb_obstacles.obstacle_type` e invoca o `place_obstacle` modal de sempre (mesmo objeto, marca `IS_OBSTACLE`, cor e medidas). Tudo procedural — nenhum modelo 3D externo, nada a licenciar. Grupo `'obstacles'` removido do painel N. `HOME_BUILDER_PT_room_layout_obstacles` continua registrado sem nada que o desenhe (compatibilidade).
- [x] Item 4 (`ui/sidebar_build.py`): grupo renomeado "Aberturas (corte na parede)" (mesmo id `'openings'`); hint + botão "Abertura (só vão)" (`caffmob_doors_windows.place_hole`, `ONLY_HOLE=True`) antes do painel legado; o corte já existia no fluxo (`confirm_placement` → `cut_wall`, PR #61) e agora está exposto no painel; região marcada e botões legados mantidos.
- [x] Testes novos: `blender_098_painel_n.py` (34 checks) OK em 5.2 e 5.3; `blender_095_galeria_tecnico.py` (36 itens, símbolo em cada um, inserir define tipo e cria objeto com `IS_OBSTACLE`) OK em 5.2 e 5.3; `test_library_technical.py` (6 testes puros). `blender_012` atualizado (ordem com `CAT:Técnico`). Vizinhos OK em 5.2: `blender_067_onda5_gavetas`, `blender_010_openings_smoke`, `blender_071_escadas`.
- Verificação: ruff — só os 2 erros pré-existentes em `draw.py:215` (E731 lambda) e `models_core.py:303` (F841 `ih_raw`), em linhas não tocadas; W293 pré-existente em `panels.py:432` corrigido; `check_api.py` OK (704 arquivos); suíte pura sem regressão vs baseline limpo: 2034 testes (2028 + 6 novos), 8 falhas + 3 erros nos dois lados, listas idênticas (i18n, biblioteca, door core, packaging, smoke; pré-existentes) — o 4º erro do baseline é o flake conhecido do `test_zip_tem_manifesto_na_raiz` por falta de espaço no /tmp, que passa isolado com o /tmp limpo.
- Commits `e074061b` (painel N, 7 arquivos, +279/−35) + `9bb793cb` (cherry-pick do item 3, 10 arquivos, +493/−13), branch `fix/painel-n-reorganizacao`, push feito, SEM PR, SEM merge.
- Incidente: `git stash` é compartilhado no repo entre worktrees — meu `stash -u` + `pop` trocou com o stash do subagente do item 3 (meu trabalho foi parar no worktree dele e o dele no meu). Recuperado sem perda (cópia dos arquivos + limpeza dos dois worktrees) e registrado em `~/AGENTS.md`. Não usar `git stash` com subagentes paralelos no mesmo repo; preferir commit temporário ou worktree limpo de HEAD para baseline.
- Aviso de numeração: este teste também é 094 — os agentes paralelos do mesmo dia também usaram 094 (clicar-abrir, editor-fantasma, luzes, viewport); os arquivos são diferentes e não conflitam no Git, mas a numeração duplicada precisa de decisão no merge.
- Limite honesto: o grupo "Imagem de referência" não aparece no inventário Probe sem imagem de referência (comportamento pré-existente do poll do painel).

Pendente — só o Leonardo confirma na UI real: apertar N e ver Chapas e Peças como aba separada do sidebar (fora do menu CAFFMob Draw) e o Construir sem Chapas/Gavetas/Obstáculos; abrir o Construtor de Armário, aba Gavetas, e ver o construtor de gavetas lá dentro (criar bloco/gaveta como antes); na galeria, abrir a categoria Técnico e ver os 36 itens com símbolos de planta, inserir um (ex.: Tomada simples) e conferir o objeto na cena; em Aberturas, apertar "Abertura (só vão)" e confirmar que o vão atravessa a parede sem montar esquadria.

## Luzes em excesso — "Luzes do Quarto" empilha e LED vaza dados (2026-12-08, branch fix/luzes-pesadas-cena, base master 6426aa32/1.46.2)
- Relato do Leonardo (2026-12-08 09:33 -03): em Luzes, o sistema adicionava luzes em quantidade excessiva e a cena ficava muito pesada.
- Causa 1 provada (sonda headless, Blender 5.2.0): "Luzes do Quarto" (`caffmob_walls.add_room_lights`, `operators/walls.py`) cria uma grade POINT de 200 W com sombra — 4 luzes num quarto 3x3 m, 12 num 4x5 m, 24 num 6x8 m, 48 num 8x10 m (espaçamento padrão 1,2192 m) — e apertar o botão de novo EMPILHAVA outra grade inteira por cima (12 → 24 objetos LIGHT, 4800 W, sem limpar nada).
- Causa 2 provada (sonda): LED do nicho (`armario_v2/led.py`) cria 1 Area Light por fita (6 num nicho de 6 prateleiras), cada uma com sombra ligada — e cada Gerar deixava 6 blocos de luz órfãos em `bpy.data.lights`, porque o `remover_sistema` apagava só os objetos (após 5 Gerar: 31 → 61 blocos, 55 órfãos).
- [x] Correção 1 (`operators/walls.py`): `_remover_luzes_do_quarto` apaga as luzes do quarto (objetos + dados órfãos + coleção vazia) e o `add_room_lights.execute` a chama antes de criar a grade nova — apertar de novo recria em vez de empilhar; o `delete_room_lights` passa a usar o mesmo helper (um só caminho de remoção). A grade em si não mudou (o espaçamento é escolha do usuário); as luzes do teto mantêm a sombra.
- [x] Correção 2 (`armario_v2/led.py`): a Area Light do LED nasce sem sombra — a fita tem 15 mm, fica 2 mm abaixo do difusor e dentro do nicho: a sombra custava um mapa por luz no Eevee e não mudava quase nada no visual; o brilho continua no difusor emissivo e a luz continua iluminando. O `remover_sistema` apaga também os dados órfãos (luz e malhas). A contagem de fitas por nicho não mudou (1 por prateleira: o efeito precisa dela).
- [x] Teste novo `tests/blender_099_luzes_leves.py` (17 checagens): grades 4/12/24/48; operador de ponta a ponta num quarto falso 4x5 m (paredes falsas + `GeoNodeWall` de mentira com altura 2,5 m) — 12 luzes, segundo aperto continua 12 sem órfãos, apagar volta à base; nicho de 6 prateleiras — 6 luzes sem sombra, 5 Gerar sem vazar blocos, LED desligado volta à base. OK em 5.2 e 5.3. `blender_041_nicho_led` atualizado (sombra → sem sombra) e OK nos dois.
- Verificação: ruff limpo nos 4 arquivos; `check_api.py` OK (702 arquivos); suíte pura sem regressão vs baseline com git stash (2028 testes, 8 falhas + 3 erros nos dois lados — i18n, biblioteca, door core, packaging, smoke; pré-existentes; o 4º erro visto numa rodada foi o `test_zip_tem_manifesto_na_raiz` flaky por falta de espaço no /tmp tmpfs de 512 MB, que passa com o /tmp limpo).
- Commit `50131a99` (branch `fix/luzes-pesadas-cena`, base master `6426aa32`), push feito, SEM PR, SEM merge. Sonda em `/tmp/probe_luzes.py` (descartável).

Pendente — só o Leonardo confirma na UI real: apertar "Luzes do Quarto" duas vezes e ver que a contagem não dobra; cena com nichos LED leve no viewport/render com o LED aceso.
## Editor de armário mostra peças que não estão no outliner nem no viewport — peças fantasma (2026-12-08, branch fix/editor-pecas-fantasma, base master 6426aa32/1.46.2)
- Relato do Leonardo (2026-12-08 09:33 -03, vídeo): ao editar um armário, o editor mostrava peças que só aparecem no editor e NÃO estão no outliner nem no viewport — parecia guardar uma cópia desativada do armário.
- Reprodução provada (sonda headless): armário 600 x 800 x 150 com 4 prateleiras, 3 apagadas na viewport com o editor fechado, abrir a sessão + sincronizar. Antes da correção: preview 4 prateleiras, cena 1 (3 fantasmas), divisões no spec 4; 1ª sync adota 0 remoções; 2ª sync nada. Controle (editor aberto antes de apagar): sync adota 3 remoções, 4 → 1.
- Causa raiz (duas peças cooperando) — NÃO há cópia desativada: `escondidos=[]` em todos os casos, e o instantâneo é texto JSON, não objetos. (1) `preview._aplicar_estado_da_cena` desenhava a peça do spec sem objeto na cena, a partir do box do spec. (2) `window._adotar_edicoes_externas` + `_vistos_na_assinatura` só adotava a remoção se a peça foi vista numa assinatura anterior — na 1ª sync após abrir, `s.assinatura is None` → `vistos` vazio → nada adotado; a assinatura gravada já não tem a peça, então o fantasma nunca mais podia ser adotado e ficava no spec para sempre.
- Correção (`caffmob_draw/armario_v2/preview.py`, `window.py`): discriminador é o instantâneo da abertura — peça sem objeto que já estava nele é fantasma e fica fora do preview; peça fora dele é trabalho novo da sessão e está protegida; armário nunca gerado desenha tudo. `_e_fantasma` (False para ferragem — que nunca tem principal —, sem identidades, ou armário não gerado), `identidades_do_snapshot`, `JanelaSessao.identidades_abertura` calculada na abertura e no início do sync; `_adotar_edicoes_externas` adota a remoção também quando a peça estava na abertura (união com `vistos`).
- Dois defeitos achados na própria correção e corrigidos: (1) ferragem sumia do preview (as 2 dobradiças da porta, sem principal por desenho) — `_e_fantasma` devolve False para ferragem. (2) porta marcada como removida: o uid estrutural é posicional e, ao acrescentar uma divisão sem Gerar, o índice das peças seguintes muda e o uid gravado já não casa — fallback por (papel, nome) em `correspondencias_da_cena` e em `_objeto_da_peca` (nomes são únicos entre peças sem origem). Limite honesto: divisão acrescentada numa sessão anterior, sem Gerar por recusa de validação, e salva assim, também está na abertura — será adotada como remoção na próxima abertura; o trabalho novo só está protegido dentro da sessão em que foi criado.
- Teste novo `tests/blender_097_editor_sem_fantasma.py` (25 checks, casos A–F): A (caso do vídeo: 1ª sync adota 3 remoções, preview 1 = cena 1, divisões 1, 0 fantasmas, dobradiças no preview, 2ª sync nada), B (controle), C (trabalho novo protegido + porta não comida pelo sync), D (preview filtra antes do sync), E (lateral apagada fora adotada), F (nunca gerado desenha tudo). OK em 5.2 e 5.3.
- Verificação: ruff limpo nos 3 arquivos; `check_api.py` OK (702 arquivos); suíte pura sem regressão vs baseline limpo com `git stash` (2028 testes, 8 falhas + 3 erros nos dois lados, listas idênticas — i18n, biblioteca, door core, packaging, smoke; pré-existentes). Vizinhos OK em 5.2: 046, 048, 050, 051, 052, 091, 092, 093. **Pré-existente, fora do escopo: `blender_047_editor_usuario_simulado` falha em 1 check ("a porta continua na cena com Off") também no baseline limpo — expectativa anterior à PR #64, que fez o Off tirar a porta de verdade da cena.**
- Numeração: o teste nasceu 094 e foi renumerado para 097 — 094 e 095 e 096 já estavam ocupados por testes paralelos do mesmo dia (luzes, viewport, painel N, clicar-abrir); 097 estava livre em todos os worktrees conferidos.
- Commit `5ff9cc9c` (branch `fix/editor-pecas-fantasma`, base master `6426aa32`), push feito, SEM PR, SEM merge.

Pendente — só o Leonardo confirma na UI real: abrir o editor de um armário e ver só as peças que estão na cena (apagar uma prateleira na viewport com o editor fechado, abrir o editor e ver que ela sumiu do preview).

## Editor de armário em L de verdade — duas pernas + núcleo, Medida A/B, planta no preview (2026-12-08, branch fix/editor-armario-em-l, base master 51e1ee96/1.46.3)
- Relato do Leonardo (2026-12-08 11:26 -03, vídeo Promob + 11:49 -03, vídeo do editor atual): o "L" da galeria era um truque 2D — `library_panel/models_core.py` (`corner_kind='L'`) só desenhava uma marca vertical na quina interna e inflava a largura efetiva em 35% de `right_width_mm`; `library_panel/popover.py:77` recusava o v2 para L ("não existe no armário v2") e o item caía no construtor antigo, que colava uma caixa retangular como segundo braço. A galeria mostrava um armário normal no lugar de um L.
- Investigação: o construtor v2 JÁ constrói carcaça em L de verdade — `armario_v2/build.py:149-150` chama `cantos_mod.carcassa_l` quando `corner_kind == 'L'`; `cantos.py` tem `pontos_l` (footprint em L), `carcassa_l` (laterais, bases em prisma hexagonal, fundos, porta lateral do canto). O editor vivo NÃO é `cabinet_editor/` (a UI 2D dele foi desregistrada na Feature 017, T027/D-04) — é a janela própria do v2 (`armario_v2/window.py` + `panel_window.py`, 7 abas). `galeria_v2.py` já aceita L. Itens em L no catálogo: 18 (`canto_l_balcao`, `canto_l_aereo`, `canto_l_esq_950`, `canto_l_2p_esq_950`, `canto_l_dir_950`, `canto_l_2p_dir_950`, `sup_baixo_l_*_800`, `sup_medio_l_*_800`, `sup_alto_l_*_800`).
- Regra "total = 400 + perna" do vídeo Promob NÃO fecha: pontos (950, 550) → 400; (1000, 550) → 450; (550, 150) → 400. Regra adotada (autoconsistente, da geometria existente `pontos_l`): D (profundidade do braço) é fixo; Medida A = largura − D; Medida B = right_width_mm − D; editar A escreve largura = A + D. Reproduz os pontos 1 e 3 e diverge só do ponto 2 (o Promob manteve A=550 ao alargar para 1000, esticando o braço para 450; aqui o braço fica e A vira 600). Divergência documentada em `cantos.py` e no teste.
- Correção: (1) `cantos.py` — helpers puros `medida_a`/`medida_b`; (2) `spec.py` — L exige Medida A > 0; (3) `props.py` — `medida_a_mm`/`medida_b_mm` como `FloatProperty` com `get`/`set` derivados (fonte única: largura/profundidade/right_width_mm); (4) `panel_window.py` — seção "Canto em L" na aba ESTRUTURA só quando é L (seletor de canto/lado, Medida A, Medida B, segunda perna; "Profundidade" vira "Profundidade do braço"; linha P5 "Medida A/B: extensão da perna além do braço." + "Planta do L no preview (vista de cima)."); (5) `preview.py` — `profundidade_da_planta` (right_width_mm para L/CONCAVO), peças com `vertices` desenham o polígono do anel inferior na PLANTA (contorno de seleção em segunda passada), `_transpor_vertices`/`_transpor_peca`, cotas Medida A/B não-clicáveis na planta, PLANTA automática na sessão quando é L; (6) `popover.py` — `_tentar_v2` libera só L (CR/OBLIQUE/CONCAVO continuam no caminho antigo).
- P2 (vídeo do editor — peça inserida nasce parcial e flutua): causa-raiz provada — `build.pecas` usava `vaos.regioes()` (as CÉLULAS = primeiro pedaço do vão) para as divisórias; num aéreo 600×700×350 com divisória central + prateleira, a divisória saía z=[0.015, 0.183] (~25% da altura) e as prateleiras x=[-0.285, 0.0] (~40% da largura). Correção: novo `vaos.regioes_inteiras` (o `regiões` da varredura, índice 0 = vão inteiro) e o loop de divisórias de `build.pecas` passa a usá-lo; internos/gavetas/portas continuam nas células (conteúdo vai na primeira célula — desenho deliberado). Após a correção: divisória z=[0.015, 0.685] e prateleiras x=[-0.285, 0.285]. Limite honesto: a prateleira no vão raiz cruza a divisória vertical (o vão 's0' é o vão inteiro); prateleira por coluna precisa do vão da coluna (ex.: 's0.b').
- P5 (vídeo do editor — rótulo de posição sem referência): `menu.texto_inline` devolvia só `f"{valor:g} mm"`. Semântica provada: MOVER = menor distância até a vizinha (`min(distancias.values())`, o lado muda sem avisar); REDIMENSIONAR = espessura; DUPLICAR = afastamento da original. Correção: `window.editar_por_delta` (ramo MOVER) grava `ed['lado_min']`; `texto_inline` prefixa a referência (`esq`/`dir`/`baixo`/`cima`, `espessura`, `da original`, fallback `à vizinha`; o `campo` digitado mantém o rótulo); `desenhar_sobreposicoes` alarga a caixa pelo `blf.dimensions` (antes 82 px fixos).
- P7 (vídeo do editor — menu de contexto idêntico para divisória e prateleira): `BTM_MT_ArmarioV2WindowContext` era o mesmo para qualquer peça. Correção: peça que não é divisória/prateleira (sem uid) recebe só Duplicar/Espelhar/Apagar; o menu da divisória/prateleira continua byte-idêntico (11 itens na mesma ordem — pinado por `blender_029_janela` e `blender_043_janela_construtor`; `blender_026_parity.py` C05 atualizado: a lateral agora espera o menu reduzido, sem a medida do armário — ação do armário, não da peça).
- Teste novo `tests/blender_100_editor_armario_em_l.py` (61 checks): regra Medida A/B (3 pontos do vídeo + autoconsistência + validação), geometria em L (base prisma 12 vértices com footprint `pontos_l`, envelope W×R×H + porta e rodapé, lateral oposta estendida até o fundo da segunda perna, 1 folha + porta lateral 1P, 3 portas 2P, porta lateral na face interna do canto, ausência de `btm_preset_extra`, espelho DIR), prateleira na perna principal, props Medida A/B + preview ao vivo sem Gerar + Gerar refletindo a medida nova, painel da janela, planta (altura = segunda perna; PLANTA automática só no L), P2 (divisória ocupa a altura inteira, prateleiras a largura inteira), P5 (inline com referência + cadeia real via sessão), P7 (menu da porta lateral reduzido vs menu da prateleira com 11 itens), e os 18 itens L inseridos pelo operador real `bpy.ops.caffmob.library_insert_model`. OK em 5.2 e 5.3.
- Verificação: ruff limpo nos arquivos tocados; `check_api.py` OK; suíte pura sem regressão vs baseline (2036 testes, 8 falhas + 4 erros nos dois lados). Vizinhos OK em 5.2: 026 (com o C05 atualizado), 029 (0 falhas), 032, 042, 097. **Pré-existentes, fora do escopo: `blender_043_janela_construtor` falha em 4 checks e `blender_047_editor_usuario_simulado` em 1 check ("a porta continua na cena com Off") também no baseline limpo — expectativa anterior à PR #64.**
- Limites honestos: segunda perna do L sem prateleiras/divisórias (compartimento vazio com a porta lateral); prateleira no vão raiz cruza a divisória vertical; arco do côncavo aproximado pela corda no polígono da planta (contorno exato); headless prova shading/estado, não os pixels do preview. Fora do escopo: P1/P3/P4/P6/P8 do vídeo do editor (backlog), arraste §6 e cores §7 do vídeo Promob, guia MCP, previews da galeria.

Pendente — só o Leonardo confirma na UI real: abrir um armário em L da galeria e ver as duas pernas de verdade; editar Medida A/B e ver a planta regenerar ao vivo; inserir divisória/prateleira e ver ocupar o vão inteiro.


## Tela inicial quebra ao tocar em "Mostrar tela inicial ao abrir" (2026-12-08, branch fix/boas-vindas-estado-premium, base master 51e1ee96/1.46.3)
- Relato do Leonardo (2026-12-08 11:52 -03, print do Windows, Blender 5.2.0, 1.46.3 do MOBI):
  ao tocar em "Mostrar tela inicial ao abrir", o popup quebra com
  `AttributeError: 'EstadoPremium' object has no attribute 'premium'`
  (traceback: `onboarding/ops.py` linha 66 `popup_menu` → linha 67 lambda →
  `desenhar_menu` linha 39 `ui.resumo(estado)` → `onboarding/ui.py` linha 44
  `if estado.premium:`).
- Causa: dois modelos de estado com nomes diferentes. `ui.py` (`montar_itens`,
  `emblema`, `resumo`) espera um `EstadoInicial` (`.premium`, `.base_url`) e o
  teste puro `test_030_tela_inicial.py` testa esse contrato. Mas
  `ops.py::desenhar_menu` passava direto o `store.carregar(context)`, que
  devolve um `EstadoPremium` do disco — dataclass com `.ativo`, `.chave`,
  `.validado_em`, sem `.premium`. O próprio `ops.py` já usava `estado.ativo`
  nos seus `if`s, então o desenho misturava os dois modelos.
- Correção (só `caffmob_draw/onboarding/ops.py`, 3 linhas): `desenhar_menu`
  converte antes de desenhar —
  `estado = state.montar_estado(premium=premium.ativo, chave=premium.chave, base_url=_base(context))`
  — e os dois `estado.ativo` viram `estado.premium`. `ui.py`, `state.py` e
  `store.py` intactos.
- Teste novo `tests/blender_101_boas_vindas_premium.py` (9 checagens, contexto e
  layout falsos no molde do 085): menu gratuito, menu premium e cabeçalho de
  boas-vindas. FALHA no código antigo com o erro exato do usuário (gratuito e
  premium) e passa no novo, em 5.2 e 5.3. Número 101 porque o 100 já era do
  editor de armário em L, em andamento em paralelo. Puros 030/085: 29 OK. Ruff
  e `check_api.py` limpos. Vizinho `blender_085_boas_vindas` OK em 5.2.
- Commit a fazer nesta branch, push feito, SEM PR, SEM merge (PR a abrir pelo agente principal).

Pendente — só o Leonardo confirma na UI real: tocar em "Mostrar tela inicial ao abrir" no Windows e ver a tela inicial abrir sem erro, com "CAFFMob Draw · Gratuito" e o botão de ativar a chave premium.

## Guia MCP na janela do addon (2026-12-08, branch feat/guia-mcp-janela-addon, base master 8feb92c3/1.46.3)
- Pedido do Leonardo (2026-12-08 11:26 -03, fila definida 11:58 -03, frente 1): a janela do
  addon ganha uma guia extra chamada MCP, onde o usuário escolhe uma porta (o addon escolhe
  uma porta livre disponível) e abaixo o addon mostra um texto e um botão de copiar com as
  instruções para o agente controlar o addon através da porta.
- Requisito central (Leonardo, 2026-12-08 12:05–12:06 -03): o texto copiável tem prompts de
  trava para o usuário colar no agente — o armário era só um exemplo. Regra geral: sempre
  que existir uma ferramenta do MCP para o que precisa ser feito, o agente DEVE usar somente
  as ferramentas do MCP, sem burlar por fora com Python direto no Blender; se NÃO existir
  determinada ferramenta, aí o agente PODE inventar (e diz o que inventou e por quê).
- Implementação: a "janela do addon" viva é a barra lateral única (`ui/sidebar.py`) — o painel
  de abas `BTM_PT_EnvironmentBuilder` (`ui/panels.py`) é código morto (classes = (), não
  registrado). A guia é a 6ª seção da barra lateral, `MCP`, depois de Produção/Projeto:
  `ui/sidebar_mcp.py` (desenho + 2 operadores), `('mcp', ...)` em `sidebar_vocab.SECTIONS`,
  `open_mcp` em `sidebar_props`, `'mcp'` em `sidebar.py::_sections()`, `sidebar_mcp` em
  `ui/__init__._MODULES`. O ligar/desligar e a porta escrevem nas MESMAS preferências do
  toggle (o `update` delas liga/desliga/reinicia o servidor) — a guia não tem estado próprio.
- Texto copiável (`mcp_server/instrucoes.py`, puro, sem `bpy`): montado a partir do catálogo
  real (`ferramentas.listar()`), então acompanha as ferramentas sozinho. Traz conexão
  (127.0.0.1:porta real, JSON + byte nulo, tools/list, tools/call, execute), a regra de
  trava em PT-BR e em EN, as 14 ferramentas com descrição, unidades e o aviso de segurança.
  `escolher_porta_livre(preferida=9877)`: devolve 9877 quando livre, senão uma porta livre do
  sistema (1024–65535); porta fora da faixa é recusada.
- Operadores novos (`caffmob_draw.mcp_usar_porta_livre`, `caffmob_draw.mcp_copiar_instrucoes`):
  o primeiro grava a porta livre na preferência (o update reinicia o servidor, se ligado);
  o segundo copia o texto com a porta real (a ativa, senão a da preferência) para
  `window_manager.clipboard`.
- Teste novo `tests/blender_102_guia_mcp.py` (32 checagens): seção no vocabulário/estado,
  operadores registrados, porta livre (9877 livre e ocupada), texto com porta real + 14
  ferramentas + trava, servidor liga/desliga na porta escolhida, desenho desligado/ligado
  com e sem preferências, operadores de ponta a ponta. OK em 5.2 e 5.3. Limite honesto
  provado por sonda: sem janela (Blender em segundo plano) o `clipboard` aceita o valor mas
  não o devolve na leitura — o teste captura o texto no ponto em que o operador o entrega
  à área de transferência; com janela, é a área de transferência do sistema.
- Verificação: ruff limpo nos 7 arquivos; `check_api.py` OK (707 arquivos, sem referência
  desconhecida). Vizinhos MCP OK em 5.2: `blender_081_mcp_servidor`, `blender_082_mcp_ferramentas`;
  puros MCP 081/082 + `test_conversao_menu`: 40 OK. Suíte pura sem regressão vs baseline em
  worktree limpo de master 8feb92c3 (2036 testes: 8 falhas + 4 erros nos dois lados — i18n
  463 traduções ausentes pré-existentes sem nenhuma string da guia, biblioteca, door core,
  packaging; os 3 erros de loader são `ModuleNotFoundError: bpy` em módulos que importam o
  `build` da raiz; o 4º erro é o `test_zip_tem_manifesto_na_raiz` flaky por ENOSPC no /tmp).
- Commit a fazer nesta branch, push feito, SEM PR, SEM merge (PR a abrir pelo agente principal).

Pendente — só o Leonardo confirma na UI real: abrir a barra lateral, ver a seção MCP por último,
ligar o servidor por ali, trocar a porta com "Usar porta livre", copiar as instruções e colar
num agente, e ver o agente usar as ferramentas do MCP em vez de Python direto.

## Viewport branco/escuro e cor da parede (2026-12-08, branch fix/viewport-branco-escuro-cor-parede, base master 8feb92c3/1.46.3)

- Frente 2 da fila do Leonardo (11:58 -03), §7 da análise do vídeo Promob: parede creme pálido (#E8EBE0–#F7F8EB) sobre
  fundo cinza escuro; o creme torna o armário branco legível; branco puro sobre fundo branco some.
- Causa-raiz medida por sonda: a parede nasce sem material (`wall_material` é None, materiais avaliados `[None]`) e o
  piso/teto nascem sem material em todos os caminhos — por isso nada da casca da sala mostra cor nem textura, mesmo
  com a Textura pressionada. O mecanismo de exibição já funcionava (modo Textura → `color_type='TEXTURE'`); faltavam
  os dados. `hb_types.py::assign_materials` é código morto com nomes de socket errados — não mexido, só anotado aqui.
- Implementado:
  - Fundo desatrelado do Linhas: branco por padrão com ou sem Linhas; o Linhas controla só as arestas. Preferência
    nova `fundo_viewport` (CLARO padrão / ESCURO) em `BTM_AddonPreferences`, com linha na barra lateral
    (`sidebar_build.draw_view_mode`) e nas preferências; o update reaplica `view_mode.apply()` e o `load_post`
    passa a sempre aplicar (a preferência vale sobre o fundo salvo no arquivo).
  - Cor da parede: módulos novos `ui/cor_parede_core.py` (puro: BRANCO (1,1,1); CREME sRGB (0.937, 0.945, 0.898),
    meio da faixa medida, com conversão sRGB→linear) e `ui/cor_parede.py` (material gerenciado "CAFFMob Parede",
    `Scene.btm_cor_parede` padrão BRANCO, aplicado via `wall_material` — mesmo caminho do seletor "Wall Material" —
    e linha ao lado dele no painel de paredes). Material próprio do usuário nunca é substituído, salvo na troca do
    enum. `load_post` aplica quando há paredes e `wall_material` é None; gancho no fim de `walls2d/apply.py::apply_plan`.
  - Piso/teto: material gerenciado "CAFFMob Piso" (quase-branco (0.96, 0.96, 0.95), teto compartilha o material),
    aplicado nos dois operadores de `floor_builder.py`, em `create_floor_mesh`/`create_ceiling_mesh` (`walls.py`) e
    numa varredura no fim de `apply_plan` para pisos/tetos `IS_FLOOR_BP`/`IS_CEILING_BP` sem material.
  - Texturas: ao entrar no modo Textura, `view_mode.apply()` chama `mobi.materiais_v2.baixar_pendentes` (import
    preguiçoso, try/except — nunca quebra o toggle), retomando as texturas do MOBI ainda pendentes (cor chapada até
    baixar). Material Preview não é derrubado pelo modo de vista (só WIREFRAME/SOLID são forçados a SOLID).
- Mudança de semântica deliberada (briefing): Linhas desligado NÃO devolve mais o fundo anterior quando o fundo é
  claro — o branco é o padrão com ou sem Linhas. O retorno ao fundo anterior agora é o caminho do ESCURO. Por isso
  `tests/blender_094_viewport_branco_linhas.py` e `tests/test_view_mode.py` foram atualizados (o teste puro
  `test_linhas_desliga_devolve_fundo_anterior` virou `test_fundo_claro_e_branco_com_ou_sem_linhas` +
  `test_fundo_escuro_devolve_fundo_anterior`).
- Teste novo `tests/blender_103_viewport_branco_escuro_parede.py` (48 checagens): matriz pura de `core.settings`
  (CLARO/ESCURO × Linhas × Sólido/Textura); cores lineares; padrão CLARO da preferência; fundo branco com Linhas
  ligado e desligado e ESCURO voltando ao THEME nas vistas de verdade; parede com o gerenciado após `apply_plan`
  (avaliada `["CAFFMob Parede"]`, branca), troca para CREME mantendo o ponteiro, material do usuário respeitado e
  forçado de volta; piso do operador com "CAFFMob Piso" e varredura de piso/teto antigos; textura com imagem em
  Sólido+TEXTURE e Material Preview preservado, resolver chamado ao entrar em Textura e não ao voltar a Sólido;
  linhas de fundo e de cor desenhadas nos painéis. **OK em 5.2 e 5.3.**
- Vizinhos: 094 atualizado OK em 5.2 e 5.3; 010 (xvfb) OK em 5.2; 098 OK em 5.2; 002 OK em 5.2. Suíte pura: 2036
  testes, só as 8 falhas + 4 erros da baseline — lista idêntica à master limpa (`ecc52c48`/`a0ea360e`), incluindo o
  `test_zip_tem_manifesto_na_raiz` flaky por ENOSPC no /tmp. Ruff nos arquivos tocados: só 1 erro pré-existente
  (`generate_floor_mesh` sem uso em `floor_builder.py:9`, não tocado por esta frente). `check_api.py` limpo.
- Limite honesto (mesmo da #68): headless não renderiza os pixels — o teste prova o estado de shading e a largura,
  não a imagem na tela. `update_wall_material` não tem guarda para parede sem modificador (pré-existente, mesmo
  comportamento do seletor "Wall Material"); parede aplicada ("baked") não recebe o material gerenciado.
- Observado durante a verificação, pré-existente na master limpa (não desta frente): `blender_005_sidebar_inventory`
  falha com capacidade perdida `['caffmob.geometry_create', 'caffmob_obstacles.place_obstacle']`; o 002 imprime um
  `ValueError: The "package" does not name an extension` no meio e ainda assim termina OK.
- Master andou durante o trabalho: PR #74 (editor em L) mergeada (`ecc52c48`) e PR #75 (guia MCP) mergeada
  (`a0ea360e`); rebase desta branch a critério do Leonardo. Commit a fazer nesta branch, push feito, SEM PR,
  SEM merge (PR a abrir pelo agente principal).

Pendente — só o Leonardo confirma na UI real: fundo branco com e sem Linhas, fundo escuro, parede branca e creme em
Sólido e Material Preview, textura aparecendo no modo Textura.

## Arraste na parede com fantasma e cotas ao vivo (2026-12-08, branch fix/arraste-parede-fantasma-cotas, base master a0ea360e/1.46.3)
- Relato do Leonardo (2026-12-08 11:26 -03, vídeo Promob, análise §6): o arraste do Promob move o módulo no plano da parede em 2D (ao longo + altura), mostra um fantasma verde em wireframe da pegada no destino (o sólido só se move ao soltar), cotas ao vivo no viewport e no painel durante o gesto, grudado na parede e preso aos limites, e o botão direito troca o plano de inserção sem soltar. No nosso arraste (`caffmob.move_on_wall`, T036) faltava o fantasma e a cota ao vivo no viewport; o botão direito cancelava.
- Investigação: o modal do aéreo (`caffmob.mover_aereo_na_parede`, 049) já tinha as 4 cotas no cabeçalho, linhas de cota no overlay GPU e troca de parede sem soltar (pela proximidade do mouse) — mas move o sólido ao vivo e não tem fantasma. O `move_on_wall` movia o sólido ao vivo, mostrava só 3 cotas no cabeçalho (sem Superior), não prendia a altura no teto (só no piso) e não trocava de parede.
- Mudança de comportamento intencional (documentada): durante o gesto o sólido fica na posição original e só o fantasma anda; o clique confirma (um passo de desfazer) e o Esc cancela. O teste de fumaça 002 seção 6a foi atualizado para a nova semântica (fantasma + confirmar).
- Correção: (1) `measure/scene_cotas.py` — prévia do arraste (`definir_preview`/`limpar_preview`/`preview_ativo`, um só arraste por vez): `for_object` devolve as cotas do destino, então o painel de cotas (`ui/object_properties.py`, que lê `for_object(...).compute()`) mostra o destino ao vivo, sem tocar no painel. (2) `move_over/ops_move_on_wall.py` — o modal guarda a colocação pendente (`pending`/`pending_wall`/`pending_length`) e só escreve no sólido ao confirmar (`_aplicar_pendente`, com re-hospedar se a parede trocou, no padrão da porta e do aéreo); altura presa a [0, teto − altura]; botão direito troca a parede sob o mouse (raio, ou a mais próxima na planta — `parede_mais_proxima_xy`, GAP-ARRASTE-04) sem soltar, mantendo altura e afastamento e refazendo a pegada; Esc e `cancel()` restauram pai/posição/rotação/inverso de antes; handler POST_PIXEL desenha o fantasma verde (12 arestas da caixa, `COR_FANTASMA`, 2 px) + as 4 linhas de cota tracejadas com rótulos (o mesmo desenho do aéreo); cabeçalho com parede + 4 cotas + "Botão direito: trocar de parede". Funções puras `arestas_fantasma`/`linhas_cota` (sem `bpy`) para o teste provar a geometria sem renderizar. (3) `overlays/selection_cotas.py` e `overlays/side_cotas.py` — ficam quietos enquanto a prévia está ativa, senão desenhariam as cotas uma segunda vez (as da posição original, no caso do `side_cotas`).
- Teste novo `tests/blender_104_arraste_parede_fantasma_cotas.py` (44 checks, molde do 049 — modal real com `self` falso, ponto e raio injetados): geometria pura do fantasma (12 arestas, largura/altura/profundidade) e das 4 linhas; modal abre com prévia ativa e handler ligado; fantasma anda e o sólido fica; painel lê a cota anterior do destino; trava no vizinho e no fim da parede; altura sobe, prende no teto e no piso; botão direito sem parede não faz nada; botão direito na parede B troca sem soltar e o clique confirma na B; Esc cancela; `cancel()` (interrupção, 3T7M) devolve o módulo. OK em 5.2 e 5.3.
- Verificação: ruff limpo nos 7 arquivos; `check_api.py` OK (707 arquivos). Vizinhos OK em 5.2: 002 (5.2 e 5.3), 049, 039, 090, 080, 067_onda1_cotas, 066_clean_viewport, 066_hetero_group, 067_ciclo_vida; puros de cotas (`test_cotas`, `test_side_cotas`, `test_080_cota_token`, `test_measure_expr`): 36 OK. TLCT sob xvfb + `--enable-event-simulate`: OK (3T7M devolve o módulo). Suíte pura sem regressão vs baseline em worktree limpo de master a0ea360e (2036 testes: 8 falhas idênticas nos dois lados — i18n, biblioteca, door core, packaging; 3 erros de loader idênticos nos dois lados; os 2 erros a mais do baseline são os flaky de packaging por ENOSPC no /tmp, provados no log do baseline).
- Limites honestos: headless prova o estado (fantasma, cotas, posição), não os pixels na tela — o desenho GPU do fantasma e das linhas só o Leonardo confere ao vivo (a espessura de 2 px do fantasma também). Os campos de cota fixa (Medidas laterais, `side_cotas.records`) continuam lendo o sólido, não o destino — só as cotas Anterior/Posterior/Inferior/Superior (RN-04) acompanham o fantasma no painel. Mouse físico não é testável headless.
- Fora do escopo: galeria Peças Soltas (frente 4), menu da porta no botão direito (pedido separado), P1/P3/P4/P6/P8 do vídeo do editor, viewport e guia MCP. O modal do aéreo (`mover_aereo_na_parede`) não ganhou fantasma — continua movendo o sólido ao vivo, como antes.
- Commit a fazer nesta branch, push feito, SEM PR, SEM merge (PR a abrir pelo agente principal).

Pendente — só o Leonardo confirma na UI real: arrastar um balcão na parede e ver o fantasma verde no destino com o sólido parado; ver as 4 cotas ao vivo no viewport e no painel durante o gesto; trocar de parede com o botão direito sem soltar; confirmar com o clique e cancelar com o Esc.

## Galeria — categoria Peças Soltas + portas de armário como itens próprios (2026-12-08, branch feat/galeria-pecas-soltas-portas, base master a0ea360e/1.46.3)

- Categoria fixa "Peças Soltas" na galeria, depois de "Técnico" (`categories_core.SIDEBAR_FIXED`, `loose_core.py`
  puro, padrão do Técnico da PR #69): 34 itens em 5 grupos — Tampos (17), Pernas de mesa (2), Prateleiras (2),
  Portas de armário (3), Componentes (10). Os grupos abrem como filhos na coluna de filtros
  (`draw.sidebar_tree` + `sidebar_open_id`; o clique no grupo filtra a grade) e a frente 2D de cada peça é
  desenhada na célula (`models_core.loose_thumb_shapes` + `draw._draw_loose_symbol`; o tampo é desenhado em
  planta, que é onde o L aparece). Tudo procedural, nenhum modelo externo; a contagem da galeria (113 itens)
  não muda — `catalogo_galeria.py` intacto.
- Tampos e componentes espelham `armario_v2/pecas_avulsas.py` (mesmos ids, rótulos e medidas); perna de mesa
  (quadrada 60×60×720 mm, redonda Ø60×720 mm — altura padrão de mesa, hipótese de trabalho, a spec só lista o
  nome) e prateleira solta (600×300×18 mm) são tipos novos lá (`PECAS` 27 → 30). A prateleira com LED é a mesma
  tábua + o sistema LED do nicho (`led.py`: perfil U, difusor e 1 Area Light sem sombra; fita 30 mm da frente,
  alma encostada na face inferior, luz 2 mm abaixo do difusor). As portas de armário são folhas de verdade
  (`aggregates/leaf.make_leaf` na inserção, não no primeiro toque): giro única 600×700×18 (dobradiça à
  esquerda, 90°), giro dupla 1200×700×18 (duas folhas esquerda/direita), deslizante 1200×700×18 (duas folhas,
  curso de `door_core.door_travel` ≈ 0,529 m) — abrem no toque pelo modo "Abrir Portas e Gavetas" (mecanismo da
  PR #67) e entram no plano de corte como porta (`btm_armario_parte`, papel PORTA, componente POR, fitas nas
  4 bordas, lido pelo adaptador ARMARIO_V2). Só as portas entram no corte; tampos/pernas/prateleiras continuam
  sem BOM, como as peças avulsas de sempre. Rótulos por extenso, sem abreviações.
- Inserção: clique no card ou arraste para a cena (`ops_detail.inserir_peca_solta` → operador novo
  `caffmob.library_insert_loose` em `library_panel/ops_loose.py`, registrado em `library_panel/__init__.py`).
  A profundidade real do componente curvo/côncavo é 95,61 mm (flecha 80 mm + faixa, medida da caixa da
  geometria) — o 600 mm do `PECAS` é a corda do arco, não a profundidade; o registro carrega 95,61 e o teste
  cruza com a geometria.
- Teste novo `tests/blender_105_galeria_pecas_soltas.py` (294 checagens): categoria e grupos, registro cruzado
  com `pecas_avulsas`, símbolo 2D de cada item dentro da caixa, inserção de cada peça solta com medidas reais,
  prateleira com LED acesa (1 Area Light sem sombra, coleção `LED_System_<id>`, fita 30 mm da frente, alma na
  face inferior), giro única 90° no toque e de volta, dupla com as duas folhas a 90°, deslizante 0,529 m sem
  girar, portas no plano de corte (1/2/2 registros POR). OK em 5.2 e 5.3. Limite honesto: headless não
  renderiza os pixels — o teste prova geometria, movimento e LED, não a imagem na tela.
- Verificação: ruff limpo nos arquivos novos/tocados (2 erros pré-existentes em `draw.py:217` e
  `models_core.py:303`, fora desta frente, não tocados); `check_api.py` OK (709 arquivos, sem referência
  desconhecida). Vizinhos OK em 5.2: `blender_095_galeria_tecnico` (52), `blender_096_clicar_abrir_janela_deslizante`
  (29), `blender_092_menu_portas` (35), `blender_093_porta_off` (70); 095 e 096 OK também em 5.3. Suíte pura
  sem regressão vs baseline em worktree limpo de master a0ea360e (2036 testes: 8 falhas + 3 erros nos dois
  lados — os 3 testes de categorias desatualizados desde a PR #69, i18n, cabeçalho da biblioteca, door core,
  paleta, packaging; os 3 erros de loader são `ModuleNotFoundError: bpy` em módulos que importam o `build` da
  raiz). A única falha nova da branch (`test_peca_desconhecida_devolve_vazio` fixava o catálogo em 27) foi
  atualizada para 30 em `tests/test_042_galeria_catalogo.py`.
- Commit a fazer nesta branch, push feito, SEM PR, SEM merge (PR a abrir pelo agente principal).

Pendente — só o Leonardo confirma na UI real: abrir a galeria, ver "Peças Soltas" com os 5 grupos, pegar um
tampo, uma perna de mesa e uma prateleira com LED (e ver o LED aceso), inserir as 3 portas e tocar em cada uma
para ver o movimento devido, e conferir as portas no orçamento/plano de corte.

## Menu de opções da porta no botão direito + clique único para abrir/fechar (2026-12-08, branch fix/menu-porta-opcoes-completo, base master 463a2d5a/1.46.3)

- Pedido do Leonardo (2026-12-08 12:36 e 13:24 -03): ao apertar com o botão direito numa porta na viewport aparece
  o menu da porta JUNTO com as opções de hoje (não é menu separado); e, com o modo abrir ("Abrir portas e gavetas")
  apertado, um toque só com o botão esquerdo em QUALQUER parte da porta abre/fecha — folha, marco, maçaneta e
  dobradiça são parte da porta. Roda em paralelo com a galeria Peças Soltas, sem tocar nela.
- Investigação: o submenu "Portas" da PR #65 só tinha Abrir/Fechar e só existia na porta do armário v2; a porta de
  ambiente da biblioteca ("Porta de giro lisa") não tinha menu nenhum — sem `MENU_ID`, nenhum adaptador de Front a
  resolvia — e o clique no marco dela não abria nada (`front_for_object` no marco de 2 folhas era None e o
  adaptador v2 não resolvia a dobradiça, irmã da folha). A hospedada na parede era excluída pelo flag
  `IS_ENTRY_DOOR_BP` em `_eh_abertura_biblioteca`, embora o flag sozinho não distinga a real (feature 010, gaiola
  com o símbolo de giro `Swing Inside`): a hospedada também o ganha. O inverter do v2 (`inverter_chave`, PR #58)
  já existia; na biblioteca não havia inverter (a folha vira folha de verdade no primeiro toque, PR #67).
- Implementado:
  - Submenu "Portas" generalizado (`armario_v2/menu.py`, mesmo `bl_idname`): as 4 opções na ordem — Inverter folha,
    Abrir/Fechar, Duplicar porta, Excluir — na porta do armário v2 E na porta da biblioteca (solta ou hospedada).
    Na porta, o "Apagar peça" genérico some (o "Excluir" é a mesma ação com o nome certo); gaveta e
    divisória/prateleira intocadas. Abrir/Fechar anima e o rótulo vira; Inverter troca só o lado, mantendo a
    abertura para fora.
  - v2: Inverter reutiliza `caffmob.door_inverter_lado`; Abrir/Fechar reutiliza `caffmob.armario_v2_alternar`;
    Excluir reutiliza `caffmob.armario_v2_apagar_peca` (marca `ajuste.removida` + regenera — apaga de verdade,
    diferente do OFF, que só desativa). Duplicar é o operador novo `caffmob.armario_v2_duplicar_porta`: copia a
    folha + puxador, neutraliza os dados v2 da cópia (`curso_mm = 0`, ponteiros do agregado limpos) e a solta como
    porta da biblioteca ao lado do armário (raiz nova com as props do `popover`) — a cópia não morre no próximo
    Gerar, porque o mecanismo de duplicata do editor apagaria uma porta de largura cheia.
  - Biblioteca: operadores novos `caffmob.porta_biblioteca_alternar` (tween de 0,35 s a 60 Hz, como o modo abrir,
    com `commit` + desfazer no fim), `caffmob.porta_biblioteca_duplicar` (copia a raiz inteira, remapeia pais e
    ponteiros do agregado, uid novo, solta ao lado sem furar a parede) e `caffmob.porta_biblioteca_excluir`
    (apaga a raiz + filhos e devolve o volume da parede: tira os booleans do corte e apaga o cortador
    `Corte_<uid8>`). Inverter estendido em `openings/direcao.py` (`caffmob.door_inverter_lado`, terceira
    ramificação): vira a dobradiça de cada folha de giro no agregado (fecha antes, o update refaz o pivô);
    deslizante avisa e não altera; pivô movido à mão recusa.
  - Clique único: `inspection/fronts.py::fronts_for_object` (lista; o marco de várias folhas traz uma frente por
    folha) + `fronts_for_object` no adaptador da biblioteca + fallback da dobradiça no adaptador v2
    (`direcao.folha_da_porta`); o modal `BTM_OT_InspectFronts` e o `scope_fronts` passam a usar a lista.
    `front_for_object` mantém o contrato de uma frente (marco com 2+ folhas continua None nele).
  - Correção junto (achado desta frente): `_eh_abertura_biblioteca` excluía a porta hospedada pelo flag
    `IS_ENTRY_DOOR_BP` — agora só exclui a porta real (gaiola com o símbolo de giro); a hospedada resolve para o
    menu e o clique. Antes, a hospedada não abria por nenhum adaptador (a real exige o símbolo; a biblioteca
    exigia não ter o flag).
- Teste novo `tests/blender_106_menu_porta_opcoes.py` (80 checagens): menu v2 com as 4 opções junto com as de hoje;
  inverter v2 (FORA_ESQ → FORA_DIR, abre 95°); abrir/fechar v2 anima e o rótulo vira; duplicar v2 (cópia solta ao
  lado, sobrevive ao Gerar, abre no toque); excluir v2 (some da cena e do orçamento); menu da biblioteca com as 4
  opções; inverter da biblioteca (ESQUERDA → DIREITA, continua para fora, abre 90°); duplicar da biblioteca
  (2 portas, as duas abrem, cópia solta); excluir da hospedada (parede volta de 1,998 para 2,25 m³, cortador e
  booleans somem); clique único no caminho real do modal com o raycast falsificado (folha, marco, maçaneta e
  dobradiça abrem e fecham; o marco de 2 folhas abre as duas, 0,718 m cada). **OK em 5.2 e 5.3.**
- Atualizados: `tests/blender_092_menu_portas.py` (o submenu agora tem as 4 opções — os 2 checks de 1 item viraram
  os 4 itens) e `tests/blender_096_clicar_abrir_janela_deslizante.py` (docstring item 2 + check do marco com 2
  frentes). Vizinhos OK em 5.2 e 5.3: 092, 096; 093 (porta OFF) e 090 (porta na parede) OK em 5.2. Suíte pura sem
  regressão vs baseline em worktree limpo de master 463a2d5a (2037 testes: 8 falhas idênticas nos dois lados —
  i18n, biblioteca, door core, packaging; 3 erros de loader idênticos; os 2 erros a mais do baseline são os flaky
  de packaging por ENOSPC no /tmp, provados no log do baseline). Ruff limpo nos arquivos tocados; `check_api.py`
  limpo (709 arquivos).
- Limites honestos: headless não renderiza os pixels e mouse físico não é testável headless — o teste prova o estado
  (menu, animação, posição), não a imagem na tela; o raycast de verdade e o clique do mouse só existem na UI real.
  A cópia da porta v2 mantém os dados da peça inertes (`curso_mm = 0`); a duplicata da porta da biblioteca com a
  folha já convertida remapeia os ponteiros do agregado para a cópia. A porta de correr camarão continua abrindo
  como giro (pré-existente, PR #67).
- Fora do escopo: galeria Peças Soltas (outro agente em paralelo), P1/P3/P4/P6/P8 do vídeo do editor, viewport,
  guia MCP, arraste.
- Commit a fazer nesta branch, push feito, SEM PR, SEM merge (PR a abrir pelo agente principal).

Pendente — só o Leonardo confirma na UI real: botão direito na porta v2 e na porta da biblioteca (solta e na
parede) com as 4 opções; inverter, duplicar e excluir nas duas; um clique em qualquer parte da porta com o modo
abrir ligado (folha, marco, maçaneta, dobradiça) abre e o próximo fecha.

