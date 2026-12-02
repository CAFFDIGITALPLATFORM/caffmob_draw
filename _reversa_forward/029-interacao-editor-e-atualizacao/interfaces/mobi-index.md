# Interface — índice de extensões do MOBI

> Data: `2026-12-02`
> Consumidor: `caffmob_draw/updater/` (novo, onda 2)
> Produtor: publicador do MOBI (`caff_systems`, `scripts/publicar-addon.ts` → `server/draw/publicacaoDoAddon.ts`)
> Fonte de verdade do formato: `.agents/skills/publicar-addon-mobi/references/runbook-mobi.md#3` e `#4`; conferência
> ao vivo em `#5`
> Confidência: 🟡 (o formato abaixo vem do runbook do projeto; a **forma exata** do JSON publicado deve ser confirmada
> com o `curl` de §5 antes de codificar)

## 1. Endpoint

```
GET https://mobi.caff.digital/blender/extensoes/index.json
```

- Somente HTTPS. Não há endpoint alternativo nem autenticação.
- O mesmo diretório serve os pacotes: `https://mobi.caff.digital/blender/extensoes/<nome>.zip`.

## 2. Cabeçalhos obrigatórios

| Cabeçalho | Valor | Por quê |
|---|---|---|
| `User-Agent` | `Blender/<versão> (<OS> <arch>; cycle=release)` — ex.: `Blender/5.2.2 (Windows AMD64; cycle=release)` | 🟢 A borda do MOBI responde **403** para User-Agent de `curl`/`requests` padrão. Sem este cabeçalho o updater nunca funciona em produção |
| `Accept` | `application/json` | explícito; a borda serve o índice como JSON |
| `If-None-Match` | opcional, `ETag` da resposta anterior | economiza banda numa verificação repetida |

O `User-Agent` é montado a partir de `bpy.app.version_string` e da plataforma local — nunca escrito à mão.

## 3. Resposta

`200 OK`, `Content-Type: application/json`, corpo com o índice do repositório de extensões gerado por
`blender --command extension server-generate`. O índice final tem **um item por plataforma**, e as plataformas que não
vieram no lote são mescladas (runbook §4).

Campos que o updater consome, por item:

| Campo | Tipo | Uso |
|---|---|---|
| `id` | string | tem de ser exatamente `caffmob_draw`; outro id é ignorado |
| `version` | string `X.Y.Z` | comparada com `blender_manifest.toml` local; só interessa **maior** |
| `blender_version_min` | string | se for maior que a versão do Blender em uso, o item é descartado com motivo |
| `platforms` | lista de string | precisa conter a plataforma local (`linux-x64`, `linux-arm64`, `windows-x64`, `windows-arm64`, `macos-x64`, `macos-arm64`) |
| `archive_url` | string relativa `./<nome>.zip` | resolvida contra a URL do índice, **nunca** concatenada à mão |
| `archive_size` | inteiro (bytes) | conferido depois do download; também alimenta a barra determinada |
| `archive_hash` | string `sha256:<64 hex>` | conferido depois do download; hash divergente aborta a instalação |

Campos presentes no índice e **ignorados** pelo updater: `tagline`, `name`, `maintainer`, `type`, `website`,
`permissions`, `blocklist`.

## 4. Erros e o que fazer

| Situação | Detecção | Comportamento |
|---|---|---|
| 403 da borda | HTTP 403 | Registra "verificação indisponível (403)" no console, **não** bloqueia o startup; revisar o `User-Agent` antes de qualquer outra hipótese |
| 404 / 5xx | código HTTP | idem; uma tentativa só por sessão |
| Timeout | 3 s de conexão e de leitura | aborta a verificação, registra e segue |
| Corpo não-JSON ou JSON inválido | `json.JSONDecodeError` | aborta com motivo; nunca instala |
| Nenhum item com `id == caffmob_draw` | filtro vazio | "add-on não está no índice"; nada a fazer |
| Nenhum item para a plataforma local | filtro por `platforms` vazio | informa a plataforma detectada; não instala |
| `version` igual ou menor | comparação semântica | não instala (regra do publicador: recusa versão igual/menor) |
| `blender_version_min` acima da atual | comparação | item descartado com motivo |
| `archive_size` divergente | `Content-Length` ≠ `archive_size` | aborta e apaga o arquivo parcial |
| `archive_hash` divergente | `sha256` ≠ `archive_hash` | aborta, apaga o parcial, **não** oferece reinício |
| Pacote sem `blender_manifest.toml` na raiz | leitura do zip | aborta; zip inválido |

## 5. Idempotência, repetição e cache

- O `GET` do índice é **read-only**: repetir não muda nada do lado do servidor.
- O download do zip é repetível; arquivo parcial é sempre descartado antes de nova tentativa.
- A borda **cacheia** o índice e o erro: pedir o pacote de uma versão ainda não publicada devolve o erro cacheado
  (runbook §5). O updater nunca pede pacote que o índice atual não cite.
- O publicador mantém snapshots imutáveis `index.<versao>.json` no diretório; o updater usa **somente**
  `index.json` e não tenta histórico.
- Não há rollback remoto: para voltar atrás, publica-se versão numericamente maior com o código anterior (runbook §7).
  O backup da instalação anterior, se houver, é **local** e é responsabilidade do updater (D-14).

## 6. Limites

| Limite | Valor | Origem |
|---|---|---|
| Timeout de conexão e leitura | 3 s | RNF da feature (não travar o startup) |
| Tentativas automáticas por sessão | 1 | RN-17 |
| Tamanho máximo aceito do índice | 1 MiB | defensivo; o índice real tem dezenas de KB |
| Tamanho máximo aceito do pacote | 64 MiB | defensivo; o ZIP das cinco plataformas fica bem abaixo |
| Verificação de atualização no startup | uma vez por sessão, após `load_post` | RN-17 |

## 7. Detecção da plataforma local

`sys.platform` + `platform.machine()` mapeados para o vocabulário do manifesto (`windows-x64`, `windows-arm64`,
`linux-x64`, `linux-arm64`, `macos-x64`, `macos-arm64`). O mapeamento fica em `updater/index.py` (puro, testável sem
`bpy`) e tem teste com as seis combinações.

⚠️ O utilitário do projeto `conferir_pacote.py --plataforma linux_x64` usa **underscore** na linha de comando; o
índice usa **hífen**. Não confundir: o valor comparado é o do índice.

## 8. Exemplo de verificação manual (antes de codificar)

```bash
curl -s -A "Blender/5.2.2 (Linux x86_64; cycle=release)" \
  https://mobi.caff.digital/blender/extensoes/index.json | head -c 2000
python3 .agents/skills/publicar-addon-mobi/scripts/conferir_pacote.py --versao <atual> --plataforma linux_x64
```

O primeiro comando mostra a forma real do JSON (campo a campo) e confirma o `User-Agent`; o segundo confere o pacote
publicado com versão, tamanho e hash — é o mesmo contrato que o updater implementa.
