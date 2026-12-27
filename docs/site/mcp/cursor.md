# Cursor

The command and the Windows form are explained in [The command to give your agent](./#command).

## TL;DR

1. Create `.cursor/mcp.json` in the project, or `~/.cursor/mcp.json` for every project.
2. Paste the entry of [Add the server](#add) with the full path of `askrgarden-cli`.
3. Open the MCP section of the settings and look for `askrgarden`.

## Add the server {#add}

Cursor reads MCP servers from a JSON file:

| File | For |
| --- | --- |
| `.cursor/mcp.json` in the project | this project |
| `~/.cursor/mcp.json` (Windows: `%USERPROFILE%\.cursor\mcp.json`) | every project |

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

`${workspaceFolder}` is replaced by the open project folder, so the agent works in the project you have open. On Windows:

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

## Check it {#check}

Open Cursor's settings, MCP section: the server should be listed with its tools. Cursor's documentation did not say how a connected server is shown when this page was written, nor whether a restart is needed after editing the file.

Source: [Cursor: MCP](https://cursor.com/docs/mcp).

## Troubleshooting

| What you see | Why | Fix |
| --- | --- | --- |
| The server does not start | The path is not absolute, or a `\` was not doubled in JSON | Use the full path of `askrgarden-cli` from [The command to give your agent](./#command) |
| The server is in one project only | The file is in `.cursor/` of that project | Use `~/.cursor/mcp.json` |
| A tool refuses a path | It is outside the allowed folders | Change `--root`, or add `--allow <folder>`: see [What the agent may touch](./#security) |

## Related

- [MCP server for AI agents](index.md)
- [Tool reference](tools.md)
