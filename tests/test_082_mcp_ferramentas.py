"""Servidor MCP embutido — catálogo de ferramentas (teste puro, sem `bpy`).

Cobre o registro (`ferramentas.py`): nomes estáveis, descrições, esquemas
válidos, validação de argumentos, ferramenta desconhecida e o texto de
instruções de uso obrigatório. Os handlers (que chamam o addon) são testados
no Blender (`blender_082_mcp_ferramentas.py`). Também guarda o layout da
entrega B: o campo da porta fica na mesma linha do toggle nas preferências.
"""

import unittest
from pathlib import Path

import _bootstrap  # noqa: F401

from caffmob_draw.mcp_server import ferramentas

TIPOS_VALIDOS = {"string", "number", "integer", "boolean", "array", "object"}


class RegistroTest(unittest.TestCase):
    def test_tem_as_ferramentas_minimas(self):
        nomes = [f["nome"] for f in ferramentas.FERRAMENTAS]
        for esperado in ("criar_parede", "editar_parede", "listar_paredes",
                         "inserir_porta", "inserir_janela", "arrastar_porta",
                         "inverter_sentido_porta", "listar_aberturas",
                         "listar_materiais", "ler_material", "aplicar_material",
                         "listar_armarios"):
            self.assertIn(esperado, nomes, f"falta a ferramenta {esperado}")

    def test_nomes_unicos_e_estaveis(self):
        nomes = [f["nome"] for f in ferramentas.FERRAMENTAS]
        self.assertEqual(len(nomes), len(set(nomes)))
        for nome in nomes:
            self.assertRegex(nome, r"^[a-z][a-z0-9_]*$")

    def test_descricao_em_portugues_e_nao_vazia(self):
        for ferramenta in ferramentas.FERRAMENTAS:
            self.assertTrue(ferramenta["descricao"].strip(), ferramenta["nome"])
            self.assertGreater(len(ferramenta["descricao"]), 20, ferramenta["nome"])

    def test_esquemas_validos(self):
        for ferramenta in ferramentas.FERRAMENTAS:
            esquema = ferramenta["esquema"]
            self.assertEqual(esquema.get("type"), "object", ferramenta["nome"])
            props = esquema.get("properties", {})
            for obrigatorio in esquema.get("required", ()):
                self.assertIn(obrigatorio, props,
                              f"{ferramenta['nome']}: obrigatório {obrigatorio!r} fora do esquema")
            for nome, espec in props.items():
                self.assertIn(espec.get("type"), TIPOS_VALIDOS,
                              f"{ferramenta['nome']}.{nome}: tipo inválido")
                if "enum" in espec:
                    self.assertTrue(espec["enum"], f"{ferramenta['nome']}.{nome}: enum vazio")

    def test_listar_devolve_catalogo_e_instrucoes(self):
        catalogo = ferramentas.listar()
        self.assertEqual(len(catalogo["tools"]), len(ferramentas.FERRAMENTAS))
        for item in catalogo["tools"]:
            self.assertEqual(set(item), {"name", "description", "inputSchema"})
            self.assertNotIn("funcao", item)
        instrucoes = catalogo["instrucoes"]
        self.assertIn("OBRIGATORIAMENTE", instrucoes)
        self.assertIn("execute", instrucoes)
        self.assertIn("MUST", instrucoes)


