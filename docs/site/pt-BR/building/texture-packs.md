# Pacotes de texturas e PBrokkR

O **PBrokkR** (antes PBRGenerator, comando `pbrgen`) é uma ferramenta separada que cria conjuntos de texturas PBR ladrilháveis a partir de uma foto, um mapa de altura ou um mapa de normais. O AskrGarden lê o que ela grava de três formas, listadas abaixo.

## TL;DR

1. Selecione um node **Material PBR**.
2. Clique em **Importar pacote de texturas…** e escolha um `.pbrpack`, ou solte-o no node.
3. Com um conjunto solto, escolha o `<prefix>_manifest.json` em **Manifesto do PBRGenerator**.
4. Só com uma foto, clique em **Gerar com PBrokkR…** e aperte **Gerar**.
5. **Desfazer** reverte a importação inteira em um passo.

## Três jeitos de trazer um conjunto {#routes}

| Caminho | O que você dá ao AskrGarden | Preenche |
| --- | --- | --- |
| Manifesto | o `<prefix>_manifest.json` da pasta | todos os slots, espaço de cor, canal, convenção do normal, tamanho do ladrilho |
| Pacote de texturas | um arquivo `.pbrpack` (ou um `.zip` de um conjunto) | o mesmo, mais as configurações do material (alpha, dois lados, atlas…) |
| Gerar texturas | uma foto; o AskrGarden roda o PBrokkR para você | o mesmo que um pacote |

## Um manifesto {#manifest}

Defina o campo **Manifesto do PBRGenerator** do material como `<prefix>_manifest.json` (ou solte o manifesto no node). Para cada mapa o manifesto lista o arquivo, os canais, a profundidade de bits, o espaço de cor e a convenção do normal, e o AskrGarden parte daí, sem adivinhar.

- A primeira linha que corresponde a um slot vence, então um mapa `roughness` solto vence um canal empacotado do mesmo conjunto.
- Mapas para os quais um material de árvore não tem slot (`curvature`, `cavity`) são ignorados em silêncio; um mapa desconhecido gera um aviso.
- Um slot que você definiu à mão no node sempre vence o manifesto.
- Os conjuntos de perfil de engine do PBrokkR (`unity_urp`, `unity_hdrp`, `unreal`, `godot`) também funcionam: os canais empacotados são mapeados pelo manifesto. Para a casca, o perfil `standalone` é o mais simples: mapas soltos, e o AskrGarden os empacota para cada destino de exportação.

## Um pacote de texturas: `.pbrpack` {#pbrpack}

Um arquivo no lugar de uma pasta: um zip com o manifesto, todos os mapas que ele lista e um pequeno `pbrpack.json` com as configurações de material que um manifesto não leva.

```json
{
  "format": "pbrpack",
  "pack_version": 1,
  "name": "bark_ropes",
  "kind": "bark",
  "manifest": "bark_ropes_manifest.json",
  "material": { "tile_size_m": 0.8, "alpha_mode": "opaque", "double_sided": false }
}
```

`kind` é `bark`, `leaf`, `ground` ou `generic` e só escolhe os padrões: casca e chão são opacos e de um lado; folha é `mask`, limite 0,5, dois lados. As chaves de `material` são os campos do próprio material PBR: `tile_size_m`, `alpha_mode`, `alpha_cutoff`, `double_sided`, `atlas`, `normal_scale`, `translucency_factor`.

### Importar um pacote no editor {#import}

Em um material PBR, sob o campo do manifesto, clique em **Importar pacote de texturas…** e escolha um `.pbrpack` ou um `.zip` — ou solte o pacote no node do material no grafo. Os mapas são extraídos para `<pasta do projeto>/textures/<nome do pacote>/`, e o manifesto e as configurações são aplicados como **uma** edição que pode ser desfeita. Uma mensagem lista o que foi definido.

### Pela linha de comando {#cli}

```powershell
.\askrgarden-cli.cmd import bark.pbrpack                              # describe it, write nothing
.\askrgarden-cli.cmd import bark.pbrpack --extract textures           # unpack into textures\<pack name>\
.\askrgarden-cli.cmd pack-textures bark_manifest.json --kind bark --tile-size 0.8   # make a pack from a set
```

### O que um pacote não pode conter {#safety}

Os leitores recusam pacotes com caminhos absolutos ou com `..`, subpastas, links, arquivos que não sejam `.png` ou `.json`, um PNG sem a assinatura PNG, mais de 64 arquivos, um arquivo acima de 64 MiB ou mais de 256 MiB no total, dois manifestos, ou uma versão mais nova que a do leitor. Notas como `*_IMPORT_NOTES.md` e lixo do sistema operacional são ignoradas. O mesmo conjunto sempre gera os mesmos bytes.

## Gerar texturas com o PBrokkR {#make-textures}

O AskrGarden pode rodar o PBrokkR para você: ele inicia o programa do próprio PBrokkR como um processo separado, pega o pacote que ele grava e o importa como acima. Funciona com o **PBrokkR instalado** (o programa que você baixou) e com a **pasta do código** do PBrokkR; não precisa dos dois.

O jeito mais simples:

