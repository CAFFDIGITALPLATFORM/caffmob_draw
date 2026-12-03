# Requirements: Contribuição premium e tela inicial do CAFFMob Draw

> Identificador: `030-contribuicao-premium-e-tela-inicial`
> Data: `2026-12-03`
> Pasta da extração reversa: `_reversa_sdd/`
> Confidência: 🟢 CONFIRMADO, 🟡 INFERIDO, 🔴 LACUNA / DÚVIDA

## 1. Resumo executivo

O CAFFMob Draw passa a apresentar uma tela inicial com acesso para relatar bugs e contribuir com o produto. A contribuição é opcional e pode ser de R$ 0,00, mas contribuições positivas concedem uma chave premium. Usuários premium deixam de receber o aviso explícito de contribuição na abertura e passam a visualizar um emblema premium, mantendo o botão de contribuição disponível. A página pública do MOBI exibe a contribuição antes do arraste do addon para o Blender, aceita Pix e cartão e libera a chave premium após a confirmação do pagamento.

## 2. Contexto a partir do legado

| Fonte | Trecho relevante | Confidência |
|-------|------------------|-------------|
| `_reversa_sdd/architecture.md#Integrações e distribuição` | O addon executa dentro do Blender, com UI, preferências, handlers e dados locais; não há API HTTP própria no pacote local. | 🟢 |
| `_reversa_sdd/architecture.md#Limites e organização` | Sessões são efêmeras; PropertyGroups, custom properties e preferências sustentam estado local, enquanto integrações remotas devem ocorrer fora do processo de modelagem. | 🟢 |
| `_reversa_sdd/inventory.md#Principais Pontos de Entrada e Configuração` | `caffmob_draw/__init__.py` registra o addon e `BTM_AddonPreferences` concentra preferências; `ui/panels.py` registra a superfície de UI existente. | 🟢 |
| `caffmob_draw/__init__.py#BTM_AddonPreferences` | O pacote já possui preferências do addon e agenda verificações no startup, oferecendo o ponto de integração para o estado premium e a tela inicial. | 🟢 |
| `caffmob_draw/texture_library/auth.py#sessao` | O addon já mantém uma sessão local no diretório de dados do usuário, padrão reutilizável para a persistência controlada da credencial recebida. | 🟡 |
| `caffmob_draw/texture_library/downloads.py#extension_path_user` | Arquivos próprios do usuário devem ser armazenados pelo caminho de extensão do Blender, sem escrever no pacote instalado. | 🟢 |
| `.agents/skills/publicar-addon-mobi/references/runbook-mobi.md#6-Arrastar para o Blender` | A página pública do MOBI resolve a versão e o pacote pelo índice oficial e apresenta o arraste para o Blender; a contribuição deve entrar antes desse ponto. | 🟢 |
| `.agents/skills/publicar-addon-mobi/references/runbook-mobi.md#5-Verificação pelo ar` | O índice e os pacotes são servidos por HTTPS e o arraste depende de metadados publicados por plataforma. | 🟢 |
| `_reversa_sdd/_pricing/product/product.md#Cenário de contribuição opcional antes do arraste` | R$ 0,00 é uma opção válida sem líquido; valores de R$ 47,00, R$ 87,00 e R$ 320,00 formam a escada de referência, com R$ 87,00 como ponto central previamente considerado. | 🟢 |
| `_reversa_sdd/_pricing/product/product.md#Limites` | O cálculo não modela taxas do gateway, descontos ou conversão; o valor exibido e a sustentabilidade devem ser tratados como decisão de produto, não como previsão de demanda. | 🟢 |
| `/home/dev/workspace/caff_systems/_reversa_sdd/security/requirements.md#SEC-02` | Segredos e tokens não podem aparecer em DTOs, logs ou respostas de erro; esse princípio se aplica à chave premium e aos dados de pagamento. | 🟢 |
| `/home/dev/workspace/caff_systems/_reversa_sdd/security/requirements.md#SEC-04` | Operações financeiras concorrentes precisam manter estado consistente e impedir liquidações duplicadas. | 🟢 |

Glossário mínimo: **tela inicial** é a primeira superfície do addon apresentada ao usuário; **contribuição** é o valor escolhido voluntariamente antes do arraste; **premium** é o estado concedido por contribuição positiva e representado por uma chave; **chave premium** é a credencial que vincula o benefício ao usuário; **MOBI** é a página pública de distribuição do addon.

