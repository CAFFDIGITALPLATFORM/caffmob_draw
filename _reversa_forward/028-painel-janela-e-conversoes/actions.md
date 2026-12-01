# Ações — 028 Painel, janela e conversões

Status em 2026-11-30. Todas executadas nesta rodada; a coluna **Prova** nomeia o ensaio ou a sonda que cobre o que
mudou.

| ID | Ação | Arquivos | Cobre | Prova | Status |
| :--- | :--- | :--- | :--- | :--- | :--- |
| T001 | Enxugar o painel N para porta de entrada (resumo + botão da janela) | `caffmob_draw/armario_v2/panel.py` | RF-01 | `blender_021_mcp_e2e` 52/52 (5 asserções reescritas) | ✅ |
| T002 | `janela_existe` pelo estado da área; `descartar_sessao_morta`; estado por execução no modal | `armario_v2/window.py`, `armario_v2/ops_window.py` | RF-02 | `probe_028` (sessão órfã) + `blender_023_janela_open` | ✅ |
| T003 | Submenu **Converter em** com Gaveteiro, Armário e Chapa MDF, com `_disponivel` | `ui/context_menu.py` | RF-03 | `probe_028` (três itens, desenho sem exceção) | ✅ |
| T004 | Assistente de conversão em armário na vista 3D | `armario_v2/wizard.py` (novo), `armario_v2/__init__.py`, `armario_v2/ponte.py` | RF-04 | `probe_028` (papéis) + sessão real: cartão desenhado, clique por `_pick`, Espaço/Esc/Enter (capturas em `audit/evidence/`) | ✅ |
| T005 | Conversão de malha em chapa MDF | `geometry_free/ops_create.py` | RF-03 | `probe_028` (item no menu); operador com `poll` próprio | ✅ |
| T006 | `Empty` controlador como raiz de componente | `selection/component.py` | RF-05 | `tests/test_component_core.py` (14/14) e `probe_028` | ✅ |
| T007 | Normalização fora do `depsgraph_update_post` (timer) | `selection/component_select.py` | RF-06 | `probe_028` (promoção ao controlador) | ✅ |
| T008 | Medida da seleção múltipla aplicada direto, num passo de Desfazer | `ui/object_properties.py` | RF-07 | revisão de código + suíte pura + sessão real: 15/15/18 divergentes, digitar 18 escreve nas três | ✅ |
| T009 | Encaixe nas extremidades e marca do cursor na medição de malha | `mesh_measure/window.py`, `mesh_measure/scene.py` | RF-08 | `blender_027_medicao_malha` OK, `blender_027_arestas_multiplos` OK | ✅ |
| T010 | Medidas sobre as arestas de cada parte | `mesh_measure/draw.py` | RF-09 | `probe_028` (três cotas, valores em mm) | ✅ |
| T011 | Camada da coleção de câmeras visível + **Mostrar na lista** | `promob/cameras.py` | RF-10 | `blender_cameras_colecao` 27/27 | ✅ |
| T012 | Atualizar o ensaio 021 para o contrato do painel enxuto | `tests/blender_021_mcp_e2e.py` | RN-01 | 52/52 | ✅ |

## Fora do escopo desta rodada (registrado, não feito)

- **Assistente com clique em peças de uma malha única**: o assistente marca **objetos**. Marcar ilhas de uma malha
  única continua exigindo **Separar peças da malha** (`caffmob.armario_v2_separar_pecas`) antes.
- **Teste visual do cartão do assistente**: o desenho depende de GPU e região real; só a máquina de estados foi provada
  sem interface.
- **Paridade de aparência do painel da janela com o mockup**: segue exigindo sessão gráfica (T033 da 021).

## Como reconferir

```bash
ruff check caffmob_draw/armario_v2 caffmob_draw/ui caffmob_draw/selection caffmob_draw/mesh_measure \
  caffmob_draw/promob caffmob_draw/geometry_free
python docs/rag/tools/check_api.py
python -m unittest discover -s tests -p "test_component*.py"
blender --background --factory-startup --python-exit-code 1 --python tests/blender_021_mcp_e2e.py
blender --background --factory-startup --python-exit-code 1 --python tests/blender_027_medicao_malha.py
blender --background --factory-startup --python-exit-code 1 --python _reversa_bugs/plugin-caffmob-draw/inspections/2026-11-30-auditoria-028/probe_028.py
```
