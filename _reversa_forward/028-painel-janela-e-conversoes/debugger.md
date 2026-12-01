# Debugger — 028 Painel, janela e conversões (2026-11-30)

Evidência antes de correção. Cada linha diz **o que foi medido**, com que ferramenta, e o veredito.

## Ferramentas

- **Blender aberto (5.2.0 LTS) via MCP, porta 9877** — projeto real do usuário, 1 789 objetos, 1 458 malhas, add-on
  `bl_ext.mobi_caff_digital.caffmob_draw` carregado.
- **Blender headless** (`--background --factory-startup`) para as sondas e os ensaios.
- Sonda desta rodada: `_reversa_bugs/plugin-caffmob-draw/inspections/2026-11-30-auditoria-028/probe_028.py` (17/17).

## Medições

### 1. Janela presa (item 2) — **defeito real, confirmado no Blender aberto**

No projeto do usuário, sem nenhuma janela do construtor aberta:

```
sessao = {window_ptr: 2483565084056, area_ptr: 2493341910392, aberto: true, armario: "Armário v2"}
area_existe  = false          # a área não está em nenhuma janela
janela_existe() = true        # código antigo: só olhava area_ptr
armario_v2_window_open.poll() = false
```

Depois de limpar a sessão órfã (pelo código antigo, à mão):

```
antes_poll = false  →  depois_poll = true
```

Ou seja: a janela tinha sido fechada pelo botão do sistema, o modal nunca recebeu evento, a sessão ficou pendurada com
ponteiro morto e o `poll` recusava **para sempre**. Corrigido em `window.janela_existe/descartar_sessao_morta` e no
`poll` de abrir; provado por `probe_028` (3 verificações) e por `blender_023_janela_open` (OK).

### 2. Painel N (item 1) — **duas superfícies, confirmado por leitura**

`armario_v2/panel.py` desenhava as sete abas, as coleções de divisórias/gavetas/internos, os campos da caixa e o
rodapé Aplicar/Cancelar — o mesmo conteúdo de `panel_window.py`, que é a janela. O ensaio 021 afirmava esse desenho
(5 asserções). Corrigido para porta de entrada; o ensaio foi reescrito e passa 52/52.

### 3. Submenu "Converter em" (itens 3 e 5) — **defeito real de duas camadas**

1. O Armário era o `armario_v2_gerar_do_modulo`, cujo `poll` exige **módulo de biblioteca** — peça solta nunca passava.
2. `hasattr(bpy.ops.caffmob, nome)` responde **True para qualquer nome** (busca dinâmica): com o módulo do operador não
   registrado, `poll()` levanta `AttributeError` e derruba o desenho do menu inteiro. Reproduzido em `probe_028`
   (`AttributeError('Polling operator "bpy.ops.caffmob.convert_to_drawer" error, could not be found')`).

Chapa MDF não existia no menu nem como operador de conversão. Corrigido com `_disponivel`, o assistente e
`caffmob.geometry_from_object`; `probe_028` lista as três opções.

### 4. Componentes legados (item 6) — **duas causas**

- `component_root` não reconhecia `Empty` controlador (o padrão das bibliotecas): a peça clicada não subia. Provado por
  `test_vazio_controlador` e por `normalize` na sonda (peça → controlador, controlador ativo).
- `select_set` dentro de `depsgraph_update_post` reavalia o grafo no meio da avaliação — fonte de travamento em cena
  grande e com componentes legados. O handler passou a agendar; quem seleciona é um timer de intervalo zero.

**O que não foi medido:** uma medição de tempo de quadro antes/depois do travamento em cena real do usuário. A
correção elimina a escrita no grafo durante a avaliação (a causa apontada pelo desenho do código), mas o ganho de
fluidez não foi cronometrado.

### 5. Medida na seleção múltipla (item 7) — **defeito real**

O caminho com a preferência ligada passava por `bpy.app.timers.register(lambda: bpy.ops.caffmob.target_multi_apply(
'INVOKE_DEFAULT', ...))`, e o `invoke` abre `invoke_props_dialog` — que exige contexto de janela. No timer, a exceção
subia e era engolida por `except Exception: pass`. Resultado: **nada acontecia**; com a preferência desligada aplicava
só o ativo ("transforma errado"). Corrigido: aplicação direta por `target.multi_apply.apply` + um passo de Desfazer.

### 6. Medição de malha (item 8) — **defeito real**

`pick_point` só aceitava vértice dentro de `PICK_PX`; a extremidade da caixa (o canto da peça) nunca era achada e o
clique no meio de uma face não fazia nada, sem retorno visual. As medidas de cada parte saíam num único rótulo
central. Corrigido: segunda passada nos cantos das partes, marca da extremidade sob o cursor com Ctrl, e uma cota por
aresta (`probe_028`: três cotas, 600 mm e 400 mm conferidos; `blender_027_medicao_malha` e
`blender_027_arestas_multiplos` OK).

### 7. Gerenciador de câmeras (item 9) — **defeito real de visibilidade**

A coleção `CAMERAS` era ligada à cena, mas a camada dela no view layer não era conferida; coleção excluída deixa a
câmera existindo e invisível na lista. Corrigido com `_camada` + `caffmob.camera_revelar` (botão **Mostrar na lista**).

## Placar medido

| Suíte | Resultado |
| :--- | :--- |
| `probe_028` (sonda desta rodada) | **17/17** |
| `blender_021_mcp_e2e.py` | **52/52** (5 asserções do painel reescritas para o contrato novo) |
| `blender_023_janela_open.py` | OK |
| `blender_017_armario_smoke.py` | OK |
| `blender_017_reabrir_smoke.py` | OK |
| `blender_023_fase7.py` | OK |
| `blender_027_medicao_malha.py` | OK |
| `blender_027_arestas_multiplos.py` | OK |
| `blender_cameras_colecao.py` | 27/27 |
| Suíte pura (`unittest discover`, 1 649 ensaios) | 1 643 OK, 5 pulados, **6 falhas pré-existentes** |
| `ruff check` nos arquivos tocados | limpo |
| `docs/rag/tools/check_api.py` | 649 arquivos, nenhum símbolo fora do 5.2 |

**As 6 falhas da suíte pura são pré-existentes**: rodadas num worktree limpo do `HEAD`, falham igual
(`test_smoke_021::test_library_palette_removed_legacy_dark_green`, `test_library_categories::{fixas_em_ordem,
pastas_soltas, validar_nome}`, `test_bug_EI4W_cabecalho_biblioteca::test_controles_sem_sobreposicao`,
`test_sessao_mobi::test_permissao_e_endereco`). Nenhuma toca arquivo desta rodada; a última é do gate de permissão
POSIX no NTFS.

## Não verificado (declarado, não presumido)

- **Desenho do cartão do assistente** (`wizard.desenhar`): depende de `gpu` e região real. A máquina de estados foi
  provada; o cartão, não.
- **Clique do assistente pela GPU**: `_pick` usa `ray_cast` da cena; provado só por leitura de código.
- **`outliner.show_active`** dentro de `temp_override`: executa só com área de Outliner; no headless e no ensaio atual
  não há Outliner, então o caminho foi pulado (o resto do operador não depende dele).
- **Fluidez do Blender com a seleção por componente ligada em cena grande**: a causa foi removida, o tempo não foi
  medido.
