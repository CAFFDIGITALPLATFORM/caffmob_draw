"""Catálogo de texturas sem duplicata nem item com conteúdo errado (auditoria 2026-12-06).

Trava a limpeza das texturas sem sentido: o catálogo embarcado não pode ter
- cópia exata na mesma coleção (mesmo sha256 do arquivo cheio, mesmo nome-base,
  só o sufixo " 2"/" 3"/" ok" difere, thumb byte-idêntico ao item mantido);
- thumb faltando no disco;
- o item `floraplac/texturizado/ok-metallon` ("ok METALLON": nome de metal com
  thumb marrom chapada, sem textura nem brilho metálico).
"""

import json
import re
import unittest
from pathlib import Path

import _bootstrap  # noqa: F401

RAIZ = Path(_bootstrap.__file__).resolve().parents[1]
CATALOGO = RAIZ / 'caffmob_draw' / 'textures' / 'catalog.json'


def _base(nome):
    """Nome sem o sufixo de cópia ("Anis 2" → "anis", "Copenhagen ok" → "copenhagen")."""
    sem_numero = re.sub(r'\s*\d+$', '', str(nome or '').strip())
    return re.sub(r'[-_ ]?(2|3|4|5|ok)$', '', sem_numero, flags=re.I).strip().lower()


def _itens(catalogo):
    for fabricante in catalogo.get('manufacturers', []):
        for colecao in fabricante.get('collections', []):
            for item in colecao.get('items', []):
                yield fabricante['id'], colecao['id'], item


class CatalogoSemDuplicataTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(CATALOGO, encoding='utf-8') as handle:
            cls.catalogo = json.load(handle)

    def test_sem_copia_exata_na_mesma_colecao(self):
        """Mesma coleção + mesmo sha256 + mesmo nome-base = cópia da importação."""
        grupos = {}
        for man, col, item in _itens(self.catalogo):
            grupos.setdefault((man, col, item.get('sha256')), []).append(item)
        copias = []
        for (man, col, _sha), itens in sorted(grupos.items()):
            if len(itens) > 1 and len({_base(i.get('name')) for i in itens}) == 1:
                copias.append(f'{man}/{col}: ' + ', '.join(i['id'] for i in itens))
        self.assertEqual(copias, [], 'copias exatas no catalogo:\n' + '\n'.join(copias))

    def test_todos_os_thumbs_existem(self):
        faltando = []
        for _man, _col, item in _itens(self.catalogo):
            caminho = RAIZ / 'caffmob_draw' / 'textures' / item['thumb']
            if not caminho.is_file():
                faltando.append(item['id'])
        self.assertEqual(faltando, [], 'thumbs faltando:\n' + '\n'.join(faltando))

    def test_ok_metallon_removido(self):
        ids = {item['id'] for _man, _col, item in _itens(self.catalogo)}
        self.assertNotIn('floraplac/texturizado/ok-metallon', ids)
        self.assertNotIn('floraplac/texturizado/ok-metallon-2', ids)

    def test_nenhum_id_repetido(self):
        ids = [item['id'] for _man, _col, item in _itens(self.catalogo)]
        self.assertEqual(len(ids), len(set(ids)), 'ids repetidos no catalogo')


if __name__ == '__main__':
    unittest.main()
