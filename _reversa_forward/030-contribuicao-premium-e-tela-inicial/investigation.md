# Investigation — Contribuição premium, tela inicial e atualização

> Data: `2026-12-03`
> Feature: `030-contribuicao-premium-e-tela-inicial`

## 1. Fontes internas consultadas

- `_reversa_sdd/architecture.md#Integrações e distribuição`: o addon executa no processo do Blender; não há API HTTP própria no pacote local.
- `_reversa_sdd/inventory.md#Principais Pontos de Entrada e Configuração`: `__init__.py` registra o addon; preferências e UI já têm pontos de extensão.
- `caffmob_draw/updater/ui.py`: o diálogo da 029 desenha a barra com `canvas.rect`; hoje o estado determinado mostra texto em MB (`recebidos / total`), que será substituído pelo gráfico slide.
- `caffmob_draw/updater/props.py`: estado do updater tem `bytes_recebidos`/`bytes_total`; serão mantidos como dados de apoio, não como indicador principal.
- `caffmob_draw/updater/__init__.py`: verificação única por sessão em thread, entrega por timer e abertura do diálogo já implementadas.
- `_reversa_forward/029-interacao-editor-e-atualizacao/interfaces/mobi-index.md`: contrato do índice oficial, User-Agent do Blender, timeout de 3 s, validação de id/versão/plataforma/tamanho/hash.
- `.agents/skills/publicar-addon-mobi/references/runbook-mobi.md#6-Arrastar para o Blender`: o arraste resolve o pacote dinamicamente pelo índice; o gate deve anteceder esse controle sem fixar URL.
- `/home/dev/workspace/caff_systems/_reversa_sdd/security/requirements.md#SEC-02` e `#SEC-04`: redação de segredos e idempotência financeira.

## 2. Decisões de pesquisa

### 2.1 Stripe no núcleo, não no MOBI

O MOBI usa React/Vite no cliente e TypeScript no servidor, mas **não** deve ganhar uma segunda integração Stripe. A integração existente e autorizada está no `caff-business-api`:

- `billing/stripe.client.ts` — SDK e cofre de credenciais;
- `billing/billing.service.ts` — criação de customer, preço e Checkout Session;
- `billing/stripe-webhook.controller.ts` — assinatura, idempotência e processamento;
- `stripe_webhook_events`, `stripe_settings`, `stripe_precos` e `stripe_customers` no Postgres.

O checkout atual `POST /api/v1/billing/checkout` é autenticado: `BillingController.checkout` chama `accountId(req)` e `BillingService.createCheckout` exige `accountId`/`ensureCustomer`. Para o público anônimo, o núcleo precisa de uma rota guest específica da contribuição, com `customer_email`, `price_data` avulso, `client_reference_id`, metadata `caff_purpose=draw_contribution`, `success_url`/`cancel_url` para `mobi.caff.digital` e rate limit. O MOBI server-side apenas proxya essa rota; não importa SDK nem guarda `sk_`/`whsec_`.

O MCP Stripe confirmou a conta `BR`, `BRL`, Checkout hospedado, guest customer suportado e webhook como fonte de verdade. Confirmou também card, Pix e boleto ativos no modo de teste; o modo live ainda precisa ser conferido antes do deploy.

### 2.2 Progresso em slide

O updater já tem barra desenhada por `canvas2d.draw`. A mudança é de apresentação:

- percentual calculado como `bytes_recebidos / bytes_total * 100`, limitado a 0–100;
- quando o total não é conhecido, estado indeterminado;
- a barra creme deve ser desenhada com cor explícita (token visual do addon), mantendo contraste;
- o texto de bytes deixa de ser o indicador principal; o percentual é o rótulo principal.

### 2.3 Tela inicial

A tela inicial não deve alterar o fluxo de modelagem. A integração recomendada é um modal/operador ou painel de entrada que consulta o estado premium no armazenamento do usuário. O botão de continuar fecha a tela e devolve o usuário ao fluxo normal.

### 2.4 Chave premium

A chave não expira, é vinculada ao pagamento e pode ser revogada. O addon guarda a chave e o estado mínimo; a validação remota decide o estado efetivo. A recuperação usa o mesmo e-mail do pagamento. O backend não deve devolver a chave em texto na recuperação; envia por e-mail.

### 2.5 Assinaturas confirmadas no RAG (T002)

