# Requirements: Interação do editor de armário v2, vistas, janelas flutuantes e atualização

> Identificador: `029-interacao-editor-e-atualizacao`
> Data: `2026-12-02`
> Pasta da extração reversa: `_reversa_sdd/`
> Confidência: 🟢 CONFIRMADO, 🟡 INFERIDO, 🔴 LACUNA / DÚVIDA

## 1. Resumo executivo

O editor de armário v2 passa a entregar o contrato de interação dos três documentos de referência na janela nativa do Blender: menu de toque longo, duplicação com distância inline, rotação, redimensionamento e "fixar largura" com grade de 5 mm, movimentação de divisórias e prateleiras com parada no limite e cotas editáveis. A janela ganha planta baixa, corte direito e corte esquerdo, mantendo a frontal fixa; a exclusão resolve a peça por identificador estável e a seleção por componente destaca o pai e os filhos. "Mover sobre" e a janela de texturas deixam de ficar presos à viewport, a aplicação de textura em duas etapas minimiza a janela, mostra uma prévia fantasma e contorna o alvo. O add-on ainda verifica atualização no startup, baixa com progresso e reinicia o Blender com segurança. O objetivo é eliminar a distância entre o mockup e a janela nativa e os defeitos de campo: exclusão falsa, botões cobertos e ausência de canal de atualização.

## 2. Contexto a partir do legado

Os três documentos de referência da feature ficam em
`novo_arm_building/CAFF_MOB_Construtor_Armarios_Blender_5_2/caff_construtor_armarios_blender_5_2/`; as citações abaixo usam
o nome do arquivo a partir dessa pasta.

| Fonte | Trecho relevante | Confidência |
|-------|------------------|-------------|
| `_reversa_sdd/addenda/017-construtor-armario-v2.md#Vigência` | O construtor atual é o armário v2 (`armario_v2`, `btm_armario`), com as sete abas do mockup, catálogo bilíngue e um passo de desfazer por confirmação; a extração original é anterior a ele. | 🟢 |
| `_reversa_sdd/domain.md#cabinet_editor` | RN-CABINET_EDITOR-01 (fila de pedidos executada por um único modal com `UNDO`), RN-02 (erro bloqueia OK/Aplicar), RN-03 (faixa de medidas) e RN-21 (clique escolhe chapa ou vão). | 🟢 |
| `_reversa_sdd/domain.md#selection` | RN-SELECTION-04 (raiz do componente), RN-06 (excluir leva a subárvore, filhos antes dos pais), RN-09 (Alt+clique isenta) e RN-10 (interruptor de seleção por componente). | 🟢 |
| `_reversa_sdd/domain.md#canvas2d` | RN-CANVAS2D-08: a tela 2D é um Image Editor sem imagem, sem cabeçalho, menus ou barra de ferramentas; só a região lateral. | 🟢 |
| `_reversa_sdd/domain.md#move_over` | RN-MOVE_OVER-01 a RN-MOVE_OVER-06: referencial, raízes, rotação, vínculo com a parede, linhas de encaixe e um alvo por eixo. | 🟢 |
| `_reversa_sdd/library_panel/requirements.md#Regras de Negócio` | A Biblioteca é um painel da viewport com categorias fixas, acervo por ambiente, detalhe e arraste; o estado do painel é único por `WindowManager`. | 🟢 |
| `_reversa_sdd/addenda/biblioteca-acervo-detalhe-arraste.md#Vigência` | O card de detalhe e o arraste de textura/modelo foram entregues; o painel minimiza e o alvo do arraste precisa estar visível. | 🟢 |
| `_reversa_sdd/addenda/080-edicao-medidas-reais.md#Vigência` | A faixa de entrada dimensional é a do master; medida manual, transação e confirmação de cota têm regras próprias que o editor deve respeitar. | 🟢 |
| `elicitacao_requisitos_caff_mob_pyside6_adendo.md#RF-PY-01..12` | Contrato de interação: zoom/pan independentes, layout responsivo, seleção contextual por ID, exclusão determinística, réguas e cotas editáveis na cena, cotas adjacentes, inserção de prateleira, abas funcionais e estado único. | 🟢 |
| `elicitacao_requisitos_caff_mob_pyside6_adendo.md#RNF-PY-01..04` | Edição de medida sem janela auxiliar, operação offline, feedback de erro acionável e compatibilidade do payload `caff_mob_armario_v2`. | 🟢 |
| `analise_requisitos_caff_mob.md#3.3` | O protótipo usa arraste de divisórias/prateleiras, snap de 10 mm, long-press de aproximadamente 520 ms, duplicação só com folga de 80 mm mais a espessura e edição inline com margem de 40 mm. | 🟢 |
| `analise_requisitos_caff_mob.md#5` e `#9` | Lacunas P0 de paridade de estado, árvore de vãos e importação JSON; critérios para declarar equivalência ao HTML, incluindo arraste com snap e cotas gerais/adjacentes. | 🟢 |
| `mockup_construtor_armarios.py#Core` | Estado único, IDs `vdiv`/`shelf`/`dbank`, exclusão por ID, duplicação e mensagem "Nenhuma peça selecionada" quando não há seleção. | 🟡 (protótipo) |
| `mockup_construtor_armarios.py#InlineEditor` | Campo `QLineEdit` embutido na cena, Enter confirma, Esc cancela, sem janela separada; é o comportamento de referência para o editor inline. | 🟡 (protótipo) |
| `caffmob_draw/armario_v2/window.py#aplicar_lote`, `#objetos_da_selecao` e `#uid_selecionado` | `objetos_da_selecao` filtra `root.children` comparando `item['nome']` da seleção com `obj.name`; a peça cujo nome não casa não entra no lote e `aplicar_lote` levanta "Nenhuma peça selecionada". A ligação correta entre a peça do preview e a divisória/prateleira é o campo `origem`. | 🟢 (código atual) |
| `caffmob_draw/armario_v2/interacao.py#posicao_com_distancia` | O commit de cota adjacente usa snap de 10 mm e margem de 40 mm; responde "Peça não encontrada" quando o uid não existe. | 🟢 (código atual) |
| `caffmob_draw/move_over/ops_dialog.py#_layout` | O diálogo "Mover Sobre" é desenhado na região e preso ao retângulo dela. | 🟢 (código atual) |
| `caffmob_draw/library_panel/draw.py#layout` | A Biblioteca é um overlay desenhado na viewport, com retângulo próprio e modo MIN/OPEN. | 🟢 (código atual) |
| `caffmob_draw/selection/component_select.py` | A normalização promove a seleção à raiz do componente; os filhos não recebem destaque próprio. | 🟢 (código atual) |
| `caffmob_draw/blender_manifest.toml` | Versão atual do add-on: `1.39.0`; é a fonte da versão local para o verificador de atualização. | 🟢 |
| `_reversa_sdd/deployment.md#Re-extração 2026-10-10` | A distribuição atual é um ZIP local instalado por "Install from Disk"; não existe verificador de atualização no add-on. | 🟢 |
| `.agents/skills/publicar-addon-mobi/references/runbook-mobi.md#4-o-que-o-publicar-addon-valida-e-faz` | O índice oficial do MOBI publica um `.zip` por plataforma com `archive_size` e `archive_hash` (sha256); é a fonte verificável para o updater. | 🟢 (processo do projeto) |

