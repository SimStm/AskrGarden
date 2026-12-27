# Salvar e arquivos

As suas árvores ficam em uma pasta de biblioteca, separada do programa. Esta página mostra o que vai em cada lugar e como salvar, abrir e compartilhar uma árvore.

## TL;DR

1. Aperte `Ctrl+S`. Na primeira vez, dê à árvore um **Nome**, um **Tipo** e uma **Categoria**.
2. Encontre-a em `Documents/AskrGarden/trees/<categoria>/<nome>.askrgarden`.
3. Abra de novo com `Ctrl+O`, ou qualquer outro arquivo com `Ctrl+Shift+O`.
4. Mude a pasta da biblioteca em **Preferências → Arquivos → Pasta padrão das árvores**.
5. Para enviar uma árvore com as texturas, rode `askrgarden-cli pack`.

## Duas pastas, nunca misturadas {#two-folders}

| Pasta | O que há nela | Quem grava lá |
| --- | --- | --- |
| **Pasta do app** (onde o AskrGarden roda; `serve --root`) | os Exemplos (`samples/`), texturas incluídas, caches | ninguém: os Exemplos são somente leitura |
| **Biblioteca** (padrão `Documents/AskrGarden`) | suas árvores, texturas, exportações, layouts | você |

Mude a biblioteca em **Preferências → Arquivos → Pasta padrão das árvores**, ou, para uma só execução, com `askrgarden-cli serve --library <pasta>`.

## Dentro da biblioteca {#library-layout}

```text
AskrGarden/
  trees/<category>/<name>.askrgarden     bushes/<category>/…     grass/<category>/…
  textures/        shared texture sets and imported packs
  exports/<name>/  exports (the default destination)
  layouts/         saved window layouts
  .cache/          caches (impostor bakes)
  .trash/          deleted trees
```

As pastas são criadas quando o primeiro salvamento ou a primeira exportação precisa delas.

## O diálogo Salvar árvore {#save-dialog}

O primeiro **Salvar** de uma árvore nova (ou de um Exemplo, ou **Salvar como**) pergunta:

![O diálogo Salvar árvore](/images/editor/save-dialog.png)

| Campo | Significado |
| --- | --- |
| **Nome** | o nome do arquivo, sem `.askrgarden` |
| **Tipo** | árvore, arbusto ou grama; deduzido da espécie e do nome, mude se precisar |
| **Categoria** | escolha uma pasta existente ou digite uma nova (ela vira uma pasta, como em `trees/tropical/`) |

O diálogo mostra o caminho resultante e pergunta antes de substituir um arquivo. **Outra pasta…** abre um diálogo de arquivo para salvar em qualquer lugar do seu computador. Depois disso, `Ctrl+S` grava direto no mesmo arquivo.

Cerca de um segundo depois de cada salvamento, o AskrGarden coloca uma pequena imagem da árvore dentro do próprio arquivo. A galeria usa essa imagem, e ela vai junto quando você copia ou envia o arquivo.

## Texturas ao salvar em outro lugar {#textures-move}

Um projeto guarda **caminhos relativos** para suas texturas. Quando você salva em outra pasta, o AskrGarden mantém os caminhos que ainda funcionam e **copia** os outros para `<nova pasta>/textures` (ou `/meshes`), reescrevendo os caminhos. O editor informa quantos arquivos foram copiados. Renomear, mover e duplicar na galeria fazem o mesmo.

## Abrir {#open}

- `Ctrl+O`: a galeria ([Galeria e biblioteca de espécies](./library)).
- `Ctrl+Shift+O` ou **Abrir do computador**: qualquer `.askrgarden`. Uma árvore aberta assim é salva de volta no próprio arquivo.
- Arquivos feitos antes da versão 1.6 terminam em `.treegen.json`. Eles abrem e salvam como antes; **Salvar como** usa a extensão nova.
- **Arquivo → Abrir recente**.
- No Windows, com o instalador: dois cliques no arquivo no Explorer, que também mostra a imagem da árvore.
- `?project=<caminho>` no endereço do editor abre um projeto diretamente.

![Abrir / Novo: a pasta Exemplos](/images/editor/gallery.png)

Sair com mudanças não salvas pergunta antes (desligue nas Preferências). **Salvar sozinho** salva depois de cada mudança, em um projeto que já tem arquivo.

## Compartilhar uma árvore: `.treegenz` {#bundle}

Um projeto referencia suas texturas; para enviá-lo a alguém, empacote-o:

```powershell
.\askrgarden-cli.cmd pack my.askrgarden                 # grava my.treegenz: o projeto + todo arquivo que ele usa
.\askrgarden-cli.cmd unpack my.treegenz -o shared\my      # de volta para uma pasta
```

Arquivos de fora da pasta do projeto vão para `external/<n>/` dentro do pacote, e o documento é reescrito para apontar para lá. Desempacotar recusa caminhos inseguros. O arquivo de projeto em si é descrito em [Formato do arquivo de projeto](../reference/file-format).

## Solução de problemas

| O que você vê | Por quê | Solução |
| --- | --- | --- |
| **Salvar** pergunta o lugar de novo | A árvore veio dos **Exemplos**, que são somente leitura | Escolha onde guardar a sua cópia |
| As texturas faltam em outro computador | Só o arquivo `.askrgarden` foi enviado; ele guarda caminhos, não imagens | Envie um `.treegenz` feito com o [`pack`](#bundle) |
| **Salvar sozinho** não faz nada | O projeto ainda não tem arquivo | Salve uma vez com `Ctrl+S` |
| Um projeto antigo termina em `.treegen.json` | Ele foi feito antes da versão 1.6 | Use como está, ou **Salvar como** para a extensão nova |

## Relacionados

- [Galeria e biblioteca de espécies](library.md)
- [Formato do arquivo de projeto](../reference/file-format.md)
- [Formatos comparados](../export/index.md)
