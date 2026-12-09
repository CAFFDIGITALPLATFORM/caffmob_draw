"""Presets de render (Leonardo, 2026-12-09; teste 115).

Os valores vêm da pesquisa "Blender Cycles — Fast, High-Quality 4K Still Renders"
(`~/workspace/research_notes/blender-cycles-4k-fast-render-presets-20261209-1359/report.md`,
§1.5/§1.6, §2): a tabela de tiers é SÍNTESE da pesquisa (iRender, TURNA, Arshvista,
Manual do Blender, SkillSafe) — o Blender não tem preset nativo low/medium/high/ultra,
só os presets de Light Paths. Cada valor abaixo cita a origem no comentário da tabela.

Mapeamento dos 6 nomes do Leonardo para os 5 tiers pesquisados:

- LOW DEFINITION → Draft/Preview (pesquisa §1.6)
- ULTRA HIGH DEFINITION FAST → Low/Fast
- MEDIUM DEFINITION → Medium
- ULTRA HIGH DEFINITION → High
- CINEMATIC → Ultra/Cinematic
- 3D PROJECT → usa os valores do Medium (256/0.02/4K): é o tier "Default 4K" da
  pesquisa, o uso geral equilibrado; o High é para finais limpos (vidro/tecido em
  close) e o Cinematic para qualidade máxima. Escolha documentada no relatório.

Comum a todos os tiers (pesquisa §1.5): GPU Compute quando há GPU disponível
(senão CPU, sem erro), Persistent Data off, Texture Cache on (5.2+), Light Tree on,
Indirect clamp 5.0 (faixa pesquisada 1–5), Filter Glossy 1.0, Min Samples 0.
Saída: PNG RGB 8-bit, compressão 90 (lossless; a pesquisa recomenda 90–100).
Cor: AgX, Look None, Exposure −0.3 (faixa pesquisada −0.7 a −0.3 p/ interior diurno).

Lacunas da pesquisa apuradas contra o Blender 5.2/5.3 real (introspecção, 2026-12-09):

- "Simplify Texture 100%": NÃO existe propriedade RNA com esse nome em 5.2 nem 5.3
  (`scene.render` não tem `simplify_texture_resolution`) — o preset NÃO a aplica;
  o controle de textura aplicado é o Texture Cache (`use_texture_cache` +
  `use_auto_generate_texture_cache`).
- "Tile 2048": NÃO existe propriedade de tile em `scene.render` no 5.2/5.3 (o Cycles X
  renderiza progressivo e o tiling é interno) — o preset NÃO a aplica.
- Fast GI: só existem `use_fast_gi` e `fast_gi_method` (REPLACE/ADD); não há
  propriedade de "Render Bounces" do Fast GI — o tier Draft usa REPLACE.

Os presets são de Cycles: aplicar um preset muda o motor da cena para Cycles (o
motor padrão do addon desde a PR 1). Resolução, saída e cor valem para qualquer
motor; amostras/denoise/bounces só existem no Cycles. O diálogo
`caffmob.rendering_settings` continua com os controles manuais do EEVEE.
"""

import bpy  # type: ignore

# Amostras mínimas do OIDN: abaixo de ~32 o denoiser borra a textura (pesquisa §1.1).
_AMOSTRAS_MINIMAS_OIDN = 32

# Resolução 4K (pesquisa §1.6).
_RES_4K = (3840, 2160)

# Exposição da pesquisa §2.2 (faixa −0.7 a −0.3 p/ interior com luz do dia).
_EXPOSICAO = -0.3

# Compressão PNG lossless; a pesquisa recomenda 90–100 (100 só custa tempo de escrita).
_COMPRESSAO_PNG = 90

# Clamp indireto dentro da faixa pesquisada 1–5 (o padrão do Blender é 10).
_CLAMP_INDIRETO = 5.0

# Amostras do viewport (pesquisa §4.2): 32–64 p/ pré-visualização responsiva.
_AMOSTRAS_VIEWPORT = 64
_LIMIAR_VIEWPORT = 0.1