## 3. Personas e cenários de uso

| Persona | Objetivo | Cenário-chave |
|---------|----------|---------------|
| Novo usuário do CAFFMob Draw | Entender o produto e escolher como apoiar seu desenvolvimento | Abre o addon, vê a opção gratuita, relata um bug ou segue para contribuir. |
| Usuário contribuinte | Receber e ativar o benefício premium | Escolhe um valor positivo no MOBI, conclui Pix ou cartão e informa a chave no addon. |
| Usuário premium | Usar o addon sem ser lembrado explicitamente da contribuição | Abre o addon, vê o emblema premium e continua encontrando o botão de contribuição. |
| Usuário que não pode contribuir | Obter o addon sem cobrança e sem linguagem punitiva | Escolhe R$ 0,00, vê “Gratuito” e a mensagem de presente com convite para ajudar quando puder. |
| Mantenedor do produto | Receber relatos acionáveis e pagamentos reconciliáveis | Consulta os envios de bug e o estado de cada contribuição sem expor credenciais. |

## 4. Regras de negócio novas ou alteradas

1. **RN-01 — Tela inicial no primeiro acesso.** Ao abrir o addon, o usuário deve encontrar uma tela inicial com identificação do produto, acesso para relatar bug, acesso para contribuir e uma opção clara de continuar para o uso do addon. 🟢
   - Origem no legado: `_reversa_sdd/inventory.md#Principais Pontos de Entrada e Configuração`.
   - Tipo: nova.
2. **RN-02 — Contribuição opcional.** A contribuição não pode bloquear o uso do addon; a opção R$ 0,00 deve ser sempre válida e deve resultar no plano exibido como **“Gratuito”**. 🟢
   - Origem no legado: `_reversa_sdd/_pricing/product/product.md#Cenário de contribuição opcional antes do arraste`.
   - Tipo: nova.
3. **RN-03 — Mensagem da opção gratuita.** A opção R$ 0,00 deve ser apresentada como um presente e informar que o usuário pode ajudar no desenvolvimento quando tiver condições, sem impedir a continuação. 🟢
   - Origem no legado: `_reversa_sdd/_pricing/product/product.md#Cenário de contribuição opcional antes do arraste`.
   - Tipo: nova.
4. **RN-04 — Valor de referência e valor livre.** A tela de contribuição deve mostrar um valor padrão de referência de **R$ 87,00**, mantendo alternativas de R$ 47,00, R$ 320,00 e R$ 0,00, além de permitir que o usuário digite outro valor entre **R$ 1,00 e R$ 1.000,00**. 🟢
   - Origem no legado: `_reversa_sdd/_pricing/product/product.md#Entradas` e `#Como escolher`; decisão do titular em 2026-12-03.
   - Tipo: nova.
5. **RN-05 — Concessão de premium.** Uma contribuição positiva confirmada concede uma chave premium; R$ 0,00 não concede premium. A mesma confirmação não pode criar benefícios duplicados. 🟡
   - Origem no legado: `_reversa_sdd/_pricing/product/product.md#Cenário de contribuição opcional antes do arraste`; `/home/dev/workspace/caff_systems/_reversa_sdd/security/requirements.md#SEC-04`.
   - Tipo: nova.
6. **RN-06 — Estado premium no addon.** Uma chave válida ativa o estado premium local, mostra um emblema premium e impede o aviso explícito de contribuição na abertura. O botão de contribuição continua visível para usuários premium. 🟢
   - Origem no legado: `caffmob_draw/__init__.py#BTM_AddonPreferences`.
   - Tipo: nova.
7. **RN-07 — Chave inválida ou revogada.** O addon não pode ativar premium com chave malformada, inválida ou revogada; a chave não expira, é vinculada ao pagamento e deve ser validada remotamente. O addon deve explicar o resultado sem revelar a chave completa. 🟢
   - Origem no legado: `/home/dev/workspace/caff_systems/_reversa_sdd/security/requirements.md#SEC-02`.
   - Tipo: nova.
8. **RN-08 — Formulário de bugs.** A tela inicial oferece um formulário próprio do CAFF MOBI para relatar bugs. Título, descrição, passos para reproduzir, versão do addon e sistema operacional são obrigatórios; o envio registra o relato no sistema de bugs, fornece um protocolo e confirma sucesso ou explica como corrigir o erro. O formulário não exige autenticação para o envio inicial. 🟢
   - Origem no legado: `_reversa_sdd/architecture.md#Limites e organização`.
   - Tipo: nova.
