# Pacote Unity

O pacote `br.dev.sims.askrgarden.forest` (em `engine/unity/`) prepara as árvores exportadas na Unity: shaders que leem os dados de vento e desenham o impostor, um componente de vento para a cena e um importador que monta os materiais, o LOD Group e um prefab.

- **Unity 6** (6000.0) ou mais nova.
- **URP**: shaders escritos à mão e versões em Shader Graph. **HDRP**: as versões em Shader Graph. O pipeline Built-in não é suportado.

## TL;DR

1. No AskrGarden, abra **Arquivo > Instalar suporte para engines…**, escolha Unity e a pasta do seu projeto.
2. Exporte a árvore em **FBX** com **Incluir impostor** ligado.
3. Copie a pasta inteira da exportação para `Assets/`. O pacote monta a árvore sozinho.
4. Arraste o prefab `_Tree` para a cena.
5. Adicione **GameObject > AskrGarden > Wind** uma vez por cena.
6. Para milhares de árvores, adicione **GameObject > AskrGarden > Askr Forest**.

::: info O que foi conferido
Conferido por execuções automáticas com URP na Unity 6000.0, 6000.6 e 6000.7, em Direct3D 12 e Vulkan: todas as passadas de todos os shaders compilam, e uma exportação FBX é importada, ganha o LOD Group e é renderizada. Desde a 1.6.0 o pacote também é usado numa cena de verdade, um vale com uma cidade e as suas florestas: as árvores foram vistas em jogos compilados com URP 17.6 (shaders escritos à mão) e HDRP 17.6 (versões em Shader Graph), no Windows com Direct3D 12. Ainda não conferido: o caminho GLB e o movimento do vento a olho.
:::

![Unity, shaders URP escritos à mão: a malha do LOD 0 (esquerda) e o impostor de perto (direita)](/images/unity/mesh-vs-impostor-urp.png)

## Instalar {#install}

Escolha um:

