# Antigravity

Google Antigravity reads MCP servers from `mcp_config.json`. The command and the Windows form are explained in
[The command to give your agent](./#command).

## Open the configuration {#open}

| Where | How |
| --- | --- |
| the IDE | **…** in the agent side panel > **MCP Servers** > **Manage MCP Servers** > **View raw config** |
| the app | **Customizations** > **Installed** > **MCP Servers**; **Copy Config File Path** gives the file's path |
| the CLI | `/mcp` opens the server manager, with status and reload |

The files are `~/.gemini/config/mcp_config.json` (every workspace) and `<workspace>/.agents/mcp_config.json` (one
workspace).

## Add the server {#add}

```json
{
  "mcpServers": {
    "treegen": {
      "command": "/path/to/TreeGenerator/treegen.sh",
      "args": ["mcp", "--root", "/home/you/trees"]
    }
  }
}
```

On Windows:

```json
{
  "mcpServers": {
    "treegen": {
      "command": "C:\\path\\to\\TreeGenerator\\.venv\\Scripts\\python.exe",
      "args": ["-m", "treegen", "mcp", "--root", "C:\\Users\\you\\Trees"],
      "env": { "PYTHONPATH": "C:\\path\\to\\TreeGenerator" }
    }
  }
}
```

Other keys: `cwd`, `disabled`, `timeoutSeconds`, `enabledTools` and `disabledTools` (to offer only some tools).

## Check it {#check}

The server manager (IDE, app, or `/mcp` in the CLI) shows its status. The app has **Restart** in each server's menu.

Source: [Antigravity: MCP](https://antigravity.google/docs/mcp).
