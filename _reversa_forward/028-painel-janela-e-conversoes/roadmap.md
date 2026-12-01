# Roadmap — 028 Painel, janela e conversões

## D-01 · Uma superfície por ferramenta (RF-01)

O construtor v2 é uma janela. A barra lateral fica com o que serve **fora** da janela: saber qual armário está
escolhido, ver as medidas e o estado da chapa, e abrir a ferramenta. As abas, as coleções (divisórias, gavetas,
internos), os campos de caixa e o rodapé Aplicar/Cancelar existem uma vez só, em `panel_window.py`, dentro da janela.

Consequência assumida: `armario_v2/panel.py` perde as funções de desenho do construtor (`_estrutura`, `_divisoes`,
`_gavetas`, `_internos`, `_portas`, `_deslizantes`, `_fundos`, `_desenhar_abas`, `_subcabecalho`, `_janela_vazia`,
`_acoes`). `ABAS` continua existindo como reexportação de `window.ABAS`, a lista canônica das sete abas da janela.

## D-02 · Janela viva é janela cuja área existe (RF-02)

`window.janela_existe(context)` deixa de acreditar no ponteiro: pergunta à cena se a área ainda existe
(`canvas_window.window_alive`). `window.descartar_sessao_morta(context)` limpa a sessão órfã e é chamado no `poll` de
abertura (pelo `execute`) e pelo próprio `poll` de `BTM_OT_ArmarioV2WindowOpen`, que passa o contexto. Um estado por
execução no modal (`_tab_pronta`, `_drag`) é reiniciado no `invoke` — antes era atributo de classe e sobrevivia à
janela anterior.

## D-03 · Menu robusto a módulo não registrado (RF-03)

`hasattr(bpy.ops.caffmob, nome)` não é teste: a busca de operadores do `bpy.ops` é dinâmica. A consulta passa por
`context_menu._disponivel(idname)`, que faz o `poll` dentro de `try` e engole `AttributeError`/`RuntimeError`. O
submenu lista as três conversões; o Gaveteiro continua condicionado ao `poll` dele, e o caminho direto do módulo de
biblioteca (`armario_v2_gerar_do_modulo`) aparece separado, quando vale.

## D-04 · Assistente de conversão na vista (RF-04)

Novo módulo `armario_v2/wizard.py`, no molde do `hud.py` (handler `POST_PIXEL` + operador modal), com estado próprio
(`_state`) e sem tocar no que já existe: o papel de cada peça continua sendo `ponte.PROP_PAPEL`, lido por
`ponte.pecas_marcadas`, e a conversão continua no operador `caffmob.armario_v2_converter_pecas` (nada é gerado nem
movido — RN-02 da 020). O assistente só escreve marcas, limpa as que ele mesmo pôs ao sair e remove o handler.

## D-05 · Vazio controlador é componente (RF-05)

`component.controller_root(obj)` devolve o `Empty` controlador mais alto acima da peça; entra como regra 6 da
precedência de `component_root`, depois das raízes com marca própria e antes do grupo livre. Assim o padrão das
bibliotecas do add-on (`Empty` com malhas filhas) responde ao clique como qualquer componente, e a separação da malha
continua possível pelo caminho normal (Alt + clique e modo de edição).

## D-06 · Selecionar fora do grafo (RF-06)

`depsgraph_update_post` só marca `_pending` e agenda `_aplicar` (`bpy.app.timers.register(..., first_interval=0.0)`).
`_aplicar` faz as mesmas checagens (interruptor, modo objeto, modal rodando, assinatura) e é quem chama `normalize`.
O `unregister` desagenda o timer pendente. Mudar a seleção durante a avaliação do grafo era a origem dos travamentos
com componentes legados e cenas grandes.

## D-07 · Medida aplicada direto, sem diálogo (RF-07)

`_request_multi_apply` chama `target.multi_apply.apply` na hora, com os uids da seleção (ou só o ativo, com a
preferência `aplicar_em_todos` desligada), grava um passo de Desfazer e reporta recusas no campo de erro. O operador
`caffmob.target_multi_apply` continua registrado (API publicada e ensaios), mas o painel não depende mais dele — o
diálogo nas mãos de um timer era o motivo de "não transforma". O editor de transformação do Blender segue sendo o
lugar de transformar; o add-on só aplica o número digitado.

## D-08 · Encaixe e cotas por aresta na medição (RF-08, RF-09)

- `window.pick_point` faz duas passadas: vértices da malha e, sem vértice no raio, cantos das caixas das partes
  visíveis (`core.box_corners`) com raio de 2× `PICK_PX`. Devolve a extremidade de verdade, que depois passa pelo
  `session.snap` (encaixe configurado).
- `draw._part_labels` sai; entra `draw._part_dimensions` + `draw._edge_measure`, que desenham largura, altura e
  profundidade **sobre** as arestas de cada parte, deslocadas para fora, com traços de extremidade na parte escolhida
  ou sob o cursor.
- O cursor com Ctrl marca a extremidade candidata (`Sessao.snap_preview`), desenhada em `_manual_measures`.

## D-09 · Câmera encontrável (RF-10)

`promob.cameras._camada(context, colecao)` devolve a `LayerCollection` da coleção `CAMERAS` com `exclude` e
`hide_viewport` desligados, e é chamada na criação da coleção. O operador `caffmob.camera_revelar` seleciona a câmera,
a deixa ativa, a desoculta e chama `outliner.show_active` nas áreas de Outliner abertas.

## Riscos e mitigação

| Risco | Mitigação |
| :--- | :--- |
| Encolher o painel N esconder um comando que só existia ali | O comando equivalente está na janela (abas e rodapé) e o ensaio 021 foi reescrito para provar o contrato novo |
| O timer de normalização ficar pendente ao desregistrar | `unregister` desagenda e zera `_pending` |
| O assistente deixar marcas ou handler ao sair | Sai por `_encerrar` em todos os caminhos (Esc, botão direito, Enter, falha na conversão, `unregister`) |
| O assistente capturar cliques da vista inteira | Só enquanto o operador está em `RUNNING_MODAL`; teclas não tratadas voltam com `PASS_THROUGH` |
