# Runbook — repositório de extensões do MOBI

Base pública: `https://mobi.caff.digital/blender/extensoes/` (`index.json` e um `.zip` por plataforma).
Medido em 2026-11-29 com a 1.38.0: cinco pacotes aceitos, índice anterior preservado, hash conferido pelo ar.

## 1. Mapa dos lugares (não confundir)

| Papel | Caminho |
|---|---|
| Repositório do addon (onde se edita e versiona) | `/home/dev/workspace/caffmob_draw` |
| Pacote que o build recebe | `/home/dev/workspace/caffmob_draw/caffmob_draw` |
| Versão | `caffmob_draw/blender_manifest.toml` + topo de `CHANGELOG.md` |
| Zip local (Install from Disk; **não** vai para o MOBI) | `python3 build.py` → `caffmob_draw.zip` |
| Repositório do MOBI (script e rotas; sem mudança por release) | `caff_systems/apps/caff-mobi` |
| VPS | alias SSH `caffsystems` (host `vmi3352280`) |
| Compose no servidor | `/var/www/theleo.info` |
| Volume no host | `/var/lib/docker/volumes/theleoinfo_caff_files/_data/mobi-media` |
| Mesma raiz dentro do contêiner | `MOBI_MEDIA_ROOT=/var/lib/caff/files/mobi-media` |
| Lote de entrada | `<raiz>/caff-mobi/blender/entrada/` |
| Publicado | `<raiz>/caff-mobi/blender/extensoes/` |
| Publicação | `docker compose run --rm --no-deps caff-mobi npx tsx scripts/publicar-addon.ts` |
| Implementação | `apps/caff-mobi/scripts/publicar-addon.ts` → `server/draw/publicacaoDoAddon.ts` |

No servidor, a pasta `blender/` fica em `mobi-media/caff-mobi/blender/`. Em 2026-11-29 ela **não** existia em
`/var/lib/caff/files/...` no host: o caminho do host é o do volume Docker acima.

## 2. Release no repositório do addon (antes do build)

1. Testes verdes (`tools/portao.sh`, ou as suítes tocadas + `python3 docs/rag/tools/check_api.py` +
   `python3 -m unittest test_i18n_coverage` em `tests/`). Falhas pré-existentes conhecidas devem ser citadas, não
   escondidas.
2. Versão nova no `blender_manifest.toml` e seção nova no `CHANGELOG.md` (regra do projeto: patch = correção;
   minor = mudança de comportamento; major = quebra de formato).
3. Branch de trabalho, commit, `git push`, `gh pr create`, `gh pr merge --merge`, `git checkout master && git pull`.
4. `git tag -a <versão> -m "..." && git push origin <versão>`.

## 3. Lote gerado pelo Blender

```bash
export BLENDER_USER_RESOURCES=/tmp/opencode/reversa-audit-080-blender
blender --background --factory-startup --command extension build --split-platforms \
  --source-dir "$ADDON_DIR/caffmob_draw" --output-dir "$PACOTES_DIR"
blender --background --factory-startup --command extension server-generate --repo-dir "$PACOTES_DIR"
```

- Saída: `caffmob_draw-<versão>-<plataforma>.zip` × 5 + `index.json`. Plataformas aceitas pelo publicador:
  `linux-x64`, `linux-arm64`, `windows-x64`, `windows-arm64`, `macos-x64`, `macos-arm64`.
- O `server-generate` lê o manifesto **de dentro** de cada zip e calcula `archive_size` e `archive_hash`
  (`sha256:<64 hex>`). Qualquer alteração posterior no zip exige refazer os dois comandos.
- `BLENDER_USER_RESOURCES` isolado evita que as preferências/extensões do usuário contaminem o pacote.

## 4. O que o `publicar-addon` valida e faz

Recusa o lote inteiro se: `id` diferente de `caffmob_draw`; versão ausente/inválida ou **igual/menor** que a
publicada na mesma plataforma; `blender_version_min` ausente; plataforma repetida ou fora da lista; `archive_url`
que não seja `./<nome>.zip`; pacote citado e ausente; tamanho ou sha256 divergentes; nome de pacote já publicado.

Quando aceita: copia os pacotes para `extensoes/`, grava `index.<maior versão do índice anterior>.json`, escreve o
índice novo em arquivo temporário + `rename`, e só então apaga os arquivos da `entrada/`. O índice final traz um item
por plataforma, mesclando plataformas que não vieram no lote. Sem lote em `entrada/`, responde `Sem lote novo` e não
muda nada — é a checagem de idempotência.

**Permissão:** o contêiner roda como `contato` (uid/gid 1001). Arquivos enviados por `rsync` como `root` precisam de
`chown -R contato:contato .../entrada` antes da publicação; senão a escrita acontece e a limpeza da entrada falha
com `EACCES ... unlink`.

## 5. Verificação pelo ar

```bash
curl -A "Blender/5.2.2 (Linux x86_64; cycle=release)" \
  https://mobi.caff.digital/blender/extensoes/index.json
python3 .agents/skills/publicar-addon-mobi/scripts/conferir_pacote.py --versao X.Y.Z --plataforma linux_x64
```

`conferir_pacote.py` baixa o índice e o pacote da plataforma pedida e confere versão, `archive_size`,
`archive_hash`, o `version` do `blender_manifest.toml` interno e a presença dos arquivos do pacote
(`blender_manifest.toml` na raiz do zip). O `curl` precisa do User-Agent do Blender: o da Python requests/curl
padrão recebe 403 na borda. Não peça o pacote antes da publicação — a borda cacheia o erro.

## 6. "Arrastar para o Blender" (página pública)

O botão de arraste em `https://mobi.caff.digital/draw` e em `/draw/documentacao#arrastar` **não tem versão fixa**:
`client/src/pages/draw/publico/ArrastarParaOBlender.tsx` usa `useIndiceDoAddon()` para ler
`/blender/extensoes/index.json` no navegador e `linkParaArrastar()` (`instalacao.ts`) resolve o `archive_url` do
pacote da plataforma escolhida, acrescentando `repository`, `blender_version_min` e `platforms` na query (é o que o
`bl_pkg` lê no arraste). Publicar o índice já atualiza o botão e o texto "CAFF MOB DRAW &lt;versão&gt; · plataforma
· tamanho" — não há arquivo estático nem constante de versão para editar em `caff_systems`.

Verificação feita na 1.38.0: o link montado para linux-x64 respondeu HTTP 200, `application/zip`, com o mesmo
`Content-Length` do `archive_size`.

## 7. Recuperação de incidentes já observados

- **EACCES no `unlink` da entrada** (1.38.0): o índice já estava na versão nova. Correção aplicada: `chown` dos
  pacotes novos em `extensoes/` e da `entrada/`, remoção manual dos `.zip` + `index.json` da entrada, conferência do
  índice e nova execução do publicador para confirmar `Sem lote novo`. Se alguém reexecutar o publicador **antes**
  dessa limpeza, a recusa aparece como `Versão igual ou menor que a publicada` — a checagem de versão
  (`publicacaoDoAddon.ts`, comparação com o índice anterior) vem antes da colisão de nome de pacote, que só seria
  atingida com uma versão maior.
- **Rollback**: não existe reescrita de pacote. Publica-se uma versão numericamente maior com o código anterior; o
  índice histórico (`index.<versão>.json`) continua no disco.
- **Versão errada publicada**: não apague nem edite o zip no servidor sem alinhar com o titular — o Blender confere
  hash e o histórico é a trilha de auditoria.
