# Roadmap: Contribuição premium, tela inicial e atualização do CAFFMob Draw

> Identificador: `030-contribuicao-premium-e-tela-inicial`
> Data: `2026-12-03`
> Requirements: `_reversa_forward/030-contribuicao-premium-e-tela-inicial/requirements.md`
> Confidência: 🟢 CONFIRMADO, 🟡 INFERIDO, 🔴 LACUNA

## 1. Resumo da abordagem

Esta feature acrescenta uma camada de entrada e distribuição ao addon existente, sem alterar a geometria, os dados do armário ou o contrato de exportação. No addon, a tela inicial, o estado premium e o updater serão integrados a `BTM_AddonPreferences`, ao registro em `__init__.py` e aos componentes de UI existentes. O updater reutilizará o índice oficial do MOBI, com comparação pura de versões, download fora do thread principal do Blender, validação de tamanho/hash, instalação segura e reinício opcional.

No MOBI, o gate de contribuição ficará antes do arraste existente. A página pública não processa Stripe: ela chama um endpoint público do `caff-business-api`, que já é o dono da integração Stripe da plataforma, e recebe de volta a URL do Checkout hospedado. O valor zero libera o arraste sem cobrança; valores positivos liberam o arraste somente após o webhook assinado confirmar o pagamento no núcleo. A chave premium é emitida no núcleo, enviada por e-mail e validada pelo addon; o MOBI não guarda segredo do Stripe. O gate lê a escada 0/47/87/320, o default 87 e a faixa livre (R$ 1,00 a R$ 1.000,00) de um contrato do núcleo, sem lista hardcoded no cliente. O gate é a única superfície pública de oferta; não há página separada de planos. O formulário próprio de bugs terá contrato separado e devolverá protocolo.

## 2. Princípios aplicados

`.reversa/principles.md` não existe nesta cópia. As regras de `CLAUDE.md` e os contratos extraídos são tratados como restrições de execução.

| Princípio | Como a feature se relaciona | Status |
|-----------|------------------------------|--------|
| Separar cálculo puro da integração Blender | Comparação de versão, seleção de pacote, progresso e idempotência terão núcleo testável fora de `bpy`. | respeita |
| Não tocar `bpy` fora do thread principal | Download e validação de rede produzem resultado para aplicação por timer no Blender. | respeita |
| Usar armazenamento de usuário | Chave e estado local usam o caminho de extensão do usuário; o pacote instalado não é sobrescrito diretamente. | respeita |
| Não expor segredos | Chaves, tokens do Stripe e dados completos de cartão ficam fora de logs e respostas públicas. | respeita |
| Preservar o legado | O arraste continua resolvendo pacote pelo `index.json`; o updater não muda ZIPs nem o manifesto publicado. | respeita |

## 3. Decisões técnicas

