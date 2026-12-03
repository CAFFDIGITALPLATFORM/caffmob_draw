# Cross-check — 029 interação do editor, janelas e atualização

> Identificador da feature: `029-interacao-editor-e-atualizacao`
> Data: `2026-12-03` · revisão pós-clarify e pós-delta de ações
> Documentos analisados:
> - [`requirements.md`](../requirements.md)
> - [`roadmap.md`](../roadmap.md)
> - [`actions.md`](../actions.md)
> - [`data-delta.md`](../data-delta.md)
> - [`interfaces/mobi-index.md`](../interfaces/mobi-index.md)
> - `_reversa_sdd/domain.md#selection`, `#canvas2d`, `#move_over`, `#cabinet_editor` e `#library_panel`
> - `_reversa_sdd/architecture.md#Integrações e distribuição`

## Resumo

| Métrica | Valor |
|---------|-------|
| Total de findings | 4 |
| CRITICAL | 0 |
| HIGH | 2 |
| MEDIUM | 1 |
| LOW | 1 |

**Veredito:** o plano e as ações estão estruturalmente sãos (44 ações, 35 concluídas, 9 abertas, sem ciclo e sem conflito de `[//]`). Restam duas lacunas de cobertura — a verificação manual do updater e a identificação da face-alvo — e uma inconsistência de contrato: os requisitos ainda descrevem “arraste”, enquanto a D-15/T042 adotam aplicação em duas etapas.

## Findings

| ID | Severidade | Eixo | Descrição | Onde está |
|----|------------|------|-----------|-----------|
| A001 | HIGH | Cobertura | RF-15/RN-17 exigem verificação manual nas preferências, mas nenhuma decisão ou ação cria o botão/operador “Verificar agora”; as ações só cobrem startup, diálogo e registro | `requirements.md` RN-17/RF-15; `roadmap.md` D-12; `actions.md` T029/T035/T037 |
| A002 | HIGH | Consistência | RN-15/RN-16/RF-13/RF-14 e o cenário “Arraste de textura” descrevem arraste contínuo; D-15/T042/onboarding descrevem aplicação em duas etapas. O contrato de aceite ficou ambíguo | `requirements.md` RN-15/RN-16/RF-13/RF-14 e Gherkin; `roadmap.md` D-15; `actions.md` T042 |
| A003 | MEDIUM | Cobertura | RF-14/RN-16 exigem contorno **e identificação** com o nome da face/objeto; D-11/T034 só descrevem o contorno, e o onboarding assume “identificada” | `requirements.md` RF-14/RN-16; `roadmap.md` D-11; `actions.md` T034; `onboarding.md` §9 |
| A004 | LOW | Consistência | D-10/D-11 e T033/T034 continuam usando “arraste” depois da D-15; padronizar a terminologia quando A002 for resolvido | `roadmap.md` D-10/D-11; `actions.md` T033/T034 |

## A001 — Verificação manual do updater sem ação

A RF-15 é Must e fecha o critério com “a verificação manual existe nas preferências”. O roadmap D-12 e as ações T029/T035/T037 cobrem apenas `verificar_no_startup`, o diálogo Aceitar/Recusar, a barra e o registro no `load_post`. Não existe ação para um operador ou botão “Verificar agora” nas preferências. Sem isso, o critério de aceite de RF-15 não pode ser provado. A direção é `/reversa-plan` ou `/reversa-to-do` para acrescentar a ação (provavelmente em `caffmob_draw/updater/ui.py` ou `props.py`); se a verificação manual sair do escopo, `/reversa-clarify` deve remover a exigência da RF-15.

## A002 — “Arraste” x aplicação em duas etapas

A RN-15/RN-16 e as RF-13/RF-14 pedem que o arraste continue, que a janela minimize e que a face seja contornada. A D-15, a T042 e o onboarding adotam um gesto em duas etapas: escolher a textura na janela flutuante, minimizar, e aplicar na viewport com um modal. A mudança é tecnicamente necessária — a investigation §9 e a D-15 provam que não há drag-and-drop entre janelas no Blender 5.2 em Python —, mas o requisito não foi reescrito. Do jeito que está, o aceite de RF-13/RF-14 não pode ser verificado: o texto exige um arraste que o plano não promete. A direção é `/reversa-clarify` para reescrever RN-15/RN-16/RF-13/RF-14 e o cenário “Arraste de textura” para “aplicação em duas etapas”, deixando explícito que o resultado (minimizar, contornar, aplicar só no alvo) é preservado e o gesto direto entre janelas não é. Depois, `/reversa-plan`/`/reversa-to-do` alinham D-10/D-11 e T033/T034.

