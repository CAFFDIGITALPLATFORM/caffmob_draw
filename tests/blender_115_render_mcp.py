"""Render 4K, sol/céu e controle remoto do MCP (Leonardo, 2026-12-09, teste 115).

Rodar de tests/:
    blender --background --factory-startup --python-exit-code 1 --python tests/blender_115_render_mcp.py

Cobre os 3 itens da PR 2 (render/MCP):

- presets: cada um dos 6 presets aplica as settings pesquisadas (motor Cycles,
  amostras, limiar, denoise OIDN, bounces, caustics, resolução, saída PNG RGB
  8-bit, AgX/None/−0.3); 3D PROJECT tem os valores do Medium;
- sol/céu: hora do dia → elevação/azimute; preset aplica mundo Sky (Multiple
  Scattering) + luz Sun com rotação coerente com o céu; presets Golden Hour e
  Nublado aplicam aerossol/ângulo;
- controle remoto: toggle liga/desliga o servidor na porta, `tools/list` devolve
  as 14 ferramentas, `conexoes_ativas()` reflete um cliente conectado, o prompt
  direto executa código Python e JSON de ferramenta, e os operadores de janela
  falham com elegância sem viewport (headless).

Limites conhecidos: a abertura da janela nova e o desenho do painel/cabeçalho
não são exercitáveis headless (não há janela) — o teste cobre a falha elegante
do operador da janela e as funções por trás dos painéis; revelar o painel Sol e
Céu funciona mesmo sem janela (o Blender headless tem uma tela com View3D).
O dispositivo fica em CPU nesta VM (não há GPU): o preset não promete GPU sem
GPU disponível.
"""

import json
import math
import socket
import sys
import time
import traceback
from pathlib import Path

import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
import _blender_env as env  # noqa: E402,F401
from caffmob_draw import mcp_remote, render_presets, sol_ceu, viewport_icons  # noqa: E402
from caffmob_draw.mcp_server import ferramentas, instrucoes, servidor  # noqa: E402
from caffmob_draw.operators import walls as walls_ops  # noqa: E402
from caffmob_draw import ops as ops_mod  # noqa: E402

FAILURES = []


def check(name, ok, detail=""):
    print(("OK   " if ok else "FALHA ") + name, detail, flush=True)
    if not ok:
        FAILURES.append(name)


def perto(a, b, tol=1e-6):
    return abs(a - b) <= tol


