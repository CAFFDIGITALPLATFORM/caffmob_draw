# Data Delta — 029 interação do editor, janelas e atualização

> Data: `2026-12-02`
> Base extraída: `_reversa_sdd/data-dictionary.md`, `_reversa_sdd/addenda/017-construtor-armario-v2.md`,
> `caffmob_draw/armario_v2/props.py`
> Regra: só o que muda. O que não aparece aqui continua como está.

## 1. Resumo

A feature muda **pouco schema persistente** e bastante **estado de sessão**. O único campo persistente envolvido
(`BTM_PG_ArmarioParte.origem`) já existe desde o `Gerar` do v2 e passa a ser usado como chave de ligação. Vistas,
zoom/pan, posição das janelas e estado do updater são transientes (sessão ou preferência), não vão para o `.blend`
como dado do armário.

## 2. Modelo persistente (`.blend`)

### 2.1 `BTM_PG_ArmarioParte.origem`

| Aspecto | Estado antes | Estado depois |
|---|---|---|
| Schema | `bpy.props.StringProperty()` já registrada | inalterado |
| Preenchimento | `build.py` grava `origem_uid=divisao.uid` nas chapas de divisória e prateleira | inalterado |
| Uso pelo editor | nenhum (a exclusão vai por nome; o menu, por índice) | **chave de ligação** entre a peça de cena e a linha de `armario.divisoes` |
| Ausência do valor | irrelevante | fallback pela ordem das chapas do mesmo papel (armário gerado antes do campo) |

**Migração:** nenhuma. Armário antigo fica com `origem == ''` e usa o fallback; o próximo `Gerar` preenche.

### 2.2 `Divisao` (spec de vãos, gravada no armário)

Sem campo novo. O que muda é a **semântica** de dois campos que já existem:

| Campo | Antes | Depois |
|---|---|---|
| `eixo` | `VERTICAL` ou `HORIZONTAL`, fixado na criação | alterável por **Rotacionar** (`D-04`); troca o papel da peça |
| `posicao` | mm a partir do início do vão, no eixo da peça | recalculada no vão de destino após o giro, com grade de 5 mm |
| `espessura` | vem do papel (`espessura_divisoria` / `espessura_prateleira`) | vem do papel de **destino** após o giro |
| `vao` | vão que contém a peça | muda para o vão que contém o centro depois do giro |

Nenhuma coleção nova. `armario.divisoes` continua sendo a lista única de divisórias e prateleiras.

## 3. Estado transiente da janela (`JanelaSessao`, `armario_v2/window.py`)

Não vai para o `.blend`; morre com a janela.

| Campo | Hoje | Depois | Motivo |
|---|---|---|---|
| `vista` | `'SPLIT' \| 'FRONTAL' \| 'LATERAL'` | atalho de compatibilidade: `SPLIT` = frontal + direita; `FRONTAL` = só frontal | toolbar existente e ensaio 023 |
| `vistas_ativas` | não existe | tupla, sempre com `'FRONTAL'`; opcionais `'PLANTA'`, `'DIREITA'`, `'ESQUERDA'` | RF-10 / RN-13 |
| `zoom_frontal`, `pan_frontal`, `zoom_lateral`, `pan_lateral` | existem | mantidos; `zoom_lateral` reutilizado pela vista que estiver à direita e ganha par por vista nova | RF-10 (zoom e pan próprios) |
| `selecionados` | lista de `{nome, vista}` | inalterado no formato; passa a receber os descendentes quando a seleção por componente está ligada | RF-09 / RN-12 |
| `menu` | não existe | `{'aberto', 'ancora', 'dono', 'acao'}` | RF-02 / D-02 |
| `edicao` | não existe | `{'modo': 'MOVER' \| 'REDIMENSIONAR' \| 'DUPLICAR' \| 'ROTACIONAR', 'uid', 'valor', 'campo'}` | RF-03 a RF-07 |

**Ordem de limpeza.** `menu` e `edicao` são reiniciados no `invoke` do modal e no fechamento da área, não em
atributo de classe — o defeito de estado que sobrevive à janela já foi corrigido na 028.

