# Tour pelo editor

O editor funciona como um programa desktop dentro do navegador: barra de menus, painéis que você organiza, atalhos e diálogos. `askrgarden-cli serve --app` o abre em uma janela própria. Ele está disponível em **português** e em **inglês** (menu **Exibir** ou **Preferências**).

![O editor, tema escuro](/images/editor.png)

## TL;DR

1. Escolha um ambiente na barra de título: **Modelar**, **Materiais** ou **Vento** (teclas `1`, `2`, `3`).
2. Arraste um node de **Nodes** para o **Grafo** e ligue-o aos vizinhos.
3. Selecione um node e mude-o em **Propriedades**. O botão de informação explica cada campo.
4. Gire o **Preview** com o botão esquerdo, e confira a luz, o vento, a estação e os LODs na barra dele.
5. Pressione `Ctrl+K` para achar qualquer comando pelo nome.
6. Olhe **Problemas** quando um node tiver uma borda colorida.

## Boas-vindas {#welcome}

![A janela de boas-vindas](/images/editor/welcome.png)

A janela abre com o app: uma árvore nova, abrir um projeto, importar ou continuar de onde parou; árvores prontas para começar; e seus projetos recentes. Desligue na própria janela ou nas **Preferências**; o menu Arquivo a abre de novo.

O AskrGarden guarda um rascunho automático da árvore que você está editando. Depois de um travamento ou de uma janela fechada, **Recuperar rascunho** a traz de volta.

## Barra de título {#title-bar}

