# Perfil de cobranca

**Gerado em:** 2026-12-02T01:24:42Z
**Versao do schema:** 1.2

| Campo | Valor | Origem |
|---|---|---|
| Modo | pesquisar (`leigo`) | digitado |
| Pais | BR | digitado |
| Moeda | BRL | digitado |
| Regiao | Brasilia, DF | digitado |
| Senioridade | junior (ate 2 anos de experiencia) | digitado |
| Taxa hora | 37,50 BRL, modo `derivado` (9000 / 240) | digitado |
| Markup de projeto | 35% | padrao |
| Regime tributario | MEI, reserva aproximada 6%, tipo `effective_reserve_estimate`, fonte: Portal do Empreendedor e regras publicas do DAS-MEI | digitado |
| Aviso de imposto destacado | `includes_vat = true`; parte pode ser repassada ao cliente (`vat_pass_through_warning = true`) | padrao do catalogo |
| Modelos de cobranca | `escopo_fechado` | padrao (advisor sem trilha de servico) |
| Perfil de cliente | nao informado (`[]`) | padrao |
| Cobranca estrangeira | nao (`billing_currency = null`, `exchange_rate_to_local = null`) | digitado |
| Pesquisa de taxa hora | indisponivel (`busca_falhou`, HTTP 402 nas 3 consultas); taxa calculada por renda e horas, `research_ref = null` | digitado |

Disclaimer: o fator de imposto registrado e uma reserva aproximada para orcamento, nao uma aliquota legal exata. Validacao tributaria real e responsabilidade do contador do usuario. Valores pesquisados ou padrao sao referencias, nao recomendacoes: revise antes de usar em proposta. Este arquivo contem dados financeiros sensiveis. Recomenda-se adicionar `_reversa_sdd/_pricing/profile.json` e `_reversa_sdd/_pricing/profile.md` ao `.gitignore` antes de commitar.
