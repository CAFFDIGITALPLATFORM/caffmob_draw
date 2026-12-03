# Regression Watch — Contribuição premium, tela inicial e atualização

> Feature: `030-contribuicao-premium-e-tela-inicial`
> Data: `2026-12-03`

## Watch principal

| ID | Origem (arquivo, seção) | Regra esperada após mudança | Tipo de verificação | Sinal de violação |
|----|--------------------------|-----------------------------|---------------------|-------------------|
| W001 | `_reversa_sdd/architecture.md#Integrações e distribuição`; `caffmob_draw/premium/store.py` | O addon não importa SDK do Stripe, não guarda `sk_`/`whsec_` e só valida a chave por HTTP no núcleo. | presença | Qualquer `import stripe`, chave secreta ou criação de Checkout em `caffmob_draw/`. |
| W002 | `caffmob_draw/premium/policy.py`; `requirements.md` RN-06 | Premium mostra emblema, remove o aviso explícito, mas mantém o botão de contribuição. | presença | `pode_contribuir()` falso para premium ou botão removido na UI. |
| W003 | `caffmob_draw/onboarding/state.py`; `requirements.md` RN-02/RN-03 | R$ 0,00 é sempre “Gratuito” e a descrição é de presente, sem cobrança. | redação | Rótulo “R$ 0,00” no lugar de “Gratuito” ou checkout criado para zero. |
| W004 | `caffmob_draw/onboarding/bug_form.py`; `requirements.md` RN-08 | Título, descrição, passos, versão e sistema são obrigatórios; envio devolve protocolo. | presença | Envio aceito sem um dos cinco campos ou resposta sem protocolo. |
| W005 | `caff_systems/apps/caff-business-api/src/billing/stripe-webhook.controller.ts`; `_reversa_sdd/security/requirements.md#SEC-04` | O webhook central reconhece `draw_contribution`, valida assinatura e não duplica chave em reentrega. | presença | Evento repetido cria segunda chave; contribuição sem conta lança erro antes do ramo próprio. |
| W006 | `caff_systems/apps/caff-business-api/src/billing/draw-contribution.service.ts` | A chave premium é guardada por hash + referência ao cofre; o banco não guarda texto da chave. | presença | Coluna com chave em claro ou log com a chave completa. |
| W007 | `caff_systems/apps/caff-mobi/server/draw/contribuicao.ts` | O MOBI só faz proxy para o núcleo; nenhum SDK/chave/webhook Stripe no MOBI. | presença | `stripe` em `apps/caff-mobi/server` ou `client`. |
| W008 | `caff_systems/apps/caff-mobi/client/src/pages/draw/publico/ContribuicaoGate.tsx` | O arraste só aparece em `free` ou `confirmed`; `pending`/`failed` não libera. | presença | Link de arraste visível antes da confirmação. |
| W009 | `caff_systems/apps/caff-business-api/src/common/tenant-validation.middleware.ts` | Apenas os caminhos exatos da contribuição pública ficam fora da validação de tenant. | presença | `/api/public/draw/*` liberar qualquer rota ou método além dos previstos. |
| W010 | `caff_systems/apps/caff-mobi/client/src/pages/draw/publico/ArrastarParaOBlender.tsx` | O gate preserva a resolução do pacote por `index.json` e plataforma. | presença | URL fixa de ZIP ou perda da query `repository`/`platforms`. |
| W011 | `caffmob_draw/updater/ui.py`; `progress.py` | O download mostra percentual e barra creme; o texto de bytes não é o indicador principal. | presença | Volta de `{} / {} MB` ou ausência do percentual. |
| W012 | `caffmob_draw/updater/install.py` | Zip com `..` ou caminho absoluto é recusado antes de extrair. | presença | `extractall` sem `nomes_seguros` ou extração fora do estágio. |
| W013 | `caff_systems/apps/caff-mobi/server/draw/bugReports.ts` | Relato público devolve protocolo, limita tentativas e não exige conta. | presença | 500 sem protocolo, ausência de rate limit ou exigência de sessão. |
| W014 | `caffmob_draw/onboarding/ops.py` | A tela inicial abre uma vez por sessão quando a preferência está ligada. | presença | Popup em loop ou abertura mesmo com `mostrar_tela_inicial=False`. |
| W015 | `caffmob_draw/data/translations/onboarding.json` | Todos os textos novos e os 23 pendentes da 029 têm pt-BR/en-US. | presença | `test_i18n_coverage` volta a listar textos sem tradução. |
| W016 | `caff_systems/apps/caff-business-api/src/billing/draw-contribution.pix.spec.ts`; `audit/pix-e2e.md` | O Checkout usa métodos dinâmicos; cartão e Pix foram cobrados no sandbox; o modo live deve repetir o padrão no deploy. | presença | `payment_method_types` fixo sem Pix, ou `pix.available=false` no modo live. |
| W017 | `caffmob_draw/onboarding/model.py`; `tests/fixtures/*_030.json` | O contrato serializável e as fixtures continuam aceitando 0/47/87/320 e recusando valores fora da faixa. | presença | `contribuicao_de_dict` aceitar valor inválido ou fixture perder um cenário. |
| W018 | `caff_systems/apps/caff-business-api/src/billing/draw-contribution-options.ts`; `ContribuicaoGate.tsx` | A UI lê escada/default de `contribution-options` e aceita valor livre entre R$ 1,00 e R$ 1.000,00, sem lista hardcoded. | presença | Valores fixos no cliente, endpoint ausente ou faixa livre divergente. |

## Observações

- O cartão e o Pix foram cobrados no sandbox em 2026-12-03 (`audit/pix-e2e.md`); o modo live não foi consultado por API com a chave de teste. A conferência live é etapa de deploy, não prova de produção antecipada.
- A UI nativa do addon foi registrada em T027 e o alerta de atualização em T030; os watch items W001–W004 e W014 valem para o código atual.
- O updater em slide foi entregue em T024/T025 e testado em T032; os watches W011/W012 substituem a leitura anterior de bytes.

## Histórico de re-extrações

<!-- Preenchido pelo agente reverso quando rodar /reversa novamente. -->

## Arquivadas

<!-- Preenchido quando um watch deixar de valer. -->
