# Painéis e layouts

Cada bloco do editor é um painel: **Nodes**, **Grafo**, **Preview** (até 6), **Propriedades** e **Problemas**. Você os organiza como em um programa desktop, e o editor lembra da sua organização.

![Quatro previews, cada um com seu LOD e seu ângulo](/images/editor-layout.png)

## TL;DR

1. Arraste um painel pela **aba**. Um bloco translúcido mostra onde ele vai ficar.
2. Arraste a borda entre dois painéis para redimensionar; dê duplo clique nela para igualar os dois.
3. Dê duplo clique em uma aba para maximizar o painel, e de novo para restaurar.
4. Traga de volta um painel fechado em **Exibir → Painéis**.
5. Guarde uma organização com **Salvar layout como**, ou recomece com **Restaurar o layout padrão**.

## Mover um painel {#move}

Arraste um painel pela **aba**. Enquanto você arrasta, um bloco translúcido mostra onde ele vai ficar:

| Solte sobre… | Resultado |
| --- | --- |
| outra aba ou uma barra de abas | o painel entra nesse grupo como uma aba |
| o meio de um painel | entra nesse grupo como uma aba |
| a parte externa de um painel (esquerda, direita, cima, baixo) | divide esse painel em dois, daquele lado |
| a faixa da borda da janela | ocupa aquele lado inteiro: uma coluna de altura total ou uma linha de largura total |

## Redimensionar {#resize}

Arraste a borda entre dois painéis. A borda move o painel que vem antes dela e **empurra** os painéis seguintes, a partir do último, em vez de espremer só o vizinho. Pelo teclado, foque uma borda e use as setas. Dê duplo clique em uma borda para igualar os dois painéis dela.

## Maximizar, fechar e trazer de volta {#maximise}

Dê duplo clique em uma aba para maximizar o painel; dê duplo clique de novo para restaurar. Feche um painel com o botão de fechar da aba e traga-o de volta em **Exibir → Painéis**.

## Layouts prontos {#presets}

**Exibir → Layout** (ou a paleta de comandos):

| Layout | Organização |
| --- | --- |
| **Padrão** | Nodes + Cena \| Preview sobre Grafo + Problemas \| Propriedades |
| **Grafo grande** | Preview \| Propriedades + Nodes \| Grafo + Problemas |
| **Clássico** | Nodes \| Grafo \| Preview, sobre Propriedades + Problemas |
| **Preview grande** | um preview grande com os outros painéis em volta |
| **Lado a lado** | o grafo e o preview em duas colunas |
| **Quatro vistas** | quatro previews ao mesmo tempo |

**Restaurar o layout padrão** põe tudo de volta. Cada [ambiente](./editor-tour#workspaces) guarda seu próprio layout.

## Seus próprios layouts {#saved}

| Comando | O que faz |
| --- | --- |
| **Salvar layout como** | pede um nome e guarda a organização atual, com as configurações de cada preview |
| **Importar layout** | lê um `.json` de layout do seu computador, confere, aplica e guarda |
| **Exportar layout** | baixa a organização atual como `askrgarden.layout.json` |
| **Renomear layout**, **Excluir layout** | no mesmo menu |

Os layouts salvos são arquivos em `Documents/AskrGarden/layouts/<nome>.json`, então você pode copiá-los para outro computador. Um arquivo que não é um layout do AskrGarden, que vem de um editor mais novo ou que cita um painel desconhecido é recusado com uma mensagem.

## Solução de problemas

| O que você vê | Por quê | Solução |
| --- | --- | --- |
| Um painel sumiu | Ele foi fechado, ou outro painel está maximizado | **Exibir → Painéis**, ou duplo clique na aba maximizada |
| A organização mudou sozinha | Cada ambiente guarda o próprio layout | Volte para o outro [ambiente](./editor-tour#workspaces) |
| Um arquivo de layout é recusado | Ele não é um layout do AskrGarden, vem de um editor mais novo ou cita um painel desconhecido | Leia a mensagem, atualize o app ou exporte o layout de novo |

## Relacionados

- [Tour pelo editor](editor-tour.md)
- [Salvar e arquivos](files.md)
