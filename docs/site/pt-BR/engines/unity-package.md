# Pacote Unity

O pacote `com.askrgarden.unity` (em `engine/unity/`) prepara as árvores exportadas na Unity: shaders que leem os dados
de vento e desenham o impostor, um componente de vento para a cena e um importador que monta os materiais, o LOD Group
e um prefab.

- **Unity 6** (6000.0) ou mais nova.
- **URP**: shaders escritos à mão e versões em Shader Graph. **HDRP**: as versões em Shader Graph. O pipeline Built-in
  não é suportado.

::: info O que foi conferido
Conferido por execuções automáticas na Unity 6000.6 com URP 17.6: todas as passadas de todos os shaders compilam, e uma
exportação FBX é importada, ganha o LOD Group e é renderizada. Desde a 1.6.0 o pacote também é usado numa cena de verdade,
um vale com uma cidade e as suas florestas: as árvores foram vistas em jogos compilados com URP 17.6 (shaders escritos à
mão) e HDRP 17.6 (versões em Shader Graph), no Windows com Direct3D 12. Ainda não conferido: o caminho GLB e o movimento
do vento a olho.
:::

![Unity, shaders URP escritos à mão: a malha do LOD 0 (esquerda) e o impostor de perto (direita)](/images/unity/mesh-vs-impostor-urp.png)

## Instalar {#install}

Escolha um:

1. **Pelo AskrGarden.** No editor: **Arquivo > Instalar suporte para engines…**, escolha Unity e a pasta do projeto (a
   pasta com `Assets` e `Packages`). Pela linha de comando:

   ```sh
   askrgarden-cli engine-package unity D:/Projects/MyGame
   ```

   O pacote vai para `Packages/com.askrgarden.unity`, onde a Unity o encontra na próxima vez que o projeto receber
   foco. Instalar de novo substitui a versão antiga sem deixar resto.
2. **Como zip.** `askrgarden-cli engine-package unity D:/somewhere --zip` (ou **Salvar como arquivo zip** na mesma janela)
   grava `AskrGarden-Unity-<version>.zip`. Descompacte na pasta `Packages` do projeto.
3. **Do disco.** Na Unity: **Window > Package Manager**, **+ > Install package from disk…** e escolha
   `engine/unity/package.json` na sua pasta do AskrGarden.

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
5. Adicione o vento uma vez por cena: **GameObject > AskrGarden > Wind**. Ele controla todas as árvores do AskrGarden:
   direção, força, rajadas e distância de desvanecimento. Também pode copiar uma **Wind Zone** da Unity. Sem ele, cada
   material usa a própria força padrão.

Para rodar a configuração à mão: clique com o botão direito no modelo, no json ou numa pasta > **AskrGarden > Set Up
Tree**, ou **Tools > AskrGarden > Set Up Every Tree In The Project**. Desligue a configuração automática em **Tools >
AskrGarden > Set Up Trees When They Are Imported**.

## O que tem no pacote {#contents}

| Parte | O que faz |
| --- | --- |
| `AskrGarden/Vegetation` (URP) | casca e folhas: alpha clip ou alpha to coverage, mapas de normal e ORM, oclusão da copa, luz passando pelas folhas, variação de cor por árvore, vento em três camadas, motion vectors |
| `AskrGarden/Impostor` (URP) | as 3 vistas mais próximas misturadas com paralaxe, o cartão recortado na silhueta em até 8 faixas, sombras voltadas para a luz, três níveis de qualidade |
| `AskrGarden/Graph/Vegetation`, `AskrGarden/Graph/Impostor` | a mesma matemática como Shader Graphs, com alvos URP Lit e HDRP Lit |
| Componente **Askr Wind** | o vento da cena |
| importador | a configuração descrita acima |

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

Projetos URP recebem os shaders escritos à mão, a menos que **Tools > AskrGarden > Use The Shader Graph Shaders**
esteja marcado. Projetos HDRP sempre recebem os grafos. Rode **Set Up Tree** de novo depois de mudar a escolha. As duas
versões usam os mesmos nomes de propriedade nos materiais, então os valores sobrevivem à troca. Num projeto só URP, a
Unity mostra o alvo HDRP dos grafos como indisponível: isso é esperado e inofensivo.

![Unity, versões em Shader Graph: a malha do LOD 0 (esquerda) e o impostor de perto (direita)](/images/unity/mesh-vs-impostor-graph.png)

De perto, o impostor mostra uma mancha mais clara e macia na copa: ele foi feito para o último LOD, visto de longe.

## O que saber {#notes}

- Mantenha a **compressão de malha desligada** nos modelos das árvores: o vento lê os pivôs de UV1 e UV2 e os pesos da
  cor de vértice, e a compressão os quantiza.
- O **FBX** é o caminho conferido. O GLB precisa do glTFast e não monta o LOD Group sozinho; o importador do pacote
  monta.
- O **Strips Drawn** do material do impostor troca overdraw por vértices (8, 4, 2 ou 1 faixa).
- Os valores de vento e seus padrões são os mesmos das outras engines ([valores de vento](./shaders#wind-globals)).
