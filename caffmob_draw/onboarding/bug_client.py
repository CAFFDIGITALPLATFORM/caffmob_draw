"""Cliente HTTP do relato de bug (030, T015).

O endpoint público fica no MOBI (`/api/public/draw/bug-reports`), que devolve
um protocolo. O cliente não usa `bpy` e aceita qualquer `opener` compatível com
`urllib.request.urlopen` para os testes.
"""

import json
import urllib.error
import urllib.request
from dataclasses import dataclass

from .bug_form import para_payload, validar


@dataclass(frozen=True)
class ResultadoBug:
    ok: bool
    protocolo: str = ""
    erro: str = ""


def enviar_bug(base_url, campos, timeout=10, opener=None):
    erros = validar(campos)
    if erros:
        return ResultadoBug(False, erro=" ".join(erros))

    url = "{}/api/public/draw/bug-reports".format(str(base_url or "").rstrip("/"))
    corpo = json.dumps(para_payload(campos), ensure_ascii=False).encode("utf-8")
    requisicao = urllib.request.Request(
        url,
        data=corpo,
        headers={"Content-Type": "application/json", "Accept": "application/json"},
        method="POST",
    )
    abrir = opener or urllib.request.urlopen
    try:
        with abrir(requisicao, timeout=timeout) as resposta:
            dados = json.loads(resposta.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as erro:
        return ResultadoBug(False, erro="O servidor recusou o relato (HTTP {}).".format(erro.code))
    except (urllib.error.URLError, TimeoutError, OSError):
        return ResultadoBug(False, erro="Não foi possível enviar agora. Verifique a conexão.")
    except (ValueError, TypeError):
        return ResultadoBug(False, erro="O servidor devolveu uma resposta inválida.")

    protocolo = str(dados.get("protocol") or dados.get("protocolo") or "")
    if not protocolo:
        return ResultadoBug(False, erro="O servidor não devolveu o protocolo do relato.")
    return ResultadoBug(True, protocolo=protocolo)
