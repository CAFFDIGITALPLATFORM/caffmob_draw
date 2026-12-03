# Onboarding — testar a 029 pela primeira vez

> Data: `2026-12-02`
> Público: quem vai revisar a feature sem ter acompanhado a implementação.
> Regra: cada passo traz o que fazer, o que deve acontecer e o que é defeito.

## 0. Preparar

```bash
cd <repo>
ruff check caffmob_draw/
python3 docs/rag/tools/check_api.py                                    # nenhum [UNKNOWN in 5.2]
python3 -m unittest discover -s tests -p "test_*.py"                   # suíte pura
```

Anote as falhas **pré-existentes** antes de começar (compare com a `master`), para não atribuí-las à feature.

## 1. Onda 1 — abrir o editor e montar um armário

1. `blender --factory-startup` → **N** (sidebar) → abrir o construtor de armário v2.
2. Na janela: aba **Estrutura** → **Montar caixa**; aba **Divisões** → uma divisória vertical e duas prateleiras;
   **OK** para gerar.
3. Esperado: a janela abre com a vista frontal e o corte, as sete abas, a barra "Selecionado: …" e OK/Aplicar/Cancelar.

**Defeito se:** abrir sem a vista frontal, faltar aba, ou o preview não desenhar as peças recém-geradas.

## 2. Onda 1 — menu de toque longo (RF-02)

1. Segure o botão do mouse sobre uma **divisória** por ~4 s, sem soltar.
2. Esperado: o menu abre no ponto, com **Duplicar, Medida do armário, Mover, Rotacionar, Redimensionar, Fixar
   largura**.
3. Solte o botão **logo após** a abertura.
4. Esperado: **nada acontece** — nenhum item é ativado pela soltura que encerrou a pressão.
5. Clique em **Mover**.
6. Esperado: a peça entra em movimento no eixo horizontal, com o número inline entre as peças vizinhas.

**Defeito se:** o menu abrir e fechar sozinho, se a soltura ativar Duplicar, ou se a peça mover no eixo errado.

## 3. Onda 1 — mover com snap de 5 mm (RF-03)

1. Com **Mover** ativo, arraste 12 mm para a direita.
2. Esperado: anda **10 mm** (múltiplo de 5), mostra a distância livre e para antes da vizinha.
3. Digite `300` no campo inline e confirme.
4. Esperado: a peça fica a 300 mm da referência, sem invadir a vizinha; um passo de desfazer.
5. Repita e aperte **Esc** antes de confirmar.

**Defeito se:** andar 12 mm (snap inativo), ultrapassar a vizinha, ou o valor digitado não respeitar o limite.

## 4. Onda 1 — rotacionar, redimensionar e fixar largura (RF-04 a RF-06)

1. Selecione uma **prateleira** → menu → **Rotacionar**.
2. Esperado: vira **divisória** (longa na vertical), mantém o centro e é reencaixada. Se não couber, recusa com
   mensagem e nada muda.
3. Selecione uma prateleira → **Redimensionar** → arraste a extremidade livre.
4. Esperado: só aquele lado muda, em múltiplos de 5 mm, com o valor na extremidade; digitar um valor absoluto
   confirma; o lado oposto fica parado.
5. Selecione a prateleira → **Fixar largura**. Esperado: o comprimento **cresce** até a lateral/topo, folga zero.
6. Selecione uma **divisória** → **Fixar largura**. Esperado: a peça **se desloca** até encostar; a espessura
   **não** muda. Com folga já zero, recusa e mostra o motivo.

**Defeito se:** a divisória "esticar" a espessura, a prateleira só andar sem crescer, ou o giro trocar a peça de
lugar sem reencaixar.

## 5. Onda 1 — duplicar com distância inline (RF-07)

1. Selecione uma divisória com folga → menu → **Duplicar**.
2. Esperado: a cópia nasce sobre a original e o campo mostra **0 mm**.
3. Digite `250` → a cópia vai para 250 mm da original.
4. Repita num vão sem folga (menos de 80 mm + espessura). Esperado: recusa com mensagem, nada muda.

## 6. Onda 1 — excluir de verdade (RF-08) — o defeito de campo

