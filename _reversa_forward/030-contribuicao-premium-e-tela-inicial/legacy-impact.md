# Legacy Impact — Contribuição premium, tela inicial e atualização

> Data: `2026-12-03`
> Feature: `030-contribuicao-premium-e-tela-inicial`
> Política de edição: `allowLegacyEdits: true`
> Caminhos liberados em `caffmob_draw/.reversa/reversa-config.json`: `caffmob_draw/**`, `tests/**`, `tools/**`, `CHANGELOG.md`.
> Caminhos do núcleo/MOBI usados por autorização do projeto `caff_systems`: `apps/caff-business-api/**`, `apps/caff-mobi/**`.

## 1. Arquivos afetados

| Arquivo afetado | Componente | Tipo | Severidade | Justificativa |
|---|---|---|---|---|
| `caffmob_draw/onboarding/state.py` | UI / entrada do addon (`_reversa_sdd/architecture.md#Limites e organização`) | regra-nova | MEDIUM | Estado e textos da tela inicial, plano gratuito e URLs públicas; não existia superfície de entrada. |
| `caffmob_draw/onboarding/model.py` | UI / entrada do addon | componente-novo | LOW | Contrato serializável de contribuição e estado, sem `bpy`. |
| `tests/fixtures/contribuicao_030.json`, `stripe_030.json`, `mobi_index_030.json` | Harness de testes | componente-novo | LOW | Fixtures de plano, eventos Stripe e cenários do índice. |
| `caff_systems/apps/caff-mobi/client/src/pages/draw/publico/contribuicaoGateCore.ts` + `contribuicao.test.tsx` | UI pública MOBI | componente-novo | MEDIUM | Regras puras do gate e testes de zero/positivo/falha. |
| `caffmob_draw/onboarding/ui.py` | UI / entrada do addon | regra-nova | MEDIUM | Itens da tela inicial e emblema; modelo puro consumido pelo registro futuro. |
| `caffmob_draw/onboarding/bug_form.py` | UI / entrada do addon | regra-nova | MEDIUM | Validação e payload do relato de bug com protocolo. |
| `caffmob_draw/onboarding/bug_client.py` | Integrações / distribuição (`_reversa_sdd/architecture.md#Integrações e distribuição`) | contrato-novo | MEDIUM | Cliente HTTP do formulário público do MOBI; sem segredo e com timeout. |
| `caffmob_draw/onboarding/ops.py` | UI / entrada do addon | componente-novo | MEDIUM | Popup nativo, abertura do MOBI e ativação da chave premium; registro em `__init__.py`. |
| `caffmob_draw/__init__.py` | Registro do addon (`caffmob_draw/__init__.py#BTM_AddonPreferences`) | contrato-alterado | HIGH | Preferências de tela inicial/premium e registro do módulo `onboarding`. |
| `caffmob_draw/onboarding/__init__.py` | UI / entrada do addon | componente-novo | LOW | Exporta estado e registra os operadores nativos. |
| `caffmob_draw/updater/progress.py` | Updater (`_reversa_forward/029-interacao-editor-e-atualizacao`) | componente-novo | MEDIUM | Percentual, barra creme e estado indeterminado do download. |
| `caffmob_draw/updater/ui.py` | Updater | regra-alterada | MEDIUM | Remove o texto de bytes e desenha o gráfico slide. |
| `caffmob_draw/updater/install.py` | Updater | regra-alterada | HIGH | Recusa zip slip antes de extrair; preserva a versão em erro. |
| `caffmob_draw/data/translations/onboarding.json` | i18n | componente-novo | LOW | Textos pt-BR/en-US da tela inicial, bug, premium e updater. |
| `CHANGELOG.md` | Documentação de release | regra-alterada | LOW | Registra a versão 1.40.0 e o fluxo entregue. |
| `caffmob_draw/premium/store.py` | Preferências / UI (`caffmob_draw/__init__.py#BTM_AddonPreferences`) | regra-nova | HIGH | Guarda a chave local e valida remotamente; o estado premium muda a experiência. |
| `caffmob_draw/premium/policy.py` | UI / preferências | regra-nova | MEDIUM | Emblema, aviso e manutenção do botão de contribuição. |
| `tests/_bootstrap.py` | Harness de testes | regra-alterada | LOW | Registra os novos pacotes puros `onboarding` e `premium` sem importar `bpy`. |
| `tests/test_030_onboarding_model.py`, `tests/test_030_tela_inicial.py`, `tests/test_030_premium_local.py`, `tests/test_030_updater_progresso.py` | Harness de testes | componente-novo | LOW | Cobertura pura dos modelos locais e do progresso do updater. |
| `caff_systems/apps/caff-business-api/src/billing/draw-contribution.service.ts` | Cobrança da plataforma (`caff_systems/_reversa_sdd/security/requirements.md#SEC-04`) | componente-novo | HIGH | Checkout guest, chave premium e idempotência no núcleo. |
| `.../draw-contribution.controller.ts` | Cobrança da plataforma | contrato-novo | HIGH | Endpoints públicos de contribuição, opções, status, validação e recuperação. |
| `.../draw-contribution-options.ts` | Cobrança da plataforma | componente-novo | HIGH | Fonte única em runtime da escada 0/47/87/320, default 87 e faixa livre. |
| `.../draw-contribution.pix.spec.ts` | Cobrança da plataforma | componente-novo | MEDIUM | Contrato do Checkout em BRL, metadata e métodos dinâmicos; live ainda bloqueado. |
| `.../stripe-webhook.controller.ts` | Cobrança da plataforma | regra-alterada | HIGH | Ramo `draw_contribution` e Pix assíncrono no webhook existente. |
| `.../stripe.types.ts` | Cobrança da plataforma | contrato-alterado | MEDIUM | Campos de `payment_intent` e total da sessão. |
| `.../billing.module.ts` | Cobrança da plataforma | contrato-alterado | MEDIUM | Registra controller/serviço da contribuição. |
| `.../common/tenant-validation.middleware.ts` | Borda pública (`caff_systems/_reversa_sdd/security/requirements.md`) | regra-alterada | HIGH | Libera apenas os caminhos exatos da contribuição pública. |
| `.../db/migrations/250_draw_contribuicoes.sql` | Banco da plataforma | delta-de-dados | HIGH | Novas tabelas `draw_contributions` e `draw_premium_keys`. |
| `caff_systems/apps/caff-mobi/server/draw/contribuicao.ts` | Distribuição MOBI (`runbook-mobi.md#6-Arrastar para o Blender`) | contrato-novo | HIGH | Proxy público; não importa Stripe nem guarda segredo. |
| `caff_systems/apps/caff-mobi/server/routers.ts` | Distribuição MOBI | contrato-alterado | MEDIUM | Registra `drawContribuicao` no roteador público. |
| `caff_systems/apps/caff-mobi/client/src/pages/draw/publico/ContribuicaoGate.tsx` | UI pública MOBI | componente-novo | HIGH | Gate antes do arraste, zero local e positivo via Checkout do núcleo. |
| `caff_systems/apps/caff-mobi/client/src/pages/draw/publico/ArrastarParaOBlender.tsx` | UI pública MOBI | regra-alterada | HIGH | O botão de arraste passa a ser renderizado depois do gate. |
| `caff_systems/apps/caff-mobi/server/draw/bugReports.ts` | Distribuição MOBI | componente-novo | HIGH | Relato público com validação, rate limit e protocolo. |
| `caff_systems/apps/caff-mobi/drizzle/schema.ts` + `0032_draw_bug_reports.sql` | Banco do MOBI | delta-de-dados | HIGH | Tabela `drawBugReports`, sem conta e com protocolo único. |
| `caff_systems/apps/caff-mobi/server/_core/index.ts` | Borda pública MOBI | contrato-novo | HIGH | Rota `POST /api/public/draw/bug-reports` com rate limit. |

