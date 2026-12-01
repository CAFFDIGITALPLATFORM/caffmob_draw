# Adendo de Elicitação — Editor CAFF MOB em PySide6

**Data:** 1º de dezembro de 2026  
**Documento-base:** `elicitacao-construtor-de-armarios-v2.md`  
**Implementação-alvo:** `mockup_construtor_armarios.py`  
**Tecnologia:** PySide6 / Qt Widgets / `QGraphicsScene` / `QGraphicsView`

Este documento não substitui a elicitação v2.0. Ele registra os requisitos de interação descobertos durante a validação do mockup Python e os critérios específicos para evitar os erros observados no editor Blender que será substituído.

## 1. Requisitos acrescentados

### RF-PY-01 — Zoom independente nas vistas

Cada vista gráfica deve aceitar zoom in e zoom out com a roda do mouse, mantendo o ponto sob o cursor como referência sempre que possível.

**Aceite:** o usuário consegue ampliar e reduzir tanto a vista frontal quanto o corte lateral sem alterar as medidas paramétricas. O zoom de uma vista não pode alterar a escala da outra.

### RF-PY-02 — Pan da cena

Cada vista deve permitir deslocamento da cena com o botão central do mouse ou ferramenta de pan.

**Aceite:** o usuário consegue reposicionar a vista quando o armário ou uma cota estiver fora do centro, sem mover peças do modelo.

### RF-PY-03 — Layout responsivo das vistas

A vista frontal e o corte lateral devem ocupar o espaço central disponível em um divisor redimensionável. O sistema não deve deixar uma grande área vazia entre as vistas nem fixar uma vista em um canto sem motivo funcional.

**Aceite:** ao redimensionar a janela ou o divisor, as duas vistas permanecem visíveis e utilizáveis. O usuário consegue aumentar a área frontal ou lateral conforme a tarefa.

### RF-PY-04 — Seleção contextual de peça

Ao selecionar uma divisória, prateleira, gaveteiro ou outro componente suportado, o editor deve:

1. realçar a peça na vista;
2. atualizar a indicação textual da seleção;
3. abrir ou ativar a aba/painel coerente com o tipo da peça;
4. exibir ações aplicáveis à peça;
5. manter a peça selecionada até nova seleção ou cancelamento.

**Aceite:** selecionar uma divisória não pode resultar em “Nenhuma peça selecionada”. A seleção gráfica e a seleção no painel devem apontar para o mesmo ID estável.

### RF-PY-05 — Inspetor próximo da seleção

A interação de seleção deve permitir que as opções da peça sejam apresentadas junto à região selecionada, por HUD/overlay na cena ou por painel contextual sincronizado. O uso não pode depender exclusivamente de procurar uma opção distante no painel lateral.

**Aceite:** após selecionar uma peça, o usuário consegue identificar suas ações sem perder a referência visual da posição selecionada. Em uma evolução posterior, o inspetor deve ser ancorado no ponto do clique ou toque longo.

### RF-PY-06 — Exclusão determinística

Delete, Backspace, botão de excluir e menu contextual devem remover a peça atualmente selecionada, usando seu ID, e não uma seleção visual implícita ou uma posição aproximada.

**Aceite:** a exclusão remove a peça da lista de divisórias, prateleiras ou gaveteiros, limpa a seleção e redesenha as duas vistas. Se não houver seleção, a mensagem deve informar isso sem alterar o estado.

### RF-PY-07 — Régua vertical editável

A vista frontal deve mostrar uma cota vertical externa correspondente à altura total do armário. A cota deve ser clicável e editável na própria cena.

**Aceite:** duplo clique na cota vertical abre um campo `QLineEdit` embutido na posição da cota. Enter confirma, Escape cancela e a alteração atualiza o estado, o desenho e o JSON. Nenhum `Toplevel` deve ser criado para a edição.

### RF-PY-08 — Cota horizontal editável

A vista frontal deve manter uma cota horizontal externa correspondente à largura total. Ela deve seguir o mesmo contrato de edição inline da régua vertical.

### RF-PY-09 — Cotas adjacentes de peças

Quando uma divisória estiver selecionada, as cotas esquerda e direita do vão devem ser editáveis. Quando uma prateleira estiver selecionada, as cotas inferior e superior devem ser editáveis.

**Aceite:** o commit deve respeitar os limites do vão e uma margem mínima de segurança. O valor inválido não pode corromper o estado.

### RF-PY-10 — Inserção de prateleira