## 4. Estado do arraste e da Biblioteca

| Chave | Onde | Antes | Depois |
|---|---|---|---|
| `WindowManager.btm_library.mode` | `library_panel/props.py` | `MIN` / `OPEN` / `MAX` | mesmo enum; durante o arraste o valor vai para `MIN` e o anterior é restaurado no fim |
| Alvo da aplicação | não persiste | não existia | `{'objeto', 'face', 'poligono', 'valido', 'textura', 'rotulo'}` em memória do modal, para a prévia fantasma, o contorno, o rótulo e a aplicação |

Sem campo novo de preferência: a minimização é comportamento, não configuração. A verificação manual é um operador (`Verificar agora`) que reutiliza `verificar_no_startup` e o mesmo estado de sessão; não cria campo persistente. Na revisão de 2026-12-03, o alvo da aplicação é preenchido pelo modal na viewport depois que a textura é escolhida na janela flutuante.

## 5. Updater

### 5.1 Preferências do add-on (persistem nas preferências do Blender)

| Campo | Tipo | Padrão | Papel |
|---|---|---|---|
| `verificar_no_startup` | bool | `True` | liga a verificação de uma vez por sessão |
| `canal` | enum `estavel` | `estavel` | reserva para canal futuro; hoje só o índice oficial |
| `ultima_verificacao` | string ISO | `''` | diagnóstico e throttling |

### 5.2 Estado de sessão (`WindowManager.btm_updater`)

| Campo | Tipo | Papel |
|---|---|---|
| `dispensada_versao` | string | versão que o usuário recusou nesta sessão (RN-17) |
| `disponivel` | bool | há versão maior publicada |
| `versao_remota` | string | versão do índice |
| `pacote` | struct | `url`, `tamanho`, `hash` do pacote da plataforma |
| `baixando` | bool | download em andamento |
| `bytes_recebidos`, `bytes_total` | int | barra determinada; `bytes_total == 0` = indeterminada |
| `status` | enum | `OCIOSO`, `VERIFICANDO`, `BAIXANDO`, `VERIFICADO`, `INSTALANDO`, `PRONTO`, `ERRO` |
| `erro` | string | motivo legível; nunca engolido |

**Nada disso grava geometria, peça ou armário.** Perder o estado numa sessão nova só repete a pergunta de atualização.

## 6. Contrato de dados exportado (`caff_mob_armario_v2`)

**Sem mudança.** `RNF-PY-04` e o schema continuam iguais: dimensões em mm, estrutura, espessuras, divisórias,
prateleiras, gavetas, internos e portas. O giro de uma peça altera `eixo` e `posicao` dentro da lista de divisórias —
que já é exportada por item —, não a forma do payload.

## 7. Migrações necessárias

Nenhuma. A lista abaixo é o que **não** precisa ser feito, e por quê:

| Migração candidata | Precisa? | Motivo |
|---|---|---|
| Preencher `origem` em armários antigos | não | o fallback por ordem de chapas cobre; o próximo `Gerar` escreve |
| Converter `sessao.vista` para `vistas_ativas` | não | sessão é transiente e o atalho `SPLIT` mantém o comportamento |
| Reescrever coleção de divisórias | não | nenhum campo novo em `Divisao` |
| Renomear objetos de peça | não | a identificação deixa de depender do nome |

## 8. Revisão 2026-12-03

Nenhum campo novo. A Biblioteca MAX continua usando `WindowManager.btm_library.mode` e a posição da janela continua
no `WindowManager`; o gesto em duas etapas usa o estado transiente do modal (textura escolhida, face, polígono)
descrito em §4. A exclusão por `origem` e o destaque da subárvore são comportamento, não schema. O payload
`caff_mob_armario_v2` segue inalterado.

## 9. Revisão 2026-12-03 (2ª rodada)

Nenhum campo persistente novo. O botão **Verificar agora** é um operador que reutiliza o índice e o estado de
sessão do updater. A prévia fantasma usa a textura escolhida e o alvo transitório (`objeto`, `face`, `poligono`,
`rotulo`), sem gravar nada no `.blend`. O payload `caff_mob_armario_v2` segue inalterado.
