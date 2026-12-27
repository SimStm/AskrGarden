# Materiais e texturas

Uma árvore costuma ter dois materiais: **casca** (uma textura que se repete ao longo dos caules) e **folhas** (cartões recortados de um atlas). Cada um é um node [Material PBR](../nodes/pbr-material.md) ligado a uma malha.

![A mesma árvore com cores lisas (esquerda) e com texturas PBR (direita)](/images/renders/textured.png)

## TL;DR

1. Adicione um **Material PBR** para a casca e um para as folhas, e ligue cada um à sua malha.
2. Solte uma imagem no node para a cor, e use **Do computador** para os outros mapas.
3. Para um conjunto feito no PBrokkR, escolha o manifesto e todos os espaços são preenchidos.
4. Para folhas, ponha **Alpha** em `mask` e ligue **Dois lados**.
5. Ponha em **Tamanho do ladrilho** o tamanho real da imagem da casca, em metros.

## Slots de textura {#slots}

| Slot | Espaço de cor | Conteúdo | Casca | Folhas |
| --- | --- | --- | --- | --- |
| `base_color` | sRGB | albedo, sem iluminação embutida; o alpha recorta as folhas | sim | sim |
| `opacity` | linear | cobertura quando o alpha não está na cor base (branco = sólido) | — | sim |
| `normal` | linear | normal em espaço tangente; a **convenção** (OpenGL ou DirectX) fica registrada | sim | sim |
| `roughness` | linear | 1 = áspero; um mapa de suavidade funciona com **Inverter** | sim | sim |
| `metallic` | linear | quase sempre vazio em árvores | raro | — |
| `occlusion` | linear | oclusão ambiente, branco = aberto | sim | opcional |
| `height` | linear | branco = alto; 16 bits mantidos como estão | sim | — |
| `translucency` | sRGB | luz atravessando a folha | — | sim |
| `tint_mask` | linear | onde se aplica uma tinta por instância | opcional | opcional |
| `emissive` | sRGB | luz emitida | — | — |

Cada slot guarda o arquivo, o **Espaço de cor**, o **Canal** (`r`, `g`, `b`, `a`, `rgb` ou `rgba`) e, para normais, a **Convenção**. O canal permite que um arquivo empacotado (um mask map da Unity, uma textura ORM) alimente vários slots sem precisar dividi-lo.

Duas regras que nunca são adivinhadas em silêncio:

- **Dado de cor é sRGB; todo o resto é linear.** O padrão do slot segue isso; você pode mudá-lo.
- **A convenção do normal viaja com a textura.** Dentro do AskrGarden todo normal é OpenGL (+Y, verde para cima). Um mapa de normais DirectX é invertido quando é gravado para um destino que quer OpenGL. A convenção vem do manifesto, da configuração do slot ou de uma dica no nome do arquivo (`_N_DX`, `_dx`) mostrada como aviso.

## Fatores e alpha {#factors}

| Campo | Chave | O que faz |
| --- | --- | --- |
| **Cor** | `base_color_factor` | multiplicador RGBA (linear); a cor quando não há textura |
| **Rugosidade**, **Metálico** | `roughness_factor`, `metallic_factor` | multiplicadores |
| **Força do normal**, **Força da oclusão** | `normal_scale`, `occlusion_strength` | a intensidade desses mapas |
| **Alpha** / **Limite do alpha** | `alpha_mode`, `alpha_cutoff` | `opaque` para a casca; `mask` recorta as folhas no limite |
| **Dois lados** | `double_sided` | desenha as duas faces (folhas) |
| **Tamanho do ladrilho** | `tile_size_m` | tamanho no mundo de um ladrilho de textura, em metros (densidade de UV da casca) |
| **Regiões do atlas** | `atlas` | retângulos das folhas `[u0, v0, u1, v1]` na textura |
| **Translucência** | `translucency_factor` | quanta luz passa (folhas) |

## Adicionando uma textura no editor {#editor}

Um campo de textura mostra a imagem. Você pode:

- clicar em **Do computador** e escolher um arquivo, ou **soltar** uma imagem no campo;
- soltar uma imagem no **node** do material no grafo (ela vira a cor base);
- abrir **Do projeto** e escolher uma das imagens que o projeto alcança. O seletor as agrupa pelo lugar onde estão: **Pasta do projeto**, **Texturas da biblioteca** e **Texturas do aplicativo (copiadas para o projeto)**.

