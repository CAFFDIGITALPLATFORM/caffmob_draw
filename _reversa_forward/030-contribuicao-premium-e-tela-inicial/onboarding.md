# Onboarding — Contribuição premium, tela inicial e atualização

## Pré-requisitos

1. Blender compatível com o manifesto do CAFFMob Draw.
2. Addon instalado localmente.
3. Acesso ao ambiente MOBI de teste e a um índice de extensões falso para os testes do updater.
4. Chaves de teste do Stripe e endereço de e-mail controlado para validação.

## Tela inicial no addon

1. Ative o addon e abra o Blender.
2. Confirme o popup **CAFFMob Draw** com **Contribuir**, **Relatar um bug**, **Ativar chave premium** (quando gratuito) e **Continuar**.
3. Confirme que **Contribuir** abre o MOBI no navegador e que **Relatar um bug** abre o formulário público.
4. Desligue **Mostrar tela inicial ao abrir** nas preferências e confirme que o popup não reaparece na sessão seguinte.

## Gate e valores

1. Abra `/draw` e confirme que o gate mostra Gratuito, R$ 47,00, R$ 87,00, R$ 320,00 e o campo de valor livre.
2. Confirme que o default é R$ 87,00 e que a escada veio de `GET /api/public/draw/contribution-options`.
3. Digite R$ 150,00 e confirme que o Checkout cobra R$ 150,00; teste R$ 0,99 e R$ 1.000,01 e confirme a recusa.
4. Confirme que não há página separada de planos; a oferta pública é o gate.

## Fluxo gratuito

1. Abra o Blender e carregue o addon.
2. Confirme que a tela inicial mostra **Relatar bug**, **Contribuir** e **Continuar**.
3. Abra a contribuição e escolha R$ 0,00.
4. Confirme o nome **Gratuito**, a mensagem de presente e o convite para ajudar futuramente.
5. No MOBI, confirme que o arraste é liberado sem criar pagamento.

## Fluxo pago

1. Escolha R$ 87,00 ou digite R$ 150,00 e escolha Pix no MOBI.
2. Confirme que o MOBI chama o endpoint público do `caff-business-api` e recebe a URL do Checkout hospedado; o MOBI não deve ter SDK nem chave do Stripe.
3. Confirme que o checkout mostra o valor e o método corretos.
4. Entregue o evento assinado de pagamento aprovado ao webhook de teste do núcleo.
5. Reenvie o mesmo evento e confirme que não há segunda chave.
6. Confirme que a chave aparece uma vez no MOBI, chega ao e-mail e pode ser recuperada pelo mesmo e-mail.
7. Ative a chave no addon e confirme emblema premium, ausência do aviso explícito e botão de contribuição mantido.

## Relato de bug

1. Na tela inicial, abra o formulário.
2. Envie título, descrição, passos, versão e sistema operacional sem autenticação.
3. Confirme o protocolo e a mensagem de sucesso.
4. Repita com campo obrigatório ausente e confirme erro acionável.

## Atualização

1. Publique no índice falso uma versão maior compatível.
2. Abra o Blender e confirme o alerta da nova versão.
3. Recuse e confirme que a versão não é baixada novamente na mesma sessão.
4. Abra nova sessão, aceite a atualização e observe o gráfico em slide.
5. Confirme a linha/barra creme avançando de 0% a 100% e o percentual legível.
6. Teste cancelamento, timeout, hash divergente e tamanho divergente; a versão atual deve permanecer intacta.
7. Com pacote válido, confirme a oferta de reinício agora/depois.