O estado atual já entrega zoom e pan por vista, seleção por clique, cotas adjacentes em diálogo, ligação da peça à divisória por `origem` e o snap de 10 mm com margem de 40 mm. Esta feature parte desse estado: não reespecifica o que já está provado, mas altera os contratos de gesto, de exclusão, de vistas e de janelas, e acrescenta o updater.

**Glossário mínimo:** vão é o espaço interno entre duas peças ou entre uma peça e a lateral do armário; peça é uma chapa gerada pelo construtor (divisória, prateleira, porta, fundo etc.); vista de corte é o desenho ortográfico do armário em um plano; updater é o verificador e instalador de atualização do add-on.

## 3. Personas e cenários de uso

| Persona | Objetivo | Cenário-chave |
|---------|----------|---------------|
| Marceneiro ou projetista de móveis | Ajustar o armário com gestos diretos, sem procurar botão no painel | Segura a divisória, escolhe Mover no menu, arrasta com snap de 5 mm e digita a distância livre entre as divisões |
| Usuário vindo do Promob | Reproduzir o menu de contexto e as cotas inline do construtor | Toca longo na prateleira, escolhe Rotacionar ou Redimensionar e confirma o valor na própria peça |
| Aplicador de texturas | Aplicar uma textura sem que a janela cubra a superfície-alvo | Escolhe a textura; a janela minimiza, uma prévia fantasma acompanha o cursor, a face é contornada e o clique aplica só ali |
| Suporte ou instalador | Manter o add-on atualizado sem reinstalar o ZIP à mão | Inicia o Blender, aceita a atualização, acompanha o progresso e reinicia com o mesmo arquivo |

## 4. Regras de negócio novas ou alteradas

1. **RN-01 — Janela nativa é a única superfície de edição.** O editor continua sendo a janela própria do Blender que edita o armário v2, com as sete abas e os botões OK/Aplicar/Cancelar; nenhuma interação desta feature abre uma janela do sistema só para editar largura, altura ou cota. 🟢
   - Origem no legado: `_reversa_sdd/domain.md#canvas2d` (RN-CANVAS2D-08); `_reversa_sdd/addenda/017-construtor-armario-v2.md#Vigência`.
   - Tipo: reutilizada.
2. **RN-02 — Um gesto, um passo de desfazer.** Menu, mover, rotacionar, redimensionar, fixar largura, duplicar e excluir passam pela fila e pelo modal com `UNDO`; o commit grava um único passo; Esc ou cancelar restaura o estado anterior sem resíduo. 🟢
   - Origem no legado: `_reversa_sdd/domain.md#cabinet_editor` (RN-CABINET_EDITOR-01); `_reversa_forward/023-janela-mockup-construtor/requirements.md` (RN-02).
   - Tipo: reutilizada.
3. **RN-03 — Grade de 5 mm e parada no limite.** Todo deslocamento, redimensionamento e deslocamento de duplicata usa múltiplos de 5 mm; a peça nunca ultrapassa o limite interno do armário nem invade a peça vizinha; o valor exibido é a dimensão ou a distância livre, sempre em milímetros. 🟡
   - Origem no legado: `analise_requisitos_caff_mob.md#3.3` (snap de 10 mm); `caffmob_draw/armario_v2/interacao.py` (passo de 10 mm).
   - Tipo: alterada (10 mm → 5 mm).
4. **RN-04 — Toque longo de 4 s abre o menu contextual.** Com o botão ainda pressionado, o menu abre ancorado no ponto de pressão com seis ações: Duplicar, Medida do armário, Mover, Rotacionar, Redimensionar e Fixar largura; itens inválidos para a peça ou para o estado ficam desabilitados com o motivo; a soltura logo após a abertura não ativa item nenhum — só um novo clique ou toque escolhe; clique fora ou Esc fecha sem alterar o armário. 🟢
   - Origem no legado: `analise_requisitos_caff_mob.md#3.3` (long-press de aproximadamente 520 ms); `mockup_construtor_armarios.py#Core` (menu contextual).
   - Tipo: alterada (520 ms → 4 s; menu com seis ações, incluindo Mover).
5. **RN-05 — Mover é uma ação do menu.** Escolher **Mover** inicia a movimentação da peça no eixo dela — vertical para a prateleira, horizontal para a divisória; a peça acompanha o ponteiro em múltiplos de 5 mm e para no limite ou na peça vizinha; o valor inline entre as peças vizinhas é editável durante o movimento; soltar confirma e Esc cancela. Não existe limiar próprio de 5 s: o gesto de entrada é o toque longo de 4 s de RN-04; um toque de 5 s não inicia movimento por si só. 🟢
   - Origem no legado: `analise_requisitos_caff_mob.md#3.3` (arraste com snap); `elicitacao_requisitos_caff_mob_pyside6_adendo.md#RF-PY-09` (cotas adjacentes).
   - Tipo: alterada (arraste direto → opção Mover do menu de 4 s; 10 mm → 5 mm).
