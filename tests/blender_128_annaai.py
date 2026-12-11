"""AnnaAi + janela Controle Remoto no design da Biblioteca (Leonardo, 2026-12-11, teste 128).

Rodar de tests/:
    blender --background --factory-startup --python-exit-code 1 --python tests/blender_128_annaai.py

Cobre:
- operadores e preferências registrados (chave mascarada, subtype PASSWORD);
- layout com medição real (blf): centro ocupado por cartões, texto dentro da
  largura — o conserto do bug do print (centro vazio, texto cortado);
- conversa de ponta a ponta com o modelo mockado: pergunta → ferramenta de
  leitura automática → resposta; alteração para na confirmação e só executa
  depois do confirmar (parede criada de verdade);
- sem chave, enviar é recusado com explicação (sem erro cru);
- salvar chave grava na preferência e não vaza no aviso;
- operadores de janela falham com elegância sem janela (headless).

Limites: abertura real da janela, desenho GPU e clique/digitação no modal só
fecham na UI real (headless não tem janela); a prova visual sai do render
offscreen das duas telas.
"""

import sys
import time
import types
from pathlib import Path

import bpy

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
import _blender_env as env  # noqa: E402,F401
from caffmob_draw import mcp_remote  # noqa: E402
from caffmob_draw.annaai import cliente, janela, layout  # noqa: E402
from caffmob_draw.library_panel import draw_kit  # noqa: E402

FAILURES = []


def check(name, ok, detail=""):
    print(("OK   " if ok else "FALHA ") + name, detail, flush=True)
    if not ok:
        FAILURES.append(name)


class PrefsFalsas:
    """Preferências de mentira: o pacote registrado direto não entra em preferences.addons."""

    def __init__(self):
        self.mcp_server_ativo = False
        self.mcp_server_porta = 9877
        self.annaai_provedor = 'ollama'
        self.annaai_modelo = ''
        self.annaai_chave_openai = ''
        self.annaai_chave_anthropic = ''
        self.annaai_chave_gemini = ''
        self.annaai_chave_openrouter = ''
        self.annaai_chave_groq = ''
        self.annaai_chave_compativel = ''
        self.annaai_base_url = ''
        self.annaai_usar_litellm = False


def esperar(context, condicao, timeout=10.0):
    """Processa a fila da thread até a condição valer (o timer do modal faria isso)."""
    fim = time.time() + timeout
    while time.time() < fim:
        janela._processar_fila(context)
        if condicao():
            return True
        time.sleep(0.02)
    return condicao()