9. **RN-09 — Gate do arraste no MOBI.** Antes de exibir ou executar o arraste do pacote, a página pública deve apresentar a escolha de contribuição, o valor, a opção gratuita e o estado do pagamento. O gate é a única superfície pública de oferta; não existe página separada de planos nesta feature. 🟢
   - Origem no legado: `.agents/skills/publicar-addon-mobi/references/runbook-mobi.md#6-Arrastar para o Blender`; decisão do titular em 2026-12-03.
   - Tipo: nova.
10. **RN-10 — Métodos de pagamento.** A página deve aceitar Pix e cartão por integração com Stripe, apresentar o valor escolhido em reais e permitir R$ 0,00 sem iniciar cobrança. 🟡
    - Origem no legado: `_reversa_sdd/_pricing/product/product.md#Entradas`; decisão explícita desta feature.
    - Tipo: nova.
11. **RN-11 — Arraste após escolha gratuita.** Ao confirmar R$ 0,00, a página deve mostrar “Gratuito”, a descrição de presente e liberar o arraste sem pedir pagamento. 🟢
    - Origem no legado: `_reversa_sdd/_pricing/product/product.md#Cenário de contribuição opcional antes do arraste`.
    - Tipo: nova.
12. **RN-12 — Arraste após pagamento confirmado.** O webhook assinado do Stripe é a fonte de verdade. Após confirmação positiva processada de forma idempotente, a página deve liberar o arraste, exibir a chave premium uma vez e enviá-la por e-mail; a recuperação posterior usa o mesmo e-mail. A chave não expira, permanece vinculada ao pagamento e pode ser revogada administrativamente. 🟢
    - Origem no legado: `.agents/skills/publicar-addon-mobi/references/runbook-mobi.md#6-Arrastar para o Blender`; `/home/dev/workspace/caff_systems/_reversa_sdd/security/requirements.md#SEC-04`.
    - Tipo: nova.
13. **RN-13 — Falha e retentativa de pagamento.** Pagamento pendente, recusado, cancelado ou interrompido não libera premium nem apresenta o arraste como pago; o usuário pode retomar sem gerar cobranças ou chaves duplicadas. 🟡
    - Origem no legado: `/home/dev/workspace/caff_systems/_reversa_sdd/security/requirements.md#SEC-04`.
    - Tipo: nova.
14. **RN-14 — Compatibilidade com distribuição.** O gate deve preservar a resolução do pacote por plataforma e versão pelo `index.json`; falha no gate não deve alterar o índice nem os ZIPs publicados. 🟢
    - Origem no legado: `.agents/skills/publicar-addon-mobi/references/runbook-mobi.md#4-O que o publicar-addon valida e faz` e `#6-Arrastar para o Blender`.
    - Tipo: alterada.
15. **RN-15 — Verificação de atualização no startup.** Ao abrir o Blender, o addon consulta uma vez por sessão a versão publicada no índice oficial. Quando detecta versão maior compatível, exibe um alerta informando a nova versão e oferece a ação de aceitar a atualização. 🟢
    - Origem no legado: `_reversa_forward/029-interacao-editor-e-atualizacao/requirements.md#Regras de negócio novas ou alteradas` (RN-17 a RN-19) e `interfaces/mobi-index.md#Endpoint`.
    - Tipo: reutilizada e refinada.
16. **RN-16 — Progresso visual da atualização.** Ao aceitar, o addon baixa a nova versão sem bloquear a interface e substitui o status textual antigo que exibe contadores de bytes por um gráfico em slide com barra creme progredindo de 0% a 100%; o percentual deve permanecer legível durante o download. 🟡
    - Origem no legado: `_reversa_forward/029-interacao-editor-e-atualizacao/requirements.md#RF-16` e `#Requisitos Não Funcionais`; decisão visual desta feature.
    - Tipo: alterada.
17. **RN-17 — Integridade e conclusão da atualização.** O addon só oferece a instalação após conferir versão, tamanho e hash do pacote oficial; ao concluir, informa o resultado e oferece reiniciar o Blender com segurança. Falha, cancelamento ou hash divergente preservam a versão atual. 🟢
    - Origem no legado: `_reversa_forward/029-interacao-editor-e-atualizacao/interfaces/mobi-index.md#Erros e o que fazer` e `#Idempotência, repetição e cache`.
    - Tipo: reutilizada.
