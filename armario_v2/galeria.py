"""Galeria -> construtor novo (spec, blocos 1 a 9).

A aba GALERIA desenha as bibliotecas herdadas (frameless, face frame, closets): o módulo sai da cena com o padrão
da construção antiga. Este módulo vigia a cena e, quando aparece um módulo novo vindo delas, roda a mesma conversão
do botão "Gerar pelo motor novo" -- sem o usuário ter de converter nada à mão.

A vigilância é um `bpy.app.timers` de meio segundo:

* só converte o que **apareceu depois** do início da sessão de trabalho (o que já estava na cena fica como está);
* espera o modal de posicionamento terminar (não converte com a peça ainda na mão do mouse);
* converte **um por vez**, para a interface não travar quando o usuário insere vários seguidos;
* módulo que a conversão recusa entra numa lista de falhas e não é tentado de novo (sem laço de erro).

O que desliga tudo é a preferência `converter_galeria_em_v2` (ligada de fábrica) -- a galeria é herdada, então o
padrão novo é o construtor v2.
"""

import bpy  # type: ignore

# Quanto tempo (em tiques de meio segundo) o módulo novo espera antes de ser convertido: dá tempo de o modal de
# posicionamento fechar e de o operador de inserção gravar as dimensões escolhidas.
ESPERA_TIQUES = 3

INTERVALO = 0.5             # segundos

_conhecidos = set()         # nomes que já estavam na cena quando a vigilância começou
_vistos = {}                # nome -> tiques seguidos visto na cena
_falhas = set()             # nomes que a conversão já recusou
_arquivo = [None]           # caminho do arquivo da vigilância atual (para recomeçar ao trocar de arquivo)


# Preferência -------------------------------------------------------------------------------------------------------
def preferencia_ligada():
    """A preferência do addon que liga a conversão automática da galeria (padrão: ligada)."""
    try:
        addon = bpy.context.preferences.addons.get(__package__.rsplit('.', 1)[0])
    except Exception:
        return True
    return bool(getattr(getattr(addon, 'preferences', None), 'converter_galeria_em_v2', True))


# Reconhecimento ----------------------------------------------------------------------------------------------------
def modulo_antigo(obj):
    """Raiz do módulo de biblioteca que `obj` representa, ou `None` quando não é módulo antigo."""
    if obj is None or getattr(obj, 'type', '') != 'MESH':
        return None
    from ..selection import classify
    from . import ops
    from .ponte import BIBLIOTECAS
    raiz, biblioteca = classify.module_root(obj)
    if raiz is None or biblioteca not in BIBLIOTECAS:
        return None
    return None if ops.e_raiz(raiz) else raiz


def modal_rodando():
    """Verdadeiro enquanto o módulo não pode ser convertido: modal aberto ou editor de armário em uso."""
    try:
        for janela in bpy.context.window_manager.windows:
            if getattr(janela, 'modal_operators', None):
                return True
    except Exception:
        return True
    try:                                                        # editor de armário antigo aberto: não mexer
        from ..cabinet_editor import props as editor_props
        if editor_props.session() is not None:
            return True
    except Exception:
        pass
    return False


def pendentes(scene=None):
    """Módulos antigos que apareceram nesta sessão e ainda não foram convertidos."""
    cena = scene or getattr(bpy.context, 'scene', None)
    if cena is None:
        return []
    itens = []
    for obj in cena.objects:
        if obj.name in _conhecidos or obj.name in _falhas:
            continue
        try:
            if getattr(obj, 'hide_viewport', False) or obj.hide_get():
                continue
            raiz = modulo_antigo(obj)
        except ReferenceError:                                  # objeto apagado no meio da leitura
            continue
        if raiz is not None and raiz.name not in _falhas and raiz not in itens:
            itens.append(raiz)
    return itens


# Conversão ---------------------------------------------------------------------------------------------------------
def converter(context, modulo):
    """Converte um módulo pelo motor novo; devolve `(raiz, avisos)` como `ponte.gerar_do_modulo`."""
    from . import ponte
    try:
        return ponte.gerar_do_modulo(context, modulo)
    except Exception as exc:                                    # nunca derruba a galeria por causa da conversão
        return None, [f"Galeria: não converti '{getattr(modulo, 'name', '?')}': {exc}"]


def converter_modulo(context, modulo):
    """Converte um módulo escolhido à mão e devolve os avisos (usado pela aba GALERIA)."""
    raiz, avisos = converter(context, modulo)
    if raiz is None:
        _falhas.add(getattr(modulo, 'name', ''))
    elif hasattr(modulo, 'name'):
        _conhecidos.add(modulo.name)
    return avisos


def converter_visiveis(context):
    """Converte todos os módulos antigos da cena (mesmo os que já estavam) e devolve `(feitos, avisos)`."""
    cena = getattr(context, 'scene', None)
    feitos, avisos = 0, []
    if cena is None:
        return feitos, avisos
    # Pelos nomes: converter mexe na cena (o módulo é ocultado e o armário v2 nasce), então as referências da
    # primeira leitura deixam de valer no meio do caminho. Cada raiz entra uma vez só: as peças do módulo apontam
    # todas para a mesma raiz.
    alvos, vistos = [], set()
    for nome in [obj.name for obj in cena.objects]:
        obj = cena.objects.get(nome)
        if obj is None:
            continue
        try:
            raiz = modulo_antigo(obj)
        except ReferenceError:                                  # objeto apagado por uma conversão anterior
            continue
        if raiz is None or raiz.name in _falhas or raiz.name in vistos:
            continue
        vistos.add(raiz.name)
        alvos.append(raiz.name)
    for nome in alvos:
        raiz = cena.objects.get(nome)
        if raiz is None:
            continue
        nova, recados = converter(context, raiz)
        avisos.extend(recados)
        if nova is None:
            _falhas.add(raiz.name)
        else:
            feitos += 1
            _conhecidos.add(raiz.name)
    return feitos, avisos


