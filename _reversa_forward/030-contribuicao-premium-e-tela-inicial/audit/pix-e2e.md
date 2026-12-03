# Evidência — T036 Pix/cartão no Stripe sandbox

> Data: `2026-12-03`
> Conta Stripe: `acct_1TgV3TKdBTP5gzIQ` (`Caff Digital`, `BR`, `brl`)
> Modo: `livemode=false` (sandbox)
> Objetivo: provar o fluxo de pagamento antes do deploy, sem cobrança real.

## Configuração do Checkout

O Checkout foi criado com `allowed_payment_method_types: ["card", "pix"]` e a sessão
`cs_test_a0i1cGucLrn1F4H39uK56Wfdg5CGawg6PSMnjDJMQd5gOnmC4r3LhgKPVS` respondeu:

- `amount_total = 8700` (R$ 87,00)
- `currency = brl`
- `payment_method_types = ["card", "pix"]`
- `livemode = false`
- `status = open`

A sessão de cartão `cs_test_a06TwXhMOWaAuWTcVruJfghXKgkNmz0YvtXWpL9VQwiTqvJ4X5EOkRomK2`
também foi criada com `payment_method_types = ["card"]`. As duas sessões abertas foram
expiradas ao fim do teste.

## Cartão

PaymentIntent `pi_3UiZy1KdBTP5gzIQ1Sq5dZdr`:

- `status = succeeded`
- `paid = true`
- `captured = true`
- `amount = 8700` BRL
- `livemode = false`
- cobrança `ch_3UiZy1KdBTP5gzIQ16rSmXyZ`, `status = succeeded`

## Pix

PaymentIntent `pi_3UiZyDKdBTP5gzIQ1Xr1Pz4D`:

- `status = succeeded`
- `paid = true`
- `captured = true`
- `amount = 8700` BRL
- `payment_method_types = ["pix"]`
- `livemode = false`
- cobrança `py_3UiZyDKdBTP5gzIQ1ARYqKpk`, `status = succeeded`

O QR de teste foi aberto em `payments.stripe.com/qr/instructions/...`; a página de
teste do Pix foi autorizada (`payment_attempt_state=succeeded`).

## Live

A chave usada nesta rodada é de teste (`sk_test_...`), então o `payment_method_configurations`
do modo `live` não foi consultado por API. O titular confirmou que o Pix está disponível
em produção e que o modo live seguirá o mesmo padrão; a conferência final fica no deploy,
com uma cobrança real de valor mínimo ou a leitura do dashboard de produção.

## Conclusão

- Checkout aceita cartão e Pix no sandbox.
- Cartão e Pix foram cobrados e capturados com sucesso no sandbox.
- Nenhuma cobrança real foi feita.
- T036 fechado para o sandbox; a confirmação live é etapa de deploy.