6. **RN-06 — Medida do armário no menu.** O item "Medida do armário" abre o editor inline da dimensão geral da vista ativa: largura na frontal, altura nas vistas laterais, profundidade na planta ou no corte lateral; o campo vem preenchido com o valor atual; o commit respeita a faixa de medidas e regenera as peças; valor inválido não altera o estado. 🟢
   - Origem no legado: `elicitacao_requisitos_caff_mob_pyside6_adendo.md#RF-PY-07` e `#RF-PY-08`; `_reversa_sdd/addenda/080-edicao-medidas-reais.md#Vigência`.
   - Tipo: reutilizada (o editor de medida já existe na janela).
7. **RN-07 — Rotacionar 90° troca o papel da peça.** A prateleira vira divisória e a divisória vira prateleira no plano da vista ativa: o eixo da peça troca entre `VERTICAL` e `HORIZONTAL`, o vão de destino é o que contém o centro depois do giro, `posicao` e `espessura` saem do papel de destino e o encaixe no vão e no limite é refeito; se a peça girada não couber, a ação é recusada com mensagem e nada muda; o veio da chapa não gira nesta feature; o giro é um passo de desfazer. 🟢
   - Origem no legado: pedido do titular; não há regra de rotação no construtor v2.
   - Tipo: nova.
8. **RN-08 — Redimensionamento parcial.** Arrastar a extremidade livre altera só aquele lado; o lado oposto fica ancorado; o snap é de 5 mm; o valor aparece inline na extremidade; digitar um valor absoluto confirma; o valor é limitado pelo vão e pela espessura mínima; valor inválido não altera a peça. A dimensão livre é o comprimento da prateleira no eixo X e a altura da divisória no eixo Z. 🟡
   - Origem no legado: `elicitacao_requisitos_caff_mob_pyside6_adendo.md#RF-PY-09` (cotas adjacentes editáveis); `mockup_construtor_armarios.py#InlineEditor`.
   - Tipo: alterada (cota em diálogo → campo inline na extremidade; 10 mm → 5 mm).
9. **RN-09 — Fixar largura fecha o vão conforme o tipo da peça.** Na prateleira, o comprimento cresce até a lateral, o topo ou a peça vizinha, com o lado oposto ancorado; na divisória a espessura não muda — a peça se desloca até zerar a folga contra a lateral ou a peça vizinha; o resultado respeita a grade de 5 mm e a margem mínima; se o vão não comportar, ou se a folga já for zero, a ação não altera nada e mostra o motivo; um passo de desfazer. 🟢
   - Origem no legado: pedido do titular; `analise_requisitos_caff_mob.md#3.3` (margem de 40 mm no commit).
   - Tipo: nova.
10. **RN-10 — Duplicação com distância inline.** A duplicata nasce na posição da original e entra em modo de movimento; o número começa em 0 e representa a distância entre as duas peças; digitar define a distância entre divisórias no eixo X ou entre prateleiras no eixo Z; soltar sem digitar mantém o deslocamento snapado; sem folga mínima de 80 mm mais a espessura, a duplicação é recusada com mensagem. 🟢
    - Origem no legado: `analise_requisitos_caff_mob.md#3.3` (duplicação só com 80 mm mais a espessura); `mockup_construtor_armarios.py#Core` (duplicação e IDs).
    - Tipo: alterada (deslocamento fixo → distância inline; 10 mm → 5 mm).
11. **RN-11 — Exclusão determinística por identificador estável.** Excluir pelo botão, por Delete/Backspace ou pelo menu resolve a peça pelo identificador estável que liga a chapa à divisória/prateleira, em qualquer vista; com peça selecionada, nunca responde "Nenhuma peça encontrada" nem "Nenhuma peça selecionada"; seleção obsoleta é re-resolvida ou recebe mensagem específica sem alterar o armário; a exclusão limpa a seleção, redesenha todas as vistas e é um passo de desfazer; a primeira exclusão de uma divisória recém-gerada, na vista frontal, é o caso mínimo de aceite e não pode responder "Nenhuma peça encontrada". 🟢
    - Origem no legado: `elicitacao_requisitos_caff_mob_pyside6_adendo.md#RF-PY-06`; `_reversa_sdd/domain.md#selection` (RN-SELECTION-06); defeito atual em `caffmob_draw/armario_v2/window.py#aplicar_lote` (busca por nome).
    - Tipo: alterada (correção de contrato).
12. **RN-12 — Seleção por componente com destaque dos filhos.** Com a opção "Seleção por componente" ligada, clicar em qualquer descendente seleciona a raiz do componente como peça ativa e destaca visualmente todos os descendentes da subárvore do módulo — não o conjunto de peças da mesma vista; as ações valem uma única vez para o conjunto, não uma vez por filho; Alt+clique isenta a peça; desligar a opção volta à seleção individual. 🟢
    - Origem no legado: `_reversa_sdd/domain.md#selection` (RN-SELECTION-04, RN-SELECTION-06, RN-SELECTION-09, RN-SELECTION-10); `caffmob_draw/selection/component_select.py`.
    - Tipo: alterada (a raiz já sobe; o destaque dos filhos e a ação atômica são novos).
13. **RN-13 — Vistas de corte: frontal fixa, planta, direita e esquerda opcionais.** A vista frontal sempre existe e não pode ser removida; o usuário adiciona ou remove planta baixa, corte direito e corte esquerdo; cada vista tem zoom e pan próprios; o layout reflui sem cobrir o painel lateral; remover uma vista não altera o armário; a seleção é compartilhada entre as vistas pelo mesmo identificador. 🟢
    - Origem no legado: `elicitacao_requisitos_caff_mob_pyside6_adendo.md#RF-PY-01` e `#RF-PY-03`; `caffmob_draw/armario_v2/preview.py` (frontal e corte lateral).
    - Tipo: alterada (uma vista lateral → três vistas de corte; frontal fixa).
14. **RN-14 — Janelas flutuantes fora da viewport.** "Mover sobre" e a janela principal de texturas (Biblioteca em MAX) são janelas flutuantes arrastáveis pelo título para qualquer área do Blender, inclusive para fora da área 3D View, sem serem presas ao retângulo da região; a posição é lembrada por sessão ou workspace; "restaurar posição" volta ao padrão; ao abrir, elas não cobrem os botões OK/Aplicar/Cancelar do editor. 🟡
    - Origem no legado: `_reversa_sdd/domain.md#move_over`; `_reversa_sdd/library_panel/requirements.md#Regras de Negócio`; `caffmob_draw/move_over/ops_dialog.py#_layout` (limite atual).
    - Tipo: alterada (janela presa à região → janela flutuante).
