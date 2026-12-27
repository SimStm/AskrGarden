# Unity

O pacote do AskrGarden leva uma árvore para a Unity com materiais, LODs, impostor e vento. Também dá para importar o FBX ou o GLB sem ele, com um pouco de trabalho à mão.

## TL;DR

1. Instale o [pacote Unity](./unity-package) em **Arquivo > Instalar suporte para engines…**.
2. Exporte a árvore em **FBX** com **Incluir texturas** ligado.
3. Copie a pasta de exportação inteira para `Assets/`.
4. Arraste para a cena o prefab que aparece ao lado do modelo.
5. Sem o pacote, ponha você mesmo o material das folhas em **Cutout**: veja [Caminho FBX](#fbx).

## Obter o pacote {#get}

[Instalação pelo GitHub e atualização por versão](https://github.com/SimStm/AskrGarden/blob/main/engine/INSTALL.md)

Nas versões com pacotes separados, baixe `AskrGarden-Unity-X.Y.Z.zip` da mesma versão do exportador. A integração usa a licença MIT.

O jeito fácil é o **pacote Unity do AskrGarden**: copie uma pasta de exportação para `Assets/` e você recebe materiais, o LOD Group com o impostor como último nível e um prefab, com vento. Veja [Pacote Unity](./unity-package).

Sem o pacote, dois caminhos ainda levam uma árvore para a Unity. Os dois mantêm todos os LODs, os materiais e os dados de vento, mas o vento e o impostor ficam esperando por um shader que os leia.

| | Caminho FBX | Caminho GLB |
| --- | --- | --- |
| Importador | o importador de FBX da própria Unity, com as configurações padrão | o pacote glTFast |
| LOD Group | montado automaticamente a partir dos nomes `_LOD<n>` | os LODs chegam como objetos filhos |
| Materiais | materiais Standard com cor base e normal ligados; atribua o resto | PBR completo, vindo do glTF |
| Dados de vento | `colors`, `uv2`, `uv3` | `color`, `uv1`, `uv2` |
| Conferido | sim, com a Unity 6000.6 (`scripts/unity_fbx_check.py`) | — |

## Caminho FBX {#fbx}

1. Exporte com **FBX** e **Incluir texturas** ligado.
2. Copie o FBX e as texturas dele para a mesma pasta dentro de `Assets/`.
3. A Unity importa com escala de arquivo 1 (metros), Y para cima, e um **LOD Group** montado a partir de `<name>_LOD0`, `_LOD1`… Cada LOD tem dois submeshes: casca e folhas.

Depois, sem o pacote:

- O material das folhas é importado como **Opaque**. Troque para **Cutout**, com o alpha cutoff igual ao **Limite do alpha** do material das folhas (0,5 por padrão), ou use um shader de folhagem.
- Os mapas de cor base e de normal ficam ligados. Rugosidade, AO e altura são gravados ao lado do FBX, mas um material Standard não os pega do FBX: atribua no material (URP Lit: Metallic/Smoothness a partir de 1 − rugosidade, Occlusion, Height Map).
- As **Malhas de sombra** (`<name>_LOD<n>_Shadow`) são importadas como filhos separados, fora do LOD Group: ajuste o renderer delas para *Shadows Only* e as malhas dos LODs para não projetarem sombra.
- O cartão de **impostor** exportado se chama `<name>_LOD<N>`, então vira o último nível do LOD Group. Os materiais da própria Unity o mostram com uma vista só; o shader de impostor do pacote o desenha direito.

## Caminho GLB {#glb}

Instale o **glTFast** (o pacote glTF da Unity) no projeto e solte o GLB em `Assets/`. Os LODs chegam como filhos, com materiais PBR completos; as folhas já vêm recortadas (`MASK`). Os dados de vento estão em `color`, `uv1` e `uv2`. O LOD Group você monta por conta própria, usando os tamanhos de tela sugeridos em `<name>_export.json`. Este caminho foi menos conferido que o FBX.

## Folhas {#leaves}

Nas configurações de importação da textura da folha, ative **Mip Maps Preserve Coverage** e ajuste o alpha cutoff dela para o limite do material das folhas. Sem isso, as folhas rareiam e somem com a distância, porque os níveis de mip borram o alpha. O importador do pacote faz isso por você.

## Shaders de vento e de impostor {#shaders}

Os dados de vento e o impostor precisam de um shader que os leia. Os materiais da própria Unity ignoram os canais de vento e mostram o cartão do impostor com uma vista só. O pacote traz os dois shaders: veja [Pacote Unity](./unity-package) e [Shaders das engines](./shaders).

## Unidades, eixos e normais {#axes}

Metros e +Y para cima em todos os formatos; o FBX declara 1 unidade = 1 m, então a escala de arquivo da Unity fica em 1. Os mapas de normais são gravados na convenção OpenGL (+Y), que é a da Unity.

## Solução de problemas

| O que você vê | Por quê | Solução |
| --- | --- | --- |
| As folhas estão sem recorte | O FBX importa o material das folhas como **Opaque** | Mude para **Cutout**, ou use o pacote |
| As folhas afinam de longe | Os níveis menores de mip borram o alpha | Ligue **Mip Maps Preserve Coverage** na textura das folhas |
| A sombra aparece como uma segunda árvore | As malhas de sombra ficam fora do LOD Group | Ponha o renderer delas em *Shadows Only* |
| Sem vento, ou impostor com uma vista só | Os materiais da Unity não leem esses dados | Instale o [pacote](./unity-package) |

## Relacionados

- [Pacote Unity](unity-package.md)
- [Impostores e florestas grandes na Unity](unity-impostors.md)
- [Shaders de engine](shaders.md)
- [Formatos comparados](../export/index.md)
