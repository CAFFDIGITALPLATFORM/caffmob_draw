# Adendo — 029 interação do editor, janelas e atualização

- **Feature:** `029-interacao-editor-e-atualizacao`
- **Data:** 2026-12-03
- **Cenário:** legado
- **Pasta forward:** `_reversa_forward/029-interacao-editor-e-atualizacao/`

## Vigência

Vigente desde 2026-12-03.

## Resumo da entrega

A 029 fechou a paridade do editor de armário v2 com os três documentos de elicitação: menu de toque longo de 4 s com seis ações, edição em grade de 5 mm, rotação de 90°, redimensionamento parcial, “fixar largura”, duplicação com distância inline, exclusão por identificador estável e seleção pela subárvore do módulo. “Mover sobre” e a Biblioteca MAX saíram da viewport para janelas próprias; a aplicação de textura virou duas etapas com prévia fantasma, contorno e rótulo da face; o updater ganhou verificação no startup, barra em slide, validação de hash/tamanho, reinício seguro e o botão **Verificar agora** nas preferências.

**Ações concluídas:** 45 de 45 em `actions.md`. A revisão final de 2026-12-03 executou T032–T034, T038–T040 e T042–T045. Testes: 67 puros da 029, 3 de i18n, ensaio `blender_029_janela.py` sem falhas, ensaio `blender_029_janelas.py` sem falhas e `check_api.py` OK. A abertura real da janela da Biblioteca foi exercitada com `xvfb-run` (duas janelas, `area_ptr` preenchido).

## Impacto por artefato da extração

| Artefato | Seção | Tipo de impacto | Delta |
|---|---|---|---|
| `_reversa_sdd/architecture.md` | `#Integrações e distribuição` | componente-novo | O addon passou a ter a janela própria da Biblioteca MAX, o diálogo do updater e a verificação manual; o editor segue local e a única chamada de rede no startup é o índice oficial. |
| `_reversa_sdd/architecture.md` | `#Limites e organização` | delta-de-dados | `WindowManager.btm_armario_sessao` guarda as vistas ativas; `btm_library` guarda ponteiros e retângulo da janela; nada disso vai para o `.blend`. |
| `_reversa_sdd/domain.md` | `#cabinet_editor` | regra-alterada | Menu de 4 s com seis ações, edição em 5 mm, rotação 90°, redimensionamento, fixar largura, duplicação com distância inline e exclusão por `origem`. |
| `_reversa_sdd/domain.md` | `#selection` | regra-alterada | A seleção por componente inscreve a subárvore do módulo e o contorno dos selecionados é desenhado numa segunda passada, acima das demais peças. |
| `_reversa_sdd/domain.md` | `#canvas2d` | regra-alterada | O editor desenha N vistas (frontal obrigatória + planta/direita/esquerda), com zoom e pan independentes e layout em grade. |
| `_reversa_sdd/domain.md` | `#move_over` | regra-alterada | “Mover sobre” roda em janela própria, com fallback para a viewport e remoção do handler ao fechar. |
| `_reversa_sdd/domain.md` | `#library_panel` | regra-alterada | MAX em janela própria; aplicação de textura em duas etapas com prévia fantasma, contorno e rótulo; a Biblioteca desce para MIN durante a aplicação. |
| `_reversa_sdd/deployment.md` | `#Re-extração 2026-10-10` | delta-de-contrato-externo | O updater usa o índice oficial, barra em slide, conferência de hash/tamanho, reinício seguro e o botão **Verificar agora** nas preferências. |

## Regras sob vigilância

Watch items **W001–W025** em [`regression-watch.md`](../../_reversa_forward/029-interacao-editor-e-atualizacao/regression-watch.md).

## Fontes

- [`requirements.md`](../../_reversa_forward/029-interacao-editor-e-atualizacao/requirements.md)
- [`roadmap.md`](../../_reversa_forward/029-interacao-editor-e-atualizacao/roadmap.md)
- [`actions.md`](../../_reversa_forward/029-interacao-editor-e-atualizacao/actions.md)
- [`progress.jsonl`](../../_reversa_forward/029-interacao-editor-e-atualizacao/progress.jsonl)
- [`legacy-impact.md`](../../_reversa_forward/029-interacao-editor-e-atualizacao/legacy-impact.md)
- [`regression-watch.md`](../../_reversa_forward/029-interacao-editor-e-atualizacao/regression-watch.md)
- [`interfaces/mobi-index.md`](../../_reversa_forward/029-interacao-editor-e-atualizacao/interfaces/mobi-index.md)
- [`onboarding.md`](../../_reversa_forward/029-interacao-editor-e-atualizacao/onboarding.md)
