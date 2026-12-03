# Actions: Contribuição premium, tela inicial e atualização do CAFFMob Draw

> Identificador: `030-contribuicao-premium-e-tela-inicial`
> Data: `2026-12-03`
> Roadmap: `_reversa_forward/030-contribuicao-premium-e-tela-inicial/roadmap.md`

## Resumo

| Métrica | Valor |
|---------|-------|
| Total de ações | 42 |
| Paralelizáveis (`[//]`) | 13 |
| Maior cadeia de dependência | 8 |

A feature cruza três superfícies: o addon (`caffmob_draw`), o MOBI (`caff_systems/apps/caff-mobi`) e o núcleo (`caff_systems/apps/caff-business-api`). O Stripe **não** entra no addon nem no MOBI: o núcleo já tem `BillingService`, `StripeWebhookController`, `stripe_settings`, `stripe_precos` e `stripe_webhook_events`. O MOBI é apenas a página pública que chama o checkout guest do núcleo; o addon é apenas o cliente que ativa a chave. O updater já existe desde a 029: esta feature **substitui o indicador de bytes** pelo gráfico slide e mantém a validação já implementada. A tela inicial e o estado premium são novos no addon.

## Cobertura RF → ações

| RF | Ações | RF | Ações |
|----|-------|----|-------|
| RF-01 | T007, T016, T017 | RF-09 | T012, T013, T017 |
| RF-02 | T014, T015, T021 | RF-10 | T016, T019, T020 |
| RF-03 | T003, T016, T017, T018 | RF-11 | T019, T028 |
| RF-04 | T003, T007, T016, T035 | RF-12 | T016, T017, T033 |
| RF-05 | T004, T018, T019, T020, T035, T036 | RF-13 | T005, T008, T023, T030 |
| RF-06 | T010, T019, T028, T035 | RF-14 | T008, T024, T025, T032 |
| RF-07 | T005, T011, T020, T022 | RF-15 | T026, T031, T032 |
| RF-08 | T009, T012, T027 | - | - |
| RF-16 | T037, T041 | RF-17 | T037, T038, T040, T041 |

## Fase 1, Preparação

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confidência | Status |
|----|-----------|--------------|-------------|--------------|-------------|--------|
| T001 | Fixar o contrato local de tela inicial, premium, updater e plano gratuito em um módulo de constantes e tipos puros, com testes de serialização sem `bpy` | - | `[//]` | `caffmob_draw/onboarding/model.py` | 🟡 | `[X]` |
| T002 | Confirmar no RAG e na documentação do MOBI as assinaturas de UI, armazenamento do usuário, `bpy.app.timers`, `gpu`/`canvas2d` e Stripe necessárias; registrar citações em `investigation.md` | - | `[//]` | `_reversa_forward/030-contribuicao-premium-e-tela-inicial/investigation.md` | 🟢 | `[X]` |
| T003 | Criar fixtures de contribuição e plano: gratuita, R$ 47,00, R$ 87,00, R$ 320,00, valor inválido e valor zero | - | `[//]` | `tests/fixtures/contribuicao_030.json` | 🟢 | `[X]` |
| T004 | Criar fixtures Stripe para Pix/cartão aprovado, pendente, recusado, cancelado, evento repetido e assinatura inválida | - | `[//]` | `tests/fixtures/stripe_030.json` | 🟢 | `[X]` |
| T005 | Criar fixtures do índice de extensões para versão igual, maior, plataforma ausente, hash divergente e pacote de outro id, reutilizando o índice real da 029 | - | `[//]` | `tests/fixtures/mobi_index_030.json` | 🟡 | `[X]` |

