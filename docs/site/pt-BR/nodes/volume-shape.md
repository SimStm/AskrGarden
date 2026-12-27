# Volume

Uma forma fechada usada pela colonização do espaço (onde galhos podem crescer) e pela poda.

![Volume: efeito dos ajustes na árvore](/images/renders/colonization-volume.png)

## TL;DR

1. Arraste **Volume** de **Nodes** para o **Grafo**.
2. Ligue a saída `volume` a **Colonização do espaço**.
3. Em **Propriedades**, comece por **Forma**, **Tamanho** e **Centro**.
4. Veja o resultado no **Preview** e as mensagens em **Problemas**.

## Como usar

No arquivo `.askrgarden` e nas ferramentas do MCP este node se chama `volume_shape`. Uma ligação só une portas que levam o mesmo tipo de valor: veja [Como o grafo funciona](../building/graph.md).

| Porta | Sentido | Leva | O que faz |
| --- | --- | --- | --- |
| `volume` | saída | `volume` | A forma. |

## Principal {#main}

| Ajuste | Padrão | Faixa | O que faz |
| --- | --- | --- | --- |
| **Forma** `shape` | `"ellipsoid"` | `ellipsoid`, `cone`, `cylinder`, `box`, `profile` | elipsoide, cone, cilindro, caixa, ou perfil (raio por altura). |
| **Tamanho** `size` | `[3.0, 3.0, 3.0]` | — | Raios (elipsoide), meias medidas (caixa), ou raio, altura, raio (cone, cilindro, perfil). |
| **Centro** `center` | `[0.0, 7.0, 0.0]` | — | Centro (elipsoide, caixa) ou centro da base (cone, cilindro, perfil), em metros. |
| **Perfil** `profile` | `[[0, 0.3], [0.4, 1.0], [1, 0.1]]` | — | Para a forma perfil: pontos [altura 0-1, raio 0-1]. |

## Avançado {#advanced}

| Ajuste | Padrão | Faixa | O que faz |
| --- | --- | --- | --- |
| **Sortear de novo** `seed_offset` | `0` | `0 … 1000000` | Muda só o sorteio deste node; os outros nodes mantêm o resultado. |

## Relacionados

- [Copas que preenchem uma forma](../building/crown-shapes.md)
- [Colonização do espaço](./space-colonization.md)
- [Todos os nodes](./index.md)