15. **RN-15 — Aplicação de textura em duas etapas minimiza a janela.** Ao escolher uma textura na janela flutuante, a janela minimiza para uma aba ou thumbnail compacta e a textura entra em modo de aplicação; uma prévia fantasma acompanha o cursor na viewport; o clique aplica e o Esc cancela, restaurando a janela e o estado anterior. 🟢
    - Origem no legado: `_reversa_sdd/addenda/biblioteca-acervo-detalhe-arraste.md#Vigência`; `caffmob_draw/library_panel/ops_drag.py`.
    - Tipo: alterada (arraste contínuo → aplicação em duas etapas com prévia fantasma).
16. **RN-16 — Alvo de textura contornado e identificado.** Durante a aplicação, a superfície sob o cursor que pode receber a textura é contornada e recebe um rótulo curto com o nome da face ou do objeto; a prévia fantasma acompanha o cursor; alvo inválido não recebe contorno ou recebe marca de recusa; o clique aplica a textura somente no alvo contornado; o contorno e o rótulo desaparecem ao aplicar ou cancelar. 🟡
    - Origem no legado: pedido do titular; `_reversa_sdd/library_panel/requirements.md#Regras de Negócio` (arraste do detalhe).
    - Tipo: nova.
17. **RN-17 — Verificação de atualização no startup.** Ao iniciar o Blender, uma vez por sessão, o add-on compara a versão do manifesto local com a versão publicada no repositório oficial de extensões; se houver versão maior, mostra um diálogo com Aceitar e Recusar, a versão atual, a versão nova e um resumo; "Recusar" dispensa a pergunta naquela sessão; falha de rede ou de índice não bloqueia o startup; e um botão **Verificar agora** nas preferências dispara a mesma checagem, com feedback de versão disponível ou erro. 🟡
    - Origem no legado: `caffmob_draw/blender_manifest.toml`; `_reversa_sdd/deployment.md#Re-extração 2026-10-10` (distribuição manual); `.agents/skills/publicar-addon-mobi/references/runbook-mobi.md` (canal oficial).
    - Tipo: nova.
18. **RN-18 — Download com progresso e reinício seguro.** O download mostra uma barra estilo slide: indeterminada enquanto o tamanho não é conhecido e determinada de 0 a 100% depois, com bytes quando disponíveis; o download é cancelável e não bloqueia a interface; ao concluir, o add-on oferece "Reiniciar agora" e "Depois"; "Reiniciar agora" salva o arquivo atual com confirmação se houver alterações, fecha o Blender e o relança com o mesmo arquivo; se o relançamento falhar, o Blender permanece aberto e mostra a instrução manual. 🟡
    - Origem no legado: pedido do titular; `_reversa_sdd/deployment.md#Re-extração 2026-10-10`.
    - Tipo: nova.
19. **RN-19 — Fonte oficial e verificação de integridade.** O updater usa HTTPS e o índice oficial do MOBI; confere identificador do add-on, versão, `archive_size` e `archive_hash` (sha256) do pacote da plataforma; recusa versão igual ou menor; guarda a versão anterior para rollback; aborta sem instalar se qualquer verificação falhar. 🟡
    - Origem no legado: `.agents/skills/publicar-addon-mobi/references/runbook-mobi.md#4-o-que-o-publicar-addon-valida-e-faz` (índice e hash); decisão de segurança desta feature.
    - Tipo: nova.
20. **RN-20 — Feedback acionável e acessível.** Toda ação inválida deixa mensagem no rodapé ou no painel com o motivo e o próximo passo; nenhum erro é engolido por `except` silencioso; itens desabilitados do menu explicam o motivo; a barra de status mostra o gesto e o valor corrente; o menu e os campos são operáveis por teclado e Esc cancela. 🟢
    - Origem no legado: `elicitacao_requisitos_caff_mob_pyside6_adendo.md#RNF-PY-03`; `_reversa_sdd/domain.md#cabinet_editor` (RN-22).
    - Tipo: reutilizada.

## 5. Requisitos Funcionais