## Fase 2, Testes

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confidência | Status |
|----|-----------|--------------|-------------|--------------|-------------|--------|
| T006 | Escrever testes do modelo local: plano gratuito nomeado “Gratuito”, valores permitidos, chave vazia/inválida e estado premium padrão | T001, T003 | `[//]` | `tests/test_030_onboarding_model.py` | 🟡 | `[X]` |
| T007 | Escrever testes da tela inicial: primeira abertura, continuar, botão de bug, botão de contribuir e emblema premium | T001 | `[//]` | `tests/test_030_tela_inicial.py` | 🟡 | `[X]` |
| T008 | Escrever testes do updater: alerta somente em versão maior compatível, recusa por sessão, percentual 0–100 e estados indeterminado/determinado | T005 | `[//]` | `tests/test_030_updater_progresso.py` | 🟢 | `[X]` |
| T009 | Escrever testes do premium local: persistência mínima, chave mascarada, ativação válida e recusa de revogada | T001 | `[//]` | `tests/test_030_premium_local.py` | 🟡 | `[X]` |
| T010 | Escrever testes do MOBI para o gate: zero libera sem cobrança; positivo bloqueia até confirmação; falha não libera | T003 | `[//]` | `caff_systems/apps/caff-mobi/client/src/pages/draw/publico/contribuicao.test.tsx` | 🟡 | `[X]` |
| T011 | Escrever testes do backend de contribuição no núcleo: idempotência por evento, uma chave por pagamento e revogação | T004 | `[//]` | `caff_systems/apps/caff-business-api/src/billing/draw-contribution.spec.ts` | 🟢 | `[X]` |

## Fase 3, Núcleo

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confidência | Status |
|----|-----------|--------------|-------------|--------------|-------------|--------|
| T012 | Implementar o núcleo local de premium: leitura/gravação mínima no diretório de usuário, validação remota por contrato, revogação, chave mascarada e estado padrão | T006, T009 | - | `caffmob_draw/premium/store.py` | 🟡 | `[X]` |
| T013 | Implementar a política visual do estado premium: emblema, remoção do aviso explícito e manutenção do botão de contribuição | T012 | - | `caffmob_draw/premium/policy.py` | 🟢 | `[X]` |
| T014 | Implementar o formulário local de bug com campos obrigatórios, validação, protocolo e mensagens de erro | T006 | - | `caffmob_draw/onboarding/bug_form.py` | 🟢 | `[X]` |
| T015 | Implementar o cliente HTTP do formulário de bug do MOBI, com timeout, tratamento de erro e retorno de protocolo | T014 | - | `caffmob_draw/onboarding/bug_client.py` | 🟡 | `[X]` |
| T016 | Implementar o modelo de estado da tela inicial e da contribuição, incluindo zero, positivo, pendente, confirmado e falha | T006 | - | `caffmob_draw/onboarding/state.py` | 🟡 | `[X]` |
| T017 | Implementar a UI da tela inicial com identificação do produto, bug, contribuição, continuar, plano gratuito e emblema | T007, T013, T016 | - | `caffmob_draw/onboarding/ui.py` | 🟡 | `[X]` |
| T018 | Implementar no núcleo o serviço de contribuição: Checkout Session `mode=payment` com `customer_email`, `client_reference_id`, metadata `caff_purpose=draw_contribution`, valores permitidos, zero sem Stripe e status por token | T010, T011 | - | `caff_systems/apps/caff-business-api/src/billing/draw-contribution.service.ts` | 🟢 | `[X]` |
| T019 | Expor endpoints públicos/guest de criar contribuição e consultar status, com rate limit, origem permitida e sem sessão do hub | T018 | - | `caff_systems/apps/caff-business-api/src/billing/draw-contribution.controller.ts` | 🟢 | `[X]` |
| T020 | Estender o webhook central para `draw_contribution`, `checkout.session.completed`, `async_payment_succeeded`/`failed`, reutilizando `stripe_webhook_events` | T019 | - | `caff_systems/apps/caff-business-api/src/billing/stripe-webhook.controller.ts` | 🟢 | `[X]` |
| T021 | Implementar o endpoint de relato de bug com validação, proteção anti-abuso e protocolo | T010 | - | `caff_systems/apps/caff-mobi/server/draw/bugReports.ts` | 🟢 | `[X]` |
| T022 | Implementar emissão e recuperação da chave premium no núcleo, com hash, e-mail e revogação, sem devolver a chave na resposta HTTP | T020 | - | `caff_systems/apps/caff-business-api/src/billing/draw-contribution.service.ts` | 🟢 | `[X]` |
| T023 | Implementar a consulta de atualização no startup já existente, garantindo alerta apenas para versão maior compatível e uma tentativa por sessão | T005, T008 | - | `caffmob_draw/updater/__init__.py` | 🟢 | `[X]` |
| T024 | Implementar o componente de progresso em slide com percentual, linha/barra creme de 0% a 100% e estado indeterminado | T008 | - | `caffmob_draw/updater/progress.py` | 🟡 | `[X]` |
| T025 | Substituir o indicador textual de bytes no diálogo do updater pelo componente de progresso em slide | T024 | - | `caffmob_draw/updater/ui.py` | 🟡 | `[X]` |
| T026 | Ajustar a validação e a instalação do updater para preservar a versão atual em erro, cancelamento ou hash divergente | T023 | - | `caffmob_draw/updater/install.py` | 🟢 | `[X]` |