| ID | Decisão | Justificativa | Alternativas descartadas | Confidência |
|----|---------|----------------|--------------------------|------------|
| D-01 | Criar módulos locais para tela inicial, premium e updater, registrados por `caffmob_draw/__init__.py`. | O addon já centraliza registro e preferências; evita acoplamento ao editor geométrico. | Colocar a lógica inteira em `ui/panels.py`; alterar os operadores de modelagem. | 🟡 |
| D-02 | Persistir apenas estado mínimo premium e credencial no diretório de usuário do Blender. | `texture_library/downloads.py` e `auth.py` já usam caminhos de usuário; não se deve escrever no pacote instalado. | Custom properties do `.blend`; arquivo dentro do ZIP instalado. | 🟢 |
| D-03 | Validar a chave premium remotamente e manter no addon somente a chave e estado mínimo local. | A chave é vinculada ao pagamento, revogável e não expira. | Validação somente local; chave derivada de dados visíveis do pagamento. | 🟢 |
| D-04 | Usar o webhook assinado do `caff-business-api` como fonte de verdade e uma chave de idempotência por evento/contribuição. | Evita liberar premium ou gerar chaves duplicadas em retentativas; o `stripe_webhook_events` existente já é a trava. | Confiar na resposta do checkout; liberar pelo retorno do navegador; criar webhook no MOBI. | 🟢 |
| D-05 | Colocar o gate de contribuição no MOBI antes de `linkParaArrastar()`, chamando o endpoint público do núcleo e preservando a resolução por índice e plataforma. | O runbook confirma que o botão atual resolve o pacote dinamicamente pelo índice; o gate só decide quando liberar. | URL fixa; alteração do publicador de extensões; checkout autenticado do hub. | 🟢 |
| D-06 | Implementar R$ 0,00 como caminho local de gratuidade no MOBI e valores positivos como Checkout hospedado criado pelo núcleo. | Zero não gera cobrança nem líquido; positivo exige confirmação do Stripe. | Criar PaymentIntent para zero; bloquear o usuário gratuito; criar checkout dentro do MOBI. | 🟢 |
| D-11 | Criar no `caff-business-api` um checkout público/guest para a contribuição, sem sessão do hub e sem `accountId`, com valores permitidos, `customer_email`, `client_reference_id` e metadata própria. | O checkout atual `/api/v1/billing/checkout` exige `req.user` e `ensureCustomer(accountId)`, então não serve ao público anônimo. | Reutilizar a rota autenticada do hub; criar Stripe no MOBI; exigir login. | 🟢 |
| D-12 | Estender o webhook central para reconhecer `draw_contribution`, emitir a chave premium, enviar e-mail e tratar Pix assíncrono, reutilizando `stripe_webhook_events`. | O webhook atual exige conta CAFF e não conhece contribuição; sem esse ramo o pagamento confirma e a chave não sai. | Webhook separado no MOBI; liberar pelo retorno do navegador. | 🟢 |
| D-07 | Usar um contrato próprio de bugs no MOBI, sem autenticação no envio inicial, com protocolo. | Foi decisão do titular e permite suporte acionável. | E-mail direto; arquivo local; formulário externo genérico. | 🟢 |
| D-08 | Substituir o indicador textual de bytes por componente de progresso em slide, com percentual e linha/barra creme de 0% a 100%. | Atende ao pedido visual e mantém progresso determinado quando `archive_size` está disponível. | `wm.progress_*`; manter apenas `030493 / 8000`; indicador textual como principal. | 🟡 |
| D-09 | Verificar atualização uma vez por sessão, alertar somente quando houver versão maior compatível e oferecer aceitar/recusar. | Reutiliza o contrato da feature 029 e evita bloquear o startup offline. | Verificar a cada abertura sem limite; instalar automaticamente sem aceite. | 🟢 |
| D-10 | Instalar em área de extensão do usuário, guardar versão anterior e só oferecer reinício após hash/tamanho válidos. | Evita corromper a versão em uso e mantém rollback local. | Sobrescrever o pacote carregado; recarregar módulos com `importlib`. | 🟡 |
| D-13 | Expor `GET /api/public/draw/contribution-options` no núcleo com moeda, default, escada 0/47/87/320, mínimo/máximo do valor livre e rótulo “Gratuito”. | É a fonte única decidida em RN-18; evita que a UI e o backend divirjam quando o pricing mudar. | Manter hardcoded com teste; configuração administrativa no MOBI. | 🟢 |
| D-14 | O gate do MOBI busca `contribution-options` e adiciona campo de valor livre validado entre R$ 1,00 e R$ 1.000,00; a escada continua em botões. | Atende RF-16/RF-17 sem transformar o gate em página de planos; zero continua local e positivo vai ao Checkout. | Página separada de planos; valor livre sem validação; manter só a escada. | 🟢 |

## 4. Premissas

Nenhuma. As dúvidas originais e as decisões pós-auditoria foram resolvidas em `/reversa-clarify` em 2026-12-03: valor livre, gate como única oferta, linguagem de contribuição e contrato único de preços. A atualização de startup foi acrescentada como requisito explícito do titular, sem marcador pendente.

## 5. Delta arquitetural

