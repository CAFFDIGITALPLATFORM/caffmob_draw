# Interface — Contribuição pública e Stripe

> Produtor: `caff-business-api` (`BillingModule`)
> Consumidor: `caff-mobi` (proxy server-side e página pública)
> Regra: o Stripe vive no núcleo. O MOBI não importa SDK, não guarda `sk_`/`whsec_` e não cria webhook próprio.

## 1. Ler as opções de contribuição

`GET /api/public/draw/contribution-options`

```json
{
  "currency": "BRL",
  "default_amount_cents": 8700,
  "amounts_cents": [0, 4700, 8700, 32000],
  "min_custom_cents": 100,
  "max_custom_cents": 100000,
  "free_label": "Gratuito"
}
```

- O gate do MOBI lê esta resposta e não mantém uma lista hardcoded.
- O contrato deriva do pricing aprovado; valores fora de `amounts_cents` só são aceitos pelo campo livre entre mínimo e máximo.
- Falha ao ler o contrato impede o gate de exibir valores inventados; o usuário recebe mensagem acionável.

## 2. Criar contribuição

`POST /api/public/draw/contributions`

```json
{
  "amount_brl": 87.0,
  "email": "usuario@example.com",
  "idempotency_key": "cliente-gerado"
}
```

- `amount_brl = 0`: não chama Stripe; cria registro `free` e devolve o token de status.
- `amount_brl` positivo: cria Checkout Session `mode=payment`, com `price_data` em BRL, `customer_email` e metadata.
- Valores aceitos: R$ 0,00, R$ 47,00, R$ 87,00, R$ 320,00 e o valor livre entre R$ 1,00 e R$ 1.000,00.
- O núcleo valida o valor de novo; o cliente não é a única barreira.

Resposta:

```json
{
  "contribution_id": "dc_...",
  "status": "free|pending",
  "checkout_url": "https://checkout.stripe.com/...",
  "status_token": "token-opaco"
}
```

`checkout_url` só existe para valor positivo. O token de status é opaco e não reutiliza o `session_id` do Stripe. O Checkout volta para `/draw?contribuicao=ok&token=...` (sucesso) ou `/draw?contribuicao=cancelada&token=...` (cancelamento), onde o gate consulta o status.

## 3. Consultar status

`GET /api/public/draw/contributions/:status_token`

```json
{
  "status": "free|pending|confirmed|declined|cancelled|failed",
  "amount_brl": 87.0,
  "premium_key": "exibida-uma-unica-vez-ou-null",
  "premium_key_prefix": "CAFF-... "
}
```

- O gate do MOBI só libera o arraste em `free` ou `confirmed`.
- `premium_key` só aparece após `confirmed` e é exibida uma vez; o envio por e-mail é a recuperação.
- `pending` não libera; a página pode consultar novamente com intervalo curto.

## 4. Webhook

`POST /api/v1/webhooks/stripe` (endpoint existente do núcleo)

- Validar `Stripe-Signature` contra o segredo do modo do evento.
- Persistir `event_id` em `stripe_webhook_events`; reentrega é no-op.
- Ramo `metadata.caff_purpose = draw_contribution`:
  - `checkout.session.completed` com `payment_status=paid` confirma cartão;
  - `checkout.session.async_payment_succeeded` confirma Pix assíncrono;
  - `checkout.session.async_payment_failed` marca falha;
  - `checkout.session.expired` marca cancelado/expirado.
- Em confirmação: gerar a chave, gravar o hash, enviar e-mail e marcar a contribuição como `confirmed`.
- Logs contêm id técnico, tipo, status e motivo; nunca cartão, token ou chave completa.

## 5. Ativação no addon

`POST /api/public/draw/premium/validate`

```json
{ "key": "chave-informada-pelo-usuario" }
```

Resposta:

```json
{ "valid": true, "premium": true, "status": "active" }
```

A chave não expira, é vinculada ao pagamento e pode ser revogada. A recuperação é feita pelo mesmo e-mail do pagamento, sem devolver a chave na resposta HTTP.

## 6. Timeouts e retentativas

- O checkout deve responder em até 3 s; falha do Stripe vira erro acionável, não cobrança duplicada.
- O webhook responde 200 depois de persistir o evento, mesmo se o processamento falhar; a falha fica registrada para reentrega.
- O processamento é idempotente por `event_id` e por `contribution_id`.
- O MOBI não deve liberar o arraste por `success_url`; só por `confirmed` no status do núcleo.
