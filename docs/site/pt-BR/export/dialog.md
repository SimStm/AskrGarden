# A janela de exportação

`Ctrl+E` (ou **Exportar** na barra de título) abre a janela de exportação. Cada escolha dela tem um equivalente na
linha de comando, e **Copiar CLI** copia a mesma exportação como um comando. Uma exportação feita no editor grava
exatamente os mesmos bytes que a linha de comando.

## Formatos {#formats}

Cartões para **GLB** (um arquivo, todos os LODs), **glTF** (JSON + .bin + texturas), **FBX** (Unity / Unreal),
**OBJ** (um por LOD, sem vento) e **USD** (USD em texto). Escolha um ou vários. Veja [Formatos comparados](./).

![A janela de exportação: formatos, destino, texturas, impostor e cartões de vegetação](/images/editor/export-dialog.png)

## Texturas {#textures}

| Escolha | Resultado | CLI |
| --- | --- | --- |
| **Incluir texturas** ligado | as imagens vão junto com o modelo | (padrão) |
| **Incluir texturas** desligado | só a malha; os materiais ficam com as cores, sem imagens e sem impostor | `--no-textures` |

Com as texturas ligadas, aparecem mais duas escolhas.

**Arquivos de textura**

| Escolha | Resultado | CLI |
| --- | --- | --- |
| **Separados** | um conjunto de mapas por material (casca, folhas) | (padrão) |
| **Atlas único** | todos os materiais num só conjunto de mapas, com as UVs já ajustadas: um material, um draw call | `--atlas` |

**Cartões de vegetação (grama, folhagem, detalhe)**

| Escolha | Resultado | CLI |
| --- | --- | --- |
| **Não** | sem cartões | (padrão) |
| **Um plano (textura de detalhe / billboard)** | uma textura de detalhe ou um billboard | `--cards 1` |
| **Dois planos em X** | o cartão cruzado clássico | `--cards 2` |
| **Três** / **Quatro planos em estrela** | mais redondo visto de qualquer lado | `--cards 3`, `--cards 4` |
| **Tamanho de cada quadro** | lado maior de um quadro, de 128 a 2048 px | `--card-px 512` |
| **Só os cartões** | só os arquivos dos cartões e o manifesto | `--cards-only` |
| **Verso próprio** | desenha o verso de cada plano como uma imagem à parte, em vez de espelhar a frente | `--card-back render` |

As duas opções estão explicadas em [Atlas único e cartões de vegetação](./atlas-and-cards).

## Impostor {#impostor}

**Incluir impostor** gera o impostor (alguns segundos com a placa de vídeo, 10 a 25 s sem ela) e o exporta como último LOD. Ele começa ligado quando o node Saída da
árvore tem **Exportar o impostor** ligado, ou quando estava ligado na sua última exportação. CLI: `--impostor`. Veja
[Impostores](../building/impostors#when).

## Destino {#destination}

| Escolha | Resultado |
| --- | --- |
| **Baixar** | o navegador baixa o resultado. **Direto, se for um só**: um arquivo é baixado como está, vários viram um `.zip`; **Sempre .zip** compacta tudo, manifesto incluído |
| **Gravar em uma pasta** | padrão `Documents/AskrGarden/exports/<name>/`; **Escolher…** seleciona outra pasta; **Abrir pasta** a mostra depois da exportação |

Os zips são determinísticos: a mesma exportação dá os mesmos bytes de zip. A janela lembra as suas últimas escolhas.

## A mesma exportação pela linha de comando {#cli}

```powershell
.\askrgarden-cli.cmd export my.askrgarden -f glb,fbx -o out\my                 # dois formatos, texturas separadas
.\askrgarden-cli.cmd export my.askrgarden -f glb --atlas --impostor            # um atlas, mais o impostor
.\askrgarden-cli.cmd export grass.askrgarden -f glb --cards 2 --cards-only     # só cartões cruzados
```

Todas as opções: [`export`](../reference/cli#export).
