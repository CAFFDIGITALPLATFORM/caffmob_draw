# Adendo — 030 contribuição premium, tela inicial e atualização

- **Feature:** `030-contribuicao-premium-e-tela-inicial`
- **Data:** 2026-12-03
- **Cenário:** legado
- **Pasta forward:** `_reversa_forward/030-contribuicao-premium-e-tela-inicial/`

## Vigência

Vigente desde 2026-12-03.

## Resumo da entrega

O CAFFMob Draw ganhou uma tela inicial com contribuição, relato de bug e ativação de chave premium; a página pública do MOBI passou a exigir a escolha de contribuição antes do arraste, aceitando R$ 0,00 como **Gratuito** e valores positivos via Checkout Stripe hospedado. O Stripe continua centralizado no `caff-business-api`: o MOBI só faz proxy e o addon só valida a chave. A atualização do addon trocou o texto de bytes por um gráfico em slide com percentual e barra creme, e a instalação recusa zip slip.

**Ações concluídas:** 36 de 36 em `actions.md`. Evidência de pagamento sandbox em `audit/pix-e2e.md` (cartão e Pix `succeeded`/`paid`/`captured`). O modo live não foi consultado por API com a chave de teste; a conferência fica no deploy.

## Impacto por artefato da extração

| Artefato | Seção | Tipo de impacto | Delta |
|---|---|---|---|
| `_reversa_sdd/architecture.md` | `#Limites e organização` | componente-novo | O addon passou a ter `onboarding/` (tela inicial, bug) e `premium/` (estado/chave), com preferências próprias e popup nativo. |
| `_reversa_sdd/architecture.md` | `#Integrações e distribuição` | contrato-novo | Contribuição guest, chave premium e webhook assíncrono vivem no `caff-business-api`; o MOBI só faz proxy e o addon não fala com o Stripe. |
| `_reversa_sdd/inventory.md` | `#Principais Pontos de Entrada e Configuração` | regra-alterada | `caffmob_draw/__init__.py` registra `onboarding`, as preferências de tela inicial/premium e o timer do popup. |
| `_reversa_sdd/deployment.md` | `#Re-extração 2026-10-10` | regra-alterada | O updater agora desenha percentual e barra creme de 0% a 100% (com estado indeterminado) e recusa zip slip antes de extrair. |
| `_reversa_sdd/domain.md` | `#Glossário adicional` | regra-nova | Termos novos: plano **Gratuito**, chave premium, contribuição guest e gate do arraste; a regra de R$ 0,00 não cobra e o premium não remove o botão de contribuir. |
| `_reversa_forward/030-contribuicao-premium-e-tela-inicial/interfaces/stripe-contribution.md` | contrato externo | delta-de-contrato-externo | Checkout público/guest em BRL, `price_data`, `customer_email`, metadata `caff_purpose=draw_contribution`, retorno para `/draw?token=...` e webhook central. |
| `caff_systems/apps/caff-mobi/.../ContribuicaoGate.tsx` e `ArrastarParaOBlender.tsx` | distribuição MOBI | regra-alterada | O arraste só aparece em `free` ou `confirmed`; o pacote continua sendo resolvido pelo `index.json` e pela plataforma. |
| `caff_systems/apps/caff-mobi/server/draw/bugReports.ts` | distribuição MOBI | componente-novo | Relato público sem conta, com protocolo e rate limit; tabela `drawBugReports` na migração 0032. |

## Regras sob vigilância

W001–W017 em [`regression-watch.md`](../../_reversa_forward/030-contribuicao-premium-e-tela-inicial/regression-watch.md).

## Fontes

