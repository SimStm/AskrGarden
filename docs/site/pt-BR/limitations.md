# Limitações e roadmap

O AskrGarden está na primeira versão (dezembro de 2026). Esta página lista o que ele ainda não faz e o que está
planejado. Cada item cita a entrada do roadmap no repositório (`knowledge/roadmap/`).

## Limitações conhecidas {#limitations}

### Engines {#engines}

- **Os pacotes das engines não estão totalmente validados.** O pacote da Unity é conferido por execuções automáticas
  de compilação e renderização na Unity 6000.6 / URP 17.6, ainda não num projeto real; o alvo HDRP só é compilado, e
  a rota GLB e o movimento do vento não foram conferidos (`unity-impostor-shader`, `unity-wind-shader`). O add-on da
  Godot e os scripts da Unreal nunca foram executados nessas engines (`godot-shaders`, `unreal-materials`). Ainda não
  há modo grama no shader de vegetação. Veja [Shaders das engines](./engines/shaders).
- **O cartão do impostor em FBX, OBJ e USD** só foi conferido na Unity, pelo FBX (`impostor-other-formats`).
- O impostor só é exportado quando está ligado (node, janela de exportação ou `--impostor`).
- Nenhuma exportação do AskrGarden foi conferida na Unreal nem na Godot.

### Formas de árvore {#shapes}

- Um caule ainda não pode se bifurcar em vários ramos iguais (`stem-fork`); copas largas usam vários níveis de galhos.
- Um galho não pode ser remodelado arrastando-o no preview 3D (`stem-hand-edit`); a forma vem dos nodes.
- Ainda não há nodes de L-system nem de simulação de crescimento (`lsystem-node`, `growth-sim-node`).
- Algumas espécies são aproximações: araucária, sapopemas da sumaúma, raízes de mangue e de figueira, o topiário em
  nuvem. O salgueiro-chorão é pesado (cerca de 100 mil triângulos) e os topiários levam alguns segundos para gerar.

### Exportação {#export}

- Sem exportação de bones (`bone-export`), estações do ano (`seasons`), lotes de variantes (`variants-batch`), proxies
  para ray tracing (`rt-and-shadow-proxies`) ou exportação de montagem instanciada (`assembly-export`).
- Atlas único: os níveis de mip acima de 2, mais ou menos, misturam regiões vizinhas; o impostor continua sendo uma
  textura separada.
- `--fbx-via blender` está escrito, mas não foi testado.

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