Qualquer imagem que o navegador consiga ler (JPEG, PNG, WebP…) é convertida para PNG e guardada na pasta `textures/` do projeto. **Opções da textura** reúne o espaço de cor, o canal, a convenção e o inverter daquele slot.

## Mapeamento da casca {#bark}

O objetivo é a mesma densidade de texels em todo lugar, sem esticar em ramos finos e sem repetições visíveis.

- `u` dá a volta no caule, `v` vai ao longo dele.
- **Ladrilhos em volta** (`uv_tiles_around` na Malha da casca) é um número inteiro por caule, calculado a partir do raio da base e do **Tamanho do ladrilho** do material quando fica em 0, para que a emenda nunca mostre um corte.
- `v` avança com o comprimento no mundo dividido pelo tamanho do ladrilho, então a casca mantém as proporções.
- **Variação de UV** dá a cada caule um deslocamento aleatório, para que vizinhos não mostrem o mesmo padrão.

## Folhas {#leaves}

- Use alpha `mask`, limite perto de 0,5 e **Dois lados** ligado.
- Coloque várias folhas em uma textura e liste-as em **Regiões do atlas**; o node Folhas escolhe uma por cartão segundo os pesos de **Variantes do atlas**.
- Quando o AskrGarden grava uma textura de folha na exportação, ele espalha a cor para a área transparente, para que os mipmaps não tenham halos escuros.
- Na engine, ligue mipmaps que preservam a cobertura na textura da folha, para que as folhas não afinem com a distância ([Unity](../engines/unity#leaves)).

## De um conjunto de texturas: PBrokkR {#pbrokkr}

O PBrokkR (antes PBRGenerator), a ferramenta irmã do AskrGarden, transforma uma foto ou um mapa de altura em um conjunto PBR ladrilhável e grava um `<prefix>_manifest.json` que descreve cada mapa. Aponte o campo **Manifesto do PBRGenerator** do material para ele e cada slot se preenche sozinho com o espaço de cor, o canal e a convenção de normal certos, além do tamanho do ladrilho em metros. Um slot que você definiu à mão continua valendo mais que o manifesto. Detalhes e o `.pbrpack` de um arquivo só: [Pacotes de texturas e PBrokkR](./texture-packs).

## Como cada formato recebe os mapas {#formats}

| Slot | glTF / GLB | FBX | USD | OBJ + MTL |
| --- | --- | --- | --- | --- |
| cor base (+ alpha) | `baseColorTexture`, modo de alpha | DiffuseColor (+ TransparentColor) | `diffuseColor`, `opacity` | `map_Kd`, `map_d` |
| normal | `normalTexture` (OpenGL) | NormalMap | `normal` | `norm` (+ `map_Bump`) |
| roughness, metallic | empacotados em uma `metallicRoughnessTexture` (G rugosidade, B metálico) | referências de textura | `roughness`, `metallic` | `map_Pr`, `map_Pm` |
| occlusion | `occlusionTexture` | propriedade personalizada | `occlusion` | — |
| height | copiado, listado em `extras.treegen` | propriedade personalizada | `displacement` | `disp` |
| translucency | copiado, listado em `extras.treegen` | propriedade personalizada | — | — |

Quando um formato não tem slot para um mapa, o arquivo ainda é gravado e listado no [manifesto de exportação](../export/manifest), para que um script de importação possa ligá-lo.

## Solução de problemas

| O que você vê | Por quê | Solução |
| --- | --- | --- |
| O relevo parece do avesso | O mapa de normais é DirectX e foi lido como OpenGL | Ajuste a **Convenção** em **Opções da textura** |
| A casca está esticada ou se repete demais | **Tamanho do ladrilho** não combina com a imagem | Ponha o tamanho real da imagem, em metros |
| A superfície está lavada ou brilhante demais | Um mapa de dados foi lido como cor, ou um de lisura como rugosidade | Ponha **Espaço de cor** em linear, ou ligue **Inverter** |
| Um espaço não segue o manifesto | Ele foi definido à mão, o que tem prioridade | Limpe o espaço |

## Relacionados

- [Material PBR](../nodes/pbr-material.md)
- [Pacotes de texturas e PBrokkR](texture-packs.md)
- [Folhas e forma da folha](leaves.md)
- [Formatos comparados](../export/index.md)