| ID | Requisito | Prioridade | Critério de aceite | Confidência |
|----|-----------|------------|--------------------|-------------|
| RF-01 | Preservar a janela nativa do construtor v2 como superfície de edição, com as sete abas, a barra "Selecionado: …" e OK/Aplicar/Cancelar. | Must | A janela abre com a vista frontal, as sete abas e os três botões; nenhum módulo PySide6/Qt é importado; fechar e reabrir mantém o armário v2 e a seleção por ID; com o armário vazio, o empty state aparece e as ações de peça ficam desabilitadas. | 🟢 |
| RF-02 | Oferecer o menu de toque longo de 4 s com Duplicar, Medida do armário, Mover, Rotacionar, Redimensionar e Fixar largura. | Must | Pressionar 4 s sobre uma peça abre o menu no ponto; os seis itens aparecem; soltar o botão logo após a abertura não ativa item nenhum; itens inválidos ficam desabilitados com motivo; "Medida do armário" abre o campo da dimensão da vista ativa; clique fora ou Esc fecha sem alterar o armário. | 🟢 |
| RF-03 | Movimentar prateleira no eixo Z e divisória no eixo X pela ação Mover do menu, com snap de 5 mm, parada no limite e distância inline editável. | Must | Escolher Mover abre o movimento no eixo da peça; cada passo é múltiplo de 5 mm; a peça para no limite ou na vizinha; o campo inline mostra a distância livre e aceita digitação; soltar grava um passo e Esc restaura. | 🟢 |
| RF-04 | Rotacionar a peça em 90° no plano da vista ativa, trocando o papel entre prateleira e divisória e recalculando o encaixe. | Must | A peça gira 90°, troca o eixo, mantém o centro e é reencaixada no vão que contém o centro; se não couber no vão ou no limite, a ação é recusada com mensagem e nada muda; um passo de desfazer. | 🟢 |
| RF-05 | Redimensionar parcialmente a peça pela extremidade livre, com snap de 5 mm, valor inline na extremidade e edição absoluta. | Must | Arrastar a extremidade muda só aquele lado; o lado oposto fica ancorado; o valor encaixa em 5 mm e aparece na extremidade; digitar o valor absoluto confirma; valor fora do vão ou abaixo do mínimo não altera; um passo de desfazer. | 🟡 |
| RF-06 | Fixar largura fechando o vão disponível: a prateleira cresce até a lateral, o topo ou a peça vizinha; a divisória se desloca até encostar, sem mudar a espessura. | Must | Na prateleira o comprimento cresce com o lado oposto ancorado; na divisória só a posição muda e a espessura fica igual; a folga zera na grade de 5 mm, respeitando a margem mínima; vão que não comporta ou folga já nula: recusa com motivo e nada muda; um passo de desfazer. | 🟢 |
| RF-07 | Duplicar a peça com distância inline começando em 0 e digitação da distância entre as peças. | Must | A cópia nasce sobre a original e o campo mostra 0 mm; digitar 250 posiciona a cópia a 250 mm; sem folga de 80 mm mais a espessura, a duplicação é recusada com mensagem; um passo de desfazer. | 🟢 |
| RF-08 | Excluir a peça selecionada por identificador estável, em qualquer vista, sem falso "Nenhuma peça encontrada". | Must | Selecionar uma divisória na frontal ou no corte e excluir remove a peça, inclusive na primeira exclusão de uma divisória recém-gerada na vista frontal, limpa a seleção e redesenha as vistas; com peça selecionada, a mensagem "Nenhuma peça encontrada" não aparece; seleção obsoleta recebe mensagem específica sem apagar outra peça; um passo de desfazer. | 🟢 |
| RF-09 | Com a seleção por componente ativa, selecionar a raiz e destacar todos os descendentes ao clicar em qualquer parte do componente. | Must | Clicar em um filho deixa a raiz ativa e contorna todos os descendentes da subárvore do módulo, não todas as peças da vista; excluir, mover e duplicar agem uma única vez no conjunto; Alt+clique seleciona só a peça; desligar a opção volta à seleção individual. | 🟢 |
| RF-10 | Manter a vista frontal fixa e permitir adicionar ou remover planta baixa, corte direito e corte esquerdo. | Must | A frontal não pode ser removida; as outras três aparecem e somem sob comando; cada uma tem zoom e pan próprios; o layout não cobre o painel lateral; remover vista não altera o armário; a seleção é a mesma por ID. | 🟢 |
| RF-11 | Tornar a janela "Mover sobre" flutuante e arrastável para fora da área 3D View. | Must | A janela é arrastada pelo título para qualquer área do Blender e não fica presa ao retângulo da viewport; a posição é lembrada; "restaurar posição" volta ao padrão; ela não cobre os botões do editor ao abrir. | 🟡 |
| RF-12 | Tornar a janela principal de texturas flutuante e arrastável para fora da área 3D View. | Must | A janela de texturas tem o mesmo comportamento de arraste e memória de posição da "Mover sobre"; ao abrir, não cobre OK/Aplicar/Cancelar; "restaurar posição" volta ao padrão. | 🟡 |
| RF-13 | Minimizar a janela de texturas durante a aplicação de textura e restaurá-la ao aplicar ou cancelar. | Must | Escolher a textura minimiza a janela e inicia o modo de aplicação com prévia fantasma; o clique aplica; aplicar ou cancelar restaura o estado anterior; Esc cancela sem aplicar. | 🟢 |
| RF-14 | Contornar e identificar a superfície que receberá a textura durante a aplicação. | Must | A face sob o cursor que pode receber a textura é contornada e recebe um rótulo curto com o nome da face/objeto; a prévia fantasma acompanha o cursor; alvo inválido não recebe contorno ou recebe marca de recusa; o clique aplica só no alvo contornado; o contorno e o rótulo somem ao aplicar ou cancelar. | 🟡 |
| RF-15 | Verificar atualização no startup, uma vez por sessão, com diálogo Aceitar/Recusar e botão **Verificar agora** nas preferências. | Must | A verificação compara a versão local com a publicada; se houver versão maior, mostra Aceitar/Recusar com as duas versões e um resumo; "Recusar" não instala e não repete na sessão; falha de rede não bloqueia o startup; o botão **Verificar agora** dispara a mesma checagem e mostra versão disponível ou erro. | 🟡 |
| RF-16 | Exibir o download da atualização com barra de progresso estilo slide, cancelável e sem bloquear a interface. | Must | A barra é indeterminada até o tamanho ser conhecido e depois vai de 0 a 100%, com bytes quando disponíveis; cancelar interrompe e mantém a versão atual; a interface continua respondendo durante o download. | 🟡 |
| RF-17 | Oferecer o reinício do Blender após a instalação, com salvamento e relançamento seguro. | Must | Ao concluir, oferece "Reiniciar agora" e "Depois"; "Reiniciar agora" salva o arquivo com confirmação, fecha e relança com o mesmo arquivo; se o relançamento falhar, o Blender permanece aberto e mostra a instrução manual. | 🟡 |
| RF-18 | Instalar atualização somente de fonte oficial e verificada, com backup e rollback. | Must | Usa HTTPS e o índice oficial; confere identificador, versão, tamanho e sha256; recusa versão igual ou menor; guarda a versão anterior e restaura se a instalação falhar; verificação falha não instala nada. | 🟡 |
| RF-19 | Dar feedback acionável e acessível para toda ação inválida. | Should | Toda recusa mostra motivo e próximo passo no rodapé ou painel; itens desabilitados explicam o motivo; Esc cancela; rótulos textuais acompanham as cores; o menu e os campos são operáveis por teclado. | 🟢 |
| RF-20 | Lembrar o conjunto de vistas, o zoom/pan de cada uma e a posição das janelas flutuantes por sessão ou workspace. | Should | Reabrir a janela restaura as vistas e o zoom/pan; reabrir as janelas flutuantes restaura a posição; na primeira vez usa o padrão; nada disso grava geometria ou peças no `.blend`. | 🟡 |

## 6. Requisitos Não Funcionais

