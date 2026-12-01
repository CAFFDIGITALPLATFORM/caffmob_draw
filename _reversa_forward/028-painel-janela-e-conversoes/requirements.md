# Requisitos — 028 Painel, janela e conversões

Feature aberta em 2026-11-30 a partir do relato do usuário (`/reversa-audit` desta rodada). Cobre dez itens de
produto: um painel da barra lateral que virou duas superfícies para a mesma ferramenta, a janela do construtor presa
num estado sem janela, o submenu **Converter em** com uma opção só, a falta de assistente de conversão na vista, os
travamentos ligados a componentes legados, o campo de medida da seleção múltipla que não aplicava, a medição de malha
sem encaixe nas extremidades e com medidas no centro, e o gerenciador de câmeras escondido do Outliner.

## Contexto

| Fato apurado | Evidência |
| :--- | :--- |
| A sessão da janela do construtor sobrevive ao fechamento da janela pelo sistema: `area_ptr != 0` com a área morta | `sonda` no Blender aberto: `sessao.area_ptr` preenchido, `area_existe: false`, `armario_v2_window_open.poll() == False` |
| O submenu **Converter em** filtrava o Armário pelo `poll` de `armario_v2_gerar_do_modulo` (exige módulo de biblioteca) e não tinha Chapa | `ui/context_menu.py` (antes da 028) |
| O campo de medida da seleção múltipla abria `caffmob.target_multi_apply` por um timer; o diálogo exige contexto de janela e a exceção era engolida | `ui/object_properties.py::_request_multi_apply` (antes da 028) |
| `select_set` rodava dentro de `depsgraph_update_post` | `selection/component_select.py::on_depsgraph_update` (antes da 028) |
| O painel N desenhava as sete abas, as ações e o rodapé do construtor, duplicando a janela | `armario_v2/panel.py` (antes da 028) |
| A medição de malha desenhava um rótulo único no centro da caixa e só aceitava vértice da malha no clique | `mesh_measure/draw.py::_part_labels`, `mesh_measure/window.py::pick_point` |
| A coleção de câmeras não garantia camada visível no view layer | `promob/cameras.py::_colecao` |

## Requisitos funcionais

- **RF-01 (N → CAFFMob Draw enxuto).** O painel da barra lateral mostra só o armário escolhido, as medidas, o estado da
  chapa, a peça escolhida e o vão ativo, com **um** botão que abre a janela do construtor. Abas, campos de divisória,
  gaveta, interno, portas, deslizantes, fundos e as ações do construtor não aparecem na barra lateral.
- **RF-02 (abrir sempre).** Clicar em **Criar armário** / **Abrir armário v2** abre a janela mesmo depois de uma janela
  anterior ter sido fechada pelo botão do sistema; uma sessão órfã nunca bloqueia a abertura.
- **RF-03 (Converter em completo).** Com uma malha selecionada, o submenu **Converter em** oferece **Gaveteiro**,
  **Armário (passo a passo)** e **Chapa MDF**; um operador de um módulo não registrado não impede o desenho do menu.
- **RF-04 (assistente no viewport).** Ao escolher **Converter em → Armário (passo a passo)**, a vista 3D mostra um
  cartão com o papel da vez e a lista dos seis papéis, marca a peça clicada com o papel da vez, aceita **Espaço** para
  pular o papel, **Enter** para converter e **Esc** para cancelar sem deixar marca.
- **RF-05 (componente com Empty controlador).** Com a seleção por componente ligada, clicar em qualquer peça de um
  componente controlado por um `Empty` seleciona o controlador mais alto, que também vira o objeto ativo.
- **RF-06 (sem travar).** A normalização da seleção não escreve no grafo durante `depsgraph_update_post`: o handler
  agenda e quem seleciona é um timer de intervalo zero.
- **RF-07 (medida na seleção múltipla aplica).** Digitar uma medida no painel com dois ou mais objetos selecionados
  aplica a medida em todos, num passo de Desfazer, sem diálogo intermediário e sem transformador paralelo no add-on.
- **RF-08 (encaixe nas extremidades).** Na janela de medição de malha, o Ctrl + clique escolhe o vértice mais próximo
  e, quando não há vértice no raio, a extremidade (canto da caixa) da parte mais próxima; a extremidade sob o cursor
  aparece marcada antes do clique.
- **RF-09 (medida em cada aresta).** As medidas da malha ficam sobre as arestas de cada parte (largura, altura,
  profundidade), deslocadas para fora, com destaque na parte escolhida ou sob o cursor — não num rótulo no centro.
- **RF-10 (câmera na lista).** O gerenciador de câmeras garante a camada da coleção visível e oferece
  **Mostrar na lista**, que seleciona a câmera, a deixa ativa e abre as coleções no Outliner.

## Requisitos não funcionais

- **RN-01.** Nenhuma alteração de produto pode quebrar os ensaios existentes: os que afirmavam a barra lateral cheia
  foram reescritos para o contrato novo (RF-01), e todos os demais seguem intactos.
- **RN-02.** Toda alteração mantém o caminho de desfazer próprio (`undo_push` em um passo) ou o retorno ao instantâneo.
- **RN-03.** O desenho (painel, HUD, prévia, medição) só lê a cena; quem escreve é operador.
- **RN-04.** Textos e comentários novos em português, `line-length = 120` (ruff) e nenhuma API fora do Blender 5.2
  (`docs/rag/tools/check_api.py`).

## Cenários (Gherkin)

```gherkin
Cenário: reabrir a janela depois de fechá-la pelo sistema
  Dado que uma janela do construtor foi aberta e depois fechada pelo botão do sistema
  Quando eu clico em "Criar armário" de novo
  Então a janela do construtor abre normalmente

Cenário: converter uma malha em armário pelo assistente
  Dado uma malha selecionada na vista 3D
  Quando eu escolho "Converter em → Armário (passo a passo)"
  Então um cartão mostra o papel da vez e a lista dos seis papéis
  E cada clique marca a peça com o papel da vez
  E Enter converte com o que está marcado e Esc cancela sem deixar marca

Cenário: selecionar componente com controlador vazio
  Dado um Empty controlador com duas malhas filhas
  Quando eu clico numa das malhas com a seleção por componente ligada
  Então o controlador fica selecionado e ativo

Cenário: medida em dois objetos de mesma largura
  Dado dois objetos selecionados com a mesma largura
  Quando eu digito uma largura no painel
  Então os dois recebem a medida e o Desfazer devolve os dois de uma vez

Cenário: medida manual na medição de malha
  Dado a janela de medição aberta
  Quando eu movimento o cursor com Ctrl
  Então a extremidade que vai receber a medida aparece marcada
  E as medidas de cada parte aparecem sobre as arestas, não no centro
```