## Fase 4, Integração

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confidência | Status |
|----|-----------|--------------|-------------|--------------|-------------|--------|
| T027 | Registrar tela inicial, premium e formulário no `__init__.py`, integrando preferências e removendo tudo em `unregister` | T017, T012, T014 | - | `caffmob_draw/__init__.py` | 🟡 | `[X]` |
| T028 | Integrar o gate do MOBI ao fluxo de arraste existente, consultando o status no núcleo e sem alterar `index.json` ou os ZIPs | T035, T022 | - | `caff_systems/apps/caff-mobi/client/src/pages/draw/publico/ArrastarParaOBlender.tsx` | 🟢 | `[X]` |
| T029 | Criar o proxy server-side do MOBI para o checkout público/status do núcleo, sem SDK ou chave Stripe no MOBI | T019 | - | `caff_systems/apps/caff-mobi/server/draw/contribuicao.ts` | 🟢 | `[X]` |
| T030 | Integrar o alerta de atualização ao startup e ao diálogo existente, mantendo o caminho de recusa por sessão | T023, T025 | - | `caffmob_draw/updater/ui.py` | 🟢 | `[X]` |
| T031 | Integrar a instalação segura ao fluxo de reinício já existente, com mensagens de sucesso, erro e cancelamento | T026 | - | `caffmob_draw/updater/restart.py` | 🟢 | `[X]` |
| T032 | Integrar o gráfico de progresso ao ciclo de download e aos testes puros do updater | T025, T030 | - | `tests/test_030_updater_progresso.py` | 🟡 | `[X]` |

## Fase 5, Polimento

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confidência | Status |
|----|-----------|--------------|-------------|--------------|-------------|--------|
| T033 | Acrescentar traduções pt-BR/en-US para tela inicial, premium, bug, contribuição e updater | T017, T025, T028 | - | `caffmob_draw/data/translations/onboarding.json` | 🟢 | `[X]` |
| T034 | Atualizar o onboarding e o CHANGELOG com o fluxo gratuito, premium, bug e atualização em slide | T028, T032 | - | `CHANGELOG.md` | 🟢 | `[X]` |
| T035 | Implementar o gate público da página com estados zero/positivo/pendente/confirmado e link para o Checkout do núcleo | T010, T019 | - | `caff_systems/apps/caff-mobi/client/src/pages/draw/publico/ContribuicaoGate.tsx` | 🟡 | `[X]` |
| T036 | Testar Pix de ponta a ponta no modo de teste e confirmar `payment_method_configurations` do modo live antes do deploy | T018, T020 | - | `caff_systems/apps/caff-business-api/src/billing/draw-contribution.pix.spec.ts` | 🟢 | `[X]` |

## Fase 6, Delta pós-auditoria

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confidência | Status |
|----|-----------|--------------|-------------|--------------|-------------|--------|
| T037 | Criar o contrato `contribution-options` no núcleo com moeda, default 87, escada 0/47/87/320, faixa livre 1–1.000 e rótulo Gratuito | - | `[//]` | `caff_systems/apps/caff-business-api/src/billing/draw-contribution-options.ts` | 🟢 | `[X]` |
| T038 | Expor `GET /api/public/draw/contribution-options` no controller público e incluir a rota exata na lista pública do tenant | T037 | `[//]` | `caff_systems/apps/caff-business-api/src/billing/draw-contribution.controller.ts` | 🟢 | `[X]` |
| T039 | Testar o contrato de opções e o valor livre no núcleo, incluindo recusa de 0,99 e 1.000,01 | T037 | - | `caff_systems/apps/caff-business-api/src/billing/draw-contribution.spec.ts` | 🟢 | `[X]` |
| T040 | Expor `opcoes` no proxy do MOBI, consumindo `contribution-options` sem hardcode de valores | T038 | - | `caff_systems/apps/caff-mobi/server/draw/contribuicao.ts` | 🟢 | `[X]` |
| T041 | Fazer o gate ler as opções do núcleo e adicionar campo de valor livre validado entre mínimo e máximo; cobrir zero, 150 e inválidos | T039, T040 | - | `caff_systems/apps/caff-mobi/client/src/pages/draw/publico/ContribuicaoGate.tsx` | 🟢 | `[X]` |
| T042 | Atualizar onboarding, contrato e CHANGELOG com valor livre e fonte única dos preços | T041 | - | `CHANGELOG.md` | 🟢 | `[X]` |