- `bpy.app.timers.register(function, *, first_interval=0, persistent=False)` — a função não recebe argumentos e devolve `None` para ser removida; o popup da tela inicial usa `first_interval=1.5`. Fonte: `docs/rag/blender-api/corpus/bpy.app.timers.md#bpy.app.timers.register`.
- `WindowManager.popup_menu(draw_func, *, title='', icon='NONE')` — `draw_func` recebe `(UIPopupMenu, Context)`, exatamente a assinatura usada em `onboarding/ops.py`. Fonte: `docs/rag/blender-api/corpus/bpy.types.WindowManager.md#bpy.types.WindowManager.popup_menu`.
- `bpy.ops.wm.url_open(*, url='')` — abre o endereço público no navegador; não há chamada de rede no processo do Blender. Fonte: `docs/rag/blender-api/corpus/bpy.ops.wm.md#bpy.ops.wm.url_open`.
- `UILayout.operator(...)` — os itens do popup são operadores registrados (`caffmob.onboarding_*`), sem desenho manual. Fonte: `docs/rag/blender-api/corpus/bpy.types.UILayout.md#bpy.types.UILayout.operator`.
- `bpy.utils.user_resource('EXTENSIONS', path='user_default', create=True)` — o updater continua instalando no diretório do usuário, nunca no pacote em uso. Fonte: `docs/rag/blender-api/corpus/bpy.utils.md#bpy.utils.user_resource`.
- `canvas2d.draw.rect/text/button` — o progresso em slide reutiliza as primitivas existentes; a cor creme é RGBA e o percentual é desenhado com `canvas.text`. Fonte: `caffmob_draw/canvas2d/draw.py#Pixels`.

### 2.6 Documentação do MOBI e Stripe

- `publicar-addon-mobi/references/runbook-mobi.md#6` — o arraste resolve o ZIP pelo `index.json`; o gate não cria URL fixa.
- `interfaces/stripe-contribution.md` — contribuição guest no núcleo, `price_data` em BRL, `customer_email`, metadata e webhook `checkout.session.completed`/`async_payment_succeeded`.
- Stripe MCP (2026-12-03): `payment_method_configurations` do sandbox com `card`, `pix` e `boleto` ativos; a conta é `BR`, `BRL`. O teste real de cartão e Pix está em `audit/pix-e2e.md`.

### 2.7 Valor livre e fonte única dos preços

A decisão pós-auditoria manteve o valor livre e rejeitou a página separada de planos. O gate passa a ler `GET /api/public/draw/contribution-options`, que publica moeda, default, escada 0/47/87/320, faixa livre de R$ 1,00 a R$ 1.000,00 e o rótulo “Gratuito”. O contrato deriva do pricing e evita a lista hardcoded no cliente.

O modelo comercial continua interno como `licenca_perpetua`; a interface pública preserva “contribuição” e “chave premium”, conforme RN-19.

## 3. Alternativas avaliadas

| Tema | Alternativa | Veredito |
|---|---|---|
| Progresso | `wm.progress_*` | Descartado: visual genérico, sem controle do gráfico slide. |
| Progresso | Manter texto de bytes | Descartado: não atende ao pedido visual. |
| Gate | URL fixa de pacote | Descartado pelo runbook: o índice resolve versão/plataforma. |
| Premium | Validação só local | Descartado: não permite revogação nem vínculo com pagamento. |
| Bug | Formulário externo | Descartado: decisão do titular por formulário próprio no MOBI. |
| Stripe | Liberar no retorno do navegador | Descartado: webhook é a fonte de verdade. |
| Stripe | Criar integração própria no MOBI | Descartado: duplicaria cliente, segredo, webhook, catálogo e idempotência do `caff-business-api`. |
| Stripe | Exigir login no hub para pagar | Descartado: o requisito é pagamento público em `mobi.caff.digital`. |

## 4. Pendências de confirmação antes da codificação

- Confirmar a configuração de Pix no modo live e executar um pagamento Pix de teste de ponta a ponta.
- Definir o caminho exato do endpoint público guest no `caff-business-api` e sua inclusão na lista de rotas públicas do tenant.
- Formato visual exato do gráfico slide (largura, altura, cor creme) no canvas do addon.
- Estratégia de anti-abuso do formulário de bug (rate limit, captcha ou equivalente).
- Como o e-mail de recuperação é verificado para evitar envio a terceiros.
