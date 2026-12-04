# Cursor

The command and the Windows form are explained in [The command to give your agent](./#command).

## Add the server {#add}

Cursor reads MCP servers from a JSON file:

| File | For |
| --- | --- |
| `.cursor/mcp.json` in the project | this project |
| `~/.cursor/mcp.json` (Windows: `%USERPROFILE%\.cursor\mcp.json`) | every project |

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

`${workspaceFolder}` is replaced by the open project folder, so the agent works in the project you have open. On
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

## Check it {#check}

Open Cursor's settings, MCP section: the server should be listed with its tools. Cursor's documentation did not say
how a connected server is shown when this page was written, nor whether a restart is needed after editing the file.

Source: [Cursor: MCP](https://cursor.com/docs/mcp).
