# Claude Code and Claude Desktop

The command and the Windows form are explained in [The command to give your agent](./#command).

## Claude Code {#claude-code}

Add the server from a terminal. Everything after `--` is the server's own command line:

```sh
claude mcp add --transport stdio --scope user treegen -- /path/to/TreeGenerator/treegen.sh mcp --root /home/you/trees
```

On Windows, with the Python form:

```sh
claude mcp add --transport stdio --scope user --env PYTHONPATH=C:\path\to\TreeGenerator treegen -- C:\path\to\TreeGenerator\.venv\Scripts\python.exe -m treegen mcp --root C:\Users\you\Trees
```

`--scope` decides where the entry is stored:

| Scope | Where | For |
| --- | --- | --- |
| `local` (default) | your user settings, for the current project only | you, in this project |
| `project` | `.mcp.json` at the project root | everyone who clones the project |
| `user` | your user settings | you, in every project |

Put `--env` before the server name and keep another option between them, as above: the CLI reads a name that comes
right after `--env` as one more variable.

A project's `.mcp.json` looks like this:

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

**Check it:** `claude mcp list` shows `Connected` or `Failed to connect`; inside a session, `/mcp` shows the server
and its tools. A server from `.mcp.json` waits for your approval the first time you start `claude` in that folder.

Source: [Claude Code: MCP](https://code.claude.com/docs/en/mcp).

## Claude Desktop {#claude-desktop}

1. Open **Settings** from the Claude menu of the system menu bar (not the settings inside the window), go to the
   **Developer** tab and click **Edit Config**. It opens `claude_desktop_config.json`, creating it if needed:

   | System | File |
   | --- | --- |
   | macOS | `~/Library/Application Support/Claude/claude_desktop_config.json` |
   | Windows | `%APPDATA%\Claude\claude_desktop_config.json` |

2. Add the server:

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

   On macOS, `"command": "/path/to/TreeGenerator/treegen.sh"` and `"args": ["mcp", "--root", "/Users/you/trees"]`.
   In JSON, every `\` of a Windows path is written `\\`.
3. Quit Claude Desktop completely and start it again.

**Check it:** in a chat, open the menu at the bottom left of the message box (**Add files, connectors, and more**),
then **Connectors**: `treegen` is listed with its tools.

Source: [MCP: Connect to local MCP servers](https://modelcontextprotocol.io/docs/develop/connect-local-servers).
