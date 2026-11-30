#!/usr/bin/env bash
# Publica o CAFFMob Draw no MOBI (mobi.caff.digital/blender/extensoes).
# Uso: bash publicar_mobi.sh [--skip-build] [--skip-upload] [--apenas-verificar]
# Variáveis: ADDON_DIR, PACOTES_DIR, BLENDER_BIN, SSH_HOST, BLENDER_USER_RESOURCES, PLATAFORMA.
set -Eeuo pipefail

SCRIPT_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
ADDON_DIR=${ADDON_DIR:-$(cd -- "$SCRIPT_DIR/../../../.." && pwd)}
PACOTES_DIR=${PACOTES_DIR:-/tmp/opencode/addon-dist}
BLENDER_BIN=${BLENDER_BIN:-blender}
SSH_HOST=${SSH_HOST:-caffsystems}
PLATAFORMA=${PLATAFORMA:-linux_x64}
export BLENDER_USER_RESOURCES=${BLENDER_USER_RESOURCES:-/tmp/opencode/reversa-audit-080-blender}
REMOTE_BASE=/var/lib/docker/volumes/theleoinfo_caff_files/_data/mobi-media/caff-mobi/blender

SKIP_BUILD=0
SKIP_UPLOAD=0
APENAS_VERIFICAR=0
for arg in "$@"; do
    case "$arg" in
        --skip-build) SKIP_BUILD=1 ;;
        --skip-upload) SKIP_UPLOAD=1 ;;
        --apenas-verificar) APENAS_VERIFICAR=1 ;;
        *) echo "Argumento desconhecido: $arg" >&2; exit 2 ;;
    esac
done

VERSAO=$(grep -E '^version = "' "$ADDON_DIR/caffmob_draw/blender_manifest.toml" | head -1 | cut -d'"' -f2)
[[ -n "$VERSAO" ]] || { echo "Não li a versão do blender_manifest.toml" >&2; exit 1; }
echo "== Versão do manifesto: $VERSAO"
[[ "$VERSAO" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]] || { echo "Versão fora de maior.menor.correção" >&2; exit 1; }

verificar() {
    echo "== Conferindo o pacote publicado ($PLATAFORMA)"
    python3 "$SCRIPT_DIR/conferir_pacote.py" --versao "$VERSAO" --plataforma "$PLATAFORMA"
}

if (( APENAS_VERIFICAR )); then
    verificar
    exit 0
fi

if (( ! SKIP_BUILD )); then
    echo "== Build das plataformas em $PACOTES_DIR"
    rm -rf -- "$PACOTES_DIR"
    mkdir -p -- "$PACOTES_DIR"
    "$BLENDER_BIN" --background --factory-startup --command extension build --split-platforms \
        --source-dir "$ADDON_DIR/caffmob_draw" --output-dir "$PACOTES_DIR"
    "$BLENDER_BIN" --background --factory-startup --command extension server-generate --repo-dir "$PACOTES_DIR"
    ls -la -- "$PACOTES_DIR"
fi
[[ -f "$PACOTES_DIR/index.json" ]] || { echo "Faltou $PACOTES_DIR/index.json" >&2; exit 1; }

if (( ! SKIP_UPLOAD )); then
    echo "== Enviando o lote para $SSH_HOST (sem --delete: o publicado é imutável)"
    rsync -az -e "ssh -o BatchMode=yes" "$PACOTES_DIR/" "$SSH_HOST:$REMOTE_BASE/entrada/"
fi

echo "== Dono da entrada (o contêiner roda como contato/1001; sem isto o unlink falha com EACCES)"
ssh -o BatchMode=yes "$SSH_HOST" "chown -R contato:contato '$REMOTE_BASE/entrada'"

echo "== Publicando"
ssh -o BatchMode=yes "$SSH_HOST" \
    'cd /var/www/theleo.info && docker compose run --rm --no-deps caff-mobi npx tsx scripts/publicar-addon.ts'

verificar

echo "== Idempotência (esperado: Sem lote novo)"
ssh -o BatchMode=yes "$SSH_HOST" \
    'cd /var/www/theleo.info && docker compose run --rm --no-deps caff-mobi npx tsx scripts/publicar-addon.ts'
echo "== Publicação de $VERSAO concluída"