- [`requirements.md`](../../_reversa_forward/030-contribuicao-premium-e-tela-inicial/requirements.md)
- [`roadmap.md`](../../_reversa_forward/030-contribuicao-premium-e-tela-inicial/roadmap.md)
- [`actions.md`](../../_reversa_forward/030-contribuicao-premium-e-tela-inicial/actions.md)
- [`progress.jsonl`](../../_reversa_forward/030-contribuicao-premium-e-tela-inicial/progress.jsonl)
- [`legacy-impact.md`](../../_reversa_forward/030-contribuicao-premium-e-tela-inicial/legacy-impact.md)
- [`regression-watch.md`](../../_reversa_forward/030-contribuicao-premium-e-tela-inicial/regression-watch.md)
- [`audit/pix-e2e.md`](../../_reversa_forward/030-contribuicao-premium-e-tela-inicial/audit/pix-e2e.md)
- [`interfaces/stripe-contribution.md`](../../_reversa_forward/030-contribuicao-premium-e-tela-inicial/interfaces/stripe-contribution.md)

## Atualização 2026-12-03

**Ações concluídas:** 42 de 42 (T001–T042). O delta pós-auditoria T037–T042 acrescentou valor livre, contrato único de preços e a leitura da escada pelo gate.

| Artefato | Seção | Tipo de impacto | Delta |
|---|---|---|---|
| `_reversa_sdd/architecture.md` | `#Integrações e distribuição` | contrato-alterado | O núcleo publica `GET /api/public/draw/contribution-options` com moeda, default 87, escada 0/47/87/320, faixa livre de R$ 1,00 a R$ 1.000,00 e rótulo Gratuito; o MOBI consome via proxy. |
| `_reversa_sdd/domain.md` | `#Glossário adicional` | regra-alterada | O valor livre passa a integrar a contribuição; o gate é a única superfície pública de oferta e não há página separada de planos. |
| `_reversa_forward/030-contribuicao-premium-e-tela-inicial/interfaces/stripe-contribution.md` | contrato externo | delta-de-contrato-externo | A interface começa por `contribution-options`; o cliente valida a faixa e o núcleo valida de novo antes do Checkout. |
| `caff_systems/apps/caff-mobi/.../ContribuicaoGate.tsx` | distribuição MOBI | regra-alterada | O gate lê a escada/default do núcleo, adiciona campo de valor livre e mantém Gratuito/47/87/320; a linguagem pública segue “contribuição” e “chave premium”. |

Regra nova sob vigilância: **W018** em [`regression-watch.md`](../../_reversa_forward/030-contribuicao-premium-e-tela-inicial/regression-watch.md).

O código foi implementado e testado localmente; o deploy desta atualização ainda está pendente. A versão publicada anteriormente continua com o gate de valores fixos até o próximo deploy.

## Atualização 2026-12-03 — deploy em produção

**Publicação:** deploy concluído em 2026-12-03, revisão `f77a6730a4e0accf934007abb9b28a5616155876` (`caff_systems` PR #537). `caff-business-api` e `caff-mobi` ficaram saudáveis na mesma revisão, e o marcador `.git/caff-deployed-revision` avançou de `b91c8c42` para `f77a6730a`.

**Validação em produção:**
- `GET https://api.caff.digital/api/public/draw/contribution-options` devolve `amounts_cents: [0, 4700, 8700, 32000]`, `default_amount_cents: 8700`, faixa `100–100000` e `free_label: Gratuito`.
- O proxy `drawContribuicao.opcoes` do MOBI devolve o mesmo contrato; o gate em `/draw` exibe a escada e o campo “Outro valor”.
- R$ 150,00 recalcula o botão de contribuição; R$ 0,50 é recusado com “O valor deve ficar entre R$ 1,00 e R$ 1.000,00, ou ser R$ 0,00.”
- A escuta do webhook de deploy segue online (pm2 `deploy`, porta 9000).

Esta atualização é operacional e não acrescenta impacto novo à extração além dos já registrados na atualização anterior. A regra **W018** continua sob vigilância.

**Evidência:** `/var/log/caff-deploy/20261203-175504-552709.log` (código de saída 0, 221s).