# Vigilância --------------------------------------------------------------------------------------------------------
def _recomecar():
    """Marca como conhecido tudo o que já está na cena: só o que aparecer daqui para frente é convertido."""
    _conhecidos.clear()
    _vistos.clear()
    cena = getattr(bpy.context, 'scene', None)
    if cena is not None:
        _conhecidos.update(obj.name for obj in cena.objects)


def _tick():
    """Tique da vigilância; devolve o intervalo até o próximo."""
    try:
        arquivo = getattr(bpy.data, 'filepath', '')
        if arquivo != _arquivo[0]:
            _arquivo[0] = arquivo
            _falhas.clear()
            _recomecar()
            return INTERVALO
        if not preferencia_ligada() or modal_rodando():
            _vistos.clear()                                     # a espera recomeça quando o modal fechar
            return INTERVALO
        contexto = bpy.context
        if getattr(contexto, 'scene', None) is None:
            return INTERVALO
        for modulo in pendentes(contexto.scene):
            tiques = _vistos.get(modulo.name, 0) + 1
            _vistos[modulo.name] = tiques
            if tiques < ESPERA_TIQUES:
                continue
            _vistos.pop(modulo.name, None)
            nova, avisos = converter(contexto, modulo)
            for aviso in avisos:
                print(f"[CAFFMob] {aviso}")
            if nova is None:
                _falhas.add(modulo.name)
            else:
                _conhecidos.add(modulo.name)
            return INTERVALO                                    # um por tique: não trava a interface
    except Exception as exc:                                    # a vigilância nunca pode derrubar o Blender
        print(f"[CAFFMob] galeria: {exc}")
    return INTERVALO


def esta_vigiando():
    """Verdadeiro quando o tique da vigilância está registrado (para a interface e para os testes)."""
    try:
        return bpy.app.timers.is_registered(_tick)
    except Exception:
        return False


# Operador da aba GALERIA -------------------------------------------------------------------------------------------
class BTM_OT_ArmarioV2GaleriaConverter(bpy.types.Operator):
    """Converte para o construtor novo os módulos da galeria: os que acabaram de ser inseridos ou todos os da cena"""

    bl_idname = "caffmob.armario_v2_galeria_converter"
    bl_label = "Converter módulos da galeria"
    bl_options = {'REGISTER', 'UNDO'}

    alvo: bpy.props.EnumProperty(
        name="Módulos",
        items=[('NOVOS', "Inseridos agora", "Só os módulos que chegaram à cena depois que o arquivo abriu"),
               ('SELECAO', "Selecionado", "O módulo de biblioteca que está selecionado"),
               ('TODOS', "Todos da cena", "Todos os módulos de biblioteca ainda na construção antiga")],
        default='NOVOS',
    )  # type: ignore

    @classmethod
    def poll(cls, context):
        if getattr(context, 'scene', None) is None:
            return False
        return True

    def execute(self, context):
        feitos, avisos = 0, []
        if self.alvo == 'TODOS':
            feitos, avisos = converter_visiveis(context)
        elif self.alvo == 'SELECAO':
            from . import ponte
            modulo = ponte.modulo_da_selecao(context)
            if modulo is None:
                self.report({'WARNING'}, "Selecione um módulo de biblioteca")
                return {'CANCELLED'}
            if converter(context, modulo)[0] is None:
                self.report({'WARNING'}, f"Não converti '{modulo.name}'")
                return {'CANCELLED'}
            feitos = 1
        else:
            for nome in [m.name for m in pendentes(getattr(context, 'scene', None))]:
                cena = getattr(context, 'scene', None)
                modulo = cena.objects.get(nome) if cena is not None else None
                if modulo is None:
                    continue
                nova, recados = converter(context, modulo)
                avisos.extend(recados)
                if nova is None:
                    _falhas.add(modulo.name)
                else:
                    feitos += 1
                    _conhecidos.add(modulo.name)
        for aviso in avisos:
            self.report({'WARNING'}, aviso)
        if not feitos:
            self.report({'INFO'}, "Nenhum módulo da galeria para converter")
            return {'CANCELLED'}
        self.report({'INFO'}, f"{feitos} módulo(s) agora no construtor novo")
        return {'FINISHED'}


_CLASSES = (BTM_OT_ArmarioV2GaleriaConverter,)


def register():
    for cls in _CLASSES:
        bpy.utils.register_class(cls)
    _arquivo[0] = getattr(bpy.data, 'filepath', '')
    _recomecar()
    if not esta_vigiando():
        bpy.app.timers.register(_tick, first_interval=1.0, persistent=True)


def unregister():
    if esta_vigiando():
        bpy.app.timers.unregister(_tick)
    for cls in reversed(_CLASSES):
        bpy.utils.unregister_class(cls)
    _conhecidos.clear()
    _vistos.clear()
    _falhas.clear()

