"""Estado premium local e validação remota (030, T012).

O addon guarda apenas a chave e o estado mínimo nas preferências do Blender; a
decisão efectiva é remota. Sem `bpy` no topo para os testes puros.
"""

import json
import urllib.error
import urllib.request
from dataclasses import dataclass

from ..onboarding.state import CAMINHO_CONTRIBUICAO


@dataclass(frozen=True)
class EstadoPremium:
    ativo: bool = False
    chave: str = ""
    validado_em: str = ""


@dataclass(frozen=True)
class ResultadoValidacao:
    valido: bool
    premium: bool
    status: str = "invalid"
    erro: str = ""


def _pacote():
    return __package__.rsplit(".", 1)[0]


def _prefs(context=None):
    if context is None:
        try:
            import bpy  # type: ignore
        except ImportError:
            return None
        context = bpy.context
    addon = context.preferences.addons.get(_pacote())
    return getattr(addon, "preferences", None)


def carregar(context=None):
    prefs = _prefs(context)
    if prefs is None:
        return EstadoPremium()
    return EstadoPremium(
        ativo=bool(getattr(prefs, "premium_ativo", False)),
        chave=str(getattr(prefs, "chave_premium", "") or ""),
        validado_em=str(getattr(prefs, "premium_validado_em", "") or ""),
    )


def salvar(context, chave, ativo, validado_em=""):
    prefs = _prefs(context)
    if prefs is None:
        return False
    prefs.chave_premium = str(chave or "")
    prefs.premium_ativo = bool(ativo)
    prefs.premium_validado_em = str(validado_em or "")
    return True


def limpar(context=None):
    return salvar(context, "", False, "")


def normalizar_chave(chave):
    return str(chave or "").strip()


def mascarar_chave(chave):
    valor = normalizar_chave(chave)
    if not valor:
        return ""
    if len(valor) <= 12:
        return valor[:3] + "…"
    return "{}…{}".format(valor[:9], valor[-3:])


def validar_remoto(base_url, chave, timeout=10, opener=None):
    valor = normalizar_chave(chave)
    if not valor:
        return ResultadoValidacao(False, False, "invalid", "Informe uma chave.")
    url = "{}/api/public/draw/premium/validate".format(str(base_url or "").rstrip("/"))
    corpo = json.dumps({"key": valor}).encode("utf-8")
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
        return ResultadoValidacao(False, False, "error", "Servidor recusou a validação (HTTP {}).".format(erro.code))
    except (urllib.error.URLError, TimeoutError, OSError):
        return ResultadoValidacao(False, False, "error", "Não foi possível validar agora. Tente de novo.")
    except (ValueError, TypeError):
        return ResultadoValidacao(False, False, "error", "Resposta inválida do servidor.")
    valido = bool(dados.get("valid")) and bool(dados.get("premium"))
    return ResultadoValidacao(valido, valido, str(dados.get("status") or ("active" if valido else "invalid")))


def ativar(context, base_url, chave, timeout=10, opener=None):
    resultado = validar_remoto(base_url, chave, timeout=timeout, opener=opener)
    if not resultado.valido:
        return resultado
    import datetime
    salvar(context, normalizar_chave(chave), True, datetime.datetime.now().isoformat(timespec="seconds"))
    return resultado


def url_de_contribuicao(base_url):
    return "{}{}".format(str(base_url or "").rstrip("/"), CAMINHO_CONTRIBUICAO)