1. **Pelo GitHub.** Instale o [Git](https://git-scm.com/downloads) e reinicie a Unity. Em **Window > Package Manager**, escolha **+ > Install package from git URL…** e cole:

   ```text
   https://github.com/SimStm/AskrGarden.git?path=/engine/unity
   ```

   Para ficar em uma versão, ponha a tag dela no fim, como `#v1.8.0`.
2. **Pelo AskrGarden.** No editor: **Arquivo > Instalar suporte para engines…**, escolha Unity e a pasta do projeto (a pasta com `Assets` e `Packages`). Pela linha de comando:

   ```sh
   askrgarden-cli engine-package unity D:/Projects/MyGame
   ```

   O pacote vai para `Packages/br.dev.sims.askrgarden.forest`, onde a Unity o encontra na próxima vez que o projeto receber foco. Instalar de novo substitui a versão antiga sem deixar resto.
3. **Como zip.** `askrgarden-cli engine-package unity D:/somewhere --zip` (ou **Salvar como arquivo zip** na mesma janela) grava `AskrGarden-Unity-<version>.zip`. Descompacte na pasta `Packages` do projeto.
4. **Do disco.** Na Unity: **Window > Package Manager**, **+ > Install package from disk…** e escolha `engine/unity/package.json` na sua pasta do AskrGarden.

Até a 1.7.0 o pacote se chamava `com.askrgarden.unity`. **Pelo AskrGarden**, o antigo é removido sozinho. Nos outros jeitos, remova ele antes: a Unity não aceita os dois. As suas cenas continuam funcionando.

Um agente de IA faz o mesmo com a ferramenta MCP [`install_engine_package`](../mcp/tools#install_engine_package).

## Configurar uma árvore {#setup}

1. Exporte a árvore com o impostor:

   ```sh
   askrgarden-cli export oak.askrgarden -f fbx -o out/oak --impostor
   ```

   ou, na janela de exportação, **FBX** com **Incluir impostor**.
2. Copie a pasta de exportação inteira para `Assets/`: o modelo, `oak_export.json` e todas as texturas.
3. O pacote configura a árvore quando ela é importada. Ao lado do modelo aparecem:

   | Arquivo | O que é |
   | --- | --- |
   | `oak_Materials/` | um material por material da árvore, com as texturas ligadas, e um `*_ORM.png` empacotado (oclusão, rugosidade, metálico) |
   | `oak_ImpostorCard.asset` | o cartão do impostor, com limites que evitam que ele seja descartado quando o shader o move |
   | `oak_Tree.prefab` | o LOD Group, com os tamanhos de tela da exportação e o impostor como último nível |

4. Solte `oak_Tree.prefab` na cena.
5. Adicione o vento uma vez por cena: **GameObject > AskrGarden > Wind**. Ele controla todas as árvores do AskrGarden: direção, força, rajadas e distância de desvanecimento. Também pode copiar uma **Wind Zone** da Unity. Sem ele, cada material usa a própria força padrão.
6. Para uma floresta, com milhares de árvores, adicione **GameObject > AskrGarden > Askr Forest**: veja [Muitas árvores](./unity-impostors#forest).

Para rodar a configuração à mão: clique com o botão direito no modelo, no json ou numa pasta > **AskrGarden > Set Up Tree**, ou **Tools > AskrGarden > Set Up Every Tree In The Project**. Desligue a configuração automática em **Tools > AskrGarden > Set Up Trees When They Are Imported**.

## O que tem no pacote {#contents}

| Parte | O que faz |
| --- | --- |
| `AskrGarden/Vegetation` (URP) | casca e folhas: alpha clip ou alpha to coverage, mapas de normal e ORM, oclusão da copa, luz passando pelas folhas, variação de cor por árvore, vento em três camadas, motion vectors |
| `AskrGarden/Impostor` (URP) | as 3 vistas mais próximas misturadas com paralaxe, o cartão recortado na silhueta em até 8 faixas, sombras voltadas para a luz, três níveis de qualidade |
| `AskrGarden/Graph/Vegetation`, `AskrGarden/Graph/Impostor` | a mesma matemática como Shader Graphs, com alvos URP Lit e HDRP Lit |
| Componente **Askr Wind** | o vento da cena |
| Componente **Askr Forest** | desenha em conjunto as árvores de Terrains e de objetos pais, com níveis que se dissolvem um no outro ([muitas árvores](./unity-impostors#forest)) |
| importador | a configuração descrita acima |

## Vento vindo de outro sistema {#external-wind}

Quando outro sistema já é o dono do vento, como um sistema de clima, ponha **Source** do componente **Askr Wind** em **External**. O componente passa a enviar só o tremular das folhas e o desvanecimento por distância, e o seu script envia direção, força e rajadas pelo método estático `AskrWind.Publish`, a cada quadro em que o vento muda:

```csharp
using AskrGarden;
using UnityEngine;

public class MyWind : MonoBehaviour
{
    void LateUpdate()
    {
        // para onde o vento sopra (mundo), força 0..1, tamanho da rajada (m), velocidade da rajada (m/s),
        // intensidade das rajadas 0..1, distância em que o movimento começa a sumir e em que some (m)
        AskrWind.Publish(transform.forward, 0.4f, 40f, 6f, 0.5f, 60f, 120f);
    }
}
```

## Escritos à mão ou Shader Graph? {#hlsl-or-graph}

| | Escritos à mão (URP) | Shader Graph (URP, HDRP) |
| --- | --- | --- |
| Pipelines | URP | URP e HDRP |
| Luz passando pelas folhas (translucidez) | sim | não (o alvo Lit não tem essa entrada) |
| Brilho das folhas (sem o cinza do céu espelhado) | segue a folha; a parte é ajustada em **Surroundings Mirrored By Leaves** | normal virada para quem olha, menos brilho |
| Alpha to coverage | sim | não |
| Níveis de qualidade do impostor | keywords do shader (variantes mais baratas) | uma só variante, com desvio por valor |
| Impostor mais simples nas passadas de profundidade e sombra | sim | não (mesmo custo em todas as passadas) |
| Fácil de mudar o visual | editar o HLSL | adicionar nodes entre a função e o master stack |

Projetos URP recebem os shaders escritos à mão, a menos que **Tools > AskrGarden > Use The Shader Graph Shaders** esteja marcado. Projetos HDRP sempre recebem os grafos. Rode **Set Up Tree** de novo depois de mudar a escolha. As duas versões usam os mesmos nomes de propriedade nos materiais, então os valores sobrevivem à troca. Num projeto só URP, a Unity mostra o alvo HDRP dos grafos como indisponível: isso é esperado e inofensivo.

![Unity, versões em Shader Graph: a malha do LOD 0 (esquerda) e o impostor de perto (direita)](/images/unity/mesh-vs-impostor-graph.png)

De perto, o impostor parece mais macio que a malha: ele foi feito para o último LOD, visto de longe.

## O que saber {#notes}

- Mantenha a **compressão de malha desligada** nos modelos das árvores: o vento lê os pivôs de UV1 e UV2 e os pesos da cor de vértice, e a compressão os quantiza.
- O **FBX** é o caminho conferido. O GLB precisa do glTFast e não monta o LOD Group sozinho; o importador do pacote monta.
- O **Strips Drawn** do material do impostor troca overdraw por vértices (8, 4, 2 ou 1 faixa).
- **Impostor claro ou escuro demais?** Depois da 1.6.1, a copa faz sombra em si mesma e brilha como as folhas. Se você tinha tingido um material de impostor para corrigir isso, volte o **Tint** para branco. **Shade Between Leaves** e **Shade Of The Crown On Itself** ajustam o resto.
- **Grama e plantas pequenas:** ponha em **Dissolve Before This Distance**, no material delas, a distância em que o Terrain ou o LOD Group para de desenhá-las: elas somem ponto a ponto, e não de uma vez.
- Os valores de vento e seus padrões são os mesmos das outras engines ([valores de vento](./shaders#wind-globals)).

## Solução de problemas

| O que você vê | Por quê | Solução |
| --- | --- | --- |
| O prefab `_Tree` não aparece | O json ou as texturas não vieram junto, ou a montagem automática está desligada | Copie a pasta inteira e clique com o botão direito no modelo > **AskrGarden > Set Up Tree** |
| Os galhos voam com o vento | **Mesh Compression** mudou os pivôs guardados nas UVs | Desligue no importador do modelo |
| As árvores ficam rosa | O projeto usa o pipeline Built-in, ou os materiais são do outro pipeline | Use URP ou HDRP e rode **Set Up Tree** de novo |
| O impostor está mais claro ou mais escuro que a árvore | O **Tint** dele foi mudado para uma versão antiga | Volte o **Tint** para branco |
| A grama some de uma vez | O Terrain para de desenhar na distância dele | Ponha essa distância em **Dissolve Before This Distance** do material |

## Relacionados

- [Impostores e florestas grandes na Unity](unity-impostors.md)
- [Unity: formas de importar](unity.md)
- [Shaders de engine](shaders.md)
- [A janela de exportação](../export/dialog.md)
