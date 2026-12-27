# Formato do arquivo de projeto

Um projeto é **um documento JSON** chamado `<name>.askrgarden`. Ele guarda o grafo inteiro, os materiais e os padrões de exportação. As texturas ficam de fora, referenciadas por caminhos relativos. Você pode lê-lo, comparar versões dele no Git e editá-lo em qualquer editor de texto; `askrgarden-cli validate` o confere.

## TL;DR

1. Abra o arquivo `.askrgarden` em qualquer editor de texto: ele é um documento JSON.
2. Procure os nodes em `graph.nodes` e as ligações em `graph.edges`.
3. Mantenha os caminhos relativos ao arquivo e os ids dos nodes como estão.
4. Confira a sua edição com `askrgarden-cli validate`.

## Por que um documento JSON {#why}

| Necessidade | Um documento JSON | JSON Lines | Zip como arquivo de trabalho |
| --- | --- | --- | --- |
| Uma versão de esquema e migrações | um só `schema_version` no topo | por linha, desajeitado | dentro, sem problema |
| Diffs no Git | diffs pequenos por linha | bom para logs, não para um grafo | um blob binário |
| Texturas | fora, por caminho relativo | igual | embutidas |
| Agentes de IA | leem e escrevem inteiro, conferem com JSON Schema | precisam remontar os registros | precisam descompactar |

O sufixo duplo mantém as ferramentas de `.json` funcionando e ainda diz o que o arquivo é. Um zip (`.treegenz`) serve só para compartilhar ([Salvar e arquivos](../guide/files#bundle)).

## Estrutura {#shape}

```json
{
  "format": "treegen",
  "schema_version": 1,
  "generator": "treegen 1.0.0",
  "name": "Oak sample",
  "units": "meters",
  "up_axis": "+Y",
  "seed": 1234,
  "graph": {
    "nodes": [
      {"id": "trunk", "type": "trunk", "params": {"length": 6.0, "base_radius": 0.25}},
      {"id": "boughs", "type": "branches", "params": {"count": 9, "angle": 55}},
      {"id": "bark", "type": "pbr_material", "params": {"name": "bark", "pbrgen_manifest": "textures/oak_bark_manifest.json"}},
      {"id": "bark_mesh", "type": "bark_mesher", "params": {"radial_segments_max": 10}},
      {"id": "out", "type": "tree_output", "params": {"lods": [1.0, 0.5, 0.2]}}
    ],
    "edges": [
      {"from": "trunk.skeleton", "to": "boughs.parent"},
      {"from": "boughs.skeleton", "to": "bark_mesh.skeleton"},
      {"from": "bark.material", "to": "bark_mesh.material"},
      {"from": "bark_mesh.mesh", "to": "out.meshes"}
    ]
  },
  "export": {"default_format": "glb"},
  "editor": {"positions": {"trunk": [0, 0], "boughs": [260, 0]}}
}
```

## Regras {#rules}

- `format` e `schema_version` são obrigatórios. A versão só sobe quando um leitor antigo leria mal um arquivo novo.
- Os **ids dos nodes** são strings estáveis (`trunk`, `branches_2`…). Eles semeiam o fluxo aleatório do node, então renomear um node o sorteia de novo.
- As **ligações** usam strings `"<node id>.<port>"`. Os nomes das portas estão na [Referência de nodes](./nodes).
- `params` guarda **todos** os parâmetros quando o editor salva, não só os alterados, para que o arquivo gere a mesma árvore depois que uma versão futura mudar um padrão. Um arquivo escrito à mão pode omitir parâmetros: eles assumem o padrão.
- Os valores variáveis usam as formas de [Números que variam](../building/graph#varying).
- **Os materiais são nodes**, então a árvore inteira é um só grafo.
- O **estado só do editor** (posições dos nodes, a vista do grafo) fica em `editor`. Ele nunca muda a geometria, e as ferramentas podem descartá-lo.
- Os **caminhos** são relativos ao documento, com barras normais. Caminhos absolutos são recusados ao salvar.
- Os arquivos salvos têm chaves ordenadas dentro de `params`, indentação de 2 espaços, UTF-8 e números decimais arredondados para 6 algarismos significativos, para que os diffs fiquem pequenos.

## Versões e migração {#versions}

Abrir um arquivo mais antigo o atualiza na memória por uma cadeia de migrações; salvar grava a versão atual. Um arquivo mais novo que o programa é recusado, com uma mensagem clara.

## Conferir um arquivo {#validate}

```powershell
.\askrgarden-cli.cmd validate my.askrgarden          # erros com o id do node e o campo
.\askrgarden-cli.cmd validate my.askrgarden --json   # o mesmo, em JSON para ferramentas
.\askrgarden-cli.cmd nodes --json                      # o catálogo de nodes com um JSON Schema por node
```

Problemas em nodes que não chegam à Saída da árvore são avisos, não erros ([Nodes soltos](../building/graph#detached)).

## Solução de problemas

| O que você vê | Por quê | Solução |
| --- | --- | --- |
| A árvore mudou depois de renomear | O id de um node alimenta os números aleatórios dele | Volte ao id antigo |
| Um caminho é recusado ao salvar | Ele é absoluto | Escreva-o relativo ao documento, com barras normais |
| O arquivo não abre | Ele foi salvo por uma versão mais nova | Atualize o AskrGarden |

## Relacionados

- [Nodes](../nodes/index.md)
- [Salvar e arquivos](../guide/files.md)
- [Linha de comando](cli.md)