## A003 — Identificação da face-alvo

A RF-14/RN-16 exigem que a face seja “contornada e identificada com o nome da face ou do objeto”. A D-11 e a T034 descrevem apenas o contorno por overlay; o onboarding §9 afirma que a face fica “contornada e identificada”, mas não há decisão nem ação que defina o rótulo. Isso pode produzir um aceite parcial: o contorno existe, o nome não. A direção é `/reversa-plan` para acrescentar a identificação à D-11/T034 (texto ou rótulo junto ao contorno) ou `/reversa-clarify` se o nome não for necessário.

## A004 — Terminologia residual de “arraste”

A D-10 e a D-11 ainda dizem “durante o arraste”, e as T033/T034 foram atualizadas para “aplicação de textura”, mas mantêm o vocabulário antigo. Não é um novo contrato, é limpeza: quando A002 for resolvido, padronizar “aplicação em duas etapas” em D-10/D-11/T033/T034 e no restante do onboarding.

## Itens verificados que passaram

### Cobertura

- Todos os 20 RFs aparecem na tabela de cobertura do roadmap e do actions.
- D-15 tem ação correspondente (T042); a exclusão de divisória recém-gerada tem T043; a subárvore da seleção tem T044.
- O cenário “Atualização disponível” foi atualizado para Aceitar/Recusar e está coberto por T035/T037/T041.
- O cenário “Seleção por componente” está coberto por T020/T044.
- O cenário “Excluir divisória selecionada” está coberto por T012/T013/T043.
- O cenário “Arraste de textura” é a exceção de A002; os demais cenários mapeiam para RFs com ação.

### Consistência

- Identificadores RF-01..RF-20, RN-01..RN-20, D-01..D-15 e T001..T044 existem; não há ID fantasma.
- “Componente” agora significa subárvore do módulo em RN-12, RF-09, D-08, T020 e T044.
- “Biblioteca em MAX” significa janela própria em RN-14, RF-12, D-09, D-15, T032 e T038.
- “Aceitar/Recusar” e “Reiniciar agora/Depois” estão alinhados em RN-17/RN-18, RF-15/RF-17, D-12 e T035/T036.
- O contrato `interfaces/mobi-index.md` aparece no roadmap §7 e não mudou com o delta.

### Coerência com o legado

- RN-SELECTION-04/06/09/10, RN-CANVAS2D-08, RN-MOVE_OVER-01..06 e RN-CABINET_EDITOR-01 continuam respeitadas.
- A mudança da Biblioteca para janela própria está declarada como `regra-alterada` no roadmap §5 e coberta por RN-14/D-09/D-15; não é uma contradição silenciosa.
- A janela “Mover sobre” mantém o `MoveOver` e só troca a superfície de desenho, como o roadmap §5 registra.

### Sanidade do actions

- 44 ações no total; 35 `[X]` e 9 `[ ]` (T032, T033, T034, T038, T039, T040, T042, T043, T044).
- 13 ações `[//]`; nenhum par `[//]` compartilha o mesmo arquivo alvo.
- Todas as dependências apontam para IDs existentes; não há ciclo; a maior cadeia tem 11 ações.
- T042 depende de T032/T034; T040 depende de T034/T038/T042; T043 depende de T013; T044 depende de T020.

## Próximo passo

1. `/reversa-clarify` na 029 para A002: substituir “arraste” por “aplicação em duas etapas” em RN-15/RN-16/RF-13/RF-14 e no Gherkin, ou decidir que o arraste é obrigatório e revisar D-15.
2. `/reversa-plan` e `/reversa-to-do` para A001 e A003: acrescentar a verificação manual (RF-15) e a identificação da face (RF-14), e padronizar a terminologia de A004.
3. Só depois `/reversa-coding` com escopo T032–T034, T038–T044.

Nenhum dos três artefatos da feature foi alterado; apenas este relatório foi reescrito.