1. Selecione uma divisória **recém-gerada, na vista frontal** → **Excluir peça**.
2. Esperado: a divisória some, a seleção é limpa e as vistas redesenham. **Não** aparece "Nenhuma peça encontrada".
3. Gere o armário de novo (OK), selecione outra divisória e exclua.
4. Esperado: mesmo resultado. Se a peça selecionada for de um armário regerado, a mensagem é específica e nada é
   apagado por engano.

**Defeito se:** aparecer "não encontrada" com a peça selecionada, ou se outra peça for removida no lugar dela.

## 7. Onda 1 — seleção por componente e vistas de corte (RF-09, RF-10)

1. Ligue **Seleção por componente** e clique numa peça filha de um módulo.
2. Esperado: a raiz fica ativa e **todos os descendentes da subárvore do módulo** aparecem destacados (não todas as peças da vista); excluir age uma vez no conjunto.
   Alt+clique seleciona só a peça.
3. Na toolbar de vistas, adicione **planta baixa**, **corte direito** e **corte esquerdo**.
4. Esperado: as quatro vistas convivem, cada uma com zoom e pan próprios, sem cobrir o painel lateral; a frontal não
   tem como ser removida; remover as outras não altera o armário.

## 8. Onda 2 — janelas fora da viewport (RF-11, RF-12)

1. Abra **Mover sobre** e arraste a janela pelo título para fora da área 3D View (sobre outra área do Blender).
2. Esperado: a janela sai da viewport e continua utilizável; a posição é lembrada ao reabrir; **restaurar posição**
   volta ao padrão.
3. Repita com a **Biblioteca** no modo maximizado: a janela da Biblioteca sai da viewport e a posição é lembrada.

**Defeito se:** a janela parar na borda da viewport (é o clamp atual de `_layout`) ou desaparecer ao sair da área.

## 9. Onda 2 — aplicação de textura em duas etapas (RF-13, RF-14)

> O Blender 5.2 não suporta arraste entre janelas em Python. Com a Biblioteca em janela própria, o gesto direto vira
> duas etapas; o resultado é o mesmo: a textura é aplicada só na face contornada.

1. Na Biblioteca flutuante, escolha uma textura baixada e clique em **Aplicar**.
2. Esperado: a janela **minimiza**, uma **prévia fantasma** da textura acompanha o cursor e o modo de aplicação
   começa na viewport.
3. Passe o mouse sobre a frente do armário.
4. Esperado: a face sob o cursor fica **contornada** e recebe um **rótulo curto com o nome do objeto/face**. Sobre o
   vazio: sem contorno (ou marca de recusa).
5. Clique na face contornada → a textura é aplicada só ali e a janela volta ao estado anterior. Repita e cancele
   com **Esc** → nada é aplicado e a janela volta.

## 10. Onda 2 — atualização (RF-15 a RF-18)

1. Com o Blender já aberto, clique em **Verificar agora** nas **preferências** do add-on.
2. Esperado: se o índice publicado tiver versão maior, aparece o diálogo com versão atual, versão nova e **Aceitar/Recusar**;
   **Recusar** não instala e não pergunta de novo na sessão.
3. Aceite → a barra aparece em formato de **slide** (indeterminada até o tamanho, depois 0–100%, com bytes), com
   cancelar.
4. Ao concluir: **Reiniciar agora** / **Depois**. **Reiniciar agora** salva com confirmação e relança o Blender com o
   mesmo arquivo.
5. Teste de recusa (obrigatório, com índice falso): hash divergente, versão igual e versão menor. Esperado: aborta
   sem instalar, mostra o motivo e não oferece reinício.

**Defeito se:** o download travar a interface, a barra for a genérica do Blender, ou a instalação ocorrer sem hash
conferido.

## 11. Se algo falhar

1. Console do Blender (Window → Toggle System Console, no Windows) — a feature não engole erro.
2. Reproduza o passo com `blender --background --factory-startup --python-exit-code 1 --python <ensaio>` quando o
   defeito não depender de janela.
3. Registre com `/reversa-debugger` antes de corrigir, para não perder a trilha.
