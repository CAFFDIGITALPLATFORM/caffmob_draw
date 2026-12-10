"""Varredura de referências à marca Promob fora do importador (item 7, 17:15 -03).

A retirada é de NOMES E DESCRIÇÕES DA MARCA — rótulos de UI, descrições, dicas, textos ao usuário e
comentários. NÃO se aplica a funcionalidade nem ao importador de projetos, que fica como está. Por isso
o que sobra com "promob" no código é só identificador interno, e cada caso tem o motivo aqui:

- o pacote `caffmob_draw/promob/` e `standards/io_promob.py`: o importador em si (módulo, classes, funções);
- `data/dimension_schema.py`, `data/properties.py`: campos do esquema de mapeamento dos dados importados
  (`promob_codes`, `PROMOB_PROP`) — renomear quebraria os arquivos já importados;
- `cutting/part_sources.py`, `cutting/part_extractor.py`, `cutting/json_exporter.py`: a fonte `PROMOB` do
  plano de corte, gravada nos JSONs exportados — renomear quebraria o vai-e-volta;
- identificadores de código: `bl_idname` (`caffmob.standards_import_promob`, `caffmob.promob_importar`,
  `caffmob.promob_reparar_matrizes`, `caffmob.promob_resolver_texturas`, `caffmob.promob_associar_textura`,
  `caffmob.promob_salvar_na_biblioteca`, `caffmob.promob_converter_para_v2`), nomes de classe (`BTM_OT_StandardsImportPromob`), chaves gravadas
  (`PROMOB_IMPORT`, `PROMOB_STANDARD`, `btm_promob_abertura`), a extensão de arquivo `.promob` e o caminho
  real de uma spec do Reversa (`_reversa_forward/015-construtor-armario-promob/...`).
- exceção decidida pelo Leonardo (21:26 -03): o nome do importador de projeto fica
  "Importar projeto .Promob" — é o nome do formato de arquivo, não da marca no texto.

O teste tira esses identificadores de cada linha e falha se "promob" sobrar em qualquer outro lugar — um
rótulo novo com a marca (`bl_label = "Importar do Promob"`) quebra o teste mesmo que a linha também tenha
um `bl_idname` com o nome.
"""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "caffmob_draw"

# Arquivos que são o importador (ou o maquinário dele): o nome fica.
EXCECOES_ARQUIVO = {
    "promob/__init__.py", "promob/cameras.py", "promob/complemento.py", "promob/leitor.py",
    "promob/mapeamento_texturas.py", "promob/ops.py", "promob/para_v2.py", "promob/texturas.py",
    "promob/converter_para_v2.py",
    "standards/io_promob.py", "data/dimension_schema.py", "data/properties.py",
    "cutting/part_sources.py", "cutting/part_extractor.py", "cutting/json_exporter.py",
}

# Identificadores internos: tirados da linha antes de procurar a marca.
IDENTIFICADORES = (
    re.compile(r"io_promob"),
    re.compile(r"PromobFormatError"),
    re.compile(r"BTM_OT_Standards(?:Import|Export)Promob"),
    re.compile(r"caffmob\.standards_(?:import|export)_promob"),
    re.compile(r"caffmob\.promob_(?:importar|salvar_blend|reparar_matrizes|resolver_texturas|associar_textura|salvar_na_biblioteca|converter_para_v2)"),
    re.compile(r"draw_promob"),
    re.compile(r"['\"]PROMOB_(?:IMPORT|STANDARD)['\"]"),
    re.compile(r"btm_promob_[a-z_]+"),
    re.compile(r"\.promob\b"),
    re.compile(r"promob\.(?:register|unregister)"),
    re.compile(r"from\s+\.+promob\s+import"),
    re.compile(r"from\s+\.\s+import\s+promob"),
    re.compile(r"015-construtor-armario-promob"),
    re.compile(r"Importar projeto \.Promob"),
)


class PromobTest(unittest.TestCase):
    def test_sem_promob_fora_do_importador(self):
        achados = []
        for caminho in sorted(ROOT.rglob("*.py")):
            relativo = str(caminho.relative_to(ROOT))
            if relativo in EXCECOES_ARQUIVO:
                continue
            texto = caminho.read_text(encoding="utf-8")
            for numero, linha in enumerate(texto.splitlines(), start=1):
                if "promob" not in linha.lower():
                    continue
                resto = linha
                for padrao in IDENTIFICADORES:
                    resto = padrao.sub("", resto)
                if re.search(r"promob", resto, re.IGNORECASE):
                    achados.append(f"{relativo}:{numero}: {linha.strip()}")
        self.assertEqual(achados, [], "\n".join(achados))

    def test_excecoes_existem_de_verdade(self):
        for relativo in sorted(EXCECOES_ARQUIVO):
            self.assertTrue((ROOT / relativo).is_file(), relativo)


if __name__ == '__main__':
    unittest.main()