18. **RN-18 — Fonte única dos valores.** A escada R$ 0,00, R$ 47,00, R$ 87,00 e R$ 320,00 e o valor padrão R$ 87,00 devem vir de um contrato do núcleo; a UI do MOBI e o addon não podem manter uma segunda cópia divergente. 🟢
    - Origem no legado: `_reversa_sdd/_pricing/product/product.json#inputs.price_ladders`; decisão do titular em 2026-12-03.
    - Tipo: nova.
19. **RN-19 — Linguagem pública da oferta.** A oferta continua apresentada como **contribuição** e **chave premium**, não como “licença perpétua”; o modelo comercial do pricing é interno e não renomeia a experiência pública nesta feature. 🟢
    - Origem no legado: `_reversa_sdd/_pricing/advisor.json#selected_models`; decisão do titular em 2026-12-03.
    - Tipo: nova.

## 5. Requisitos Funcionais

| ID | Requisito | Prioridade | Critério de aceite | Confidência |
|----|-----------|------------|--------------------|------------|
| RF-01 | Exibir a tela inicial do addon com identificação do produto, botão de relatar bug, botão de contribuir e ação de continuar. | Must | No primeiro acesso, os quatro elementos aparecem; continuar abre o fluxo normal do addon; fechar/reabrir não perde o estado premium salvo. | 🟢 |
| RF-02 | Oferecer o formulário próprio de relato de bug do CAFF MOBI a partir da tela inicial. | Must | O usuário preenche título, descrição, passos para reproduzir, versão do addon e sistema operacional, envia sem autenticação, recebe protocolo e confirmação de sucesso ou erro acionável e retorna à tela inicial. | 🟢 |
| RF-03 | Exibir o fluxo de contribuição opcional no addon e no MOBI. | Must | O fluxo mostra R$ 0,00, R$ 47,00, R$ 87,00, R$ 320,00 e o valor padrão R$ 87,00 antes da confirmação. | 🟡 |
| RF-04 | Permitir escolher R$ 0,00 e apresentar o plano como “Gratuito”. | Must | Ao escolher zero, a tela mostra “Gratuito”, uma descrição de presente e o convite para ajudar quando puder; nenhuma cobrança é iniciada. | 🟢 |
| RF-05 | Aceitar Pix e cartão por Stripe para contribuições positivas. | Must | O usuário pode selecionar Pix ou cartão, visualizar o valor em BRL e receber estado de pendente, aprovado ou recusado sem expor dados de cartão ao addon. | 🟡 |
| RF-06 | Colocar a tela de contribuição antes do arraste do addon no MOBI. | Must | Sem escolher gratuito ou concluir uma contribuição positiva, o controle de arraste não libera o pacote; ao concluir, o controle fica disponível. | 🟢 |
| RF-07 | Conceder uma chave premium sem expiração para contribuição positiva confirmada. | Must | O webhook assinado do Stripe confirma o pagamento; cada pagamento libera uma chave vinculada à operação, exibida uma vez e enviada por e-mail; repetição do evento não gera outra concessão; a recuperação posterior usa o mesmo e-mail. | 🟢 |
| RF-08 | Permitir ativar a chave premium no addon por validação remota. | Must | Uma chave válida e não revogada ativa premium e persiste no armazenamento do usuário; uma chave inválida ou revogada não altera o estado e mostra mensagem acionável. | 🟢 |
| RF-09 | Ajustar a tela inicial para o estado premium. | Must | Usuário premium vê o emblema, não recebe aviso explícito de contribuição na abertura e continua vendo o botão de contribuição. | 🟢 |
| RF-10 | Tratar pagamento pendente, recusado, cancelado e interrompido. | Must | Nenhum desses estados libera premium ou o arraste pago; o usuário pode tentar novamente sem cobrança duplicada. | 🟡 |
| RF-11 | Preservar o arraste por plataforma e versão publicados no índice oficial. | Must | O pacote liberado corresponde à plataforma e à versão resolvidas pelo `index.json`, sem URL fixa criada pelo novo fluxo. | 🟢 |
| RF-12 | Exibir mensagens de estado e recuperação. | Should | O usuário identifica valor, status, próximo passo e canal de recuperação; nenhum estado termina em tela sem ação ou mensagem. | 🟡 |
| RF-13 | Detectar uma nova versão compatível no startup e alertar o usuário. | Must | Ao abrir o Blender, uma verificação por sessão compara a versão local com o índice oficial; quando existe versão maior compatível, o alerta mostra a versão nova e oferece aceitar ou recusar a atualização; falha de rede não bloqueia o addon. | 🟢 |
| RF-14 | Baixar a atualização com gráfico em slide e barra creme de 0% a 100%. | Must | Após aceitar, o gráfico substitui o status textual antigo de bytes, mostra percentual legível e a linha/barra creme avança de 0% a 100%; o usuário pode cancelar sem interromper o uso do Blender. | 🟡 |
| RF-15 | Validar e concluir a atualização com instalação e reinício seguros. | Must | O addon valida id, versão, tamanho e SHA-256 antes de instalar; pacote inválido não substitui a versão atual; após sucesso oferece reiniciar agora ou depois. | 🟢 |
| RF-16 | Permitir valor livre entre R$ 1,00 e R$ 1.000,00 no gate, além da escada fixa. | Must | O usuário consegue digitar um valor, o valor é validado no cliente e no núcleo e o Checkout cobra exatamente o valor escolhido; zero continua gratuito. | 🟢 |
| RF-17 | Fornecer a escada de valores e o default a partir do núcleo. | Must | A UI não contém uma segunda lista hardcoded; uma alteração no contrato do núcleo muda a escada exibida e os testes comparam UI e núcleo. | 🟢 |

