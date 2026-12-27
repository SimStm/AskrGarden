# Malha importada

Lê uma malha GLB, glTF, OBJ ou FBX: um cartão de folha próprio, um fruto ou uma referência.

## TL;DR

1. Arraste **Malha importada** de **Nodes** para o **Grafo**.
2. Ligue a saída `mesh` a **Malha das folhas**.
3. Em **Propriedades**, comece por **Arquivo** e **Escala**.
4. Veja o resultado no **Preview** e as mensagens em **Problemas**.

## Como usar

No arquivo `.askrgarden` e nas ferramentas do MCP este node se chama `mesh_input`. Uma ligação só une portas que levam o mesmo tipo de valor: veja [Como o grafo funciona](../building/graph.md).

| Porta | Sentido | Leva | O que faz |
| --- | --- | --- | --- |
| `material` | entrada (opcional) | `material` | Material a usar. |
| `mesh` | saída | `mesh` | A malha (todas as partes juntas). |

## Principal {#main}

| Ajuste | Padrão | Faixa | O que faz |
| --- | --- | --- | --- |
| **Arquivo** `path` | — | — | Arquivo da malha relativo ao projeto. |
| **Escala** `scale` | `1` | `0.0001 … 1000` | Multiplica as posições. |
| **Nome da malha** `mesh_name` | `""` | — | Nome nos arquivos exportados (vazio = nome do arquivo). |

## Avançado {#advanced}

| Ajuste | Padrão | Faixa | O que faz |
| --- | --- | --- | --- |
| **Sortear de novo** `seed_offset` | `0` | `0 … 1000000` | Muda só o sorteio deste node; os outros nodes mantêm o resultado. |

## Relacionados

- [Folhas e forma da folha](../building/leaves.md)
- [Malha das folhas](./leaf-mesher.md)
- [Todos os nodes](./index.md)
