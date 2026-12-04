# MCP server for AI agents

The **Model Context Protocol** (MCP) lets an AI agent call tools that a program offers. `treegen mcp` is
AskrGarden's MCP server: an agent such as Claude Code, Claude Desktop, Codex, OpenCode, Cursor or Antigravity can
create a tree from a preset, change its node graph, look at a preview picture, read the numbers and export it, through
the same core as the editor and the command line. The same project gives the same bytes as `treegen export`.

::: info In validation
The server is written and tested in the repository (roadmap `mcp-server`, in validation). The client pages below
follow each client's official documentation as read in December 2026; they have not all been tried with AskrGarden.
:::

## Start the server {#start}

```sh
treegen mcp --root <workspace folder> [--library <folder>] [--allow <folder>]
```

| Option | Meaning |
| --- | --- |
| `--root` | the workspace folder: relative paths in tool arguments start here (default: the current folder) |
| `--library` | your library folder (default: the editor's saved setting, else `Documents/AskrGarden`) |
| `--allow` | one more folder the tools may read and write; repeat it for several |

The server talks over **stdio**: the agent's program starts it and exchanges JSON messages through its input and
output. You do not run it by hand; you add it to your agent's configuration. The process ends when the agent
closes it.

## The command to give your agent {#command}

Every client needs a command and its arguments. Use absolute paths.

| System | Command | Arguments |
| --- | --- | --- |
| macOS, Linux | `/path/to/TreeGenerator/treegen.sh` | `mcp --root /home/you/trees` |
| Windows | `C:\path\to\TreeGenerator\.venv\Scripts\python.exe` | `-m treegen mcp --root C:\Users\you\Trees`, with the environment variable `PYTHONPATH=C:\path\to\TreeGenerator` |

On Windows the launcher `treegen.cmd` is a batch file. Some clients start a command without a shell and cannot run a
batch file, so the Python form above is the safe one: it starts the same server.

## What the agent may touch {#security}

- The tools read and write **only** inside the allowed folders: the workspace root, your library folder and each
  `--allow` folder. Any other path is refused with a message that lists the allowed folders.
- The sample trees that ship with AskrGarden are read-only. An agent copies one with `save_project` before changing
  it.
- A project whose textures or meshes point outside the allowed folders is refused.
- No network access, no shell. The only other program it may start is PBrokkR (PBRGenerator), for
  `make_textures`, when you configured it.
- Exports overwrite files with the same name in the output folder (default `<root>/out/exports/<project name>`).
- Like `treegen serve`, the server is local and single-user and has no login. Start it only from a client you trust,
  and keep `--allow` narrow.

## A typical session {#session}

1. `list_presets`, then `new_project` from the preset closest to what you asked for.
2. `describe_node` to learn a node's parameters, then `set_params` to change them.
3. `validate_project` and `build_project` to check the result and read the numbers (height, crown, triangles per
   LOD).
4. `render_preview` to look at a picture; repeat 2–4.
5. `export_project` to write GLB, glTF, FBX, OBJ or USD with textures and, if wanted, the impostor.

Two ready-made prompts help: `build_tree_from_description` and `tune_tree`. See the [Tool reference](./tools).

## Set it up in your agent {#setup}

| Agent | Page |
| --- | --- |
| Claude Code, Claude Desktop | [Claude Code and Claude Desktop](./claude) |
| Codex | [Codex](./codex) |
| OpenCode | [OpenCode](./opencode) |
| Cursor | [Cursor](./cursor) |
| Antigravity | [Antigravity](./antigravity) |
| anything else that speaks MCP over stdio | [Any stdio client](./generic) |