## 6. Requisitos Não Funcionais

| Tipo | Requisito | Evidência ou justificativa | Confidência |
|------|-----------|----------------------------|------------|
| Segurança | A chave premium deve ser vinculada ao pagamento, validada remotamente, revogável administrativamente e não deve ser registrada em texto completo em logs, mensagens de erro ou analytics. | `/home/dev/workspace/caff_systems/_reversa_sdd/security/requirements.md#SEC-02`; o estado premium concede benefício. | 🟢 |
| Segurança | Dados de cartão devem ser tratados pelo Stripe; o addon não deve receber nem persistir número completo, código de segurança ou equivalente. | Decisão explícita desta feature e princípio de minimização de segredo. | 🟡 |
| Segurança | Confirmações de pagamento e concessões premium devem ser idempotentes, com proteção contra repetição e concorrência. | `/home/dev/workspace/caff_systems/_reversa_sdd/security/requirements.md#SEC-04`. | 🟢 |
| Privacidade | O formulário de bugs deve coletar apenas título, descrição, passos para reproduzir, versão do addon e sistema operacional, além de eventual contato necessário para retorno; o MOBI deve indicar finalidade e retenção. | Decisão desta sessão de esclarecimento. | 🟡 |
| Disponibilidade | Falha temporária do pagamento ou da validação não deve impedir o uso gratuito nem corromper o estado local do addon. | RN-02 e RN-13. | 🟡 |
| Compatibilidade | O addon continua operando localmente e mantém o fluxo normal quando não há rede; apenas contribuição, validação remota e formulário dependem de rede. | `_reversa_sdd/architecture.md#Limites e organização`. | 🟡 |
| Distribuição | O gate não modifica `index.json`, hashes, ZIPs ou regras de publicação por plataforma. | `.agents/skills/publicar-addon-mobi/references/runbook-mobi.md#4-O que o publicar-addon valida e faz`. | 🟢 |
| Atualização | A verificação ocorre no máximo uma vez por sessão, tem timeout de 3 s e não bloqueia o startup; download e instalação aplicam resultado no thread principal. | `_reversa_forward/029-interacao-editor-e-atualizacao/interfaces/mobi-index.md#Erros e o que fazer`; `_reversa_forward/029-interacao-editor-e-atualizacao/requirements.md#6-Requisitos Não Funcionais`. | 🟢 |
| Interface | O progresso da atualização usa gráfico em slide com percentual e linha/barra creme de 0% a 100%, substituindo o texto de bytes como indicador principal. | Decisão visual explícita desta feature. | 🟡 |
| Observabilidade | Pagamentos, webhooks e concessões devem registrar identificadores técnicos, status, assinatura validada e motivo de falha sem registrar chaves, tokens ou dados de cartão. | `/home/dev/workspace/caff_systems/_reversa_sdd/security/requirements.md#SEC-02`; decisão desta sessão. | 🟢 |
| Acessibilidade | A tela inicial, os estados de contribuição e o emblema premium devem ser operáveis por teclado, ter foco visível e não depender apenas de cor ou ícone. | Convenções de UI existentes e necessidade de estados equivalentes. | 🟡 |
| Internacionalização | Textos novos devem seguir o mecanismo i18n existente do addon e ter pt-BR e en-US. | `_reversa_forward/029-interacao-editor-e-atualizacao/requirements.md#6-Requisitos Não Funcionais`. | 🟢 |
| Testabilidade | O fluxo deve permitir testes de contrato para zero, valores positivos, valor livre, estados Stripe, idempotência, chave inválida e recuperação do arraste. | RN-05, RN-07, RN-12, RN-13 e RN-18. | 🟡 |
| Consistência | A escada 0/47/87/320 e o default 87 devem ser lidos de um contrato do núcleo, sem cópia divergente na UI. | RN-18; `_reversa_sdd/_pricing/product/product.json#inputs.price_ladders`. | 🟢 |