| Componente | Arquivo de origem no legado | Tipo de mudança | Resumo |
|------------|------------------------------|-----------------|--------|
| Preferências do addon | `caffmob_draw/__init__.py#BTM_AddonPreferences` | contrato-alterado | Acrescenta estado/configuração de tela inicial, premium e atualização. |
| Tela inicial | `caffmob_draw/ui/panels.py` e registro em `caffmob_draw/__init__.py` | componente-novo | Apresenta contribuição, bug, continuar, estado gratuito e emblema premium. |
| Credencial premium | `caffmob_draw/texture_library/auth.py#sessao` | regra-alterada | Reutiliza armazenamento de usuário para chave e estado mínimo; validação passa a ser remota. |
| Updater | `_reversa_forward/029-interacao-editor-e-atualizacao/roadmap.md#Delta arquitetural` | contrato-alterado | Mantém o módulo updater planejado e substitui bytes como indicador principal por gráfico slide. |
| Distribuição MOBI | `.agents/skills/publicar-addon-mobi/references/runbook-mobi.md#6-Arrastar para o Blender` | contrato-alterado | Gate de contribuição precede o arraste sem mudar `index.json` ou URLs de pacote. |
| Contribuição pública | `caff_systems/apps/caff-business-api/src/billing/billing.controller.ts` | contrato-novo | Checkout guest no núcleo, sem sessão do hub, para a página do MOBI. |
| Contrato de preços | `_reversa_sdd/_pricing/product/product.json` | contrato-novo | `contribution-options` publica escada, default e faixa livre para o gate; sem página de planos. |
| Pagamento e premium | `caff_systems/apps/caff-business-api/src/billing/stripe-webhook.controller.ts` | contrato-alterado | Webhook central ganha o ramo `draw_contribution`, chave e e-mail; `stripe_webhook_events` segue como idempotência. |
| Relato de bugs | `_reversa_sdd/architecture.md#Limites e organização` | contrato-novo | Endpoint do MOBI para registro e protocolo. |

## 6. Delta no modelo de dados

- O `.blend` não recebe campos de contribuição, premium ou updater.
- Preferências e estado de sessão do addon ganham campos para primeira abertura, estado premium, chave local, versão recusada, versão disponível, status do download, bytes e percentual.
- O `caff-business-api` registra a contribuição, o evento Stripe processado, a chave premium, a revogação e o e-mail de recuperação; o MOBI guarda apenas o protocolo de bug e o estado público da sessão.
- A escada e o default não são dados de banco: vêm do contrato público `contribution-options`, derivado do pricing; o valor efetivamente pago é gravado em `draw_contributions.amount_cents`.
- O detalhe completo está em [`data-delta.md`](data-delta.md).

## 7. Delta de contratos externos

| Contrato | Tipo | Arquivo de detalhe |
|----------|------|--------------------|
| Índice e pacote do addon | HTTPS GET / arquivo binário | [`interfaces/mobi-index.md`](interfaces/mobi-index.md) |
| Contribuição pública, opções, Stripe e status | HTTP + webhook HTTPS | [`interfaces/stripe-contribution.md`](interfaces/stripe-contribution.md) |
| Relato de bug | HTTP | [`interfaces/bug-report.md`](interfaces/bug-report.md) |
| Validação e recuperação premium | HTTP | [`interfaces/premium-key.md`](interfaces/premium-key.md) |

## 8. Plano de migração

1. Adicionar os campos locais com defaults compatíveis: usuário não premium, tela inicial habilitada e verificação de atualização habilitada uma vez por sessão.
2. Manter a distribuição atual e envolver o arraste existente com o gate; usuários que escolherem R$ 0,00 não exigem migração de pagamento.
3. Criar tabelas/entidades de contribuição, eventos idempotentes, chaves premium e relatos de bugs no MOBI sem alterar dados de extensões já publicados.
4. Implantar o checkout público/guest e o ramo de webhook no `caff-business-api` antes de ativar o gate positivo; manter o caminho gratuito disponível durante a transição.
5. Liberar o updater depois de validar contra índice falso, pacote com hash divergente e falha de rede.
6. Testar Pix no modo de teste e confirmar a configuração equivalente no modo live antes de publicar.
7. Publicar `contribution-options` antes de ligar o campo livre; o gate deve funcionar com a escada do contrato e recusar valores fora da faixa.