A ação “Adicionar prateleira” deve localizar o maior espaço vertical livre no vão ativo, inserir a prateleira no centro aproximado desse espaço, atribuir ID, selecionar a nova peça e atualizar a vista.

**Aceite:** a ação não pode gerar exceção silenciosa nem deixar a interface sem resposta. Se o armário estiver vazio, deve criar a estrutura mínima ou informar a impossibilidade.

### RF-PY-11 — Abas funcionais

Cada aba do construtor deve responder ao clique e apresentar conteúdo ou ações correspondentes: Estrutura, Divisões, Gavetas, Internos, Portas, Deslizantes e Fundos.

**Aceite:** clicar em uma aba altera o conteúdo visível, registra a aba ativa e não retorna uma área vazia sem mensagem. Os botões de ação devem estar conectados a comandos verificáveis.

### RF-PY-12 — Contrato único de estado

A interface não deve manter uma cópia concorrente das dimensões e peças. Cada item gráfico deve apontar para o objeto do núcleo por ID, e toda mutação deve passar por uma função de domínio.

**Aceite:** selecionar, editar, excluir e exportar devem refletir o mesmo estado em cena, painel e payload `caff_mob_armario_v2`.

## 2. Requisitos não funcionais acrescentados

### RNF-PY-01 — Edição sem janela auxiliar

A edição de medidas deve usar widget embutido na cena, como `QGraphicsProxyWidget` com `QLineEdit`, ou mecanismo equivalente. É proibida a abertura de uma janela separada para largura, altura ou cotas adjacentes.

### RNF-PY-02 — Operação offline

A aplicação deve iniciar sem acesso à internet depois que PySide6 e os assets locais forem preparados. Ícones devem ser carregados de arquivos locais ou de um pacote local auditável.

### RNF-PY-03 — Feedback de erro

Toda ação inválida deve deixar mensagem acionável no rodapé/status bar ou no painel. Erros não podem ser engolidos por `except` silencioso quando impedirem a ação solicitada.

### RNF-PY-04 — Compatibilidade do payload

O editor deve continuar exportando `schema = caff_mob_armario_v2`, `blender_target = 5.2.0`, dimensões em milímetros, estrutura, espessuras, divisórias, prateleiras, gavetas, internos e portas.

## 3. Matriz de aceite da versão PySide6

| Requisito | Situação na versão atual | Evidência/observação |
|---|---|---|
| RF-PY-01 Zoom frontal/lateral | Implementado | Roda do mouse em cada `QGraphicsView` |
| RF-PY-02 Pan | Implementado | Botão central do mouse |
| RF-PY-03 Layout responsivo | Implementado | `QSplitter` horizontal |
| RF-PY-04 Seleção contextual | Implementado | ID, realce, aba e status |
| RF-PY-05 Inspetor próximo | Parcial | Painel sincronizado; HUD ancorado é evolução prevista |
| RF-PY-06 Exclusão | Implementado | Botão, Delete e Backspace por ID |
| RF-PY-07 Régua vertical | Implementado | Cota `height` com editor inline |
| RF-PY-08 Cota horizontal | Implementado | Cota `width` com editor inline |
| RF-PY-09 Cotas adjacentes | Implementado | `vleft`, `vright`, `sbot`, `stop` |
| RF-PY-10 Adicionar prateleira | Implementado | Maior vão livre e seleção automática |
| RF-PY-11 Abas | Implementado | `QTabWidget` com handlers por aba |
| RF-PY-12 Estado único | Implementado no núcleo atual | Itens usam IDs do `Core` |
| RNF-PY-01 Sem janela para cotas | Implementado | `QGraphicsProxyWidget` + `QLineEdit` |
| RNF-PY-02 Offline | Preparado | PySide6 em `.venv-caff`; assets locais ainda podem ser ampliados |
| RNF-PY-03 Feedback | Parcial | Status bar cobre ações principais; ampliar mensagens de validação |
| RNF-PY-04 Payload | Implementado | `caff_mob_armario_v2` |

## 4. Pendências de paridade com o HTML original

Este adendo não declara paridade total com todos os catálogos do HTML. Permanecem itens para evolução: dez modelos completos de gaveta na UI, opções individuais de frentes e contra-frentes, árvore de vãos, portas com todos os estilos, materiais e acabamentos, duplicação com todos os casos de folga, undo/redo, importação do JSON no Blender, plano de corte tabular completo e inspetor ancorado diretamente no ponto de toque.

Essas pendências não invalidam as correções dos erros de interação desta versão, mas devem permanecer visíveis no backlog para que o mockup não seja considerado equivalente ao HTML antes de cumprir os critérios da análise aprofundada.