1. Instale o PBrokkR 1.1.1 ou mais novo.
2. Abra-o uma vez (ou rode `pbrokkr-cli --version`). O PBrokkR deixa então um aviso dizendo onde está (`%APPDATA%\SIMSDEV Forge\apps\pbrokkr.json` no Windows).
3. No AskrGarden, **Gerar com PBrokkR…** o acha sozinho.

O PBrokkR é procurado nesta ordem, e o primeiro que for achado vale:

| Ordem | Onde | Exemplo |
| --- | --- | --- |
| 1 | a pasta salva em **Preferências > Apps do Forge** | `C:\Users\voce\AppData\Local\Programs\PBrokkR` |
| 2 | a variável de ambiente `TREEGEN_PBRGEN` | os mesmos tipos de pasta acima |
| 3 | o aviso que cada execução do PBrokkR deixa (registro dos apps do Forge) | `%APPDATA%\SIMSDEV Forge\apps\pbrokkr.json` |
| 4 | o `pbrokkr-cli` no PATH | marcado por padrão no instalador do PBrokkR |
| 5 | as pastas de instalação de costume | `%LOCALAPPDATA%\Programs\PBrokkR`, `%ProgramFiles%\PBrokkR`, `/Applications/PBrokkR.app` |
| 6 | uma pasta ao lado da pasta do código do AskrGarden | `../PBRGenerator`, `../PBrokkR`, `../pbr-generator` |

Em 1 e 2, qualquer um destes serve:

- a **pasta do programa**, a que tem `pbrokkr.exe` e `pbrokkr-cli.exe` (no macOS, `PBrokkR.app`);
- o próprio `pbrokkr-cli.exe`;
- a **pasta do código** (o checkout `PBRGenerator`, com o pacote `pbrgen` e o seu `.venv`), ou um dos launchers `pbrgen.cmd` / `pbrgen.sh` dela.

Uma pasta salva errada aparece como erro; o AskrGarden nunca usa outro PBrokkR no lugar sem avisar.

```powershell
.\askrgarden-cli.cmd pbrgen                                            # where PBrokkR was found, and its version
.\askrgarden-cli.cmd make-textures photos\oak_bark.jpg --kind bark --project my.askrgarden
```

O novo conjunto vai para `<pasta do projeto>/textures/<nome>/`. Veja [`make-textures`](../reference/cli#make-textures) para todas as opções.

### No editor {#make-textures-editor}

Selecione um node de **material PBR**. Sob o campo do manifesto, ao lado de **Importar pacote de texturas…**, clique em **Gerar com PBrokkR…**. Na caixa de diálogo:

![A caixa de diálogo Gerar texturas com o PBrokkR](/images/editor/pbrokkr-dialog.png)

1. Escolha uma imagem do seu computador. Ela é copiada para `<pasta do projeto>/textures/source/` quando você aperta **Gerar**.
2. Diga o que a imagem é: uma **foto**, um **mapa de altura** ou um **mapa de normais**.
3. Escolha o tipo de textura (casca, folha, chão ou genérico), o nome do conjunto e, se quiser, uma predefinição do PBrokkR.
4. Ajuste as opções que o PBrokkR oferece: tamanho, modo de emenda, tamanho do ladrilho em metros e força do normal. As escolhas e a explicação vêm do próprio PBrokkR. Para uma foto de casca ou de chão, o modo de emenda começa em *periodic*, para o conjunto ladrilhar.

Enquanto o PBrokkR trabalha, a caixa de diálogo mostra o tempo gasto e as últimas linhas que ele imprimiu. Quando termina, o manifesto e as texturas do material são definidos de uma vez, e **Desfazer** reverte, como num pacote importado. Se falhar, a mensagem e o registro ficam na caixa de diálogo.

Quando o PBrokkR não é encontrado, a caixa de diálogo diz o motivo e deixa você escolher a pasta dele (a do programa ou a do código) ou **Detectar sozinho**. O mesmo local está em **Preferências > Apps do Forge**.

Limites: a entrada é uma imagem, não uma descrição em texto; uma geração por vez; sem botão de cancelar (a caixa de diálogo fica aberta enquanto roda); uma geração para após 300 segundos.

## Solução de problemas

| O que você vê | Por quê | Solução |
| --- | --- | --- |
| O PBrokkR não é encontrado | Ele nunca foi aberto, ou está em outra pasta | Abra o PBrokkR uma vez, ou escolha a pasta em **Preferências > Apps do Forge** |
| Uma pasta salva dá erro | O PBrokkR não está mais lá | Escolha a pasta de novo ou clique em **Detectar sozinho** |
| Um pacote é recusado | Ele quebra uma [regra de segurança](#safety): caminhos, tipos de arquivo ou tamanho | Faça o pacote de novo com o PBrokkR ou com `pack-textures` |
| A geração das texturas para | Uma execução termina depois de 300 segundos | Escolha um tamanho menor, ou faça o conjunto no PBrokkR e importe |

## Relacionados

- [Materiais e texturas](materials.md)
- [Material PBR](../nodes/pbr-material.md)
- [Linha de comando](../reference/cli.md)
