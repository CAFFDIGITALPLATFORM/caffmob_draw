"""Exibição do armário v2: variante da preferência e migração da marca de versão (024, T010/T011; RN-01, RN-04).

Dois níveis, como decidido no clarify (D-08):

- `BTM_AddonPreferences.exibicao_armario` é o **padrão de fábrica** dos armários novos;
- `Scene.btm_view_mode` continua sendo o **estado do arquivo** e o controle "Sólido·Textura" da barra lateral manda
  na cena. A variante não inventa mecanismo: liga/desliga o interruptor Linhas que já existe (`ui/view_mode.apply`
  aplica a vista e `overlays/arestas.py` desenha as arestas pretas, com a espessura da preferência).

A migração (T011) percorre uma vez as raízes `btm_armario` com `exibicao_versao == 0`, garante a textura padrão nas
peças sem material, aplica a variante da preferência, grava `exibicao_versao = 1` e avisa uma vez por cena. Rodar de
novo não muda nada (idempotente).

A versão 2 (decisão 11, espessura como FloatProperty) copia o enum legado de espessura para o float `_mm` nas
raízes com `exibicao_versao < 2` — spec (nove campos), divisões e contrato de chapas da cena. O passo só copia
quando o `_mm` ainda está no default: arquivo salvo pelo código antigo nunca escreveu o `_mm` (ele não existia),
então o default prova que o valor certo é o do enum; arquivo salvo pelo código novo já tem o `_mm` escrito (e o
enum sincronizado com ele), então não há o que copiar. Sem esse cuidado o arquivo antigo perderia 18/25 mm: o
Blender descarta o valor gravado quando o tipo da propriedade muda (provado por sonda no 5.2 — lateral '18'
virava 15.0 e o bruto não aparecia em `obj.get()` nem em `obj.keys()`).
"""

from bpy.app.handlers import persistent  # type: ignore

from ..data.i18n import N_, tr

EXIBICAO_SO, EXIBICAO_LINHAS = 'TEXTURA_SO', 'TEXTURA_LINHAS'
# Versão atual da migração (T011 + decisão 11): `migrar()` carimba as raízes com ela e só volta a
# migrar as que ainda estão abaixo dela. A 1 era a textura (docstring, 024_migracao e 024_visual); a 2 é a
# espessura como FloatProperty — o enum legado vira o float `_mm` na abertura do arquivo antigo.
VERSAO_ATUAL = 2
EXIBICAO_ITEMS = [
    (EXIBICAO_SO, N_("Somente textura"), N_("Material puro, sem linhas de aresta")),
    (EXIBICAO_LINHAS, N_("Textura com linhas"), N_("Material com as arestas de todos os objetos")),
]
VARIANTES = {EXIBICAO_SO: (True, False), EXIBICAO_LINHAS: (True, True)}


# Vista de conferencia (spec 8.2): montado normal ou raio-X de arame para ver canais, travessas e ferragens.
VISTA_MONTADA, VISTA_RAIO_X = 'MONTADA', 'RAIO_X'
VISTA_ITEMS = [('MONTADA', N_("Montado"), N_("Vista normal")),
               ('RAIO_X', N_("Raio-X (arame)"), N_("Pecas em arame, para conferir o interior"))]


def aplicar_vista(root, modo):
    """Leva o armario para a vista escolhida (arame ou normal); devolve True quando e raio-X."""
    if root is None:
        return False
    raio = str(modo or '').upper() == VISTA_RAIO_X
    for filho in root.children_recursive:
        if getattr(filho, 'type', '') != 'MESH':
            continue
        filho.display_type = 'WIRE' if raio else 'TEXTURED'
        filho.show_in_front = raio
    return raio


def linhas(variante):
    """O interruptor Linhas da variante (`TEXTURA_SO` desliga, `TEXTURA_LINHAS` liga)."""
    return VARIANTES.get(variante, VARIANTES[EXIBICAO_SO])[1]


def preferencia():
    """Valor de `exibicao_armario` nas preferências do add-on, ou `TEXTURA_SO` fora do Blender."""
    import bpy  # type: ignore

    pacote = __package__.rsplit('.', 1)[0]
    addon = bpy.context.preferences.addons.get(pacote)
    return getattr(getattr(addon, 'preferences', None), 'exibicao_armario', EXIBICAO_SO)


def aplicar(context, variante=None):
    """Leva a variante para a cena pelo modo de vista existente; devolve True quando aplicou."""
    from ..ui import view_mode

    cena = getattr(context, 'scene', None)
    if cena is None or not hasattr(cena, 'btm_view_mode'):
        return False
    variante = preferencia() if variante is None else variante
    cena.btm_view_mode = 'TEXTURE'
    cena.btm_view_lines = linhas(variante)
    view_mode.apply(context, cena)
    return True