# Chave: (amostras, limiar de ruído, resolução_x, resolução_y, porcentagem,
#         qualidade do OIDN, bounces total/difuso/brilhante/transmissão,
#         caustics, fast_gi, descrição)
PRESETS = {
    'LOW': {
        'amostras': 64, 'limiar': 0.05, 'resolucao': (1920, 1080), 'porcentagem': 50,
        'qualidade_denoise': 'FAST', 'bounces': (8, 2, 2, 8),
        'caustics': False, 'fast_gi': True,
        'descricao': "Rascunho: layout e checagem de luz (Draft/Preview da pesquisa).",
    },
    'ULTRA_FAST': {
        'amostras': 128, 'limiar': 0.03, 'resolucao': _RES_4K, 'porcentagem': 100,
        'qualidade_denoise': 'HIGH', 'bounces': (8, 4, 2, 8),
        'caustics': False, 'fast_gi': False,
        'descricao': "4K rápido p/ entrega num PC lento (Low/Fast da pesquisa).",
    },
    'MEDIUM': {
        'amostras': 256, 'limiar': 0.02, 'resolucao': _RES_4K, 'porcentagem': 100,
        'qualidade_denoise': 'HIGH', 'bounces': (12, 4, 3, 12),
        'caustics': False, 'fast_gi': False,
        'descricao': "4K padrão equilibrado (Medium da pesquisa).",
    },
    '3D_PROJECT': {
        'amostras': 256, 'limiar': 0.02, 'resolucao': _RES_4K, 'porcentagem': 100,
        'qualidade_denoise': 'HIGH', 'bounces': (12, 4, 3, 12),
        'caustics': False, 'fast_gi': False,
        'descricao': "Uso geral: os valores do Medium (ver o módulo).",
    },
    'ULTRA': {
        'amostras': 512, 'limiar': 0.01, 'resolucao': _RES_4K, 'porcentagem': 100,
        'qualidade_denoise': 'HIGH', 'bounces': (12, 6, 4, 12),
        'caustics': False, 'fast_gi': False,
        'descricao': "Final limpo, vidro/tecido em close (High da pesquisa).",
    },
    'CINEMATIC': {
        'amostras': 1024, 'limiar': 0.01, 'resolucao': _RES_4K, 'porcentagem': 100,
        'qualidade_denoise': 'HIGH', 'bounces': (12, 8, 4, 12),
        'caustics': False, 'fast_gi': False,
        'descricao': "Qualidade máxima; pode demorar horas num PC lento (Ultra/Cinematic).",
    },
}

# Ordem de apresentação: a ordem do pedido do Leonardo (10:59 -03).
ORDEM_PRESETS = ('CINEMATIC', '3D_PROJECT', 'ULTRA', 'ULTRA_FAST', 'MEDIUM', 'LOW')

_NOMES_PRESET = {
    'CINEMATIC': "Cinematic",
    '3D_PROJECT': "3D Project",
    'ULTRA': "Ultra High Definition",
    'ULTRA_FAST': "Ultra High Definition Fast",
    'MEDIUM': "Medium Definition",
    'LOW': "Low Definition",
}

ITENS_PRESET = [(chave, _NOMES_PRESET[chave], PRESETS[chave]['descricao'])
                for chave in ORDEM_PRESETS]


def _tem_gpu_disponivel():
    """True quando as preferências do Cycles listam um dispositivo que não é CPU.

    Sem GPU (ou sem o addon Cycles nas preferências) o preset fica no CPU sem erro:
    a pesquisa recomenda GPU primeiro, mas CPU é a única opção quando não há
    backend suportado — e 4K fica lento de qualquer jeito nesse caso.
    """
    try:
        registro = bpy.context.preferences.addons.get("cycles")
        if registro is None:
            return False
        for dispositivo in registro.preferences.devices:
            if dispositivo.type != 'CPU':
                return True
    except Exception:  # noqa: BLE001 — sem informação de GPU, vale CPU
        pass
    return False


