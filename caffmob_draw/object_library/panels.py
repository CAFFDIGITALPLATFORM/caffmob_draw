"""Interface da biblioteca de objetos (feature 009, T030; D-14, /impeccable).

A grade de objetos (categorias, busca, miniaturas, "Acrescentar à biblioteca") vivia na seção
"Inserir" da barra lateral e migrou para a categoria "Objetos" da Biblioteca (decisão do
Leonardo, 2026-12-09). Aqui fica só a seção Selecionado: Retexturizar.
"""

from ..data.i18n import tr


def draw_retexture(layout, context):
    col = layout.column(align=True)
    for scope, text in (('PART', tr("Parte selecionada")), ('ITEM', tr("Item inteiro"))):
        row = col.row(align=True)
        row.label(text=text)
        row.operator("caffmob.object_retexture_finish", text=tr("Acabamento"), icon='MATERIAL').scope = scope
        row.operator("caffmob.object_retexture_image", text=tr("Imagem"), icon='IMAGE_DATA').scope = scope
