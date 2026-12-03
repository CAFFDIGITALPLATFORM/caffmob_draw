# Interface — Índice, gate e arraste do MOBI

> Consumidor: página pública do MOBI e `caffmob_draw/updater/`
> Fonte: `.agents/skills/publicar-addon-mobi/references/runbook-mobi.md#6-Arrastar para o Blender`

## Índice existente

`GET https://mobi.caff.digital/blender/extensoes/index.json`

O updater deve manter `User-Agent` compatível com Blender, aceitar JSON, escolher `id=caffmob_draw`, versão maior, plataforma compatível, `archive_url`, `archive_size` e `archive_hash`. Timeout de conexão/leitura: 3 s. Uma tentativa por sessão.

## Gate de arraste

1. A página apresenta contribuição, valor e opção R$ 0,00.
2. R$ 0,00 cria estado gratuito e libera o link já resolvido por `linkParaArrastar()`.
3. Valor positivo inicia o fluxo Stripe e mantém o arraste bloqueado até evento confirmado.
4. Após confirmação idempotente, o gate libera o mesmo pacote resolvido pelo índice, sem URL fixa.

## Erros

| Erro | Resposta |
|---|---|
| Índice indisponível | Não bloquear o uso gratuito; informar indisponibilidade do pagamento/updater. |
| Pacote sem plataforma | Não liberar atualização; informar plataforma. |
| Hash/tamanho divergente | Remover parcial, não instalar e preservar versão atual. |
| Pagamento pendente/recusado | Não liberar benefício pago; permitir retomar. |