## 9. Riscos e mitigações

| Risco | Impacto | Probabilidade | Mitigação |
|-------|---------|---------------|-----------|
| Webhook processado duas vezes | alto | médio | Persistir identificador do evento em `stripe_webhook_events` e chave de idempotência por contribuição antes da concessão. |
| Chave premium exposta em log ou e-mail indevido | alto | médio | Redação de segredo, e-mail somente ao endereço do pagamento e recuperação autenticada pelo mesmo e-mail. |
| Gate bloquear usuários gratuitos | alto | médio | Fluxo R$ 0,00 local, testes offline e fail-safe que nunca cobra sem confirmação. |
| Duplicar a integração Stripe no MOBI | alto | alto | Reutilizar `BillingService`/`StripeWebhookController` do núcleo; o MOBI só chama o endpoint público. |
| Checkout público ser abusado | médio | alto | Limite de taxa por IP, valores permitidos, e-mail validado e endpoint exato na lista pública do tenant. |
| Pix funcionar no teste e falhar no live | alto | médio | Verificar `payment_method_configurations` no modo live e testar uma cobrança Pix real antes do deploy. |
| Atualizador bloquear o startup | alto | médio | Timeout de 3 s, uma tentativa por sessão e execução fora do thread principal. |
| Pacote adulterado ou incompatível | alto | baixo | Conferir id, versão, plataforma, tamanho e SHA-256 antes da instalação. |
| Gráfico perder legibilidade em Blender com escala alta | médio | médio | Percentual textual, contraste da barra creme, teste em escalas de UI e estados indeterminado/determinado. |
| Formulário sem autenticação receber spam | médio | alto | Limitação de taxa, validação de payload, proteção anti-abuso e protocolo sem expor dados internos. |
| UI e núcleo divergirem na escada/default | médio | médio | Contrato `contribution-options` é a fonte única e teste compara UI e núcleo. |
| Valor livre ser abusado ou cobrar errado | médio | médio | Validar R$ 1,00–R$ 1.000,00 no cliente e no núcleo; conferir `amount_total` no Checkout. |

## 10. Critério de pronto

- [ ] Todas as ações do `actions.md` marcadas `[X]`, incluindo as novas ações de RF-16/RF-17 após o `/reversa-to-do`
- [ ] Checkout público/guest, Stripe, webhook, chave premium e recuperação cobertos por testes de contrato no núcleo
- [ ] Nenhuma integração Stripe, chave secreta ou webhook novo dentro de `caff-mobi`
- [ ] Tela inicial mostra estados gratuito e premium corretamente
- [ ] Formulário de bug devolve protocolo e trata falhas recuperáveis
- [ ] Updater alerta no startup, aceita/recusa, baixa sem bloquear e usa gráfico slide creme de 0% a 100%
- [ ] Updater recusa hash/tamanho/id/versão inválidos e preserva a instalação atual
- [ ] Pix testado de ponta a ponta no modo de teste e configuração live confirmada
- [ ] Valor livre aceito entre R$ 1,00 e R$ 1.000,00 e recusado fora da faixa
- [ ] Escada/default lidos de `contribution-options`, sem lista hardcoded na UI
- [ ] `cross-check.md` (se executado) sem CRITICAL nem HIGH
- [ ] `regression-watch.md` gerado
- [ ] Re-extração reversa executada e sem regressão vermelha (recomendado, não obrigatório)

## 11. Histórico de alterações

| Data | Alteração | Autor |
|------|-----------|-------|
| 2026-12-03 | Plano inicial gerado após esclarecimento dos requisitos | reversa |
| 2026-12-03 | Delta pós-auditoria: valor livre e contrato `contribution-options` | reversa |
