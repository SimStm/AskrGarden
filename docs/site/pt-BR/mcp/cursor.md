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
    "treegen": {
      "type": "stdio",
      "command": "/path/to/TreeGenerator/treegen.sh",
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
    "treegen": {
      "type": "stdio",
      "command": "C:\\path\\to\\TreeGenerator\\.venv\\Scripts\\python.exe",
      "args": ["-m", "treegen", "mcp", "--root", "${workspaceFolder}"],
      "env": { "PYTHONPATH": "C:\\path\\to\\TreeGenerator" }
    }
  }
}
```

## Conferir {#check}

Abra as configurações do Cursor, na seção MCP: o servidor deve aparecer na lista com as ferramentas dele. A
documentação do Cursor não dizia, quando esta página foi escrita, como um servidor conectado é mostrado, nem se é
preciso reiniciar depois de editar o arquivo.

Fonte: [Cursor: MCP](https://cursor.com/docs/mcp).
