# Ponto de Equilíbrio do Produto

**Gerado em:** 2026-12-02T10:30:56Z
**Versão da fórmula:** 1.0
**Moeda:** BRL

**Pré-requisitos consumidos:**
- Advisor: `_reversa_sdd/_pricing/advisor.json` (modelo escolhido: `licenca_perpetua`)
- Profile: `_reversa_sdd/_pricing/profile.json` (reserva de imposto de 6%, regime `MEI`)
- Research: `_reversa_sdd/_pricing/research/comparables.json` foi consultado, mas não foi usado para montar a escada porque não apresentou preços públicos compatíveis em BRL para licença perpétua. A escada abaixo foi digitada pelo usuário.

## Entradas

| Item | Valor |
|---|---:|
| Custo mensal para manter rodando | R$ 550,00 |
| Renda mensal desejada | R$ 9.000,00 |
| Investimento a recuperar | R$ 0,00 |
| Horizonte de recuperação | 12 meses |
| Reserva de imposto do profile | 6% |
| Custo mensal total | R$ 550,00 |
| Custo no horizonte | R$ 6.600,00 |
| Escada de preços por licença | R$ 47,00, R$ 87,00, R$ 320,00 (digitado) |

A fórmula da licença perpétua é: líquido por licença = preço × (1 - reserva de imposto). Para cobrir o custo no horizonte, a calculadora divide R$ 6.600,00 pelo líquido e arredonda para cima. Para atingir a meta, soma R$ 108.000,00 de renda desejada no horizonte, chegando a R$ 114.600,00, e também arredonda para cima.

## Modelo: Licença perpétua

**Canal:** direto
**Cobrança:** venda única
**Escada usada:** por licença
**Comissão:** não se aplica no canal direto

| Preço | Líquido por licença | Licenças para cobrir custo (12 meses) | Licenças para a meta | Licenças por mês |
|---:|---:|---:|---:|---:|
| R$ 47,00 | R$ 44,18 | 150 | 2.594 | 217 |
| R$ 87,00 | R$ 81,78 | 81 | 1.402 | 117 |
| R$ 320,00 | R$ 300,80 | 22 | 381 | 32 |

**Leitura:** A R$ 87,00 por licença você precisa de 81 licenças em 12 meses para cobrir o custo e 1402 (117 por mês) para a meta.

## Cenário de contribuição opcional antes do arraste

O valor `R$ 0,00` pode ser aceito como contribuição, mas não entra como licença pagante efetiva na conta: depois da reserva de 6%, o líquido continua `R$ 0,00`. Portanto, o ponto de equilíbrio depende da quantidade de pessoas que escolher valores positivos.

| Contribuição | Líquido após reserva de 6% | Para cobrir R$ 6.600 no horizonte | Para atingir R$ 114.600 no horizonte |
|---:|---:|---:|---:|
| R$ 0,00 | R$ 0,00 | impossível somente com esse valor | impossível somente com esse valor |
| R$ 47,00 | R$ 44,18 | 150 | 2.594 |
| R$ 87,00 | R$ 81,78 | 81 | 1.402 |
| R$ 320,00 | R$ 300,80 | 22 | 381 |

Se uma fração `p` dos usuários pagar e os demais pagarem R$ 0, a quantidade total de usuários necessários, em uma aproximação de conversão fixa, é a quantidade de pagantes da tabela dividida por `p`, arredondada para cima. Por exemplo, com 10% de conversão no valor de R$ 87,00, seriam necessários pelo menos 810 usuários para cobrir o custo do horizonte e 14.020 para atingir a meta. Isso é uma transformação matemática da conversão informada, não uma previsão de mercado.

## Resumo

| Modelo | Menor exigência (preço mais alto) | Maior exigência (preço mais baixo) |
|---|---|---|
| Licença perpétua | a R$ 320,00: 22 para o custo, 381 para a meta | a R$ 47,00: 150 para o custo, 2.594 para a meta |

## Como escolher

Escolha o ponto da escada que você acredita conseguir vender; a tabela diz o que cada ponto exige. Nenhum preço desta lista é recomendação: a calculadora não sabe quantos clientes existem para o produto. A opção de contribuição livre amplia o alcance, mas exige que os pagamentos positivos sustentem os usuários que pagarem R$ 0,00.

## Limites

Esta calculadora não modela churn, conversão, taxa de pagamento do gateway, descontos, trial, imposto específico de produto nem câmbio. O investimento a recuperar é diluído em parcelas iguais ao longo do horizonte, sem juros.

## Disclaimer

Esta calculadora mostra o que cada preço exige, não quantos clientes você vai conseguir. Não modela churn, conversão nem taxas de pagamento. A reserva de imposto vem do profile e pode não ser o regime certo para venda de produto; valide com o contador. Comissões de loja mudam; confira a página oficial. Recomenda-se adicionar `_reversa_sdd/_pricing/product/` ao `.gitignore`.