| Tipo | Requisito | Evidência ou justificativa | Confidência |
|------|-----------|----------------------------|-------------|
| Desempenho | Abrir a janela em menos de 2 s; redesenhar o preview em menos de 200 ms por commit; responder ao arraste em até 50 ms por quadro; nenhum evento bloquear a thread principal por mais de 100 ms. | `_reversa_forward/023-janela-mockup-construtor/requirements.md#6`; `_reversa_sdd/architecture.md#Integrações e distribuição` (callbacks no thread principal). | 🟢 |
| Desempenho | A verificação de atualização tem timeout de 3 s e não congela a interface; o resultado é aplicado na thread principal. | Decisão desta feature; regra do projeto de não tocar `bpy` fora da thread principal. | 🟡 |
| Segurança | O updater usa somente HTTPS e o índice oficial; verifica identificador, versão, tamanho e sha256 antes de instalar; não executa código baixado antes da verificação; mantém backup e rollback. | `.agents/skills/publicar-addon-mobi/references/runbook-mobi.md`; decisão de segurança desta feature. | 🟡 |
| Segurança | Nenhuma escrita fora das pastas do add-on e do usuário; a instalação é atômica e uma falha não corrompe a versão em uso. | `_reversa_sdd/deployment.md#Re-extração 2026-10-10`; regra não-destrutiva do Reversa. | 🟡 |
| Observabilidade | Cada verificação, download e instalação registra versão local, versão publicada, origem, hash e resultado no console; falhas têm motivo; nenhum `except` silencioso. | `elicitacao_requisitos_caff_mob_pyside6_adendo.md#RNF-PY-03`. | 🟢 |
| Compatibilidade | Blender 5.2; Windows, Linux e macOS; sem PySide6/Qt no add-on; núcleo de cálculo importável sem `bpy`; `check_api.py` sem API desconhecida. | `caffmob_draw/blender_manifest.toml`; regras do projeto em `CLAUDE.md`. | 🟢 |
| Acessibilidade | Menu e campos operáveis por teclado; Esc cancela; foco visível; rótulos textuais além da cor; contraste adequado. | `elicitacao_requisitos_caff_mob_pyside6_adendo.md#RNF-PY-03`; decisão desta feature. | 🟡 |
| Internacionalização | Todos os textos novos em pt-BR e en-US pelo mecanismo de internacionalização (i18n) existente. | Regra do projeto; `caffmob_draw/data/i18n.py`. | 🟢 |
| Testabilidade | Testes puros para snap, limites, rotação, fixar largura, duplicação e resolução de exclusão; testes de fumaça no Blender para vistas, janelas flutuantes e updater com servidor HTTP falso. | `CLAUDE.md#Comandos`; harness de testes do projeto. | 🟢 |
| Offline | O editor e as texturas funcionam sem internet; a verificação de atualização é a única chamada de rede no startup e a falha não bloqueia o uso. | `elicitacao_requisitos_caff_mob_pyside6_adendo.md#RNF-PY-02`; decisão desta feature. | 🟢 |
| Persistência | Vistas, zoom/pan e posições das janelas são preferências de sessão ou workspace, não dados do armário. | Decisão desta feature; `_reversa_sdd/addenda/017-construtor-armario-v2.md#Vigência`. | 🟡 |

## 7. Critérios de Aceitação

```gherkin
Cenário: Menu de toque longo em uma divisória
  Dado o armário v2 montado com uma divisória
  Quando pressiono a divisória por 4 s
  Então o menu contextual abre no ponto da pressão com Duplicar, Medida do armário, Mover, Rotacionar, Redimensionar e Fixar largura
  E soltar o botão logo após a abertura não ativa nenhuma ação
  E fechar o menu com Esc não altera o armário

Cenário: Medida do armário pelo menu
  Dado o menu aberto em uma peça
  Quando escolho "Medida do armário" e digito 1200 mm
  Então a largura do armário passa a 1200 mm, as peças são regeneradas e a medida fica num único passo de desfazer
  E um valor fora da faixa não altera o armário

Cenário: Mover divisória com snap de 5 mm
  Dado uma divisória selecionada entre dois vãos
  Quando abro o menu com toque longo e escolho Mover, arrastando 12 mm para a direita
  Então a divisória anda 10 mm, para antes da vizinha e mostra a distância livre editável
  E soltar grava um passo de desfazer

Cenário: Mover prateleira e digitar a distância
  Dado uma prateleira selecionada
  Quando escolho Mover no menu, arrasto para cima e digito 300 mm no campo inline
  Então a prateleira fica a 300 mm da prateleira de baixo, sem invadir a de cima
  E Esc antes do commit restaura a posição original

Cenário: Duplicar com distância iniciando em zero
  Dado uma divisória selecionada com folga suficiente
  Quando escolho Duplicar
  Então a cópia nasce sobre a original e o campo inline mostra 0 mm
  E digitar 250 mm posiciona a cópia a 250 mm da original
  E sem folga de 80 mm mais a espessura a duplicação é recusada com mensagem

Cenário: Rotacionar 90 graus
  Dado uma prateleira selecionada
  Quando escolho Rotacionar
  Então a prateleira vira divisória, mantém o centro e é reencaixada no vão que contém o centro
  E se a peça girada não couber no vão, a ação é recusada e nada muda

Cenário: Redimensionar parcial com valor absoluto
  Dado uma prateleira selecionada
  Quando arrasto a extremidade livre até 415 mm
  Então o valor encaixa em 415 mm, o lado oposto não se move e o campo aparece na extremidade
  E digitar 500 mm confirma 500 mm; digitar um valor impossível não altera a peça

Cenário: Fixar largura preenche o vão
  Dado uma prateleira com 120 mm de folga até a lateral
  Quando escolho Fixar largura
  Então a prateleira ocupa o vão até a lateral, com folga zero e respeito à grade de 5 mm
  E se o vão não comportar a peça, a ação é recusada com mensagem

Cenário: Fixar largura em uma divisória
  Dado uma divisória com 120 mm de folga até a divisória vizinha
  Quando escolho Fixar largura
  Então a divisória se desloca até encostar na vizinha, com a espessura inalterada
  E se a folga já for zero, a ação não altera nada e mostra o motivo

Cenário: Excluir divisória selecionada
  Dado uma divisória selecionada na vista frontal
  Quando escolho "Excluir peça"
  Então a divisória é removida, a seleção é limpa e as vistas são redesenhadas
  E a mensagem "Nenhuma peça encontrada" não é exibida

Cenário: Excluir com seleção obsoleta
  Dado uma divisória selecionada que foi regenerada e não existe mais
  Quando escolho "Excluir peça"
  Então o editor informa que a peça não existe mais e não altera o armário
  E a seleção é limpa ou refeita pelo identificador estável, sem apagar outra peça

Cenário: Seleção por componente
  Dado a opção "Seleção por componente" ligada e um módulo com filhos
  Quando clico em uma peça filha
  Então a raiz do componente fica ativa e todos os descendentes são destacados
  E uma exclusão remove o componente uma única vez; Alt+clique seleciona só a peça

Cenário: Vistas de corte
  Dado a janela aberta na vista frontal
  Quando adiciono planta baixa, corte direito e corte esquerdo
  Então as três vistas aparecem sem cobrir o painel lateral, cada uma com zoom e pan próprios
  E a frontal não pode ser removida; remover as outras não altera o armário

Cenário: Mover sobre fora da viewport
  Dado a janela "Mover sobre" aberta
  Quando arrasto pelo título para fora da área 3D View
  Então a janela continua visível sobre a outra área do Blender, sem ser presa ao retângulo da viewport
  E ao reabrir, a posição é lembrada; "restaurar posição" volta ao padrão

Cenário: Aplicação de textura em duas etapas
  Dado a janela de texturas flutuante aberta e uma textura escolhida
  Quando inicio a aplicação e movo o cursor para uma face do armário
  Então a janela minimiza, uma prévia fantasma acompanha o cursor e a face é contornada e identificada com o nome do objeto
  E ao clicar, a textura é aplicada só na face contornada e a janela restaura; Esc cancela e restaura sem aplicar

Cenário: Atualização disponível
  Dado o Blender iniciado com a versão 1.39.0 e o índice publicado com 1.40.0
  Quando a verificação de startup termina
  Então aparece o diálogo com Aceitar e Recusar e as duas versões
  E "Recusar" dispensa a pergunta nesta sessão; "Aceitar" inicia o download com barra de progresso
  E o botão "Verificar agora" nas preferências dispara a mesma checagem e mostra o resultado

Cenário: Falha de atualização
  Dado o download concluído com hash divergente
  Quando o updater verifica o pacote
  Então a instalação é abortada, a versão atual continua funcionando e o motivo é exibido
  E nenhum reinício é oferecido

Cenário: Reinício após atualizar
  Dado o pacote verificado e instalado
  Quando escolho "Reiniciar agora"
  Então o Blender salva o arquivo com confirmação, fecha e relança com o mesmo arquivo
  E se o relançamento falhar, o Blender permanece aberto e mostra a instrução manual
```

