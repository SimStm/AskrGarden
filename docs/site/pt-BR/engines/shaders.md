# Shaders de engine

Uma árvore exportada leva dados que só um shader correspondente usa. O repositório tem um conjunto de shaders por engine em `engine/`. Eles compartilham a mesma matemática, os mesmos valores de vento e os mesmos nomes, então a árvore se move e tem a mesma aparência em cada engine.

## TL;DR

1. No editor, abra **Arquivo > Instalar suporte para engines…** e escolha a engine e a pasta do projeto.
2. Exporte a árvore com as texturas e o impostor.
3. Copie a pasta inteira da exportação para o projeto, com o `<name>_export.json`.
4. Deixe o assistente de importação montar os materiais, as distâncias dos LODs e o impostor.
5. Ponha um objeto de vento na cena e use a distância do impostor em **fim do desvanecimento**.

::: warning Situação
- **Unity** (`engine/unity/`): compilado e renderizado por execuções automáticas na Unity 6000.0, 6000.6 e 6000.7, e usado numa cena de verdade com URP 17.6 e HDRP 17.6. Veja [Pacote Unity](./unity-package).
- **Unreal** (`engine/unreal/`): escrito a partir da documentação da Unreal, **nunca rodou na Unreal**. Veja [Unreal Engine](./unreal).
- **Godot** (`engine/godot/`): conferido na Godot 4.8 com Forward+. Veja [Godot](./godot).
:::

## O que os shaders fazem {#what}

| Dado | Gravado como | Um shader usa para |
| --- | --- | --- |
| Vento (`treegen_wind_v1`) | cor de vértice + conjuntos de UV 1–2 | curvar a árvore inteira, balançar cada galho em torno do seu pivô, agitar as folhas ([layout](../building/lods-and-wind#wind)) |
| Oclusão de ambiente da copa | alfa da cor de vértice | escurecer o interior da copa |
| Translucidez das folhas | uma textura listada no manifesto | deixar a luz passar pelas folhas |
| Atlas e metadados do impostor | `<name>_Impostor_*.png`, `<name>_export.json` | escolher e misturar as 3 vistas mais próximas, deslocá-las pela profundidade, reiluminar com as normais gravadas ([impostores](../building/impostors)) |

Cada engine recebe duas famílias de shader:

- **Vegetação** (casca e folhas): vento em três camadas (agitar das folhas, dobra do galho em torno do pivô, balanço da árvore inteira), folhas recortadas, iluminação nos dois lados com luz passando pelas folhas, a oclusão de ambiente gravada, e um desvanecimento do vento com a distância.
- **Impostor**: desenha o cartão do último LOD. Escolhe as três vistas gravadas mais próximas, mistura, desloca por um passo de paralaxe e ilumina o resultado com as normais gravadas. As faixas do cartão seguem a silhueta das vistas visíveis, então menos pixels vazios são desenhados.

Um auxiliar de importação por engine lê o `<name>_export.json` e ajusta os materiais, as distâncias de troca de LOD e os valores do impostor, então uma árvore não precisa de configuração manual.

## Instalar o pacote de uma engine {#install}

O menu **Arquivo > Instalar suporte para engines…** do editor copia o pacote de uma engine para um projeto: escolha a engine e a pasta do projeto, ou marque **Salvar como arquivo zip**. A linha de comando faz o mesmo:

```sh
askrgarden-cli engine-package --list
askrgarden-cli engine-package unity D:/Projects/MyGame
askrgarden-cli engine-package godot D:/Projects/MyGodotGame
askrgarden-cli engine-package unreal D:/Projects/MyUnrealGame --zip
```

| Engine | Instala como | Um projeto é reconhecido por |
| --- | --- | --- |
| Unity | `<project>/Packages/br.dev.sims.askrgarden.forest` | `Assets/` mais `Packages/` ou `ProjectSettings/` |
| Godot | `<project>/addons/askrgarden` | `project.godot` |
| Unreal | `<project>/Plugins/AskrGarden` | um arquivo `.uproject` |

Qualquer outra pasta recebe a pasta do pacote dentro dela. Instalar de novo substitui a versão antiga e remove os arquivos que não estão mais no pacote; nada fora da pasta do pacote é tocado. `--zip` grava `AskrGarden-<Engine>-<version>.zip`. Agentes de IA usam a ferramenta MCP [`install_engine_package`](../mcp/tools#install_engine_package).

## Valores de vento {#wind-globals}

O vento é global: um conjunto de valores para a cena inteira, definido por um objeto de vento (Unity, Godot) ou por uma Material Parameter Collection (Unreal). Mesmo significado e mesmos padrões em todas as engines:

| Valor | Padrão | Significado |
| --- | --- | --- |
| direção | (1, 0) | direção do vento no plano do chão |
| força | 0,5 | 0 = parado, 1 = forte |
| escala da rajada | 40 | tamanho de uma rajada em metros |
| velocidade da rajada | 6 | quão rápido as rajadas viajam, em metros por segundo |
| quantidade de rajada | 0,5 | quanto as rajadas somam à força |
| início do desvanecimento | 60 | distância em metros em que o vento começa a diminuir |
| fim do desvanecimento | 120 | distância em que o vento some; use a distância de troca para o impostor |

| Engine | Onde ficam os valores |
| --- | --- |
| Unity | valores globais de shader `_AskrWindDirection` (direção e força), `_AskrWindGust` (tamanho, velocidade, quantidade), `_AskrWindFade` (início, fim), definidos pelo componente **Askr Wind** (ele pode copiar uma Wind Zone) |
| Unreal | `MPC_AskrWind`: `WindDir`, `WindStrength`, `GustScale`, `GustSpeed`, `GustAmount`, `FadeStart`, `FadeEnd` |
| Godot | Shader Globals `askr_wind_dir`, `askr_wind_strength`, `askr_gust_scale`, `askr_gust_speed`, `askr_gust_amount`, `askr_fade_start`, `askr_fade_end`, definidos pelo node **AskrWind** |

Cada material também tem as próprias amplitudes e frequências por camada: balanço principal de 3° a 0,25 Hz, dobra do galho de 12° a 0,6 Hz, agitar das folhas de 0,03 m a 2,5 Hz. Defina uma amplitude como 0 para desligar a camada.

## Roteiro {#roadmap}

| Item | Engine | Situação |
| --- | --- | --- |
| `unity-impostor-shader` | Unity URP / HDRP | renderizado por execuções automáticas e usado numa cena de verdade |
| `unity-wind-shader` | Unity URP / HDRP | em validação: movimento do vento ainda não conferido a olho |
| `unreal-materials` | Unreal | em validação: escrito, nunca rodou |
| `godot-shaders` | Godot 4 | conferido na Godot 4.8, Forward+ |

## Solução de problemas

| O que você vê | Por quê | Solução |
| --- | --- | --- |
| A árvore não se mexe | A cena não tem um objeto de vento, ou a força dele é 0 | Adicione **Askr Wind** (Unity), **AskrWind** (Godot) ou `MPC_AskrWind` (Unreal) |
| O vento para quando o impostor aparece | O impostor não balança | Iguale o **fim do desvanecimento** à distância da troca |
| As folhas não deixam a luz passar | Um material comum ignora o mapa de translucidez | Use o shader de vegetação do pacote |
| Um arquivo que você editou no pacote sumiu | Instalar de novo substitui a pasta do pacote | Guarde as suas versões fora dela |

## Relacionados

- [Pacote Unity](unity-package.md)
- [Godot](godot.md)
- [Unreal Engine](unreal.md)
- [LODs e vento](../building/lods-and-wind.md)
