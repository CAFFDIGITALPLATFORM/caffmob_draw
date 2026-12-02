"""029 (T003; RN-11, D-01): identidade estável entre a chapa da cena e a linha da estrutura.

Contrato de `armario_v2/vaos.py`: `resolver_por_origem(descritores, divisoes)` devolve
`({nome: uid}, motivo)` — casa `parte.origem` com `divisao.uid`, cai na ordem das chapas do mesmo papel quando a
origem está vazia e nomeia a recusa quando nada casa.
"""

import unittest

import _bootstrap  # noqa: F401
import _fixtures_029 as fx
from caffmob_draw.armario_v2 import vaos


class ResolverPorOrigemTest(unittest.TestCase):
    def test_origem_vence_a_ordem_das_chapas(self):
        divisoes = [fx.divisoria('a', 300.0), fx.divisoria('b', 600.0)]
        descritores = [
            {'nome': 'Divisória direita', 'papel': 'DIVISORIA', 'origem': 'b'},
            {'nome': 'Divisória esquerda', 'papel': 'DIVISORIA', 'origem': 'a'},
        ]
        mapa, motivo = vaos.resolver_por_origem(descritores, divisoes)
        self.assertEqual(motivo, '')
        self.assertEqual(mapa, {'Divisória direita': 'b', 'Divisória esquerda': 'a'})

    def test_origem_ausente_cai_na_ordem_das_chapas_do_papel(self):
        divisoes = [fx.divisoria('a', 300.0), fx.divisoria('b', 600.0), fx.prateleira('p', 400.0)]
        descritores = [
            {'nome': 'Divisória 1', 'papel': 'DIVISORIA', 'origem': ''},
            {'nome': 'Prateleira 1', 'papel': 'PRATELEIRA', 'origem': ''},
            {'nome': 'Divisória 2', 'papel': 'DIVISORIA', 'origem': ''},
        ]
        mapa, motivo = vaos.resolver_por_origem(descritores, divisoes)
        self.assertEqual(motivo, '')
        self.assertEqual(mapa, {'Divisória 1': 'a', 'Prateleira 1': 'p', 'Divisória 2': 'b'})

    def test_origem_reivindicada_nao_se_repete_no_fallback(self):
        divisoes = [fx.divisoria('a', 300.0), fx.divisoria('b', 600.0)]
        casos = [
            [{'nome': 'Explícita', 'papel': 'DIVISORIA', 'origem': 'a'},
             {'nome': 'Sem origem', 'papel': 'DIVISORIA', 'origem': ''}],
            [{'nome': 'Sem origem', 'papel': 'DIVISORIA', 'origem': ''},
             {'nome': 'Explícita', 'papel': 'DIVISORIA', 'origem': 'a'}],
        ]
        for descritores in casos:
            mapa, motivo = vaos.resolver_por_origem(descritores, divisoes)
            self.assertEqual(motivo, '')
            self.assertEqual(mapa['Explícita'], 'a')
            self.assertEqual(set(mapa.values()), {'a', 'b'})

    def test_recusa_nomeia_a_peca_sem_linha(self):
        divisoes = [fx.divisoria('a', 300.0)]
        descritores = [
            {'nome': 'Divisória 1', 'papel': 'DIVISORIA', 'origem': ''},
            {'nome': 'Divisória fantasma', 'papel': 'DIVISORIA', 'origem': 'sumiu'},
        ]
        mapa, motivo = vaos.resolver_por_origem(descritores, divisoes)
        self.assertEqual(mapa, {'Divisória 1': 'a'})
        self.assertIn('fantasma', motivo)

    def test_papel_fora_da_estrutura_nao_entra_na_recusa(self):
        descritores = [{'nome': 'Lateral esquerda', 'papel': 'LATERAL', 'origem': ''},
                       {'nome': 'Base inferior', 'papel': 'BASE_INF', 'origem': 'x'}]
        mapa, motivo = vaos.resolver_por_origem(descritores, [])
        self.assertEqual((mapa, motivo), ({}, ''))

    def test_origem_de_divisao_que_nao_existe_cai_na_ordem(self):
        divisoes = [fx.prateleira('p', 650.0)]
        descritores = [{'nome': 'Prateleira 1', 'papel': 'PRATELEIRA', 'origem': 'uid-antigo'}]
        mapa, motivo = vaos.resolver_por_origem(descritores, divisoes)
        self.assertEqual((mapa, motivo), ({'Prateleira 1': 'p'}, ''))


if __name__ == '__main__':
    unittest.main()
