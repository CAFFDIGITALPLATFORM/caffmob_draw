# Cross-check — Contribuição premium, tela inicial e atualização

> Identificador da feature: `030-contribuicao-premium-e-tela-inicial`
> Data: `2026-12-03` · revisão 2 após a correção do plano
> Documentos auditados:
> - [`requirements.md`](../requirements.md)
> - [`roadmap.md`](../roadmap.md)
> - [`actions.md`](../actions.md)
> - [`investigation.md`](../investigation.md)
> - [`interfaces/stripe-contribution.md`](../interfaces/stripe-contribution.md)

## Resumo

| Métrica | Valor |
|---------|-------|
| Total de findings | 2 |
| CRITICAL | 0 |
| HIGH | 0 |
| MEDIUM | 2 |
| LOW | 0 |

**Veredito:** Aprovado com ressalvas. A duplicação do Stripe, o checkout público e o webhook do núcleo foram corrigidos no plano. Restam dois riscos médios, ambos de validação/contrato, que não impedem iniciar a codificação com teste controlado.

## Findings

| ID | Severidade | Eixo | Descrição | Onde está |
|----|------------|------|-----------|-----------|
| A003 | MEDIUM | Integrações / EdgeCases | Pix e cartão foram cobrados no sandbox; falta apenas a conferência live no deploy, conforme evidência em `audit/pix-e2e.md` | `requirements.md` RF-05; `roadmap.md` D-06; `actions.md` T036 |
| A006 | MEDIUM | Completude / Experiência | O contrato já define status por token, mas ainda falta fixar as URLs exatas de retorno e a política de exibição/reenvio da chave | `interfaces/stripe-contribution.md`; `actions.md` T019, T028, T035 |

## Findings resolvidos na revisão 2

| ID anterior | Como foi resolvido |
|-------------|--------------------|
| A001 — Stripe duplicado no MOBI | O plano passou a usar `caff-business-api`: D-11 (checkout guest), D-12 (webhook/chave), T018–T022 no núcleo e T029 apenas como proxy do MOBI. Nenhuma ação cria SDK, segredo ou webhook Stripe no MOBI. |
| A002 — Falta checkout público | D-11 e T019 criam endpoints públicos/guest no núcleo; T018 trata zero sem Stripe e positivo com Checkout; T029 faz o proxy server-side do MOBI. |
| A004 — Webhook não trata contribuição | T020 estende o webhook central para `draw_contribution`, `checkout.session.completed` e Pix assíncrono; T022 emite/recupera a chave no núcleo. |
| A005 — Addon poderia processar Stripe | O resumo do roadmap fixa o addon como cliente da chave; a investigação 2.1 e as ações T017/T027 não incluem SDK ou segredo Stripe no `caffmob_draw`. |

---

## A003 — Pix e cartão testados no sandbox; live fica para o deploy

**Severidade:** MEDIUM

O MCP Stripe confirmou a conta `BR`, moeda `BRL`, Checkout hospedado e guest customer. A configuração de teste retorna:

- `card.available = true`, preferência `on`;
- `pix.available = true`, preferência `on`;
- `boleto.available = true`, preferência `on`.

O T036 foi além da configuração: no sandbox real, o cartão `pi_3UiZy1KdBTP5gzIQ1Sq5dZdr` e o Pix `pi_3UiZyDKdBTP5gzIQ1Xr1Pz4D` terminaram `succeeded`, `paid` e `captured` em BRL 87,00. A evidência está em `audit/pix-e2e.md`. O modo `live` não foi consultado por API porque a chave disponível é de teste; o titular confirmou que produção usa o mesmo padrão, e a conferência final fica no deploy.

**Direção:** no deploy, conferir `payment_method_configurations` live e fazer uma cobrança real mínima ou leitura do dashboard. Se Pix não estiver ativo, aplicar o fallback.

---

## A006 — Faltam URLs exatas e política de exibição/reenvio da chave

**Severidade:** MEDIUM

O contrato `interfaces/stripe-contribution.md` já define:

- `POST /api/public/draw/contributions`;
- `GET /api/public/draw/contributions/:status_token`;
- webhook central com `caff_purpose=draw_contribution`;
- status `free|pending|confirmed|declined|cancelled|failed`;
- chave exibida uma vez e recuperada por e-mail.

O contrato agora fixa `success_url` em `/draw?contribuicao=ok&token=...` e `cancel_url` em `/draw?contribuicao=cancelada&token=...`, que são a página onde o gate consulta o status. Ainda faltam o tempo exato de polling, a política de reenvio da chave por e-mail/limite de tentativas e a decisão sobre colar a chave manualmente ou por link `caffmob://`.

Sem isso, a implementação pode liberar o arraste no retorno do navegador ou deixar o usuário sem o próximo passo.

**Direção:** completar o contrato antes de T035/T028; a decisão é de UX e segurança, não de arquitetura.

---

## Respostas diretas às perguntas do titular

1. **A integração Stripe está no addon?** Não. O addon continua sem SDK, sem chave secreta e sem dados de cartão; ele abre a página pública e ativa a chave.
2. **Está correta no `mobi.caff.digital`?** A página pública é o lugar correto; o Stripe fica no `caff-business-api`, não no servidor do MOBI.
3. **Vai reutilizar o Stripe do hub?** Sim. O plano revisado usa `BillingService`, `StripeWebhookController`, `stripe_settings`, `stripe_precos` e `stripe_webhook_events` do núcleo.
4. **O pagamento fica público sem ir ao hub?** Sim, pelo endpoint guest do núcleo. O checkout autenticado do hub não é usado.
5. **Mostrará checkout e fluxo completo?** Sim: página do MOBI → endpoint público do núcleo → Checkout hospedado → retorno ao MOBI → webhook assinado → chave emitida/enviada → gate libera o arraste. Falta apenas fechar as URLs/política de A006 e validar Pix live em A003.

## Itens verificados que passaram

### Cobertura

- Todos os RF-01 a RF-15 têm pelo menos uma ação correspondente.
- As decisões D-01 a D-12 têm ação associada.
- Não há IDs de ação duplicados; T001–T036 são únicos.
- Não há ciclo de dependência.
- Todas as dependências apontam para IDs existentes.
- As tarefas `[//]` não compartilham arquivo alvo.
- T025 e T030 compartilham `updater/ui.py`, mas são sequenciais (T030 depende de T025).

### Addon

- `caffmob_draw` não contém integração Stripe, `checkout` ou `PaymentIntent`; a única ocorrência de “stripe” é um teste de textura, sem relação com pagamento.
- O componente público `ArrastarParaOBlender` não exige sessão, então o gate pode ser inserido sem login.
- O updater já tem verificação no startup, download em thread, hash e reinício; a mudança para o gráfico em slide está coberta por T024/T025/T030/T032.

### Núcleo

- `BillingService` já cria Checkout Session com `mode=payment`, `success_url`, `cancel_url`, metadata e `client_reference_id`.
- `StripeWebhookController` já valida assinatura e mantém idempotência em `stripe_webhook_events`.
- O plano revisado não cria segundo cliente/segredo/webhook no MOBI.
- A conta Stripe consultada via MCP é `BR`, `BRL`, com cartão, Pix e boleto ativos no modo de teste.

## Próximo passo

Não há CRITICAL nem HIGH. A codificação pode começar pela ordem T018 → T019 → T020 → T022 → T035/T028, deixando T036 para o teste Pix antes do deploy. A006 deve ser fechado durante T019/T035.

Nenhum dos documentos de requisitos, roadmap, ações, investigação ou interfaces foi alterado por esta auditoria; o relatório é a única escrita.
