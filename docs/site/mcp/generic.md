# Any stdio client

Any program that speaks MCP over **stdio** can use AskrGarden. The command and the Windows form are explained in [The command to give your agent](./#command).

## TL;DR

1. Give your client the command `askrgarden-cli mcp --root <folder>`, with full paths.
2. Choose **stdio** as the transport.
3. Call `workspace_info` first: it lists the folders the server may touch.
4. To test without a client, use the MCP Inspector.

## What the client must do {#contract}

- Start `askrgarden-cli mcp` as a child process, with the arguments you chose.
- Send JSON-RPC 2.0 messages on its standard input, one per line (UTF-8), and read the answers from its standard output, one per line.
- Read the server's log lines from standard error, if wanted: the server writes nothing else to standard output.
- To stop it, close its standard input.

Most clients take the same JSON entry, named `mcpServers`:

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

## Protocol versions {#versions}

The server answers the `2026-07-28` revision (with `server/discover`) and the older handshake revisions `2025-11-25`, `2025-06-18`, `2025-03-26` and `2024-11-05` (`initialize`, then `notifications/initialized`). It offers tools, resources and prompts. Not implemented, on purpose: subscriptions, progress, cancellation and logging notifications.

## Try it by hand {#try}

The MCP Inspector starts a server and lets you call its tools from the browser:

```sh
npx @modelcontextprotocol/inspector /Applications/AskrGarden.app/Contents/MacOS/askrgarden-cli mcp --root /Users/you/trees
```

It needs Node.js. Call `workspace_info` first: it lists the folders the server may touch.

Source: [MCP specification: transports](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports).

## Troubleshooting

| What you see | Why | Fix |
| --- | --- | --- |
| The server does not start | The path is not absolute, or a `\` was not doubled in JSON | Use the full path of `askrgarden-cli` from [The command to give your agent](./#command) |
| The client cannot read an answer | It mixes standard error with standard output | Read the messages from standard output only |
| A tool refuses a path | It is outside the allowed folders | Change `--root`, or add `--allow <folder>`: see [What the agent may touch](./#security) |

## Related

- [MCP server for AI agents](index.md)
- [Tool reference](tools.md)