class ValidacaoTest(unittest.TestCase):
    def _erros(self, nome, argumentos):
        for ferramenta in ferramentas.FERRAMENTAS:
            if ferramenta["nome"] == nome:
                return ferramentas._validar(ferramenta["esquema"], argumentos)
        self.fail(f"ferramenta {nome} não existe")

    def test_argumentos_validos_passam(self):
        self.assertEqual(self._erros("criar_parede",
                                     {"comprimento_mm": 5000, "altura_mm": 2600}), [])
        self.assertEqual(self._erros("inserir_porta",
                                     {"parede": "Parede", "x_mm": 1500,
                                      "acabamento": "madeira"}), [])
        self.assertEqual(self._erros("listar_paredes", {}), [])

    def test_falta_obrigatorio_recusa(self):
        erros = self._erros("criar_parede", {"altura_mm": 2600})
        self.assertTrue(any("comprimento_mm" in e for e in erros), erros)
        erros = self._erros("inserir_porta", {"parede": "Parede"})
        self.assertTrue(any("x_mm" in e for e in erros), erros)

    def test_tipo_errado_recusa(self):
        erros = self._erros("criar_parede",
                            {"comprimento_mm": "5000", "altura_mm": 2600})
        self.assertTrue(any("comprimento_mm" in e for e in erros), erros)
        erros = self._erros("criar_parede",
                            {"comprimento_mm": 5000, "altura_mm": True})
        self.assertTrue(any("altura_mm" in e for e in erros), erros)

    def test_fora_da_faixa_recusa(self):
        erros = self._erros("criar_parede",
                            {"comprimento_mm": 50, "altura_mm": 2600})
        self.assertTrue(any("comprimento_mm" in e for e in erros), erros)
        erros = self._erros("inserir_porta",
                            {"parede": "Parede", "x_mm": 1500, "largura_mm": 100})
        self.assertTrue(any("largura_mm" in e for e in erros), erros)

    def test_enum_invalido_recusa(self):
        erros = self._erros("inserir_porta",
                            {"parede": "Parede", "x_mm": 1500, "acabamento": "rosa"})
        self.assertTrue(any("acabamento" in e for e in erros), erros)
        erros = self._erros("aplicar_material",
                            {"objeto": "Parede", "material": "madeira",
                             "dominios": ["TETO"]})
        self.assertTrue(any("dominios" in e for e in erros), erros)

    def test_argumento_desconhecido_recusa(self):
        erros = self._erros("criar_parede",
                            {"comprimento_mm": 5000, "altura_mm": 2600, "cor": "azul"})
        self.assertTrue(any("cor" in e for e in erros), erros)

    def test_argumentos_sem_ser_objeto_recusam(self):
        for ferramenta in ferramentas.FERRAMENTAS:
            self.assertTrue(ferramentas._validar(ferramenta["esquema"], []),
                            ferramenta["nome"])
            self.assertTrue(ferramentas._validar(ferramenta["esquema"], None),
                            ferramenta["nome"])


class ChamarTest(unittest.TestCase):
    def test_ferramenta_desconhecida_da_erro_claro(self):
        with self.assertRaises(ValueError) as ctx:
            ferramentas.chamar("criar_paredezinha", {})
        self.assertIn("criar_paredezinha", str(ctx.exception))
        self.assertIn("criar_parede", str(ctx.exception))

    def test_nome_sem_ser_texto_da_erro(self):
        with self.assertRaises(ValueError):
            ferramentas.chamar(42, {})

    def test_argumentos_invalidos_dao_erro_antes_do_handler(self):
        # A validação é pura: nem chega a tocar no `bpy` ou no addon.
        with self.assertRaises(ValueError) as ctx:
            ferramentas.chamar("criar_parede", {"altura_mm": 2600})
        self.assertIn("comprimento_mm", str(ctx.exception))


class LayoutPreferenciasTest(unittest.TestCase):
    """Entrega B: o campo da porta fica na mesma linha do toggle nas preferências."""

    def test_porta_na_mesma_linha_do_toggle(self):
        fonte = (Path(__file__).resolve().parents[1]
                 / "caffmob_draw" / "__init__.py").read_text(encoding="utf-8")
        inicio = fonte.index('box.label(text="Servidor MCP"')
        trecho = fonte[inicio:inicio + 1200]
        linhas = [l for l in trecho.splitlines() if "mcp_server_" in l]
        # Toggle e porta no mesmo `row(`: a linha do toggle abre a row e a porta
        # vem dentro dela, antes de qualquer outro `box.` ou `layout.`.
        self.assertTrue(any("linha = box.row" in l for l in trecho.splitlines()),
                        "a caixa do MCP não tem uma linha única para toggle + porta")
        self.assertTrue(any("mcp_server_ativo" in l for l in linhas))
        self.assertTrue(any("mcp_server_porta" in l for l in linhas))
        # A porta continua só editável com o servidor ligado.
        self.assertIn("sub.active = self.mcp_server_ativo", trecho)


if __name__ == "__main__":
    unittest.main()