## 2. Diff conceitual por componente

### Addon — entrada e premium

O addon ganhou modelos puros para a tela inicial, o plano gratuito e o estado premium, e a UI nativa foi registrada em T027: `onboarding/` abre um popup por sessão (quando a preferência está ligada) e `premium/` guarda a chave nas preferências, com decisão efetiva remota. A política mantém o botão de contribuição visível mesmo no premium.

### Núcleo — cobrança

A cobrança da plataforma deixou de ser uma hipótese no MOBI: o `caff-business-api` ganhou o serviço guest, o controller público e o contrato `contribution-options`; o webhook central passou a reconhecer `caff_purpose=draw_contribution`. O `stripe_webhook_events` existente continua sendo a trava de idempotência. A chave é guardada por hash e referência ao cofre, nunca em texto no banco. O gate do MOBI lê a escada/default do contrato e aceita valor livre entre R$ 1,00 e R$ 1.000,00.

### MOBI — distribuição

O MOBI passou a ser somente a página pública e o proxy server-side. O gate libera R$ 0,00 localmente; valor positivo abre o Checkout hospedado do núcleo. O `index.json` e os ZIPs não mudam.

## 3. Preservadas

- `_reversa_sdd/domain.md#canvas2d` (RN-CANVAS2D-08): a tela 2D continua sendo um Image Editor sem cabeçalho, menus ou barra de ferramentas.
- `_reversa_sdd/domain.md#move_over` (RN-MOVE_OVER-01..16): o referencial, as raízes e o vínculo de parede não foram tocados.
- `_reversa_sdd/domain.md#selection` (RN-SELECTION-01..15): seleção, exclusão e redimensionamento continuam iguais.
- `_reversa_sdd/architecture.md#Integrações e distribuição`: o addon continua executando no processo Blender; a novidade é a tela de entrada, não um servidor local.
- `_reversa_sdd/architecture.md#Empacotamento`: `build.py` continua empacotando apenas `caffmob_draw/`; os módulos novos entram no pacote.

## 4. Modificadas

- O addon deixa de ter apenas a sidebar como entrada: passa a ter tela inicial nativa, estado premium e formulário de bug (T012–T017 + T027).
- O núcleo passa a aceitar contribuição pública sem `accountId` e sem `ensureCustomer`; o checkout autenticado do hub continua intacto.
- O webhook central passa a tratar contribuição e Pix assíncrono, além dos eventos de fatura/assinatura.
- O MOBI passa a exibir o gate antes do arraste; o link de arraste só aparece depois de gratuito/confirmado. A escada e o default vêm do núcleo, e o campo livre aceita R$ 1,00–R$ 1.000,00.

## 5. Observações de fronteira

- O addon não recebeu SDK, chave secreta, `PaymentIntent` ou webhook do Stripe.
- O MOBI não recebeu SDK, chave secreta ou webhook do Stripe.
- A migração `250` é aditiva; não altera tabelas existentes.
- A UI nativa do addon (operador/menu), o registro em `__init__.py` e o progresso em slide do updater foram executados em T024/T025/T027/T030.
