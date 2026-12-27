# Cursor

O comando e a forma para Windows estão explicados em [O comando para dar ao seu agente](./#command).

## TL;DR

1. Crie `.cursor/mcp.json` no projeto, ou `~/.cursor/mcp.json` para todos os projetos.
2. Cole a entrada de [Adicionar o servidor](#add) com o caminho completo do `askrgarden-cli`.
3. Abra a seção MCP das configurações e procure `askrgarden`.

## Adicionar o servidor {#add}

O Cursor lê os servidores MCP de um arquivo JSON:

| Arquivo | Para |
| --- | --- |
| `.cursor/mcp.json` no projeto | este projeto |
| `~/.cursor/mcp.json` (Windows: `%USERPROFILE%\.cursor\mcp.json`) | todos os projetos |

```json
{
  "mcpServers": {
    "askrgarden": {
      "type": "stdio",
      "command": "/Applications/AskrGarden.app/Contents/MacOS/askrgarden-cli",
      "args": ["mcp", "--root", "${workspaceFolder}"]
    }
  }
}
```

`${workspaceFolder}` é trocado pela pasta do projeto aberto, então o agente trabalha no projeto que você tem aberto. No Windows:

```json
{
  "mcpServers": {
    "askrgarden": {
      "type": "stdio",
      "command": "C:\\Users\\you\\AppData\\Local\\Programs\\AskrGarden\\askrgarden-cli.exe",
      "args": ["mcp", "--root", "${workspaceFolder}"]
    }
  }
}
```

## Conferir {#check}

Abra as configurações do Cursor, na seção MCP: o servidor deve aparecer na lista com as ferramentas dele. A documentação do Cursor não dizia, quando esta página foi escrita, como um servidor conectado é mostrado, nem se é preciso reiniciar depois de editar o arquivo.

Fonte: [Cursor: MCP](https://cursor.com/docs/mcp).

## Solução de problemas

| O que você vê | Por quê | Solução |
| --- | --- | --- |
| O servidor não inicia | O caminho não é absoluto, ou uma `\` não foi dobrada no JSON | Use o caminho completo do `askrgarden-cli` de [O comando para dar ao seu agente](./#command) |
| O servidor só aparece em um projeto | O arquivo está no `.cursor/` desse projeto | Use `~/.cursor/mcp.json` |
| Uma ferramenta recusa um caminho | Ele está fora das pastas permitidas | Mude o `--root`, ou adicione `--allow <pasta>`: veja [O que o agente pode tocar](./#security) |

## Relacionados

- [Servidor MCP para agentes de IA](index.md)
- [Referência das ferramentas](tools.md)
