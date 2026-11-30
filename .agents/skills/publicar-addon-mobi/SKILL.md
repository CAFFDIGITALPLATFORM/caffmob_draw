---
name: publicar-addon-mobi
description: Publica uma versão nova do CAFFMob Draw no repositório de extensões do MOBI (https://mobi.caff.digital/blender/extensoes/), do versionamento ao pacote verificado no ar. Use SEMPRE que o usuário pedir para publicar/subir/distribuir o addon ou o .zip no MOBI, em mobi.caff.digital, "publicar no site", "subir a versão", "atualizar a extensão no Blender", "gerar os pacotes das plataformas" ou "rodar o publicar-addon" — mesmo sem citar esta skill. Também use para diagnosticar índice desatualizado, EACCES no publicar-addon, sha256/tamanho divergente ou "Sem lote novo". Cobre o repositório certo (caffmob_draw, não a cópia espelhada da raiz), o build com o Blender, o rsync para a VPS e o docker compose do caff-mobi.
---

# Publicar o CAFFMob Draw no MOBI

Publica em `https://mobi.caff.digital/blender/extensoes/` o que está no `master` de
`/home/dev/workspace/caffmob_draw`. O caminho já foi medido de ponta a ponta (1.38.0, 2026-11-29): build local,
upload para a VPS, `publicar-addon.ts` no contêiner e conferência do pacote pelo ar.

## Antes de começar

1. **Local certo:** o pacote é `caffmob_draw/` dentro do repositório `caffmob_draw`. Os `*.py` soltos na raiz são uma
   cópia antiga e não empacotam. Não publique a partir de worktree de feature nem de `caff_systems`: lá só existe o
   script de publicação, não o addon.
2. **Versão coerente:** `caffmob_draw/blender_manifest.toml` e o topo de `CHANGELOG.md` com a versão nova, maior que
   a publicada, testes verdes, PR mesclado no `master` e tag criada. O MOBI recusa versão igual ou menor por
   plataforma — não tente "republicar" a mesma versão com outro conteúdo.
3. **Acesso:** alias SSH `caffsystems` funcional (`ssh -o BatchMode=yes caffsystems hostname`). Publicação em
   produção só a pedido do usuário; avise antes de rodar o passo que escreve no servidor.

## Caminho curto (script)

```bash
bash .agents/skills/publicar-addon-mobi/scripts/publicar_mobi.sh
```

O script faz build → upload → permissão → publicação → verificação. Variáveis úteis: `ADDON_DIR`, `PACOTES_DIR`,
`BLENDER_BIN`, `SSH_HOST`. Use `--skip-build` para reaproveitar pacotes já gerados e `--apenas-verificar` para só
conferir o que está no ar. O script é uma conveniência: os comandos abaixo são a fonte da verdade e bastam para
executar à mão ou diagnosticar uma falha.

## Passo a passo (o que o script faz)

Detalhes, formatos do `index.json` e erros conhecidos: `references/runbook-mobi.md`.

1. **Gerar os pacotes e o índice do lote** (pasta de saída vazia, perfil do Blender isolado):

   ```bash
   export BLENDER_USER_RESOURCES=/tmp/opencode/reversa-audit-080-blender
   blender --background --factory-startup --command extension build --split-platforms \
     --source-dir "$ADDON_DIR/caffmob_draw" --output-dir "$PACOTES_DIR"
   blender --background --factory-startup --command extension server-generate --repo-dir "$PACOTES_DIR"
   ```

   Resultado: cinco `.zip` (`linux-x64`, `linux-arm64`, `macos-x64`, `macos-arm64`, `windows-x64`) mais `index.json`.
   `python3 build.py` gera outro artefato (`caffmob_draw.zip`, para Install from Disk) e **não** serve para o MOBI.

2. **Enviar o lote para a entrada da VPS** (nada de `rsync --delete`; o histórico publicado é imutável):

   ```bash
   rsync -az /caminho/do/lote/ \
     caffsystems:/var/lib/docker/volumes/theleoinfo_caff_files/_data/mobi-media/caff-mobi/blender/entrada/
   ```

3. **Acertar o dono antes de publicar.** O upload entra como `root` e o contêiner roda como `contato` (uid/gid
   1001); sem este passo o `publicar-addon` falha em `EACCES: permission denied, unlink` **depois** de já ter
   escrito o índice novo.

   ```bash
   ssh caffsystems 'chown -R contato:contato \
     /var/lib/docker/volumes/theleoinfo_caff_files/_data/mobi-media/caff-mobi/blender/entrada'
   ```

4. **Publicar:**

   ```bash
   ssh caffsystems 'cd /var/www/theleo.info && \
     docker compose run --rm --no-deps caff-mobi npx tsx scripts/publicar-addon.ts'
   ```

   Saída esperada: `Aceitos: caffmob_draw-<versão>-<plataforma>.zip, ...`. O script confere o lote inteiro antes de
   escrever, guarda o índice anterior como `index.<versão anterior>.json`, publica atomicamente e consome a entrada.

5. **Verificar pelo ar** (o User-Agent do Blender é necessário; o do Python leva 403 na borda):

   ```bash
   curl -A "Blender/5.2.2 (Linux x86_64; cycle=release)" \
     https://mobi.caff.digital/blender/extensoes/index.json
   python3 .agents/skills/publicar-addon-mobi/scripts/conferir_pacote.py --versao <X.Y.Z>
   ```

   Confira as cinco plataformas na versão nova, baixe um pacote e compare `archive_size`, `archive_hash` e o
   `blender_manifest.toml` interno. Rode o passo 4 de novo: deve responder `Sem lote novo; nada mudou.`

## Se algo falhar

- **`Lote recusado: EACCES ... unlink .../entrada/*.zip`**: o índice já foi atualizado. Não reexecute às cegas: a
  recusa viria primeiro como **"Versão igual ou menor que a publicada"** (a checagem de versão vem antes da colisão
  de nome em `publicacaoDoAddon.ts`; se a versão fosse maior, seria "Nome de pacote já publicado"). Faça o `chown`
  do passo 3, apague os `.zip` e o `index.json` **da entrada**, confira o índice publicado e rode o passo 4 só para
  confirmar `Sem lote novo`.
- **`Versão igual ou menor que a publicada`**: suba a versão no manifesto e no changelog, refaça o build. Pacote
  publicado é imutável; rollback é publicar uma versão **maior** com o código antigo.
- **`Sha256/Tamanho diferente`**: o zip mudou depois do `server-generate`. Refaça build + server-generate na mesma
  pasta e reenvie o lote inteiro.
- **Índice antigo no `curl`**: confirme que o passo 4 terminou antes de testar (a borda guarda erro em cache) e que
  você está lendo `extensoes/index.json`, não um `index.<versão>.json` histórico.

Não edite `server/draw/publicacaoDoAddon.ts` nem as rotas do MOBI para "fazer passar": elas já existem e estão
corretas. Nenhuma mudança de código em `caff_systems` é necessária para publicar uma versão do addon.

## E o botão "Arrastar para o Blender"?

Não é um passo extra. A página pública do CAFF MOB DRAW (`/draw` e `/draw/documentacao#arrastar`,
`client/src/pages/draw/publico/ArrastarParaOBlender.tsx` + `instalacao.ts`) lê o mesmo `index.json` no navegador e
monta o link de arraste em runtime. Publicado o índice, o botão já aponta para a versão nova — não há versão fixa no
código nem arquivo estático para trocar. Para provar, monte o link como `linkParaArrastar` faz e dê HEAD nele:

```
https://mobi.caff.digital/blender/extensoes/caffmob_draw-<versão>-<plataforma>.zip?repository=<url do index.json>&blender_version_min=5.2.0&platforms=<plataforma>
```