Rastreabilidade dos requisitos funcionais para os cenários:

| RF | Cenário(s) |
|----|------------|
| RF-01 | Todos os cenários partem da janela aberta; "Vistas de corte" verifica a frontal fixa. |
| RF-02 | Menu de toque longo; Medida do armário pelo menu. |
| RF-03 | Mover divisória com snap de 5 mm; Mover prateleira e digitar a distância. |
| RF-04 | Rotacionar 90 graus. |
| RF-05 | Redimensionar parcial com valor absoluto. |
| RF-06 | Fixar largura preenche o vão; Fixar largura em uma divisória. |
| RF-07 | Duplicar com distância iniciando em zero. |
| RF-08 | Excluir divisória selecionada; Excluir com seleção obsoleta. |
| RF-09 | Seleção por componente. |
| RF-10 | Vistas de corte. |
| RF-11 | Mover sobre fora da viewport. |
| RF-12 | Aplicação de textura em duas etapas (janela de texturas) e Mover sobre fora da viewport (comportamento comum). |
| RF-13 | Aplicação de textura em duas etapas. |
| RF-14 | Aplicação de textura em duas etapas. |
| RF-15 | Atualização disponível; Falha de atualização. |
| RF-16 | Atualização disponível. |
| RF-17 | Reinício após atualizar. |
| RF-18 | Falha de atualização. |
| RF-19 | Todos os cenários negativos (mensagens de recusa e Esc). |
| RF-20 | Vistas de corte e Mover sobre fora da viewport (memória de estado). |

## 8. Prioridade MoSCoW

A feature é ampla: o editor, as janelas e o updater podem ser entregues em duas ondas sem perder o contrato do titular. Os itens Must formam a onda 1 (interação, exclusão, seleção e vistas) e a onda 2 (janelas, texturas e atualização); os Should são acabamento e podem entrar depois sem bloquear a paridade.

| Item | MoSCoW | Justificativa |
|------|--------|---------------|
| RF-01 | Must | Sem a janela nativa e as sete abas, a feature não tem onde acontecer. |
| RF-02 | Must | O menu de toque longo é o caminho de descoberta das ações pedidas. |
| RF-03 | Must | A movimentação com snap e limite é o gesto central do editor. |
| RF-04 | Must | A rotação é uma das seis ações explícitas do menu. |
| RF-05 | Must | O redimensionamento parcial com valor inline é o que o mockup já cobria e o editor ainda não. |
| RF-06 | Must | "Fixar largura" é uma das seis ações explícitas do menu. |
| RF-07 | Must | A duplicação com distância inline é o fluxo de produtividade pedido. |
| RF-08 | Must | A exclusão falsa é um defeito de campo que bloqueia a edição. |
| RF-09 | Must | A seleção por componente é a base para editar e excluir conjuntos. |
| RF-10 | Must | As vistas de planta, direita e esquerda são o núcleo da paridade visual pedida. |
| RF-11 | Must | A janela "Mover sobre" presa à viewport cobre os botões e impede o fluxo. |
| RF-12 | Must | A janela de texturas presa à viewport tem o mesmo problema. |
| RF-13 | Must | Sem a minimização, a janela cobre o alvo da aplicação. |
| RF-14 | Must | Sem o contorno e o rótulo, o usuário não sabe qual face receberá a textura. |
| RF-15 | Must | A verificação no startup é o canal de atualização pedido. |
| RF-16 | Must | O progresso é a única forma de o usuário saber que o download está vivo. |
| RF-17 | Must | Instalar sem reiniciar deixa a versão nova inativa. |
| RF-18 | Must | Atualizar sem verificar hash expõe a instalação a pacote corrompido ou trocado. |
| RF-19 | Should | Melhora a experiência e a acessibilidade, mas não bloqueia o fluxo principal. |
| RF-20 | Should | A memória de vistas e posições é conveniência; o padrão atende o primeiro uso. |
| Notas de versão detalhadas no diálogo de atualização | Could | O resumo de uma linha basta para decidir; notas completas podem vir depois. |
| Atualização automática sem confirmação | Won't | O titular pediu confirmação com Aceitar/Recusar; instalar sozinho contraria o controle do usuário. |
| PySide6/Qt dentro do add-on | Won't | O Blender 5.2 não embarca PySide6; o contrato é de comportamento, não de tecnologia. |
| Histórico undo/redo multi-passo no editor | Won't | O editor usa o passo único do Blender por gesto; multi-passo é evolução separada. |

