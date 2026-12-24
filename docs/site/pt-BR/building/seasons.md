# Estações

Uma árvore pode ser gerada na primavera, no verão, no outono ou no inverno. A casca e os galhos continuam iguais; as
folhas mudam de cor, e parte delas cai.

## Ver uma estação {#see}

![O menu Estação e um carvalho no outono](/images/editor/seasons.png)

Abra **Estação** na barra sobre a vista 3D e escolha uma. A escolha é do projeto: ela é salva, pode ser desfeita, e a
exportação a usa. **Nenhuma** é a árvore como o material a descreve.

As espécies da biblioteca que perdem folhas já têm suas estações. Se nenhum material de folha as tem ainda, **Sugerir
cores** preenche um conjunto comum para começar.

## Descrever uma estação {#describe}

Selecione o material das folhas e abra **Folhas por estação**. Para cada estação:

| Campo | O que faz |
| --- | --- |
| **Cor das folhas** | repinta a imagem da folha; as partes claras e escuras continuam |
| **Folhas** | quantas ficam na árvore (0% = nenhuma) |
| **Usar outra imagem** | uma imagem de folha sua para aquela estação |

O que você não mexer continua como o material é.

As folhas que sobram no outono são algumas das do verão, nos mesmos lugares, então duas exportações da mesma árvore
combinam.

## Exportar {#export}

A exportação grava a estação escolhida no projeto. Para gravar as quatro de uma vez, uma pasta para cada:

```sh
askrgarden-cli export oak.askrgarden -f glb -o out --season all
```

Cada estação é um modelo próprio, com suas texturas: não existe um controle na engine que passe de uma para a outra. Neve,
flores e frutos não são feitos pela estação.
