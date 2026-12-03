# Data Delta — Contribuição premium, tela inicial e atualização

> Data: `2026-12-03`
> Base extraída: `_reversa_sdd/architecture.md`, `_reversa_sdd/inventory.md`, `_reversa_forward/029-interacao-editor-e-atualizacao/data-delta.md`
> Regra: somente o delta é descrito; o restante permanece como está.

## 1. Estado local do addon

### 1.1 Preferências

| Campo | Tipo | Padrão | Papel |
|---|---|---|---|
| `mostrar_tela_inicial` | bool | `True` | Decide se a entrada inicial deve ser apresentada. |
| `premium_ativo` | bool | `False` | Cache visual/local do estado validado. |
| `chave_premium` | string | `''` | Credencial local; nunca aparece em logs completos. |
| `premium_validado_em` | string ISO | `''` | Diagnóstico e renovação de validação. |
| `verificar_atualizacao_startup` | bool | `True` | Habilita a verificação uma vez por sessão. |

### 1.2 Estado de sessão no `WindowManager`

| Campo | Tipo | Papel |
|---|---|---|
| `tela_inicial_aberta` | bool | Controla a entrada visual atual. |
| `updater.status` | enum | `OCIOSO`, `VERIFICANDO`, `DISPONIVEL`, `BAIXANDO`, `VALIDANDO`, `PRONTO`, `ERRO`, `CANCELADO`. |
| `updater.versao_remota` | string | Versão maior encontrada. |
| `updater.percentual` | float | 0 a 100 para o gráfico slide. |
| `updater.bytes_recebidos` / `bytes_total` | int | Dados de apoio; não são o indicador principal. |
| `updater.dispensada_versao` | string | Versão recusada nesta sessão. |
| `updater.erro` | string | Mensagem acionável sem segredos. |

## 2. Modelo do núcleo (`caff-business-api`)

| Entidade | Campos novos ou relevantes | Regra |
|---|---|---|
| `draw_contributions` | id, token público opaco, e-mail, valor em centavos, status, `stripe_checkout_session_id`, `stripe_payment_intent_id`, `idempotency_key`, timestamps | R$ 0,00 é registrado como `free` e não cria Checkout; positivo nasce `pending` e só vira `confirmed` pelo webhook. |
| `draw_premium_keys` | id, `contribution_id`, hash da chave, prefixo mascarado, e-mail, status, `revoked_at`, `delivered_at`, timestamps | Uma chave por contribuição; sem expiração; vínculo ao pagamento; revogação administrativa. |
| `stripe_webhook_events` | tabela existente | Reutilizada como trava de idempotência por `event_id`; não criar tabela paralela no MOBI. |

O Checkout usa `price_data` de uma compra avulsa em BRL, com `product_data.name` da contribuição. Não é necessário criar um `price_` permanente em `stripe_precos` para cada valor; o catálogo existente continua sendo dos serviços e pacotes do hub.

## 3. Modelo do MOBI

| Entidade | Campos novos ou relevantes | Regra |
|---|---|---|
| `drawBugReports` | protocolo, título, descrição, passos, addon version, OS, contato opcional, status, timestamps | Envio inicial sem autenticação; protocolo retornado ao usuário. |

O MOBI não guarda chave privada do Stripe, segredo de webhook, dados de cartão nem o hash da chave premium. Ele mantém apenas o estado público da sessão de contribuição e o protocolo de bug.

## 4. Contrato de preços públicos

O gate não mantém a escada em código. O núcleo publica um contrato derivado de
`_reversa_sdd/_pricing/product/product.json`:

| Campo | Exemplo | Papel |
|---|---|---|
| `currency` | `BRL` | Moeda do Checkout. |
| `default_amount_cents` | `8700` | Valor pré-selecionado. |
| `amounts_cents` | `[0, 4700, 8700, 32000]` | Escada fixa exibida em botões. |
| `min_custom_cents` | `100` | Piso do valor livre. |
| `max_custom_cents` | `100000` | Teto do valor livre. |
| `free_label` | `Gratuito` | Rótulo do plano zero. |

O valor efetivamente pago continua sendo gravado em `draw_contributions.amount_cents`;
o contrato não cria tabela nova e não altera o schema do `.blend`.

## 5. Migração e compatibilidade

- Nenhuma alteração no schema do `.blend` ou no payload `caff_mob_armario_v2`.
- Preferências ausentes recebem defaults na instalação/atualização.
- Chaves e contribuições anteriores inexistentes não exigem backfill.
- A publicação de extensões continua usando `index.json` e os ZIPs existentes.
- Eventos Stripe antigos não devem ser reprocessados sem idempotency key.