## Notas de execução

### Rodada de 2026-12-03 — núcleo e gate público

- `caff-business-api`: criados `draw-contribution.service.ts`, `draw-contribution.controller.ts`, migração `250_draw_contribuicoes.sql`, ramo `draw_contribution` no webhook central e rotas públicas no `tenant-validation`.
- `caff-mobi`: criado `server/draw/contribuicao.ts` como proxy do núcleo (sem Stripe), registrado em `routers.ts`; `ContribuicaoGate.tsx` integrado ao `ArrastarParaOBlender`.
- Testes: `draw-contribution.spec.ts` (5), `stripe-webhook.signature.spec.ts`, `billing.controller.spec.ts` e `contribuicao.test.ts` (4) passaram.
- `tsc` do núcleo só mostra as 2 falhas preexistentes de `cancelamento-otp.spec.ts`; `tsc` do MOBI só mostra dependências preexistentes de `three`/`sharp`.
- Addon: implementados T006, T007, T009, T012–T017 e T023–T034. O popup nativo, o progresso em slide, o zip slip, o i18n e o CHANGELOG estão ligados; 22 testes puros passam e `test_i18n_coverage` agora passa.
- MOBI: T021 criou `drawBugReports`, a migração 0032 e a rota pública com rate limit/protocolo.
- T036: `draw-contribution.pix.spec.ts` cobre o contrato do Checkout (BRL, metadata e métodos dinâmicos) e passa. No sandbox real, o cartão `pi_3UiZy1KdBTP5gzIQ1Sq5dZdr` e o Pix `pi_3UiZyDKdBTP5gzIQ1Xr1Pz4D` terminaram `succeeded`/`paid`/`captured` em BRL 87,00; as sessões abertas foram expiradas. Evidência em `audit/pix-e2e.md`. A configuração live não foi consultada por API (chave de teste); o titular confirmou que produção usa o mesmo padrão, e a conferência final fica no deploy.
- T001–T005, T008, T010 e T011 concluídos: `model.py` com serialização, citações no `investigation.md`, fixtures de contribuição/Stripe/índice, testes do updater (6), do gate MOBI (3) e do núcleo (6, incluindo repetição sem duplicar chave). **As 36 ações originais estão `[X]`.**
- Delta pós-auditoria: T037–T042 concluídas. O núcleo expõe `contribution-options`; o MOBI faz proxy; o gate aceita valor livre e lê a escada/default do núcleo. Testes: 11 no núcleo e 9 no MOBI/gate.

## Como reconferir

Addon:

```bash
ruff check caffmob_draw/
python docs/rag/tools/check_api.py
python -m unittest discover -s tests -p "test_030_*.py"
blender --background --factory-startup --python-exit-code 1 --python tests/blender_030_updater.py
```

Núcleo (Stripe, checkout público e webhook):

```bash
cd caff_systems/apps/caff-business-api
npm test -- --run draw-contribution
npm test -- --run stripe-webhook
```

MOBI (gate, proxy e bug):

```bash
cd caff_systems/apps/caff-mobi
npm test -- --run contribuicao
npm test -- --run bugReports
```

## Histórico de alterações

| Data | Alteração | Autor |
|------|-----------|-------|
| 2026-12-03 | Versão inicial gerada por `/reversa-to-do` | reversa |
| 2026-12-03 | Revisão pós-auditoria: Stripe centralizado no `caff-business-api`, checkout público/guest e Pix E2E | reversa |
