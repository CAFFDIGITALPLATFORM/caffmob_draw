"""Campos e validação do relato de bug (030, T014).

O formulário é local; o envio HTTP fica em `bug_client.py`. A validação é pura
para poder ser usada tanto pelo painel do addon quanto pelos testes.
"""

from dataclasses import dataclass

CAMPOS_OBRIGATORIOS = (
    ("titulo", "Título"),
    ("descricao", "Descrição"),
    ("passos", "Passos para reproduzir"),
    ("versao_addon", "Versão do addon"),
    ("sistema", "Sistema operacional"),
)


@dataclass(frozen=True)
class CamposBug:
    titulo: str = ""
    descricao: str = ""
    passos: str = ""
    versao_addon: str = ""
    sistema: str = ""
    contato: str = ""


def validar(campos):
    """Lista de mensagens; vazia quando o relato pode ser enviado."""
    erros = []
    for atributo, rotulo in CAMPOS_OBRIGATORIOS:
        if not str(getattr(campos, atributo, "") or "").strip():
            erros.append("Informe o campo {}.".format(rotulo))
    if len(str(campos.descricao or "")) > 4000:
        erros.append("A descrição deve ter no máximo 4.000 caracteres.")
    if len(str(campos.passos or "")) > 4000:
        erros.append("Os passos devem ter no máximo 4.000 caracteres.")
    email = str(campos.contato or "").strip()
    if email and ("@" not in email or "." not in email.rsplit("@", 1)[-1]):
        erros.append("Informe um e-mail de contato válido ou deixe em branco.")
    return erros


def para_payload(campos):
    return {
        "title": str(campos.titulo or "").strip(),
        "description": str(campos.descricao or "").strip(),
        "reproduction_steps": str(campos.passos or "").strip(),
        "addon_version": str(campos.versao_addon or "").strip(),
        "operating_system": str(campos.sistema or "").strip(),
        "contact_email": str(campos.contato or "").strip(),
    }


def mensagem_sucesso(protocolo):
    if protocolo:
        return "Relato enviado. Protocolo: {}.".format(protocolo)
    return "Relato enviado. Obrigado por ajudar."
