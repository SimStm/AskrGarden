# Cursor

O comando e a forma para Windows estão explicados em [O comando para dar ao seu agente](./#command).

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

`${workspaceFolder}` é trocado pela pasta do projeto aberto, então o agente trabalha no projeto que você tem aberto. No
Windows:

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

Abra as configurações do Cursor, na seção MCP: o servidor deve aparecer na lista com as ferramentas dele. A
documentação do Cursor não dizia, quando esta página foi escrita, como um servidor conectado é mostrado, nem se é
preciso reiniciar depois de editar o arquivo.

Fonte: [Cursor: MCP](https://cursor.com/docs/mcp).
