# Limitações e roadmap

Esta página lista o que ele ainda não faz e o que está
planejado. O nome entre parênteses é o nome curto do trabalho planejado.

## Limitações conhecidas {#limitations}

### Engines {#engines}

- **Os pacotes das engines não estão totalmente validados.** O pacote da Unity é conferido por execuções automáticas
  de compilação e renderização na Unity 6000.6 / URP 17.6, ainda não num projeto real; o alvo HDRP só é compilado, e
  a rota GLB e o movimento do vento não foram conferidos (`unity-impostor-shader`, `unity-wind-shader`). O add-on da
  Godot só foi conferido na Godot 4.8 com Forward+ (`godot-shaders`); os scripts da Unreal nunca foram executados
  (`unreal-materials`). Ainda não
  há modo grama no shader de vegetação. Veja [Shaders das engines](./engines/shaders).
- **O cartão do impostor em FBX, OBJ e USD** só foi conferido na Unity, pelo FBX (`impostor-other-formats`).
- O impostor só é exportado quando está ligado (node, janela de exportação ou `--impostor`).
- Nenhuma exportação do AskrGarden foi conferida na Unreal.

### Formas de árvore {#shapes}

- Ainda não há node de simulação de crescimento (`growth-sim-node`). [Idade](./building/modifiers#age) mostra uma árvore pronta quando
  era mais nova.
- Alguns detalhes sorteados de um [arquivo importado do SpeedTree](./tutorials/3-import-spm) saem diferentes do original.
- Algumas espécies são aproximações: araucária, sapopemas da sumaúma, raízes de mangue e de figueira, o topiário em
  nuvem. A touceira de bambu e o carvalho são pesados (90 a 100 mil triângulos) e os topiários levam alguns segundos para gerar.

### Exportação {#export}

- Os [ossos](./export/bones) vêm sem animação nem juntas de física, e só foram conferidos na Unity.
- Uma estação é uma exportação própria; nada passa de uma para a outra ([Estações](./building/seasons)).
- Sem lotes de variantes (`variants-batch`), proxies
  para ray tracing (`rt-and-shadow-proxies`) ou exportação de montagem instanciada (`assembly-export`).
- Atlas único: os níveis de mip acima de 2, mais ou menos, misturam regiões vizinhas; o impostor continua sendo uma
  textura separada.
- `--fbx-via blender` deixa de fora os ossos e o cartão do impostor.
- O Blender abre o mapa de normal do OBJ como sRGB e a casca fica escura: mude a imagem para *Non-Color*.

### Programas {#programs}

- Os [programas para desktop](./desktop) não são assinados (o sistema avisa na primeira vez) e não avisam de
  atualização; os builds de Linux e macOS são testados pelo workflow de release, mas ainda não foram abertos numa
  área de trabalho (`desktop-app`). Sem
  versão web pública (`web-publication`).
- O servidor MCP para agentes de IA ([MCP](./mcp/)) passa nos próprios testes, mas ainda não foi usado por cada
  cliente de IA (`mcp-server`).
- Criar texturas com o PBrokkR pelo editor foi testado com um programa substituto, ainda não com o PBrokkR de verdade
  (`pbrgen-integration`).
- Ainda não há referência por foto: um grafo inicial a partir de fotos de árvores (`photo-reference`), com um modelo de
  profundidade opcional (`photo-depth-lift`).

## Feito na primeira versão {#done}

| Item do roadmap | O que entregou |
| --- | --- |
| `core-graph-and-format` | o arquivo de projeto, o registro de nodes, o avaliador do grafo, a linha de comando |
| `skeleton-generators` | tronco, galhos, colonização do espaço, volumes, modificadores |
| `mesh-and-glb` | malhas de casca e folhas, GLB/glTF |
| `pbr-materials` | o node de material PBR e a passagem de bastão com o PBRGenerator |
| `web-editor` | o servidor local e o editor |
| `formats-obj-usd-fbx` | exportação OBJ, USD e FBX; importação glTF, OBJ e FBX |
| `engine-data-and-lods` | dados de vento, a cadeia de LODs, normais e AO da copa |
| `impostor-lod` | o impostor octaédrico |
| `presets-and-docs` | árvores de exemplo e o primeiro guia do usuário |
| `vegetation-shader-research` | as fórmulas de vento e de impostor comuns aos shaders das engines |
