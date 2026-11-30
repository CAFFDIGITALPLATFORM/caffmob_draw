---
tags: [skill-creator]
max_turns: 25
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]
---

Fui publicar a 1.38.0 do addon no MOBI e o `docker compose run --rm --no-deps caff-mobi npx tsx scripts/publicar-addon.ts` devolveu: "Lote recusado: EACCES: permission denied, unlink '/var/lib/caff/files/mobi-media/caff-mobi/blender/entrada/caffmob_draw-1.38.0-linux_x64.zip'". Não quero piorar: explica o que aconteceu e o passo a passo para destravar sem republicar errado. Não execute nada no servidor. Salve em diagnostico.md.