def script():
    context = bpy.context
    env.clean_scene()

    # Registro ---------------------------------------------------------------------------------
    for nome_op in ('annaai_window', 'annaai_enviar', 'annaai_confirmar', 'annaai_recusar',
                    'mcp_remote_window'):
        check(f"operador caffmob.{nome_op} registrado", hasattr(bpy.ops.caffmob, nome_op))
    check("modal da janela registrado", hasattr(bpy.ops.caffmob_draw, 'janela_agente_modal'))

    import caffmob_draw as addon
    propriedades = addon.BTM_AddonPreferences.bl_rna.properties
    for campo in ('annaai_provedor', 'annaai_modelo', 'annaai_chave_openai',
                  'annaai_chave_anthropic', 'annaai_chave_gemini', 'annaai_usar_litellm'):
        check(f"preferência {campo} existe", campo in propriedades)
    check("chave mascarada (subtype PASSWORD)",
          propriedades['annaai_chave_openai'].subtype == 'PASSWORD',
          propriedades['annaai_chave_openai'].subtype)

    # Layout com medição real ------------------------------------------------------------------
    prefs = PrefsFalsas()
    prefs.annaai_provedor = 'openai'   # sem chave: prova também o cartão Como conectar
    janela._prefs = lambda _context: prefs
    dados = janela._dados(context)
    for aba in ("mcp", "annaai"):
        dados["aba"] = aba
        elementos, _rolagem = layout.montar(1280, 800, 1.0, dados, draw_kit.width_of)
        cartoes = [e for e in elementos if e["tipo"] == "cartao"]
        check(f"aba {aba}: centro ocupado por cartões", len(cartoes) >= 2,
              f"{len(cartoes)} cartões")
        fora = [e["id"] for e in elementos if e["x"] < 0 or e["x"] + e["w"] > 1280.5]
        check(f"aba {aba}: nada fora da janela", not fora, str(fora[:3]))
        cortado = [e["id"] for e in elementos if e["tipo"] == "texto"
                   for linha in e["linhas"]
                   if draw_kit.width_of(linha, e["tamanho"]) > e["w"] + 0.5]
        check(f"aba {aba}: nenhum texto cortado", not cortado, str(cortado[:3]))

    # Janela sem janela (headless): falha elegante, sem exceção --------------------------------
    resultado = bpy.ops.caffmob.annaai_window()
    check("abrir AnnaAi headless não quebra", resultado in ({'FINISHED'}, {'CANCELLED'}),
          str(resultado))
    resultado = bpy.ops.caffmob.mcp_remote_window()
    check("abrir Controle Remoto headless não quebra",
          resultado in ({'FINISHED'}, {'CANCELLED'}), str(resultado))

    # Conversa com modelo mockado --------------------------------------------------------------
    roteiro = [
        cliente.Resposta("", [cliente.ChamadaFerramenta("c1", "listar_paredes", {})]),
        cliente.Resposta("A cena tem as paredes listadas."),
        cliente.Resposta("Vou criar a parede.",
                         [cliente.ChamadaFerramenta(
                             "c2", "criar_parede",
                             {"comprimento_mm": 3000, "altura_mm": 2600})]),
        cliente.Resposta("Parede de 3000 mm criada."),
    ]
    chamadas_modelo = []

    def completion_falso(modelo, mensagens, ferramentas=None, chave=None, base_url=None,
                         usar_litellm=True, **_kw):
        chamadas_modelo.append(modelo)
        return roteiro.pop(0)

    cliente_original = cliente.completion
    cliente.completion = completion_falso
    try:
        estado = janela.estado()
        estado.limpar_conversa()
        janela._CONVERSA = None

        # Sem chave (OpenAI): recusa com explicação, sem chamar o modelo.
        prefs.annaai_provedor = 'openai'
        estado.pergunta_texto = "Quais paredes tem?"
        check("sem chave, enviar é recusado", not janela.enviar_pergunta(context))
        check("sem chave, aviso explica como conectar", "chave" in estado.aviso, estado.aviso)
        check("sem chave, modelo não foi chamado", not chamadas_modelo)

        # Salvar chave grava e não vaza.
        estado.chave_texto = "sk-teste-9876"
        check("salvar chave", janela.salvar_chave(context))
        check("chave gravada na preferência", prefs.annaai_chave_openai == "sk-teste-9876")
        check("chave não vaza no aviso", "sk-teste-9876" not in estado.aviso)

        # Leitura automática: pergunta → listar_paredes → resposta.
        estado.pergunta_texto = "Quais paredes tem no projeto?"
        check("enviar pergunta", janela.enviar_pergunta(context))
        check("resposta do modelo processada",
              esperar(context, lambda: any("paredes listadas" in b["texto"]
                                           for b in estado.bolhas)))
        textos = [b["texto"] for b in estado.bolhas]
        check("bolha da resposta na tela", any("paredes listadas" in t for t in textos),
              str(textos))
        check("ferramenta de leitura registrada", any("listar_paredes" in t for t in textos))

        # Alteração: para na confirmação; parede só existe depois do confirmar.
        paredes_antes = len([o for o in context.scene.objects if o.get('IS_WALL_BP')])
        estado.pergunta_texto = "Crie uma parede de 3000 mm"
        check("enviar pedido de alteração", janela.enviar_pergunta(context))
        check("pedido processado", esperar(context, lambda: estado.pendente is not None))
        check("confirmação pendente na tela", estado.pendente is not None,
              str(estado.pendente))
        paredes_meio = len([o for o in context.scene.objects if o.get('IS_WALL_BP')])
        check("nada executou antes de confirmar", paredes_meio == paredes_antes,
              f"{paredes_antes} -> {paredes_meio}")
        check("confirmar executa", janela.confirmar_acao(context))
        paredes_depois = len([o for o in context.scene.objects if o.get('IS_WALL_BP')])
        check("parede criada depois do confirmar", paredes_depois == paredes_antes + 1,
              f"{paredes_antes} -> {paredes_depois}")
        check("resposta final processada",
              esperar(context, lambda: any("3000 mm criada" in b["texto"]
                                           for b in estado.bolhas)))
        textos = [b["texto"] for b in estado.bolhas]
        check("bolha final na tela", any("3000 mm criada" in t for t in textos), str(textos))
    finally:
        cliente.completion = cliente_original

    # Prompt direto continua funcionando pelo caminho antigo ------------------------------------
    cena = context.scene
    cena.caffmob_mcp_prompt = "print('annaai-128')"
    cena.caffmob_mcp_prompt_modo = 'PYTHON'
    ok, texto = mcp_remote.executar_prompt(cena)
    check("prompt direto executa", ok and "annaai-128" in texto, texto[:80])

    print(f"128: {len(FAILURES)} falha(s): {FAILURES}", flush=True)
    if FAILURES:
        raise SystemExit(1)


script()
