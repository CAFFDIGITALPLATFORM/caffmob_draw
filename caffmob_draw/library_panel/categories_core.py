"""Categorias da Biblioteca CAFFMob (feature 012, T013; D-17, RN-02 a RN-04). Python puro.

As fixas (Armários, Portas, Janelas, Armários autorais, Técnico, Peças Soltas, Objetos) vêm do pacote. As linhas/ambientes (Cozinha,
Banheiro, Sala, ...) dão a chapa e as medidas do módulo, não são categorias. As do usuário ficam em
`categories.json` na biblioteca do usuário (`library_panel/categories.py`), com nome e linha. Cada categoria é
também uma pasta de módulos de `customize/library_io` (pastas que já existiam viram categoria COZ).
"""

import json
from collections import namedtuple

from ..customize import manifest
from ..data.i18n import N_, tr

Category = namedtuple('Category', 'name line fixed')

LINES = ('COZ', 'DOR', 'BAN', 'SAL', 'ESC')
LINE_LABELS = {'COZ': N_("Cozinha"), 'DOR': N_("Dormitório"), 'BAN': N_("Banheiro"), 'SAL': N_("Sala"),
               'ESC': N_("Escritório")}
FIXED = (
    Category("Armários", 'COZ', True),
    Category("Armários autorais", 'COZ', True),
)
OPENING_CATEGORIES = (
    Category("Portas", 'COZ', True),
    Category("Janelas", 'COZ', True),
)
TECHNICAL_CATEGORIES = (
    Category("Técnico", 'COZ', True),
)
LOOSE_CATEGORIES = (
    Category("Peças Soltas", 'COZ', True),
)
OBJECT_CATEGORIES = (
    Category("Objetos", 'COZ', True),
)
# Ordem do documento da Biblioteca: Armários, Portas, Janelas, Armários autorais, Técnico, Peças Soltas, Objetos. As
# linhas/ambientes continuam existindo para o card de detalhe; só a navegação principal mudou.
SIDEBAR_FIXED = (FIXED[0], OPENING_CATEGORIES[0], OPENING_CATEGORIES[1], FIXED[1], TECHNICAL_CATEGORIES[0],
                 LOOSE_CATEGORIES[0], OBJECT_CATEGORIES[0])
DEFAULT_LINE = 'COZ'
SCHEMA_VERSION = 1

EMPTY = N_("Digite um nome para a categoria")
REPEATED = N_("Já existe uma categoria com esse nome")
INVALID_CHAR = N_("O nome não pode ter < > : \" / \\ | ? * nem terminar em ponto")
INVALID_FILE = N_("Arquivo de categorias inválido; as categorias do usuário foram ignoradas")


def all_categories(user):
    """Fixas (incluindo Portas/Janelas) e depois as do usuário, na ordem em que foram criadas."""
    return list(SIDEBAR_FIXED) + list(user)


def sidebar_categories(user):
    """Categorias da coluna lateral da Biblioteca na ordem do documento, depois as do usuário."""
    return list(SIDEBAR_FIXED) + list(user)


def _key(name):
    return name.strip().casefold()


def validate_name(name, user):
    """None se o nome serve; senão o motivo (texto traduzível)."""
    clean = (name or "").strip()
    if not clean:
        return EMPTY
    if manifest.file_stem(clean) != clean:          # a pasta da categoria tem de ser a do módulo salvo (pergunta 57)
        return INVALID_CHAR
    if _key(clean) in {_key(c.name) for c in all_categories(user)}:
        return REPEATED
    return None


def parse(text):
    """(categorias do usuário, avisos). Arquivo vazio = nenhuma; inválido = nenhuma, com aviso."""
    if not (text or "").strip():
        return [], []
    try:
        data = json.loads(text)
    except ValueError:
        return [], [tr(INVALID_FILE)]
    items = data.get('categories', []) if isinstance(data, dict) else []
    categories, warnings = [], []
    fixed = {_key(c.name) for c in SIDEBAR_FIXED}
    for item in items:
        if not isinstance(item, dict) or not str(item.get('name') or "").strip():      # null = ausente (F-06)
            warnings.append(tr("Categoria sem nome ignorada"))
            continue
        name = str(item['name']).strip()
        if _key(name) in fixed or _key(name) in {_key(c.name) for c in categories}:
            warnings.append(tr("Categoria repetida ignorada: {}").format(name))
            continue
        line = item.get('line')
        if line not in LINES:
            warnings.append(tr("Linha desconhecida na categoria {}: usada Cozinha").format(name))
            line = DEFAULT_LINE
        categories.append(Category(name, line, False))
    return categories, warnings


def dump(user):
    return json.dumps({"schema-version": SCHEMA_VERSION,
                       "categories": [{"name": c.name, "line": c.line} for c in user]},
                      ensure_ascii=False, indent=2)


def merge_folders(user, folders):
    """Acrescenta as pastas de módulos que ainda não são categoria (linha COZ); ignora as fixas e as ocultas."""
    known = {_key(c.name) for c in all_categories(user)}
    merged = list(user)
    for folder in folders:
        if folder.startswith('.') or _key(folder) in known:
            continue
        merged.append(Category(folder, DEFAULT_LINE, False))
        known.add(_key(folder))
    return merged


def with_line(user, name, line):
    """Troca a linha de uma categoria do usuário."""
    return [Category(c.name, line if _key(c.name) == _key(name) else c.line, False) for c in user]