def aplicar_preset(cena, nome):
    """Aplica o preset de render à cena; devolve o resumo do que foi aplicado.

    Levanta ValueError para nome desconhecido e KeyError/AttributeError se a cena
    não tiver os atributos esperados (só acontece fora do Blender 5.2/5.3).
    """
    if nome not in PRESETS:
        raise ValueError(f"preset desconhecido: {nome!r} (disponíveis: {', '.join(PRESETS)})")
    preset = PRESETS[nome]
    if preset['amostras'] < _AMOSTRAS_MINIMAS_OIDN:
        raise ValueError("o preset tem menos amostras que o mínimo do OIDN "
                         f"({_AMOSTRAS_MINIMAS_OIDN})")

    # Motor: os presets são de Cycles (o padrão do addon desde a PR 1).
    cena.render.engine = 'CYCLES'
    cycles = cena.cycles

    # Dispositivo: GPU quando há uma disponível, senão CPU (sem erro).
    gpu = _tem_gpu_disponivel()
    cycles.device = 'GPU' if gpu else 'CPU'

    # Amostragem adaptativa (pesquisa §1.1).
    cycles.samples = preset['amostras']
    cycles.use_adaptive_sampling = True
    cycles.adaptive_threshold = preset['limiar']
    cycles.adaptive_min_samples = 0

    # Denoise OIDN (pesquisa §1.2): Albedo+Normal, Prefilter Accurate, GPU quando há.
    cycles.use_denoising = True
    cycles.denoiser = 'OPENIMAGEDENOISE'
    cycles.denoising_input_passes = 'RGB_ALBEDO_NORMAL'
    cycles.denoising_prefilter = 'ACCURATE'
    cycles.denoising_quality = preset['qualidade_denoise']
    cycles.denoising_use_gpu = gpu

    # Light Paths (pesquisa §1.3).
    total, difuso, brilhante, transmissao = preset['bounces']
    cycles.max_bounces = total
    cycles.diffuse_bounces = difuso
    cycles.glossy_bounces = brilhante
    cycles.transmission_bounces = transmissao
    cycles.caustics_reflective = preset['caustics']
    cycles.caustics_refractive = preset['caustics']
    cycles.sample_clamp_indirect = _CLAMP_INDIRETO
    cycles.blur_glossy = 1.0
    cycles.use_fast_gi = preset['fast_gi']
    if preset['fast_gi']:
        cycles.fast_gi_method = 'REPLACE'
    cycles.use_light_tree = True

    # Performance/memória (pesquisa §1.4): sem Persistent Data p/ still único,
    # Texture Cache ligado (5.2+; guardado por hasattr p/ não quebrar noutra versão).
    cena.render.use_persistent_data = False
    if hasattr(cena.render, 'use_texture_cache'):
        cena.render.use_texture_cache = True
    if hasattr(cena.render, 'use_auto_generate_texture_cache'):
        cena.render.use_auto_generate_texture_cache = True

    # Resolução (pesquisa §1.6).
    largura, altura = preset['resolucao']
    cena.render.resolution_x = largura
    cena.render.resolution_y = altura
    cena.render.resolution_percentage = preset['porcentagem']

    # Saída: PNG RGB 8-bit, compressão 90, lossless (pesquisa §2.1).
    saida = cena.render.image_settings
    saida.file_format = 'PNG'
    saida.color_mode = 'RGB'
    saida.color_depth = '8'
    saida.compression = _COMPRESSAO_PNG

    # Cor: AgX, Look None, Exposure −0.3 (pesquisa §2.2).
    cena.view_settings.view_transform = 'AgX'
    cena.view_settings.look = 'None'
    cena.view_settings.exposure = _EXPOSICAO

    # Viewport estilo Corona (pesquisa §4.2): amostras 64, limiar 0.1, denoise off.
    cycles.preview_samples = _AMOSTRAS_VIEWPORT
    cycles.use_preview_adaptive_sampling = True
    cycles.preview_adaptive_threshold = _LIMIAR_VIEWPORT
    cycles.use_preview_denoising = False
    cycles.preview_denoiser = 'AUTO'

    return {
        'preset': nome,
        'nome': _NOMES_PRESET[nome],
        'motor': 'CYCLES',
        'dispositivo': cycles.device,
        'amostras': preset['amostras'],
        'limiar': preset['limiar'],
        'resolucao': f"{largura}x{altura} ({preset['porcentagem']}%)",
        'denoise': preset['qualidade_denoise'],
        'bounces': preset['bounces'],
        'caustics': preset['caustics'],
        'fast_gi': preset['fast_gi'],
    }


class CAFFMOB_OT_aplicar_preset_render(bpy.types.Operator):
    """Aplica um preset de render (Cycles 4K) à cena."""

    bl_idname = "caffmob.aplicar_preset_render"
    bl_label = "Aplicar preset de render"
    bl_description = "Aplica um preset de render Cycles (amostras, denoise, bounces, resolução 4K)"
    bl_options = {'REGISTER', 'UNDO'}

    preset: bpy.props.EnumProperty(
        name="Preset",
        description="Preset de render (valores da pesquisa 2026-12-09)",
        items=ITENS_PRESET,
        default='MEDIUM',
    )  # type: ignore

    def execute(self, context):
        resumo = aplicar_preset(context.scene, self.preset)
        self.report({'INFO'}, "Preset {} aplicado: {} amostras, {} ({})".format(
            resumo['nome'], resumo['amostras'], resumo['resolucao'], resumo['dispositivo']))
        return {'FINISHED'}


classes = (CAFFMOB_OT_aplicar_preset_render,)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(classes):
        if cls.is_registered:
            bpy.utils.unregister_class(cls)
