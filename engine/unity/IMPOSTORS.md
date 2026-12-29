# Impostors with mipmaps / Impostores com mipmaps

## Português — da árvore à cena

### 1. Atualize os dois lados

Instale o aplicativo novo. No editor do AskrGarden, use **File > Install engine support…**, selecione Unity e a pasta que contém Assets. Confira se br.dev.sims.askrgarden.forest está na versão 1.1.0 ou mais nova. Se o projeto mantém uma cópia em Assets, atualize essa cópia pelo fluxo do projeto. Evite instalar o mesmo shader duas vezes. Faça o primeiro teste em uma pasta de exportação nova.

### 2. Configure a árvore

No nó de saída da árvore, abra a seção de impostor. Ative **Exportar o impostor**. Comece com estes valores.

| Controle | Valor inicial | O que conferir |
| --- | --- | --- |
| Vistas por lado | 8 | 64 direções. Use hemisfério para câmera no chão e esfera completa se puder ver de baixo. |
| Pixels por vista | 256 | Atlas de cor 2048 × 2048. Em 512, a área de textura quadruplica. |
| Escala da normal | 0,5 | Normal e profundidade em 1024 × 1024. Use 1 para testar detalhes em close. |
| LOD de origem | 0 | Compare a silhueta com a última malha antes do impostor. |

A margem é automática. O gerador aumenta o raio da projeção e recalcula profundidade, cartão e tiras juntos. Uma vista de 256 reserva 8 pixels de cada lado e usa 240 no centro. A imagem continua com 256 pixels. Não ajuste o raio à mão.

Para ativar mips, use grade e resolução por vista em potências de dois, pelo menos 128 pixels por vista, normal em escala inteira ou metade e atlas de até 8192 pixels por lado. Grades 6 e 12 usam o caminho sem mips. Para 128, 256 e 512 pixels os tetos são 2, 3 e 4.

### 3. Exporte e confira os arquivos

Escolha FBX e marque **Include impostor**. Pela linha de comando, rode na pasta do seu projeto de árvore.

~~~sh
askrgarden-cli export mangrove.askrgarden -f fbx -o out/mangrove --impostor
~~~

Abra mangrove_export.json e procure o objeto impostor. No exemplo, grid=8, frame_px=256, normal_px=128, padding_px=8 e max_mip=3. Se os últimos campos faltarem, confira a versão do executável. Se forem zero, reveja a configuração. Nunca edite o JSON para forçar mips em um atlas antigo.

### 4. Importe na Unity

Copie a pasta inteira para Assets, incluindo FBX, JSON, texturas da árvore e PNGs BaseColor, NormalDepth e Strips do impostor. Espere a importação. Se necessário, clique com o botão direito no modelo e escolha **AskrGarden > Set Up Tree**. Use o prefab terminado em _Tree e confira o último nível do LOD Group. Atualize também as referências de qualquer instanciador que mantenha cópias dos materiais.

| Recurso | Resultado esperado |
| --- | --- |
| BaseColor | sRGB, mipmaps, streaming, trilinear, Preserve Coverage com o mesmo Alpha Cutoff do material |
| NormalDepth | Linear, mipmaps, streaming, trilinear, sem Preserve Coverage. O alfa contém profundidade. |
| Strips | Linear, Point, sem mipmaps. Cada texel guarda limites geométricos. |
| Material do impostor | Safe Atlas Mip = 3 no exemplo. O valor zero mantém a leitura antiga. |

Ao mudar Alpha Cutoff, execute Set Up Tree novamente. Confira também os overrides por plataforma. Reduzir o atlas no importador pode consumir a margem.

### 5. Configure o streaming no jogo

Em **Edit > Project Settings > Quality**, selecione o nível usado pelo player e confira **Texture Streaming**. Ative-o no nível de teste, confira as câmeras incluídas e registre o orçamento de memória. Primeiro compare com o streaming desligado. Depois repita a mesma rota com ele ligado, aguardando a estabilização das texturas. Mipmaps completos ocupam cerca de um terço a mais que o nível base. A economia depende dos níveis residentes.

O limite do shader controla a amostragem. Ele não obriga a Unity a manter um nível na memória. Observe loadedMipmapLevel no player. No exemplo, mantenha cor até nível 3 e normal até 2 para preservar a mesma margem física. Se a memória apertar ou o desenho indireto não informar distâncias, teste sem streaming nesses atlas ou gerencie os níveis solicitados no renderizador. Considere a árvore mais próxima que usa cada atlas compartilhado.

### 6. Valide aparência, sombras e custo

1. Force o último LOD temporariamente. Compare a mesma árvore a 15, 25, 50, 100 e 200 m. Gire 360 graus. Procure franjas contra céu claro e falhas entre folhas contra fundo escuro.
2. Volte ao LOD automático. Ajuste a transição pelo tamanho na tela e confira o campo de visão e o LOD Bias. Os 15 m são uma distância de inspeção.
3. Com luz direcional baixa e chão claro, confira Cast Shadows, distância de sombras e cascatas. No Frame Debugger procure ShadowCaster. Compare a copa e a sombra ao atravessar cada LOD. Uma sombra cortada sempre à mesma distância pode vir da configuração de sombras.
4. Monte 30 × 30 cópias compartilhando material. No player, fixe resolução, câmera, vento e qualidade. Registre tempo de CPU e GPU, memória de textura, quantidade de desenhos e custo de sombras. Repita desligando só as sombras distantes. Para florestas grandes, meça também descarte por área visível, instancing e pixels sobrepostos.

Se a copa sumir, confira primeiro o cutoff e o alfa de cor. Se aparecer outra vista, confira a versão do material, o tamanho real dos atlas e os níveis residentes. Se o custo não cair, confira quantas árvores ainda usam malha e quantas entram nas cascatas. Para voltar ao estado anterior, restaure a pasta inteira da exportação anterior e execute Set Up Tree.

## English — setup checklist

1. Update both the desktop app and the Unity package (1.1.0 or later). Install one copy with File > Install engine support. Use a fresh export directory.
2. In Tree Output enable the impostor, choose 8 views per side, 256 pixels per view, half-size normals and source LOD 0. Use the hemisphere for ground cameras. The bake reserves eight pixels on each side inside each view.
3. Export FBX with Include impostor using the command above. Check padding_px=8 and max_mip=3 in the impostor object. Power-of-two grids and frames of at least 128 pixels, full or half normals and atlases up to 8192 pixels qualify. Older exports and unsupported layouts retain the no-mip path.
4. Copy the complete folder into Assets. Run AskrGarden > Set Up Tree on the model and place the _Tree prefab. Check the last LOD. Only BaseColor uses sRGB and coverage preservation. NormalDepth stores depth in alpha. Both stream trilinear mipmaps. Strips stays point sampled without mips.
5. Check Texture Streaming for the active Quality tier and cameras. Compare the same player route with streaming off and on. Monitor loadedMipmapLevel, especially with indirect draws. For this example keep colour at level 3 or finer and half-size normals at 2 or finer. Shader gradients cannot restore evicted levels.
6. Orbit the tree and inspect 15–200 m against light and dark backgrounds. Check ShadowCaster, cascades and LOD transitions. Benchmark 900 shared copies with fixed settings, recording GPU time, texture memory and shadow cost separately. Restore the entire previous export and rerun setup to roll back.