def _migrar_espessuras(armario):
    """Copia o enum legado de espessura para o float `_mm` (decisão 11, versão 2); devolve quantos campos mudaram.

    Só copia quando o `_mm` ainda está no default (15.0, ou 6.0 no fundo): arquivo salvo pelo código antigo
    nunca escreveu o `_mm`, então o default prova que o valor certo é o do enum. Arquivo salvo pelo código
    novo já tem o `_mm` escrito — e o enum sincronizado com ele (o callback `_espessura_mm_changed` mantém
    os dois iguais a cada escrita) — então o default prova que não há o que copiar. O enum fica como está:
    quem grava o spec (`ponte._gravar_spec`, `ops.gravar_divisoes`, `ops.semear_contrato`) mantém os dois
    sincronizados.

    A foto dos enums é tirada ANTES de escrever qualquer `_mm`: escrever o `_mm` dispara o callback, que
    sincroniza TODOS os enums com os `_mm` atuais — sem a foto, o primeiro campo escrito destruiria os enums
    dos campos seguintes antes de serem copiados (a sonda provou: só a lateral migrava; porta e base inferior
    perdiam o 25/18 e ficavam em 15.0).
    """
    from . import spec as spec_mod

    legados = {}
    for campo in spec_mod.THICKNESS_FIELDS:
        padrao = 6.0 if campo == 'espessura_fundo' else 15.0
        alvo = getattr(armario, campo + '_mm', None)
        if alvo is None:
            continue
        if abs(float(alvo) - padrao) < 1e-9 and str(getattr(armario, campo)) != str(int(padrao)):
            legados[campo] = float(getattr(armario, campo))
    mudados = 0
    for campo, valor in legados.items():
        setattr(armario, campo + '_mm', valor)
        mudados += 1
    divisoes = []
    for item in getattr(armario, 'divisoes', ()):
        if abs(float(getattr(item, 'espessura_mm', 15.0)) - 15.0) < 1e-9 \
                and str(getattr(item, 'espessura', '15')) != '15':
            divisoes.append((item, float(item.espessura)))
    for item, valor in divisoes:
        item.espessura_mm = valor
        mudados += 1
    return mudados


def _migrar_espessuras_contrato(contrato):
    """Copia o enum legado do contrato para o float `_mm`; devolve quantos campos mudaram (mesma guarda).

    Mesma foto antes de escrever: o callback do contrato sincroniza todos os enums a cada escrita do `_mm`.
    """
    from . import spec as spec_mod

    legados = {}
    for papel in spec_mod.THICKNESS_FIELDS:
        if papel == 'espessura_folha':
            continue
        padrao = 6.0 if papel == 'espessura_fundo' else 15.0
        alvo = getattr(contrato, papel + '_mm', None)
        if alvo is None:
            continue
        if abs(float(alvo) - padrao) < 1e-9 and str(getattr(contrato, papel)) != str(int(padrao)):
            legados[papel] = float(getattr(contrato, papel))
    mudados = 0
    for papel, valor in legados.items():
        setattr(contrato, papel + '_mm', valor)
        mudados += 1
    return mudados


def migrar(cena=None):
    """Migra uma vez cada raiz com `exibicao_versao < VERSAO_ATUAL`; devolve quantas raízes mudaram.

    O contrato de chapas é migrado em todas as cenas do arquivo (não só na passada), com a mesma guarda: sem
    raiz para carimbar, o default do `_mm` é o que prova que o arquivo é antigo.
    """
    import bpy  # type: ignore

    from . import build

    padrao = preferencia()
    migrados = 0
    for raiz in list(bpy.data.objects):
        if not build.e_raiz(raiz):
            continue
        armario = getattr(raiz, 'btm_armario', None)
        if armario is None or armario.exibicao_versao >= VERSAO_ATUAL:
            continue
        if armario.exibicao_versao == 0:
            chapa = build.materiais(armario.acabamento).get('CHAPA')
            for filho in raiz.children:
                parte = getattr(filho, 'btm_armario_parte', None)
                if parte is None or parte.material or filho.type != 'MESH' or chapa is None:
                    continue
                if chapa.name not in [material.name for material in filho.data.materials
                                     if material is not None]:
                    filho.data.materials.append(chapa)
            armario.exibicao = padrao
        _migrar_espessuras(armario)
        armario.exibicao_versao = VERSAO_ATUAL
        migrados += 1
    for cena_atual in list(bpy.data.scenes):
        contrato = getattr(cena_atual, 'btm_armario_contrato', None)
        if contrato is not None:
            _migrar_espessuras_contrato(contrato)
    return migrados


def _avisar(texto):
    """Aviso único na barra de status das janelas abertas (sem janela, só o registro no console)."""
    import bpy  # type: ignore

    print(texto)
    gerenciador = getattr(bpy.context, 'window_manager', None)
    if gerenciador is None:
        return
    for janela in gerenciador.windows:
        try:
            janela.workspace.status_text_set(texto)
        except (AttributeError, RuntimeError):
            pass


@persistent
def _ao_carregar(_arquivo):
    """Arquivo aberto: migra as raízes pendentes e avisa uma vez."""
    import bpy  # type: ignore

    migrados = migrar(getattr(bpy.context, 'scene', None))
    if migrados:
        _avisar(tr("Textura padrão aplicada em {} armário(s)").format(migrados))


def register():
    import bpy  # type: ignore

    if _ao_carregar not in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.append(_ao_carregar)


def unregister():
    import bpy  # type: ignore

    if _ao_carregar in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.remove(_ao_carregar)
