# Modelo de Venda

**Gerado em:** 2026-12-01T22:42:06Z
**Versao do schema:** 1.0
**Regras:** `sale-models.md` v1.0
**Artefato JSON:** `_reversa_sdd/_pricing/advisor.json`

## Suas respostas

| Pergunta | Resposta |
|---|---|
| Tipo de software | App desktop (`app_desktop`) |
| Origem | Para vender a muitos (`muitos`) |
| Quem paga | Os dois (`ambos`) |
| Quem hospeda | O cliente instala na maquina ou servidor dele (`cliente_instala`) |
| Custo mensal para manter rodando | 200 |
| Preferencia de renda | Pagamento unico (`unico`) |

## Modelos de venda avaliados

| # | Modelo | Viavel | Pontos | Por que | Riscos |
|---|---|---|---|---|---|
| 1 | Publicar em loja (Google Play, App Store, Microsoft Store, Steam), venda unica ou assinatura dentro da loja, com comissao (`loja_de_apps`) | Sim | 4 | apps mobile e desktop sao distribuidos por lojas; pessoas fisicas compram em loja; feito para muitos, e a loja alcanca muitos | a loja cobra comissao sobre cada venda; ver tabela em store-commissions.md; A loja pode rejeitar ou remover o app por regra propria, e a revisao atrasa lancamentos.; O preco fica exposto e comparado com concorrentes na mesma vitrine. |
| 2 | Vender a licenca uma vez, o cliente instala e usa para sempre (`licenca_perpetua`) | Sim | 3 | o cliente instala e usa por conta propria; voce aceita pagamento unico | venda unica nao cobre custo mensal continuo; Depois da venda, cada atualizacao e suporte sao custo seu sem receita nova.; Copia e uso alem do combinado sao dificeis de controlar quando o cliente instala. |
| 3 | Licenca por periodo (mensal ou anual), o cliente instala e renova (`aluguel`) | Sim | 3 | o cliente instala, entao a licenca pode ter prazo e renovacao; ha custo mensal, e a renovacao ajuda a cobrir | O cliente pode nao renovar, e a receita cai sem aviso.; Voce precisa de um jeito de bloquear o uso quando a licenca vence, e isso exige trabalho tecnico.; Dar suporte a varias versoes instaladas em maquinas diferentes custa tempo. |
| 4 | Cobrar pelo trabalho de construir ou evoluir para um cliente (`servico_sob_medida`) | Sim | 1 | empresas costumam contratar desenvolvimento e evolucao | A renda para quando o projeto acaba: voce precisa de novos clientes o tempo todo.; Mudanca de escopo sem aditivo vira trabalho de graca.; Depender de um cliente grande deixa voce vulneravel se ele for embora. |
| 5 | Acesso continuo ao software que voce hospeda, cobranca mensal ou anual (`assinatura`) | Sim | 1 | ha custo mensal, e a cobranca recorrente cobre esse custo | Servidor, APIs e suporte sao conta sua todo mes, mesmo com poucos assinantes.; Cancelamentos corroem a receita: e preciso repor clientes sempre.; Qualquer queda do servico vira reclamacao imediata de todos os assinantes. |

## Modelos escolhidos

- `licenca_perpetua`: Vender a licenca uma vez, o cliente instala e usa para sempre

Trilhas: servico = false, produto = true

Preco sugerido informado na entrevista: R$ 87,00, com possibilidade de o usuario pagar outro valor (inclusive zero) antes de arrastar o pacote para o Blender. O calculo fica para o product.

## Proximo passo

Rode `/reversa-pricing-profile` para registrar como voce cobra.

## Disclaimer

Este e um guia de opcoes, nao consultoria comercial. A viabilidade e calculada por regras simples sobre as suas respostas. Percentuais de comissao de loja vem de `store-commissions.md` e mudam com o tempo; confira a pagina oficial antes de decidir. Recomenda-se adicionar `_reversa_sdd/_pricing/advisor.json` e `_reversa_sdd/_pricing/advisor.md` ao `.gitignore` antes de commitar.