## 7. Critérios de Aceitação

```gherkin
Cenário: Abertura inicial do addon
  Dado um usuário sem estado premium local
  Quando ele abre o CAFFMob Draw
  Então a tela inicial mostra relatar bug, contribuir e continuar
  E o usuário pode continuar sem contribuir

Cenário: Usuário escolhe o plano gratuito
  Dado o gate de contribuição aberto no MOBI
  Quando o usuário escolhe R$ 0,00
  Então a página mostra o nome "Gratuito"
  E mostra a descrição de presente e o convite para ajudar quando puder
  E libera o arraste sem iniciar cobrança

Cenário: Usuário paga por Pix
  Dado o usuário escolheu R$ 87,00 e Pix
  Quando o webhook assinado do Stripe confirma a contribuição
  Então o MOBI libera o arraste
  E exibe uma chave premium uma vez e a envia por e-mail
  E permite recuperação posterior usando o mesmo e-mail
  E uma repetição da confirmação não cria uma segunda concessão

Cenário: Usuário paga com cartão
  Dado o usuário escolheu uma contribuição positiva e cartão
  Quando o pagamento é aprovado
  Então o MOBI mostra o valor aprovado e libera o arraste
  E não envia os dados completos do cartão ao addon

Cenário: Pagamento pendente ou recusado
  Dado o usuário escolheu uma contribuição positiva
  Quando o pagamento fica pendente, é recusado ou é cancelado
  Então o MOBI não libera o benefício pago
  E mostra o estado e o próximo passo
  E o usuário pode retomar sem cobrança duplicada

Cenário: Ativação de chave válida
  Dado o usuário possui uma chave premium válida
  Quando ele informa a chave no addon
  Então o addon mostra o emblema premium
  E não mostra o aviso explícito de contribuição na abertura
  E mantém o botão de contribuição disponível

Cenário: Chave inválida
  Dado o usuário informa uma chave inválida ou revogada
  Quando o addon valida a chave
  Então o estado premium não é ativado
  E a mensagem não revela a chave completa

Cenário: Relato de bug enviado
  Dado a tela inicial aberta
  Quando o usuário preenche título, descrição, passos para reproduzir, versão do addon e sistema operacional e envia o formulário sem autenticação
  Então o sistema registra o relato no sistema de bugs e devolve um protocolo
  E confirma o recebimento ou informa um erro recuperável
  E o usuário consegue voltar ao fluxo normal do addon

Cenário: Falha de rede no fluxo gratuito
  Dado o usuário escolheu R$ 0,00
  Quando a rede fica indisponível
  Então o addon continua utilizável
  E o MOBI mantém a opção gratuita disponível ou informa claramente a indisponibilidade sem cobrar

Cenário: Nova versão detectada no startup
  Dado o Blender abriu com uma versão local menor que a versão compatível publicada
  Quando o addon conclui a verificação de atualização da sessão
  Então mostra um alerta com a nova versão
  E oferece aceitar ou recusar a atualização
  E uma falha de rede não bloqueia o uso do addon

Cenário: Download com gráfico em slide
  Dado o usuário aceitou uma atualização válida
  Quando o addon baixa o pacote
  Então exibe um gráfico em slide com percentual legível
  E a linha/barra creme avança de 0% a 100%
  E não usa o status textual antigo de contadores de bytes como indicador principal

Cenário: Pacote de atualização inválido
  Dado o índice informa tamanho ou hash divergente para a nova versão
  Quando o download termina
  Então o addon recusa a instalação
  E preserva a versão atual
  E informa o motivo do erro

Cenário: Valor livre no gate
  Dado o gate de contribuição aberto no MOBI
  Quando o usuário digita R$ 150,00
  Então o gate aceita o valor e o Checkout cobra R$ 150,00
  E valores menores que R$ 1,00 ou maiores que R$ 1.000,00 são recusados com mensagem

Cenário: Escada de valores vinda do núcleo
  Dado o contrato do núcleo com a escada 0/47/87/320 e default 87
  Quando a página pública carrega o gate
  Então os valores exibidos são os do contrato
  E não existe lista hardcoded divergente no cliente
```

