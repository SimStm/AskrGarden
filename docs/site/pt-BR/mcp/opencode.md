# OpenCode

O comando e a forma para Windows estão explicados em [O comando para dar ao seu agente](./#command).

## Adicionar o servidor {#add}

O jeito mais simples é o comando do próprio OpenCode, rodado na pasta do seu projeto. Acrescente `--global` para deixar
o servidor disponível em todos os projetos:

```sh
opencode mcp add askrgarden -- /Applications/AskrGarden.app/Contents/MacOS/askrgarden-cli mcp --root /Users/you/trees
```

No Windows:

```sh
opencode mcp add askrgarden -- C:\Users\you\AppData\Local\Programs\AskrGarden\askrgarden-cli.exe mcp --root C:\Users\you\Trees
```

A entrada que ele grava na configuração do projeto tem este formato. No OpenCode, o comando e os argumentos são um
só array, e um servidor local tem `"type": "local"`:

```json
{
  "$schema": "https://opencode.ai/config.json",
  "mcp": {
    "servers": {
      "askrgarden": {
        "type": "local",
        "command": ["/Applications/AskrGarden.app/Contents/MacOS/askrgarden-cli", "mcp", "--root", "/Users/you/trees"],
        "environment": {}
      }
    }
  }
}
```

Outros campos: `cwd`, `timeout`, e `disabled` para manter a entrada sem conectá-la.

::: warning Confira o arquivo que ele gravou
A documentação do OpenCode descreve este layout mais novo, com os servidores em `mcp.servers`. Versões mais antigas do
OpenCode põem cada servidor direto em `mcp`, com um campo `enabled`. Se você escrever o arquivo à mão, compare com o
que o `opencode mcp add` grava na sua versão.
:::

## Conferir {#check}

`opencode mcp list` lista o servidor; `/mcps` dentro do OpenCode o mostra.

Fonte: [OpenCode: MCP servers](https://opencode.ai/docs/mcp-servers/).
