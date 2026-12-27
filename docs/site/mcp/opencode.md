# OpenCode

The command and the Windows form are explained in [The command to give your agent](./#command).

## TL;DR

1. Run `opencode mcp add askrgarden --` followed by the full path of `askrgarden-cli` and `mcp --root <folder>`.
2. Add `--global` to have it in every project.
3. Check it with `opencode mcp list`, or `/mcps` inside OpenCode.

## Add the server {#add}

The simplest way is OpenCode's own command, run in your project folder. Add `--global` to make the server available in every project:

```sh
opencode mcp add askrgarden -- /Applications/AskrGarden.app/Contents/MacOS/askrgarden-cli mcp --root /Users/you/trees
```

On Windows:

```sh
opencode mcp add askrgarden -- C:\Users\you\AppData\Local\Programs\AskrGarden\askrgarden-cli.exe mcp --root C:\Users\you\Trees
```

The entry it writes in the project configuration has this shape. In OpenCode the command and its arguments are one array, and a local server has `"type": "local"`:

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

Other fields: `cwd`, `timeout`, and `disabled` to keep the entry without connecting it.

::: warning Check the file it wrote
OpenCode's documentation describes this newer layout, with the servers under `mcp.servers`. Older OpenCode versions put each server directly under `mcp` with an `enabled` field. If you write the file by hand, compare with what `opencode mcp add` writes on your version.
:::

## Check it {#check}

`opencode mcp list` lists the server; `/mcps` inside OpenCode shows it.

Source: [OpenCode: MCP servers](https://opencode.ai/docs/mcp-servers/).

## Troubleshooting

| What you see | Why | Fix |
| --- | --- | --- |
| The server does not start | The path is not absolute, or a `\` was not doubled in JSON | Use the full path of `askrgarden-cli` from [The command to give your agent](./#command) |
| A file written by hand is refused | Older versions put each server directly under `mcp` | Compare with what `opencode mcp add` writes |
| A tool refuses a path | It is outside the allowed folders | Change `--root`, or add `--allow <folder>`: see [What the agent may touch](./#security) |

## Related

- [MCP server for AI agents](index.md)
- [Tool reference](tools.md)
