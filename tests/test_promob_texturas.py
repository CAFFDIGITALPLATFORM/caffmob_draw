"""126, item 2: associação de texturas do Promob ao catálogo do addon (puro, sem `bpy`).

- `resolver_por_nome`: o nome de exibição ('Freijó Imperial(1)', 'Cinza(5)') casa com o item do catálogo;
- `mapeamento_texturas.resolver_com_mapa`: o mapa curado resolve os casos medidos no ELEDE
  ('coz_branco', 'cin_cor_001', 'acril_incolor') e o mapa do usuário ganha do curado;
- `nao_resolvidos`: só lista o material sem imagem com o marcador ou o prefixo 'Importado ·'.
"""
import tempfile
import unittest

import _bootstrap  # noqa: F401
from caffmob_draw.promob import mapeamento_texturas, para_v2, texturas

ITENS = para_v2._catalogo_do_addon()


class ResolverPorNomeTest(unittest.TestCase):
    def test_freijo_imperial_casa_com_o_thera(self):
        item, confianca = texturas.resolver_por_nome('Freijó Imperial(1)', ITENS)
        self.assertIsNotNone(item)
        self.assertEqual(item['id'], 'duratex/thera/freijo-imperial-thera')
        self.assertEqual(confianca, 'alta')

    def test_cinza_casa_com_um_cinza_do_catalogo(self):
        item, _confianca = texturas.resolver_por_nome('Cinza(5)', ITENS)
        self.assertIsNotNone(item)
        self.assertIn('cinza', item['name'].lower())

    def test_nome_sem_palavras_nao_casa(self):
        item, confianca = texturas.resolver_por_nome('Xyzq (9)', ITENS)
        self.assertIsNone(item)
        self.assertIsNone(confianca)

    def test_sugerir_ordena_e_limita(self):
        sugestoes = texturas.sugerir('Freijó Imperial', ITENS, limite=3)
        self.assertLessEqual(len(sugestoes), 3)
        self.assertEqual(sugestoes[0][0]['id'], 'duratex/thera/freijo-imperial-thera')


class MapaCuradoTest(unittest.TestCase):
    def test_branco_da_cozinha_vai_para_o_branco_diamante(self):
        alvo, confianca, origem = mapeamento_texturas.resolver_com_mapa('coz_branco', ITENS)
        self.assertEqual(alvo, ('catalogo', 'duratex/cristallo/branco-diamante-cristallo'))
        self.assertEqual(origem, 'curado')
        self.assertEqual(confianca, 'media')

    def test_cin_cor_001_vira_cinza_solido(self):
        alvo, _confianca, origem = mapeamento_texturas.resolver_com_mapa('cin_cor_001', ITENS)
        self.assertEqual(alvo, ('cor', (0x9A, 0x9A, 0x9A)))
        self.assertEqual(origem, 'curado')

    def test_acril_incolor_vira_vidro(self):
        alvo, _confianca, _origem = mapeamento_texturas.resolver_com_mapa('acril_incolor', ITENS)
        self.assertEqual(alvo, ('vidro', 'incolor'))

    def test_mapa_do_usuario_ganha_do_curado(self):
        mapa = {'coz branco': (('catalogo', 'duratex/thera/freijo-imperial-thera'), 'manual')}
        alvo, _confianca, origem = mapeamento_texturas.resolver_com_mapa('coz_branco', ITENS, mapa)
        self.assertEqual(alvo, ('catalogo', 'duratex/thera/freijo-imperial-thera'))
        self.assertEqual(origem, 'manual')

    def test_sem_mapa_nem_nome_nao_resolve(self):
        alvo, confianca, origem = mapeamento_texturas.resolver_com_mapa('Xyzq (9)', ITENS)
        self.assertIsNone(alvo)
        self.assertIsNone(confianca)
        self.assertIsNone(origem)

    def test_mapa_do_usuario_grava_e_carrega(self):
        with tempfile.TemporaryDirectory() as pasta:
            mapa = {'freijo imperial': (('catalogo', 'duratex/thera/freijo-imperial-thera'), 'manual')}
            self.assertTrue(mapeamento_texturas.gravar_mapa_usuario(pasta, mapa))
            lido = mapeamento_texturas.carregar_mapa_usuario(pasta)
            self.assertEqual(lido['freijo imperial'][0], ('catalogo', 'duratex/thera/freijo-imperial-thera'))

    def test_nao_resolvidos_lista_so_sem_imagem(self):
        materiais = [
            dict(nome='Importado · Acabamento do modelo (não resolvido)', tem_imagem=False, usos=3),
            dict(nome='Importado · Freijó Imperial(1)', tem_imagem=False, usos=4),
            dict(nome='Freijo Imperial Thera', tem_imagem=True, usos=18),
            dict(nome='Cinza Fossil Cristallo', tem_imagem=True, usos=2),
        ]
        achados = mapeamento_texturas.nao_resolvidos(materiais, ITENS)
        self.assertEqual([a[0] for a in achados], [
            'Importado · Acabamento do modelo (não resolvido)', 'Importado · Freijó Imperial(1)'])
        self.assertEqual(achados[1][2], ('catalogo', 'duratex/thera/freijo-imperial-thera'))


class ParedeBrancaTest(unittest.TestCase):
    """D3: a parede do Promob é 100% branca; sem acabamento resolvido, o importador usa branco."""

    def _conversao(self):
        from types import SimpleNamespace

        from caffmob_draw.promob import para_v2
        projeto = SimpleNamespace(materiais={}, avisos=[])
        return para_v2.Conversao(projeto, catalogo=ITENS, pbr=[])

    def _parede(self, material_das_faces):
        from types import SimpleNamespace

        item = SimpleNamespace(nome='Parede teste', altura=2700, alinhamento='Direita', visivel=True,
                               material_das_faces=material_das_faces, materiais_por_trecho={},
                               pontos=[(0, 0, 150), (3000, 0, 150)])
        conversao = self._conversao()
        conversao._parede(item, 'pav1')
        self.assertEqual(len(conversao.paredes), 1)
        material_id = conversao.paredes[0]['material_id']
        return next(d for d in conversao.materiais_do_documento.values() if d['id'] == material_id)

    def test_parede_sem_acabamento_vira_branca(self):
        dado = self._parede('cin_cor_999')
        self.assertEqual(dado['cor'], '#FFFFFF')
        self.assertEqual(dado['nome'], 'Branco')

    def test_parede_sem_material_vira_branca(self):
        dado = self._parede(None)
        self.assertEqual(dado['cor'], '#FFFFFF')


if __name__ == '__main__':
    unittest.main()