## 8. Prioridade MoSCoW

| Item | MoSCoW | Justificativa |
|------|--------|---------------|
| RF-01, RF-03, RF-04 | Must | Entregam a tela inicial e a escolha gratuita solicitadas. |
| RF-05, RF-06, RF-07 | Must | Formam o gate de contribuição, pagamento e concessão premium antes do arraste. |
| RF-08, RF-09 | Must | Fazem o benefício chegar ao addon e alteram corretamente a experiência premium. |
| RF-02 | Must | O relato de bugs é uma função explícita da tela inicial. |
| RF-10, RF-11, RF-13, RF-14, RF-15 | Must | Evitam liberação indevida, preservam a distribuição e entregam a atualização solicitada. |
| RF-12 | Should | Torna pendências e falhas recuperáveis para o usuário. |
| RF-16, RF-17 | Must | Completam o valor livre e eliminam a duplicação da escada de preços. |
| Segurança e idempotência | Must | Pagamentos e chaves não podem gerar concessão duplicada ou vazamento de segredo. |
| Acessibilidade e internacionalização | Should | Mantêm a feature utilizável e coerente com o addon existente. |

## 9. Esclarecimentos

### Sessão 2026-12-03

- **Q:** Para onde deve ser enviado o formulário de relato de bugs e quais campos são necessários?
  **R:** O formulário será próprio do CAFF MOBI, sem autenticação no envio inicial, com título, descrição, passos para reproduzir, versão do addon e sistema operacional obrigatórios. O sistema de bugs deve devolver um protocolo.
- **Q:** Como deve funcionar a chave premium?
  **R:** A chave é vinculada ao pagamento, não expira, pode ser revogada administrativamente e é validada remotamente. O addon armazena apenas a chave e o estado mínimo local.
- **Q:** Qual deve ser o fluxo de confirmação do pagamento?
  **R:** O webhook assinado do Stripe é a fonte de verdade; a página libera o arraste somente após confirmação processada de forma idempotente.
- **Q:** Como a chave premium deve ser entregue e recuperada?
  **R:** A chave é exibida uma vez após o pagamento e enviada por e-mail. A recuperação posterior usa o mesmo e-mail.

### Sessão 2026-12-03 — decisões pós-auditoria

- **Q:** O valor livre de RN-04 continua no escopo?
  **R:** Sim. O gate aceita valor digitado entre R$ 1,00 e R$ 1.000,00, além da escada fixa e do Gratuito.
- **Q:** O que “ofertas e preços” deve significar nas páginas públicas?
  **R:** Apenas o gate atual antes do arraste; não haverá página separada de planos nesta feature.
- **Q:** Como o produto deve se apresentar ao público?
  **R:** Mantém “contribuição” e “chave premium”; “licença perpétua” fica como modelo interno do pricing e não renomeia a experiência pública.
- **Q:** Qual deve ser a fonte única dos valores 47/87/320 e do default 87?
  **R:** O contrato do núcleo é a fonte única; a UI não mantém lista hardcoded divergente.

## 10. Lacunas

- Nenhuma lacuna de requisitos registrada após a sessão de esclarecimento de 2026-12-03.

## 11. Histórico de alterações

| Data | Alteração | Autor |
|------|-----------|-------|
| 2026-12-03 | Versão inicial gerada por `/reversa-requirements` | reversa |
| 2026-12-03 | Acrescentada detecção de atualização no startup e progresso visual em gráfico slide | reversa |
| 2026-12-03 | Esclarecimentos pós-auditoria: valor livre, gate como única oferta, linguagem de contribuição e fonte única dos preços | reversa |
