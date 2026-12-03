"""Contrato serializável da tela inicial, premium e contribuição (030, T001).

O dicionário é a forma que atravessa o addon, o MOBI e os testes. Nada aqui
importa `bpy`; a leitura/gravação real fica em `premium/store.py`.
"""

from dataclasses import asdict, dataclass

from .state import PLANO_GRATUITO, VALOR_PADRAO, VALORES, EstadoInicial

PLANO_PREMIUM = "Premium"
PLANO_GRATUITO_NOME = PLANO_GRATUITO


@dataclass(frozen=True)
class Contribuicao:
    valor: int = VALOR_PADRAO
    email: str = ""
    plano: str = ""
    status: str = "pending"

    def nome_do_plano(self):
        if self.status == "free" or self.valor <= 0:
            return PLANO_GRATUITO
        return self.plano or PLANO_PREMIUM


def contribuicao_para_dict(contribuicao):
    return asdict(contribuicao)


def contribuicao_de_dict(dados):
    dados = dados or {}
    valor = int(dados.get("valor", VALOR_PADRAO))
    if valor not in VALORES and valor != 0 and not 100 <= valor <= 100000:
        raise ValueError("valor de contribuição fora da faixa")
    return Contribuicao(
        valor=valor,
        email=str(dados.get("email", "") or ""),
        plano=str(dados.get("plano", "") or ""),
        status=str(dados.get("status", "pending") or "pending"),
    )


def estado_para_dict(estado):
    return asdict(estado or EstadoInicial())


def estado_de_dict(dados):
    dados = dados or {}
    return EstadoInicial(
        premium=bool(dados.get("premium", False)),
        chave=str(dados.get("chave", "") or ""),
        base_url=str(dados.get("base_url", "https://mobi.caff.digital") or "https://mobi.caff.digital"),
        mostrar_contribuicao=bool(dados.get("mostrar_contribuicao", True)),
        mostrar_bug=bool(dados.get("mostrar_bug", True)),
    )
