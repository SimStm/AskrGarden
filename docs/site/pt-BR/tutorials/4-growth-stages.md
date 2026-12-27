# Fases de crescimento: da muda à árvore

Faça a mesma árvore em várias idades, para um jogo em que as árvores crescem.

## TL;DR

1. Adicione **Idade** depois do último node **Galhos** e antes das folhas e da casca.
2. Arraste de 1 até 0 para ver a árvore em cada idade.
3. Salve um arquivo por fase, por exemplo em 0.25, 0.5 e 1.
4. Exporte cada arquivo e troque os modelos no jogo.

## 1. Adicione o node Idade {#add}

Procure **Idade** no painel **Nodes** e arraste para o grafo. Ligue-o depois do último node **Galhos** e antes das folhas e da casca: as duas devem ler o esqueleto que sai de **Idade**.

## 2. Veja crescer {#watch}

Arraste **Idade** de 1 até 0.

![A mesma árvore com idade 0,2, 0,4, 0,7 e 1](/images/renders/age.png)

- A árvore nova está grossa demais? Aumente **Grossura**.
- Os galhos devem nascer baixos e subir com o tronco? Aumente **Copa sobe**.

## 3. Um arquivo por fase {#files}

Ponha **Idade** em 0,25 e salve como `oak_1`, depois 0,5 como `oak_2` e 1 como `oak_3`. Exporte:

```sh
askrgarden-cli export oak_1.askrgarden -f glb -o out/oak_1
askrgarden-cli export oak_2.askrgarden -f glb -o out/oak_2
askrgarden-cli export oak_3.askrgarden -f glb -o out/oak_3
```

## 4. No jogo {#game}

Troque um modelo pelo seguinte. Tronco e galhos mantêm a forma de uma idade para a outra, então a mudança é pequena. As folhas são colocadas de novo em cada idade: esconda a troca com uma transição.

## Solução de problemas

| O que você vê | Por quê | Solução |
| --- | --- | --- |
| As folhas ou a casca não mudam | Elas leem o esqueleto de antes da **Idade** | Ligue as duas à saída da **Idade** |
| A árvore nova está grossa demais | Ela engrossa cedo demais | Aumente a **Grossura** |
| As folhas saltam na troca | Elas são colocadas de novo em cada idade | Esconda a troca com um esmaecimento |

## Relacionados

- [Idade](../nodes/age.md)
- [Modificadores](../building/modifiers.md)
- [Linha de comando](../reference/cli.md)
