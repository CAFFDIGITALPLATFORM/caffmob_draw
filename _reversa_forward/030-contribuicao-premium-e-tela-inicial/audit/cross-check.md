# Cross-check — Páginas públicas do MOBI x pricing da feature 030

> Identificador da feature: `030-contribuicao-premium-e-tela-inicial`
> Data: `2026-12-03` · revisão pós-deploy
> Documentos analisados:
> - [`requirements.md`](../requirements.md)
> - [`roadmap.md`](../roadmap.md)
> - [`actions.md`](../actions.md)
> - `_reversa_sdd/_pricing/advisor.json`
> - `_reversa_sdd/_pricing/product/product.json`
> - `origin/master` de `caff_systems` (`b91c8c42`)
> - `https://mobi.caff.digital/draw` e `https://mobi.caff.digital/` (produção)

## Resumo

| Métrica | Valor |
|---------|-------|
| Total de findings | 3 |
| CRITICAL | 0 |
| HIGH | 0 |
| MEDIUM | 2 |
| LOW | 1 |

**Veredito:** Aprovado com ressalvas. O gate está publicado e os valores do pricing estão na página. Restam o valor livre de RN-04 e a decisão sobre uma página de ofertas/planos.

## O que está publicado

O deploy de 2026-12-03 confirmou `caff-business-api` e `caff-mobi` no commit `b91c8c42`. As URLs públicas agora mostram:

- `/draw`: bloco **Contribua com o CAFFMob Draw**, com **Gratuito — R$ 0,00**, **R$ 47,00**, **R$ 87,00** e **R$ 320,00**; o botão de arraste só aparece depois de escolher Gratuito/continuar ou confirmar o pagamento.
- `/`: o mesmo gate dentro da seção do addon.
- O link de arraste publicado aponta para o pacote `1.40.0`.

## Findings

| ID | Severidade | Eixo | Descrição | Onde está |
|----|------------|------|-----------|-----------|
| A001 | MEDIUM | Cobertura / Requisito | O gate só oferece 47/87/320 e Gratuito; não permite o valor livre previsto em RN-04 | `ContribuicaoGate.tsx` (`VALORES = [47, 87, 320]`) x `requirements.md` RN-04 |
| A002 | MEDIUM | Consistência / Oferta | Não existe página pública de ofertas/planos; os valores aparecem apenas no gate e são chamados de “contribuição”, não de “licença perpétua” | `InicialPublica.tsx`, `ApresentacaoDraw.tsx`, `conteudo.ts`; `product.json` |
| A003 | LOW | Consistência / Manutenção | Os valores e o default estão duplicados no código, sem leitura do artefato de pricing | `ContribuicaoGate.tsx` x `_pricing/product/product.json` |

## A001 — Falta o valor livre de RN-04

O `requirements.md` RN-04 pede R$ 87,00 como referência, 47/87/320, R$ 0,00 e **outro valor aceito pelo produto**. O componente atual tem apenas os três botões e o gratuito. O `product.json` também só definiu a escada 47/87/320, então o código está alinhado ao pricing, mas incompleto em relação ao requisito.

**Direção:** decidir se o valor livre continua no escopo. Se sim, adicionar campo validado (mínimo/máximo) e teste de contrato; se não, atualizar o requisito e o pricing para declarar a oferta fechada.

## A002 — Não há página de ofertas/planos

As páginas públicas apresentam o produto e o addon, mas não uma seção/tabela de planos. O único lugar com valores é o gate antes do arraste. O pricing escolheu `licenca_perpetua`, enquanto a interface chama os valores de “contribuição” e concede “chave premium”.

**Direção:** decidir se “ofertas e preços” significa (a) a escada dentro do gate, (b) uma seção pública de planos, ou (c) uma página dedicada. Hoje só (a) existe.

## A003 — Valores duplicados

`product.json` contém 47/87/320; `ContribuicaoGate.tsx` repete `[47, 87, 320]` e `87` como default. Hoje os números conferem, mas uma alteração de pricing exige editar o componente e o backend.

**Direção:** expor a escada em um contrato/configuração do núcleo ou adicionar um teste que compare o componente com o `product.json`.

## Respostas diretas

1. **As páginas públicas estão atualizadas?** Sim. `/draw` e `/` já mostram o gate após o deploy `b91c8c42`.
2. **Possuem capacidade das ofertas e preços do pricing?** Parcialmente. Os valores 47/87/320, o default 87 e o Gratuito batem com `product.json`; falta o valor livre de RN-04.
3. **Existe página de ofertas/planos?** Não. Os valores estão no gate de contribuição, não em uma tabela pública de planos.
4. **O pricing foi aplicado?** Os três valores e o default estão na UI. O modelo `licenca_perpetua` não aparece como oferta pública; a UI usa “contribuição/premium”.

## Itens verificados que passaram

- Deploy confirmado no artefato: `caff-business-api` e `caff-mobi` em `b91c8c42`.
- Gate visível em `/draw` e `/`.
- Gratuito mostra a descrição de presente e libera o arraste após “Continuar gratuitamente”.
- Arraste publicado aponta para `1.40.0` e preserva a resolução por plataforma/índice.
- Valores da UI conferem com a escada do `product.json`.
- Checkout sandbox: cartão e Pix `succeeded/paid/captured` em R$ 87,00.
- Nenhum artefato de requisitos, roadmap ou ações foi alterado por esta auditoria.

## Próximo passo

1. Decidir o escopo do valor livre (RN-04).
2. Decidir se haverá página de ofertas/planos ou se o gate é a única superfície.
3. Se o pricing continuar sendo a fonte única, criar um contrato que leve 47/87/320 para a UI sem duplicação.

Nenhum dos três artefatos da feature foi alterado; apenas este relatório foi reescrito.
