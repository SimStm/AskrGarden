# Impostors with mipmaps / Impostores com mipmaps

## PortuguÃªs â€” da Ã¡rvore Ã  cena

### 1. Atualize os dois lados

Instale o aplicativo novo. No editor do AskrGarden, use **File > Install engine supportâ€¦**, selecione Unity e a pasta que contÃ©m Assets. Confira a versÃ£o 1.1.0 de com.askrgarden.unity. Se o projeto mantÃ©m uma cÃ³pia em Assets, atualize essa cÃ³pia pelo fluxo do projeto. Evite instalar o mesmo shader duas vezes. FaÃ§a o primeiro teste em uma pasta de exportaÃ§Ã£o nova.

### 2. Configure a Ã¡rvore

No nÃ³ de saÃ­da da Ã¡rvore, abra a seÃ§Ã£o de impostor. Ative **Exportar o impostor**. Comece com estes valores.

| Controle | Valor inicial | O que conferir |
| --- | --- | --- |
| Vistas por lado | 8 | 64 direÃ§Ãµes. Use hemisfÃ©rio para cÃ¢mera no chÃ£o e esfera completa se puder ver de baixo. |
| Pixels por vista | 256 | Atlas de cor 2048 Ã— 2048. Em 512, a Ã¡rea de textura quadruplica. |
| Escala da normal | 0,5 | Normal e profundidade em 1024 Ã— 1024. Use 1 para testar detalhes em close. |
| LOD de origem | 0 | Compare a silhueta com a Ãºltima malha antes do impostor. |

A margem Ã© automÃ¡tica. O gerador aumenta o raio da projeÃ§Ã£o e recalcula profundidade, cartÃ£o e tiras juntos. Uma vista de 256 reserva 8 pixels de cada lado e usa 240 no centro. A imagem continua com 256 pixels. NÃ£o ajuste o raio Ã  mÃ£o.

Para ativar mips, use grade e resoluÃ§Ã£o por vista em potÃªncias de dois, pelo menos 128 pixels por vista, normal em escala inteira ou metade e atlas de atÃ© 8192 pixels por lado. Grades 6 e 12 usam o caminho sem mips. Para 128, 256 e 512 pixels os tetos sÃ£o 2, 3 e 4.

### 3. Exporte e confira os arquivos

Escolha FBX e marque **Include impostor**. Pela linha de comando, rode na pasta do seu projeto de Ã¡rvore.

~~~sh
askrgarden-cli export mangrove.treegen.json -f fbx -o out/mangrove --impostor
~~~

Abra mangrove_export.json e procure o objeto impostor. No exemplo, grid=8, frame_px=256, normal_px=128, padding_px=8 e max_mip=3. Se os Ãºltimos campos faltarem, confira a versÃ£o do executÃ¡vel. Se forem zero, reveja a configuraÃ§Ã£o. Nunca edite o JSON para forÃ§ar mips em um atlas antigo.

### 4. Importe na Unity

Copie a pasta inteira para Assets, incluindo FBX, JSON, texturas da Ã¡rvore e PNGs BaseColor, NormalDepth e Strips do impostor. Espere a importaÃ§Ã£o. Se necessÃ¡rio, clique com o botÃ£o direito no modelo e escolha **AskrGarden > Set Up Tree**. Use o prefab terminado em _Tree e confira o Ãºltimo nÃ­vel do LOD Group. Atualize tambÃ©m as referÃªncias de qualquer instanciador que mantenha cÃ³pias dos materiais.

| Recurso | Resultado esperado |
| --- | --- |
| BaseColor | sRGB, mipmaps, streaming, trilinear, Preserve Coverage com o mesmo Alpha Cutoff do material |
| NormalDepth | Linear, mipmaps, streaming, trilinear, sem Preserve Coverage. O alfa contÃ©m profundidade. |
| Strips | Linear, Point, sem mipmaps. Cada texel guarda limites geomÃ©tricos. |
| Material do impostor | Safe Atlas Mip = 3 no exemplo. O valor zero mantÃ©m a leitura antiga. |

Ao mudar Alpha Cutoff, execute Set Up Tree novamente. Confira tambÃ©m os overrides por plataforma. Reduzir o atlas no importador pode consumir a margem.

### 5. Configure o streaming no jogo