def script():
    cena = bpy.context.scene

    # Registra só os módulos desta PR (+ walls, p/ o reuso do setup_world_lighting,
    # e ops, p/ o diálogo de rendering_settings). O `_blender_env` já registra o addon
    # inteiro (inclusive estes módulos, via `__init__.py`): o re-registro levanta
    # ValueError, que aqui só diz que já estavam registrados (mesmo padrão do 116).
    for modulo in (render_presets, sol_ceu, viewport_icons, mcp_remote, walls_ops, ops_mod):
        try:
            modulo.register()
        except ValueError:
            pass
        except Exception as exc:  # noqa: BLE001
            check(f"registrar {modulo.__name__}", False, f"{type(exc).__name__}: {exc}")
            return
    check("registrar os módulos da PR", True)

    # Classes e operadores registrados -------------------------------------------------
    check("painel Sol e Céu registrado", hasattr(bpy.types, 'CAFFMOB_PT_sol_ceu'))
    check("painel Controle Remoto registrado", hasattr(bpy.types, 'CAFFMOB_PT_mcp_remote'))
    for nome_op in ('aplicar_preset_render', 'aplicar_sol_ceu', 'sol_ceu_hora',
                    'mostrar_painel_sol_ceu', 'mcp_prompt_executar', 'mcp_remote_window'):
        check(f"operador caffmob.{nome_op} registrado",
              hasattr(bpy.ops.caffmob, nome_op))
    check("operador caffmob.rendering_settings registrado",
          hasattr(bpy.ops.caffmob, 'rendering_settings'))
    check("operador caffmob_walls.setup_world_lighting registrado",
          hasattr(bpy.ops.caffmob_walls, 'setup_world_lighting'))

    # Presets de render -----------------------------------------------------------------
    esperados = {
        'LOW': dict(amostras=64, limiar=0.05, res=(1920, 1080), porc=50,
                    qualidade='FAST', bounces=(8, 2, 2, 8), fast_gi=True),
        'ULTRA_FAST': dict(amostras=128, limiar=0.03, res=(3840, 2160), porc=100,
                           qualidade='HIGH', bounces=(8, 4, 2, 8), fast_gi=False),
        'MEDIUM': dict(amostras=256, limiar=0.02, res=(3840, 2160), porc=100,
                       qualidade='HIGH', bounces=(12, 4, 3, 12), fast_gi=False),
        '3D_PROJECT': dict(amostras=256, limiar=0.02, res=(3840, 2160), porc=100,
                           qualidade='HIGH', bounces=(12, 4, 3, 12), fast_gi=False),
        'ULTRA': dict(amostras=512, limiar=0.01, res=(3840, 2160), porc=100,
                      qualidade='HIGH', bounces=(12, 6, 4, 12), fast_gi=False),
        'CINEMATIC': dict(amostras=1024, limiar=0.01, res=(3840, 2160), porc=100,
                          qualidade='HIGH', bounces=(12, 8, 4, 12), fast_gi=False),
    }
    for nome, esp in esperados.items():
        cena.render.engine = 'BLENDER_EEVEE'  # o preset tem que trazer p/ Cycles
        try:
            resumo = render_presets.aplicar_preset(cena, nome)
        except Exception as exc:  # noqa: BLE001
            check(f"preset {nome} aplica sem erro", False, f"{type(exc).__name__}: {exc}")
            continue
        cyc = cena.cycles
        ok = (cena.render.engine == 'CYCLES'
              and cyc.samples == esp['amostras']
              and perto(cyc.adaptive_threshold, esp['limiar'])
              and cyc.use_adaptive_sampling and cyc.adaptive_min_samples == 0
              and cyc.use_denoising and cyc.denoiser == 'OPENIMAGEDENOISE'
              and cyc.denoising_input_passes == 'RGB_ALBEDO_NORMAL'
              and cyc.denoising_prefilter == 'ACCURATE'
              and cyc.denoising_quality == esp['qualidade']
              and (cyc.max_bounces, cyc.diffuse_bounces, cyc.glossy_bounces,
                   cyc.transmission_bounces) == esp['bounces']
              and not cyc.caustics_reflective and not cyc.caustics_refractive
              and cyc.use_fast_gi == esp['fast_gi']
              and perto(cyc.sample_clamp_indirect, 5.0) and perto(cyc.blur_glossy, 1.0)
              and cyc.use_light_tree and not cena.render.use_persistent_data
              and cena.render.use_texture_cache
              and (cena.render.resolution_x, cena.render.resolution_y) == esp['res']
              and cena.render.resolution_percentage == esp['porc']
              and cena.render.image_settings.file_format == 'PNG'
              and cena.render.image_settings.color_mode == 'RGB'
              and cena.render.image_settings.color_depth == '8'
              and cena.render.image_settings.compression == 90
              and cena.view_settings.view_transform == 'AgX'
              and cena.view_settings.look == 'None'
              and perto(cena.view_settings.exposure, -0.3)
              and cyc.preview_samples == 64
              and perto(cyc.preview_adaptive_threshold, 0.1)
              and not cyc.use_preview_denoising
              and resumo['preset'] == nome)
        check(f"preset {nome} aplica as settings pesquisadas", ok,
              f"motor={cena.render.engine} amostras={cyc.samples} "
              f"res={cena.render.resolution_x}x{cena.render.resolution_y} "
              f"dispositivo={cyc.device}")
        # Sem GPU nesta VM, o preset fica no CPU sem erro (não promete GPU).
        check(f"preset {nome} sem GPU fica no CPU", cyc.device == 'CPU', cyc.device)

    # 3D PROJECT = Medium (escolha documentada no módulo).
    resumo_medium = render_presets.aplicar_preset(cena, 'MEDIUM')
    chaves = ('amostras', 'limiar', 'resolucao', 'denoise', 'bounces')
    valores_medium = tuple(resumo_medium[k] for k in chaves)
    resumo_projeto = render_presets.aplicar_preset(cena, '3D_PROJECT')
    check("3D PROJECT usa os valores do Medium",
          tuple(resumo_projeto[k] for k in chaves) == valores_medium,
          str(valores_medium))

    # Nome desconhecido é recusado.
    try:
        render_presets.aplicar_preset(cena, 'INEXISTENTE')
        check("preset desconhecido é recusado", False, "não levantou erro")
    except ValueError:
        check("preset desconhecido é recusado", True)

    # O operador do preset aplica (via bpy.ops) e o diálogo aplica via update.
    resultado = bpy.ops.caffmob.aplicar_preset_render(preset='LOW')
    check("operador aplicar_preset_render executa",
          resultado == {'FINISHED'} and cena.cycles.samples == 64,
          f"{resultado} amostras={cena.cycles.samples}")
    resultado = bpy.ops.caffmob.rendering_settings(preset='ULTRA')
    check("diálogo rendering_settings aplica o preset no update",
          resultado == {'FINISHED'} and cena.cycles.samples == 512,
          f"{resultado} amostras={cena.cycles.samples}")

    # Sol e céu ------------------------------------------------------------------------
    for hora, elev_esp, azim_esp in ((6.0, 0.0, 90.0), (12.0, 65.0, 180.0),
                                     (18.0, 0.0, 270.0)):
        elev, azim = sol_ceu.hora_para_sol(hora)
        check(f"hora {hora:.0f}h → elevação {elev_esp:.0f}° e azimute {azim_esp:.0f}°",
              perto(math.degrees(elev), elev_esp, 0.01)
              and perto(math.degrees(azim), azim_esp, 0.01),
              f"elev={math.degrees(elev):.2f} azim={math.degrees(azim):.2f}")

    resumo_ceu = sol_ceu.aplicar_preset_ceu(cena, 'MEIO_DIA')
    check("preset MEIO_DIA usa o setup_world_lighting",
          resumo_ceu['usou_setup_world_lighting'] is True)
    mundo = cena.world
    no_ceu = next((n for n in mundo.node_tree.nodes
                   if n.bl_idname == 'ShaderNodeTexSky'), None)
    check("mundo Sky criado (Multiple Scattering)",
          no_ceu is not None and no_ceu.sky_type == 'MULTIPLE_SCATTERING',
          getattr(no_ceu, 'sky_type', None))
    check("nó Sky com elevação 60° e rotação 180°",
          no_ceu is not None and perto(math.degrees(no_ceu.sun_elevation), 60.0, 0.01)
          and perto(math.degrees(no_ceu.sun_rotation), 180.0, 0.01),
          f"elev={math.degrees(no_ceu.sun_elevation):.2f} "
          f"rot={math.degrees(no_ceu.sun_rotation):.2f}" if no_ceu else "")
    sol = cena.objects.get(sol_ceu.NOME_SOL)
    check("luz Sun criada", sol is not None and sol.type == 'LIGHT'
          and sol.data.type == 'SUN')
    if sol is not None:
        check("luz Sun com força 5 e ângulo 0.526°",
              perto(sol.data.energy, 5.0) and perto(math.degrees(sol.data.angle), 0.526, 0.01),
              f"energia={sol.data.energy} ângulo={math.degrees(sol.data.angle):.3f}")
        bpy.context.view_layer.update()
        esperado_dir = -sol_ceu.direcao_sol(math.radians(60.0), math.radians(180.0))
        real_dir = sol.matrix_world.to_quaternion() @ Vector((0, 0, -1))
        check("luz Sun aponta na direção do céu",
              (real_dir - esperado_dir).length < 1e-4,
              f"real={tuple(round(v, 4) for v in real_dir)} "
              f"esperado={tuple(round(v, 4) for v in esperado_dir)}")

    sol_ceu.aplicar_preset_ceu(cena, 'GOLDEN_HOUR')
    no_ceu = next((n for n in mundo.node_tree.nodes
                   if n.bl_idname == 'ShaderNodeTexSky'), None)
    check("Golden Hour: elevação 12° e aerossol 3.0",
          no_ceu is not None and perto(math.degrees(no_ceu.sun_elevation), 12.0, 0.01)
          and perto(no_ceu.aerosol_density, 3.0),
          f"elev={math.degrees(no_ceu.sun_elevation):.2f}" if no_ceu else "")
    sol_ceu.aplicar_preset_ceu(cena, 'NUBLADO')
    no_ceu = next((n for n in mundo.node_tree.nodes
                   if n.bl_idname == 'ShaderNodeTexSky'), None)
    check("Nublado: aerossol 9.0 e ângulo do sol 5°",
          no_ceu is not None and perto(no_ceu.aerosol_density, 9.0)
          and perto(math.degrees(cena.objects[sol_ceu.NOME_SOL].data.angle), 5.0, 0.01))

    # Hora do dia via operador: 8h move o sol p/ ~32.5° e azimute 120°.
    props = cena.caffmob_sol_ceu
    props.hora = 8.0
    resultado = bpy.ops.caffmob.sol_ceu_hora()
    check("operador hora do dia aplica 8h",
          resultado == {'FINISHED'} and perto(math.degrees(props.elevacao), 32.5, 0.01)
          and perto(math.degrees(props.azimute), 120.0, 0.01),
          f"{resultado} elev={math.degrees(props.elevacao):.2f} "
          f"azim={math.degrees(props.azimute):.2f}")
    resultado = bpy.ops.caffmob.aplicar_sol_ceu(preset='POR_DO_SOL')
    check("operador aplicar_sol_ceu com preset Pôr do sol",
          resultado == {'FINISHED'} and perto(math.degrees(props.elevacao), 3.0, 0.01),
          f"{resultado} elev={math.degrees(props.elevacao):.2f}")
    try:
        sol_ceu.aplicar_preset_ceu(cena, 'INEXISTENTE')
        check("preset de céu desconhecido é recusado", False, "não levantou erro")
    except ValueError:
        check("preset de céu desconhecido é recusado", True)

    # Sem janela (headless) o Blender ainda tem uma tela com área View3D: o
    # operador revela o painel nela e devolve FINISHED, sem erro. A troca de aba
    # em si não é verificável headless: a região UI devolve "UNSUPPORTED" sem
    # janela real — só vale a verificação ao vivo.
    resultado = bpy.ops.caffmob.mostrar_painel_sol_ceu()
    area_3d = next((a for a in bpy.context.screen.areas if a.type == 'VIEW_3D'), None)
    check("mostrar painel sem janela executa sem erro",
          resultado == {'FINISHED'} and area_3d is not None
          and area_3d.spaces.active.show_region_ui,
          f"{resultado} show_region_ui="
          f"{area_3d.spaces.active.show_region_ui if area_3d else None}")
    resultado = bpy.ops.caffmob.mcp_remote_window()
    check("abrir janela remota sem viewport é CANCELLED sem erro",
          resultado == {'CANCELLED'}, str(resultado))

    # MCP: catálogo, toggle, conexão ativa, prompt direto --------------------------------
    catalogo = ferramentas.listar()["tools"]
    check("catálogo MCP tem as 14 ferramentas", len(catalogo) == 14, str(len(catalogo)))
    nomes = {f["name"] for f in catalogo}
    check("catálogo MCP tem os nomes esperados",
          nomes == {'criar_parede', 'editar_parede', 'listar_paredes', 'inserir_porta',
                    'inserir_janela', 'arrastar_porta', 'inverter_sentido_porta',
                    'listar_aberturas', 'listar_materiais', 'ler_material',
                    'aplicar_material', 'listar_armarios', 'listar_modelos_armario',
                    'inserir_armario'},
          str(sorted(nomes)))

    porta = instrucoes.escolher_porta_livre(preferida=19877)
    check("porta livre escolhida", 1024 <= porta <= 65535, str(porta))
    try:
        servidor.iniciar(porta)
    except Exception as exc:  # noqa: BLE001
        check("servidor MCP liga na porta", False, f"{type(exc).__name__}: {exc}")
        return
    check("servidor MCP ligado", servidor.esta_ativo()
          and servidor.porta_ativa() == porta, str(servidor.porta_ativa()))
    check("conexoes_ativas() vazia sem cliente", servidor.conexoes_ativas() == [])

    cliente = socket.create_connection(("127.0.0.1", porta), timeout=5.0)
    cliente.settimeout(5.0)

    def _pedido(mensagem):
        """Envia um pedido, drena a fila no principal e lê a resposta."""
        cliente.sendall(json.dumps(mensagem).encode() + b"\0")
        time.sleep(0.2)
        servidor._SERVIDOR.bombear()
        dados = b""
        while not dados.endswith(b"\0"):
            parte = cliente.recv(65536)
            if not parte:
                break
            dados += parte
        return json.loads(dados[:-1])

    try:
        resposta = _pedido({"type": "tools/list"})
        check("tools/list pelo socket devolve as 14 ferramentas",
              resposta.get("status") == "ok"
              and len(resposta.get("result", {}).get("tools", [])) == 14,
              str(resposta.get("status")))
        conexoes = servidor.conexoes_ativas()
        check("conexoes_ativas() reflete o cliente conectado",
              len(conexoes) == 1 and conexoes[0]["endereco"].startswith("127.0.0.1:")
              and conexoes[0]["desde"], str(conexoes))
        resposta = _pedido({"type": "tools/call", "name": "listar_paredes",
                            "arguments": {}})
        check("tools/call listar_paredes funciona",
              resposta.get("status") == "ok", str(resposta.get("status")))
    finally:
        cliente.close()
    for _tentativa in range(40):
        if servidor.conexoes_ativas() == []:
            break
        time.sleep(0.05)
    check("conexoes_ativas() vazia depois do cliente fechar",
          servidor.conexoes_ativas() == [], str(servidor.conexoes_ativas()))

    # Prompt direto (função + operador).
    cena.caffmob_mcp_prompt_modo = 'PYTHON'
    cena.caffmob_mcp_prompt = "result = 40 + 2"
    ok, texto = mcp_remote.executar_prompt(cena)
    check("prompt direto Python executa e devolve 42", ok and "42" in texto, texto[:80])
    resultado = bpy.ops.caffmob.mcp_prompt_executar()
    check("operador do prompt direto guarda o resultado",
          resultado == {'FINISHED'} and "42" in cena.caffmob_mcp_prompt_resultado,
          f"{resultado} {cena.caffmob_mcp_prompt_resultado[:40]}")
    cena.caffmob_mcp_prompt_modo = 'FERRAMENTA'
    cena.caffmob_mcp_prompt = '{"name": "listar_paredes", "arguments": {}}'
    ok, texto = mcp_remote.executar_prompt(cena)
    check("prompt direto JSON chama a ferramenta", ok and "ok" in texto, texto[:80])
    cena.caffmob_mcp_prompt = '{"name": "listar_paredes"'
    ok, texto = mcp_remote.executar_prompt(cena)
    check("prompt direto com JSON inválido é recusado com texto",
          not ok and "JSON inválido" in texto, texto[:80])
    cena.caffmob_mcp_prompt = '{"name": "ferramenta_que_nao_existe", "arguments": {}}'
    ok, texto = mcp_remote.executar_prompt(cena)
    check("prompt direto com ferramenta desconhecida é recusado",
          not ok and "desconhecida" in texto, texto[:120])
    cena.caffmob_mcp_prompt = ""
    ok, texto = mcp_remote.executar_prompt(cena)
    check("prompt direto vazio é recusado", not ok, texto[:80])

    servidor.parar()
    check("toggle desliga o servidor", not servidor.esta_ativo()
          and servidor.porta_ativa() is None)
    check("conexoes_ativas() vazia com o servidor desligado",
          servidor.conexoes_ativas() == [])

    # Deixa a cena como o addon a deixaria: Cycles.
    cena.render.engine = 'CYCLES'


if __name__ == "__main__":
    try:
        script()
    except Exception:
        traceback.print_exc()
        FAILURES.append("exceção")
    print(("FALHAS: " + ", ".join(FAILURES)) if FAILURES else "TESTE 115 OK")
    raise SystemExit(1 if FAILURES else 0)
