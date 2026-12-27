# Antigravity

Google Antigravity reads MCP servers from `mcp_config.json`. The command and the Windows form are explained in [The command to give your agent](./#command).

## TL;DR

1. Open **MCP Servers**, **Manage MCP Servers**, **View raw config** in the agent panel.
2. Paste the entry of [Add the server](#add) with the full path of `askrgarden-cli`.
3. Check the status in the server manager.

## Open the configuration {#open}

| Where | How |
| --- | --- |
| the IDE | **…** in the agent side panel > **MCP Servers** > **Manage MCP Servers** > **View raw config** |
| the app | **Customizations** > **Installed** > **MCP Servers**; **Copy Config File Path** gives the file's path |
| the CLI | `/mcp` opens the server manager, with status and reload |

The files are `~/.gemini/config/mcp_config.json` (every workspace) and `<workspace>/.agents/mcp_config.json` (one workspace).

## Add the server {#add}

```json
{
  "mcpServers": {
    "askrgarden": {
      "command": "/Applications/AskrGarden.app/Contents/MacOS/askrgarden-cli",
      "args": ["mcp", "--root", "/Users/you/trees"]
    }
  }
}
```

On Windows:

```json
{
  "mcpServers": {
    "askrgarden": {
      "command": "C:\\Users\\you\\AppData\\Local\\Programs\\AskrGarden\\askrgarden-cli.exe",
      "args": ["mcp", "--root", "C:\\Users\\you\\Trees"]
    }
  }
}
```

Other keys: `cwd`, `disabled`, `timeoutSeconds`, `enabledTools` and `disabledTools` (to offer only some tools).

## Check it {#check}

The server manager (IDE, app, or `/mcp` in the CLI) shows its status. The app has **Restart** in each server's menu.

Source: [Antigravity: MCP](https://antigravity.google/docs/mcp).

## Troubleshooting

| What you see | Why | Fix |
| --- | --- | --- |
| The server does not start | The path is not absolute, or a `\` was not doubled in JSON | Use the full path of `askrgarden-cli` from [The command to give your agent](./#command) |
| The server is listed but does not answer | It was changed while running | Use **Restart** in the menu of the server |
| A tool refuses a path | It is outside the allowed folders | Change `--root`, or add `--allow <folder>`: see [What the agent may touch](./#security) |

## Related

- [MCP server for AI agents](index.md)
- [Tool reference](tools.md)