Em **Edit > Project Settings > Quality**, selecione o nÃ­vel usado pelo player e confira **Texture Streaming**. Ative-o no nÃ­vel de teste, confira as cÃ¢meras incluÃ­das e registre o orÃ§amento de memÃ³ria. Primeiro compare com o streaming desligado. Depois repita a mesma rota com ele ligado, aguardando a estabilizaÃ§Ã£o das texturas. Mipmaps completos ocupam cerca de um terÃ§o a mais que o nÃ­vel base. A economia depende dos nÃ­veis residentes.

O limite do shader controla a amostragem. Ele nÃ£o obriga a Unity a manter um nÃ­vel na memÃ³ria. Observe loadedMipmapLevel no player. No exemplo, mantenha cor atÃ© nÃ­vel 3 e normal atÃ© 2 para preservar a mesma margem fÃ­sica. Se a memÃ³ria apertar ou o desenho indireto nÃ£o informar distÃ¢ncias, teste sem streaming nesses atlas ou gerencie os nÃ­veis solicitados no renderizador. Considere a Ã¡rvore mais prÃ³xima que usa cada atlas compartilhado.

### 6. Valide aparÃªncia, sombras e custo

1. Force o Ãºltimo LOD temporariamente. Compare a mesma Ã¡rvore a 15, 25, 50, 100 e 200 m. Gire 360 graus. Procure franjas contra cÃ©u claro e falhas entre folhas contra fundo escuro.
2. Volte ao LOD automÃ¡tico. Ajuste a transiÃ§Ã£o pelo tamanho na tela e confira o campo de visÃ£o e o LOD Bias. Os 15 m sÃ£o uma distÃ¢ncia de inspeÃ§Ã£o.
3. Com luz direcional baixa e chÃ£o claro, confira Cast Shadows, distÃ¢ncia de sombras e cascatas. No Frame Debugger procure ShadowCaster. Compare a copa e a sombra ao atravessar cada LOD. Uma sombra cortada sempre Ã  mesma distÃ¢ncia pode vir da configuraÃ§Ã£o de sombras.
4. Monte 30 Ã— 30 cÃ³pias compartilhando material. No player, fixe resoluÃ§Ã£o, cÃ¢mera, vento e qualidade. Registre tempo de CPU e GPU, memÃ³ria de textura, quantidade de desenhos e custo de sombras. Repita desligando sÃ³ as sombras distantes. Para florestas grandes, meÃ§a tambÃ©m descarte por Ã¡rea visÃ­vel, instancing e pixels sobrepostos.

Se a copa sumir, confira primeiro o cutoff e o alfa de cor. Se aparecer outra vista, confira a versÃ£o do material, o tamanho real dos atlas e os nÃ­veis residentes. Se o custo nÃ£o cair, confira quantas Ã¡rvores ainda usam malha e quantas entram nas cascatas. Para voltar ao estado anterior, restaure a pasta inteira da exportaÃ§Ã£o anterior e execute Set Up Tree.

## English â€” setup checklist

1. Update both the desktop app and the Unity package (1.1.0 or later). Install one copy with File > Install engine support. Use a fresh export directory.
2. In Tree Output enable the impostor, choose 8 views per side, 256 pixels per view, half-size normals and source LOD 0. Use the hemisphere for ground cameras. The bake reserves eight pixels on each side inside each view.
3. Export FBX with Include impostor using the command above. Check padding_px=8 and max_mip=3 in the impostor object. Power-of-two grids and frames of at least 128 pixels, full or half normals and atlases up to 8192 pixels qualify. Older exports and unsupported layouts retain the no-mip path.
4. Copy the complete folder into Assets. Run AskrGarden > Set Up Tree on the model and place the _Tree prefab. Check the last LOD. Only BaseColor uses sRGB and coverage preservation. NormalDepth stores depth in alpha. Both stream trilinear mipmaps. Strips stays point sampled without mips.
5. Check Texture Streaming for the active Quality tier and cameras. Compare the same player route with streaming off and on. Monitor loadedMipmapLevel, especially with indirect draws. For this example keep colour at level 3 or finer and half-size normals at 2 or finer. Shader gradients cannot restore evicted levels.
6. Orbit the tree and inspect 15â€“200 m against light and dark backgrounds. Check ShadowCaster, cascades and LOD transitions. Benchmark 900 shared copies with fixed settings, recording GPU time, texture memory and shadow cost separately. Restore the entire previous export and rerun setup to roll back.
