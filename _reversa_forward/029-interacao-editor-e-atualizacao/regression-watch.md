# Regression Watch: Interação do editor de armário v2 (onda 1)

> Identificador: `029-interacao-editor-e-atualizacao`
> Data: `2026-12-02`
> Fonte: `_reversa_sdd/domain.md` e `_reversa_sdd/addenda/017-construtor-armario-v2.md` (regras 🟢) e o
> `legacy-impact.md` desta feature

## 1. Watch principal

| ID | Origem (arquivo, seção) | Regra esperada após mudança | Tipo de verificação | Sinal de violação |
|----|-------------------------|-----------------------------|---------------------|-------------------|
| W001 | `armario_v2/interacao.py`, `PASSO` | O snap da janela e do núcleo é de 5 mm em qualquer caminho de edição (mover, redimensionar, duplicar, fixar largura, trocar eixo) | automática | Posição parar em múltiplo de 10 mm, ou `test_029_vaos_edicao`/`test_interacao_armario` voltarem a esperar o passo antigo |
| W002 | `armario_v2/vaos.py`, `mover`/`redimensionar` | Peça nunca sai do vão: para na borda e respeita folga mínima de 80 mm mais a espessura | automática | Peça encostar ou atravessar a vizinha, ou `redimensionar` devolver lista sem recusa |
| W003 | `armario_v2/vaos.py`, `fixar_largura` | Prateleira estica a espessura até encostar; divisória só desloca até zerar a folga, mantendo a espessura | automática | Divisória mudar de espessura, ou prateleira parar antes do encontro |
| W004 | `armario_v2/vaos.py`, `trocar_eixo` | A peça sai do vão de origem, entra no vão que contém o centro e adota posição e espessura do papel de destino; filha incompatível é recusada | automática | Peça aparecer em dois vãos, ou o eixo trocado perder a subárvore |
| W005 | `armario_v2/vaos.py`, `resolver_por_origem` | A chapa casa a linha por `parte.origem`; sem `origem`, cai na ordem das chapas do mesmo papel; sem linha, recusa nomeada | automática | O casamento voltar a depender da posição na lista e uma exclusão apagar a peça errada |
| W006 | `armario_v2/window.py`, `objetos_da_selecao`/`divisao_da_peca` | A exclusão e o destaque usam o `uid` resolvido por `origem`, com a mensagem "Seleção desatualizada…" quando nada casa | presença | Voltar "Nenhuma peça encontrada", ou a exclusão usar `context.active_object` em vez da seleção da janela |
| W007 | `armario_v2/ops_window.py`, modal | O menu abre só depois de 4 s de toque, mostra as seis ações, ignora a soltura que o abriu e fecha com clique fora sem alterar o armário | presença | Menu abrir no clique curto, ativar item na soltura, ou clique fora mover peça |
| W008 | `armario_v2/window.py`/`preview.py`, vistas | `vistas_ativas` sempre contém a FRONTAL, o atalho SPLIT volta a frontal + direita e zoom e pan são independentes por vista | automática | Vista sem frontal, ou o zoom de uma vista mudar o das outras |
| W009 | `armario_v2/window.py`, `encerrar_edicao` | Cada gesto confirmado gera um passo de desfazer e Cancelar (ESC) devolve a posição da partida | presença | Dois passos de desfazer por gesto, ou ESC deixar a peça movida |
| W010 | `armario_v2/vaos.py`, `duplicar` | Sem `distancia`, duplicar mantém o contrato da 017 (meio do maior vão livre); com distância, usa a folga mínima | automática | `test_017_vaos` vermelho, ou a cópia nascer colada na original |
| W011 | `selection/component_select.py` | Com "Seleção por componente" ligada, o clique inscreve os descendentes e mantém o item clicado ativo | automática | Peça filha ficar de fora da seleção da janela |
| W012 | `data/translations/armario_v2.json` | Todo texto novo tem `pt_BR` e `en_US` e cada msgid pertence a um arquivo só | automática | `tests/test_i18n_coverage.py` vermelho por texto sem tradução ou msgid duplicado |

| W013 | `armario_v2/vaos.py`, `_varrer` | Colunas e faixas com largura zero continuam reservando o próprio nome; a peça gravada no caminho vizinho (`.b`/`.a`) permanece no armário quando a divisória encosta na parede | automática | Prateleira somindo de `build.pecas` quando uma divisória vai para a posição 0 ou para o fim do vão |
| W014 | `armario_v2/window.py`, `JanelaSessao.armario_root` | A raiz é re-resolvida pelo nome depois de um desfazer do Blender; nenhum `Object` fica guardado como referência viva | presença | `ReferenceError: StructRNA of type Object has been removed` no desenho da janela ou nos operadores depois de Ctrl+Z |
| W015 | `updater/index.py` | Só versão estritamente maior é oferecida, para a plataforma local; `archive_url` é resolvida contra a URL do índice consultado | automática | Oferecer atualização para quem já está na versão publicada, ou apontar para o MOBI quando o índice veio de outro endereço |
| W016 | `updater/install.py` | Tamanho e sha256 conferidos, `blender_manifest.toml` na raiz, mesmo `id`, backup da versão anterior e troca no diretório de extensões do usuário | automática | Instalar hash divergente ou pacote de outro add-on, escrever no pacote em uso, ou não guardar a versão anterior |
| W017 | `data/translations/armario_v2.json` | Toda ação do menu de toque longo tem tradução nos dois idiomas (inclusive "Rotacionar") | automática | Item do menu em português com a interface em inglês |

| W018 | `move_over/ops_dialog.py`, janela própria | O modal roda na janela em que foi lançado: a janela nova recebe o operador por `temp_override`, o desenho vai para `SpaceImageEditor`, o fallback fica no `SpaceView3D` e handler/janela são removidos em `_finish`, `cancel` e `unregister` | presença | Painel desenhado sem receber mouse/Esc (modal preso na viewport), ou handler/janela órfãos ao fechar |

| W019 | `move_over/ops_dialog.py`, fallback | Sem janela nova (ou com a área convertida) o diálogo continua na viewport, a área volta ao tipo `VIEW_3D` e nenhum ponteiro de janela fica pendurado | presença | Diálogo preso numa área convertida, ou `_SESSAO` com `window_ptr` diferente de zero depois do fallback |

## 2. Histórico de re-extrações

_(vazio: o adendo de `/reversa-sync` ainda não foi gerado)_

## 3. Observações

Sem peso de regressão, mas registradas para a próxima rodada:

- O ensaio `tests/blender_029_janela.py` roda com `--background` (máquina de estados). A passada gráfica foi feita
  em 2026-12-02 com `tests/_gui_029_probe.py` (janela real, quatro vistas, menu, zoom/pan, edição e Ctrl+Z):
  0 falhas, três defeitos corrigidos e as capturas em `%TEMP%/gui029_*.png`.
- A ordem das vistas no desenho (frontal, planta, direita, esquerda) e o enquadramento por vista não foram olhados em
  tela; só o layout puro (`interacao.layout_em_grade`) está coberto por teste.
- `ruff check caffmob_draw/` continua com 2 avisos antigos em `caffmob_draw/armario_v2/panel.py` (import
  `typing.Optional` sem uso e `armario` atribuído e não usado), fora do escopo desta feature.