Da esquerda para a direita: o ícone do AskrGarden, os menus (**Arquivo**, **Editar**, **Exibir**, **Ajuda**), os [ambientes](#workspaces), desfazer / refazer / salvar, o nome da árvore e se ela está salva, a paleta de comandos, as preferências e **Exportar**. Uma barra fina sob a barra de título corre enquanto a árvore ou o impostor está sendo gerado, ou o projeto sendo salvo ou exportado.

Em uma janela estreita os rótulos somem por etapas; cada um continua como dica ao passar o mouse e nos menus.

## Ambientes {#workspaces}

O seletor na barra de título (ou as teclas `1`, `2`, `3`) muda o que fica em volta da vista 3D. A árvore e a câmera continuam.

| Ambiente | Para |
| --- | --- |
| **Modelar** | os nodes, a **Cena** (o que cresce em quê), o grafo e as propriedades |
| **Materiais** | os materiais, seus **Mapas**, o [recorte da folha](../building/leaves#cutout) e as [estações](../building/seasons) |
| **Vento** | as **Condições** do vento, as **Rajadas** no tempo, os números de vento da árvore e seu [esqueleto](../export/bones) |

Cada um guarda sua própria organização de painéis.

## Os painéis {#panels}

| Painel | O que contém |
| --- | --- |
| **Nodes** | a biblioteca de nodes, agrupada por família, com uma caixa de busca; passe o mouse sobre um item para ver a ajuda |
| **Grafo** | os nodes e suas ligações |
| **Preview** | a vista 3D da árvore; você pode abrir até 6 |
| **Propriedades** | os campos do node selecionado |
| **Problemas** | erros e avisos, cada um com seu node e campo |

Você pode mover, dividir, empilhar e redimensionar todos os painéis: veja [Painéis e layouts](./dock-and-layouts).

## Painel Nodes {#nodes-panel}

Arraste um node para o grafo, dê duplo clique nele ou pressione `+` para adicioná-lo perto do centro da vista. Cada tipo de node tem seu próprio ícone, também no menu de botão direito do grafo.

## Grafo {#graph}

- As portas são coloridas pelo tipo de valor que carregam; uma ligação entre tipos diferentes é recusada enquanto você arrasta.
- `Shift` + arrastar seleciona vários nodes; `Ctrl` / `Shift` + clique soma à seleção. Uma seleção se move, copia (`Ctrl+C` / `Ctrl+V`), duplica (`Ctrl+D`) e apaga em conjunto. Copiar e colar também funcionam entre projetos.
- `L` (ou **Organizar**) arruma o grafo da esquerda para a direita.
- Um node mostra o que contém: uma miniatura de textura em um material, uma amostra de cor, seus números principais.
- Um node que não chega à **Saída da árvore** recebe uma **borda amarela tracejada**: seus problemas são avisos, então uma parte pela metade nunca bloqueia a árvore. Um node com um erro bloqueante recebe uma **borda vermelha** e sua mensagem.
- Clique com o botão direito em um node para duplicar, copiar, desconectar e apagar; clique com o botão direito no grafo vazio para adicionar um node, colar, selecionar tudo, organizar ou ver tudo.

## Propriedades {#properties}

Três abas: **Node** (o node selecionado), **Árvore** (nome, **Semente**, dados da árvore) e **Saída** (LODs, engine, impostor). O ambiente Vento soma a aba **Vento**.

Os campos ficam em grupos recolhíveis (Principal, Avançado, Texturas, LODs, Engine, Impostor…) com uma caixa de filtro. Ao lado de cada campo:

![Propriedades de um node Galhos, com o cartão de informação de Ângulo aberto](/images/editor/inspector.png)

- um **botão de informação** com o que ele faz, sua faixa e seu padrão (o texto vem do registro de nodes, o mesmo texto da [Referência de nodes](../reference/nodes));
- uma marca quando o valor é diferente do padrão, com **Voltar ao padrão**.

Um valor errado aparece em vermelho sob o campo e não é enviado. Números que podem variar têm um seletor de modo: **Fixo**, **± variação** ou **Curva** ([Como o grafo funciona](../building/graph#varying)). Os campos de textura mostram a imagem, com **Do computador**, soltar um arquivo ou escolher do projeto ([Materiais e texturas](../building/materials)).

## Preview {#preview}

Gire com o botão esquerdo do mouse e use a roda para zoom. O **gizmo de eixos** no canto superior direito gira junto com a câmera: clique em X, Y ou Z para olhar daquele lado, clique no centro para perspectiva, arraste para girar.

A barra sobre a vista:

| Botão | O que contém |
| --- | --- |
| **Regras**, **Galho**, **Desenhar** | [editar galhos um a um](../building/hand-editing) |
| **Luz** | direção, altura e força do sol, sombras, fundo; em uma árvore importada, **Luz do arquivo importado** |
| **Vento** | ligado ou não, força, rajadas, direção |
| **Estação** | [da primavera ao inverno](../building/seasons) |
| **Mostrar** | a superfície (**Iluminado**, **Só cor**, **Normais**, **Oclusão**, **UV**, **Partes**), um [canal de vento](../building/lods-and-wind#channels), aramado, esqueleto, grade, escala, girar sozinho |
| **LOD** | um por LOD, depois **Impostor** |
| **Foto**, **Enquadrar** | salvar uma imagem (PNG); ajustar a árvore à vista |

Em uma vista estreita os nomes somem e continuam como dica.

Com o impostor na tela, aparecem mais chaves: **Misturar 3 vistas**, **Paralaxe**, **Ver vistas**, **Lado a lado**, **Depurar** e **Gerar impostor de novo** ([Impostores](../building/impostors#preview)).

Cada preview tem suas próprias configurações. **Exibir → Novo preview 3D** abre outro, por exemplo o LOD 0 e o LOD 2 lado a lado; quatro previews do mesmo LOD custam uma única geração.

## Barra de status {#status-bar}

O estado da geração com um indicador giratório, depois os números do LOD na tela: vértices, triângulos, caules, folhas e o tempo de geração, e a contagem de problemas.

## Paleta de comandos e atalhos {#shortcuts}

`Ctrl+K` abre a **paleta de comandos**: digite parte de um comando, de um painel, de um layout ou de um arquivo recente. `F1` lista todos os atalhos.

![A paleta de comandos](/images/editor/palette.png)

| Teclas | Faz |
| --- | --- |
| `Ctrl+S` / `Ctrl+Shift+S` | salvar / salvar como |
| `Ctrl+O` | abrir (galeria) |
| `Ctrl+Shift+O` | abrir do computador |
| `Ctrl+E` | exportar |
| `Ctrl+,` | preferências |
| `Ctrl+Z` / `Ctrl+Y` | desfazer / refazer (edições de um mesmo campo em 0,8 s se juntam) |
| `Ctrl+C` / `Ctrl+V` / `Ctrl+D` | copiar / colar / duplicar nodes |
| `Ctrl+A`, `Delete` | selecionar tudo, apagar |
| `F` | ver tudo |
| `L` | organizar |
| `R` | sortear a semente de novo |
| `+` / `-` | zoom |
| `1`, `2`, `3` | ambiente: Modelar, Materiais, Vento |
| `F1` | atalhos de teclado |

## Preferências {#preferences}

`Ctrl+,` abre as **Preferências**: idioma; tema (escuro, claro, do sistema), cor de destaque e espaçamento; salvar sozinho depois de cada mudança; avisar antes de descartar mudanças; a espera antes de regenerar; quantos núcleos, ou a placa de vídeo, desenham os impostores; opções do grafo (alinhar à grade, minimapa, miniaturas e valores nos nodes, ligações animadas, estilo das ligações, fundo); a explicação embaixo de cada campo; a chave técnica de cada parâmetro; em **Arquivos**, a pasta padrão das suas árvores; e, em **Apps do Forge**, os outros apps do Forge achados neste computador, como o PBrokkR. As preferências ficam guardadas no navegador; a pasta padrão fica guardada na sua conta de usuário.

![O diálogo Preferências](/images/editor/preferences.png)

![O tema claro](/images/editor-light.png)

## Deixe seu Feedback {#feedback}

**Ajuda > Deixe seu Feedback** manda um recado para o autor: seu nome e e-mail, o tipo (geral, reportar bug, sugerir funcionalidade, outras sugestões, reclamações, outros), de 1 a 5 estrelas e seus comentários, mais os campos opcionais "do que você gostou" e "do que você não gostou". É a única vez que o AskrGarden usa a internet, e só quando você clica em **Enviar**. Seu nome e e-mail ficam lembrados neste computador para a próxima vez. Sem conexão, o texto continua no formulário e você pode tentar de novo.

## Solução de problemas

| O que você vê | Por quê | Solução |
| --- | --- | --- |
| Um node tem a borda amarela tracejada | Ele não chega à **Saída da árvore** | Ligue-o, ou deixe assim: ele não bloqueia a árvore |
| Um node tem a borda vermelha | Ele tem um erro que bloqueia | Leia em **Problemas** e corrija o campo |
| Um valor fica vermelho e nada muda | Ele está fora da faixa, então não foi enviado | Digite um valor dentro da faixa que o botão de informação mostra |
| O trabalho se perdeu quando o app fechou | Ele não estava salvo | **Recuperar rascunho** na janela de boas-vindas |

## Relacionados

- [Painéis e layouts](dock-and-layouts.md)
- [Como o grafo funciona](../building/graph.md)
- [Sua primeira árvore](first-tree.md)