## 9. Esclarecimentos

### Sessão 2026-12-02

- **Q:** Como separar o toque longo de 4 s (menu) do de 5 s (movimentação) no mesmo alvo?
  **R:** Opção (c) com o ajuste do titular: **um único gesto** — deixar pressionado abre o menu, e o **movimento é
  um item do menu**. Fica assim: o menu abre aos 4 s com o botão ainda pressionado e traz seis ações, incluindo
  Mover; a soltura logo após a abertura não ativa item nenhum (o ponto da pressão cai dentro do menu, então só um
  novo clique ou toque escolhe); o limiar de 5 s deixa de existir como gesto separado. Reescritas RN-04, RN-05,
  RF-02 e RF-03 e os cenários de mover.
- **Q:** O que "rotacionar 90°" muda na peça?
  **R:** (a) no plano da vista ativa, **trocando o papel**: prateleira vira divisória e vice-versa. O eixo troca
  entre `VERTICAL` e `HORIZONTAL`, o vão de destino é o que contém o centro depois do giro, `posicao` e `espessura`
  saem do papel de destino e o encaixe é refeito; não couber = recusa com mensagem e nada muda. O veio da chapa não
  gira nesta feature. Reescritas RN-07 e RF-04 e o cenário de rotação.
- **Q:** O que "fixar largura" faz quando a peça é uma divisória?
  **R:** (a) na prateleira e (b) na divisória: o comprimento da prateleira cresce até a lateral, o topo ou a
  vizinha, com o lado oposto ancorado; a divisória **não estica a espessura** — ela se desloca até zerar a folga
  contra a lateral ou a vizinha. Reescritas RN-09 e RF-06; cenário novo "Fixar largura em uma divisória".

### Sessão 2026-12-03

- **Q:** O gesto de 5 s para mover substitui o menu de 4 s?
  **R:** Não. Mantém-se RN-05: o menu abre aos 4 s e Mover é um item; não há segundo limiar de 5 s.
- **Q:** A janela principal de texturas deve sair da viewport?
  **R:** Sim. A Biblioteca em MAX é uma janela flutuante, arrastável para fora da 3D View e com posição lembrada; a redação antiga da T032 deve ser alinhada a RF-12/RN-14.
- **Q:** O que é um "componente" na seleção por componente?
  **R:** A subárvore do módulo: a raiz e todos os descendentes reais. Não é o conjunto de peças da mesma vista.
- **Q:** Qual é o cenário mínimo do erro de exclusão?
  **R:** Divisória recém-gerada, na vista frontal, na primeira exclusão. A peça deve ser removida sem "Nenhuma peça encontrada".
- **Q:** Quais rótulos o diálogo de atualização deve usar?
  **R:** Manter os atuais: "Aceitar/Recusar" e "Reiniciar agora/Depois".

**Segunda rodada (auditoria):**

- **Q:** Como o usuário dispara a verificação manual de atualização?
  **R:** Por um botão **Verificar agora** nas preferências do add-on, com o mesmo contrato da verificação de startup e feedback de versão disponível ou erro.
- **Q:** Como a textura é aplicada com a Biblioteca em janela própria?
  **R:** Em duas etapas, com prévia fantasma: escolher a textura na janela flutuante, a janela minimiza, a prévia acompanha o cursor na viewport e o clique aplica na face contornada. O arraste direto entre janelas fica descartado.
- **Q:** Como a face-alvo é identificada?
  **R:** Além do contorno, recebe um rótulo curto com o nome da face ou do objeto ao lado da borda.

## 10. Lacunas

Nenhuma lacuna em aberto: as três dúvidas (D-01 a D-03) foram fechadas em 2026-12-02 e as oito decisões de 2026-12-03 estão registradas na seção de esclarecimentos.

**Fora de escopo por decisão:**

- PySide6/Qt dentro do add-on: o contrato de interação dos três documentos vale para a janela nativa; a tecnologia do mockup não é importada.
- Histórico undo/redo com vários passos: cada gesto continua sendo um passo do Blender; multi-passo é feature separada.
- Atualização automática sem confirmação e reinstalação silenciosa: o fluxo é sempre Aceitar/Recusar e o reinício é oferecido, não imposto.
- Gesto separado de 5 s para mover: descartado; Mover é um item do menu de 4 s.
- Janela de texturas presa à viewport: descartada; a Biblioteca em MAX é uma janela flutuante fora da 3D View.
- Arraste direto de textura entre janelas: descartado; a aplicação é em duas etapas, com prévia fantasma e clique.
- Janela sempre-no-topo do sistema operacional: "fora da viewport" significa fora da área 3D View, sobre qualquer área do Blender ou da tela, não uma janela que flutua sobre outros aplicativos.
- Assinatura criptográfica do pacote: a verificação desta feature é HTTPS mais `archive_hash`; assinatura é endurecimento futuro.

## 11. Histórico de alterações

| Data | Alteração | Autor |
|------|-----------|-------|
| 2026-12-02 | Versão inicial gerada por `/reversa-requirements` | reversa |
| 2026-12-02 | `/reversa-clarify`: D-01, D-02 e D-03 fechadas; RN-04, RN-05, RN-07, RN-09, RF-02 a RF-06, cenários, rastreabilidade e MoSCoW atualizados | reversa |
| 2026-12-03 | `/reversa-clarify`: mantidos 4 s + menu, janela de texturas flutuante, componente como subárvore, exclusão de divisória recém-gerada e rótulos Aceitar/Recusar no updater | reversa |
| 2026-12-03 | `/reversa-clarify` (2ª rodada): botão Verificar agora, aplicação de textura em duas etapas com prévia fantasma e rótulo da face junto ao contorno | reversa |
