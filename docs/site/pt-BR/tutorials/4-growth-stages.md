# Fases de crescimento: da muda à árvore

Faça a mesma árvore em várias idades, para um jogo em que as árvores crescem.

## 1. Adicione o node Idade {#add}

Procure **Idade** no painel **Nodes** e arraste para o grafo. Ligue-o depois do último node **Galhos** e antes das folhas e da casca: as duas devem ler o
esqueleto que sai de **Idade**.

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

Troque um modelo pelo seguinte. Tronco e galhos mantêm a forma de uma idade para a outra, então a mudança é pequena. As folhas são
colocadas de novo em cada idade: esconda a troca com uma transição.
