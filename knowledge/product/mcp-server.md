---
type: Reference
title: MCP server
description: The treegen MCP server (stdio) that lets AI agents build, edit, preview and export trees; how to start it, which folders it may touch, every tool, and a client config.
tags: [product, mcp, agents, cli]
---

# MCP server

`askrgarden-cli mcp` runs a [Model Context Protocol](https://modelcontextprotocol.io) server on stdin / stdout so an AI
agent (Claude Desktop, Claude Code, an IDE agent) can do what the CLI and the editor do: create a tree from a
preset, edit its node graph, look at a preview, read the numbers, and export GLB / glTF / FBX / OBJ / USDA.

It is a thin wrapper over `treegen.api` and the helpers the CLI uses (rule: `knowledge/rules/one-pipeline.md`). It
holds no geometry code and **no state between calls**: every tool takes the project file path and reads or writes
the file, so the same document gives the same bytes as `askrgarden-cli export`. Standard library only, no `mcp` SDK, no
network access. Code: `treegen/mcp_server.py`. Tests: `tests/test_mcp.py`.

## Start it

```
askrgarden-cli mcp [--root DIR] [--library DIR] [--allow DIR ...]
```

| Flag | Meaning |
| --- | --- |
| `--root DIR` | Workspace folder. Relative paths in tool arguments start here. Default: the current folder. |
| `--library DIR` | The user library folder (saved trees). Default: the editor's saved setting, else `Documents/AskrGarden`. |
| `--allow DIR` | One more folder the tools may read and write. Repeatable. |

Launchers: `askrgarden-cli.cmd mcp ...` (Windows), `./askrgarden-cli.sh mcp ...` (macOS / Linux). Nothing is printed to stdout
except JSON-RPC messages; logs and stray prints go to stderr. The process ends when stdin closes.

Protocol: newline-delimited JSON-RPC 2.0 (UTF-8, one message per line). Revision `2026-07-28` (every request
carries `_meta["io.modelcontextprotocol/protocolVersion"]`, `server/discover`, results with `resultType`) and the
older handshake revisions `2025-11-25`, `2025-06-18`, `2025-03-26` and `2024-11-05` (`initialize`, then
`notifications/initialized`): the requested version is echoed when supported, else `2025-11-25` is offered. An
unknown version in a modern request answers error `-32022` with the supported list. Notifications are never
answered. Not implemented, by design: subscriptions, progress, cancellation, logging notifications.

Tool errors (bad arguments, invalid project, path refused) come back as a normal result with `isError: true` and a
message that says how to fix the call. Protocol errors (unknown tool or method, bad JSON) are JSON-RPC errors
(`-32700`, `-32600`, `-32601`, `-32602`, `-32603`). Every tool has an `inputSchema` (every property described), an
`outputSchema`, annotations (read-only / destructive / idempotent) and returns `structuredContent` plus a text copy.

## Security model

- Tools read and write **only** inside the *allowed folders*: the workspace root, the library folder and every
  `--allow` folder. The `samples/` folder that ships with treegen is **read-only** (copy a sample with
  `save_project(copy_from=...)`).
- Any other path, relative (`..`) or absolute, is refused with a message that lists the allowed folders. The
  `workspace_info` tool reports them.
- A project whose texture, manifest or mesh references resolve outside the readable folders is refused for build,
  export, preview, save and patch.
- Project files must be named `*.treegen.json`; previews are saved only as `.png`.
- No network access, no shell, no other program is started, except `make_textures`, which runs PBrokkR (the
  installed program or a checkout, found as `pbrokkr-integration.md` says) on an image inside the allowed folders.
- The same tools are the features of the Forge app contract: `askrgarden-cli manifest` lists them and
  `askrgarden-cli call <tool> --args JSON` runs one (`forge-apps.md`). `call` is **not** confined to the allowed
  folders, like every other CLI command: it is a person or another Forge app at the command line.
- Exports overwrite files of the same name in the output folder (default `<root>/out/exports/<project name>`).
- The server is local and single-user, like `askrgarden-cli serve`: it has no authentication. Start it only from the
  client you trust, and keep `--allow` narrow.

## Tools

All tools take `path` = a `.treegen.json` file (relative to the root, or absolute inside an allowed folder), except
`import_speedtree`, which takes a SpeedTree `.spm` / `.stt` file (`knowledge/product/spm-import.md`).
Editing tools save the file and return the validation of the result (`ok`, `errors`, `warnings`).

| Tool | Purpose | Main arguments | Result |
| --- | --- | --- | --- |
| `workspace_info` | Folders it may touch, library, samples, formats, version | none | folders, `export_formats`, counts |
| `list_nodes` | Node types with category, summary and ports (`askrgarden-cli nodes`) | `category`, `language` | `nodes[]`, `categories`, `value_types` |
| `describe_node` | One node type: ports and every parameter (kind, default, range, options, help en / pt) | `type`, `language` | `params[]`, ports, `value_hint` |
| `list_presets` | Base presets and ~40 species for `new_project` | `category`, `kind`, `language` | `presets[]`, `categories` |
| `new_project` | Write a project from a preset (`askrgarden-cli new`) | `path`, `preset`, `name`, `seed`, `overwrite` | summary + validation |
| `read_project` | Summary, one node in detail, or the full document | `path`, `view`, `node` | nodes, edges, or `document` |
| `validate_project` | Check a project (`askrgarden-cli validate`) | `path` | `ok`, `errors[]`, `warnings[]` |
| `save_project` | Write a full document, or copy a project / sample (rebases texture paths) | `path`, `doc` or `copy_from`, `name`, `overwrite`, `allow_invalid` | validation, `notes` |
| `set_params` | Set node parameters, checked against the registry; `null` resets | `path`, `node`, `params` | `set`, `reset_to_default`, validation |
| `add_node` | Add an unconnected node | `path`, `type`, `id`, `params` | node id, ports, validation |
| `connect` | Edge `node.port -> node.port` (types must match) | `path`, `from`, `to`, `replace` | `connected`, `replaced` |
| `disconnect` | Remove edge(s) into an input | `path`, `to`, `from` | `removed` |
| `remove_node` | Delete a node and its edges | `path`, `node`, `force` | `removed_node`, `removed_connections` |
| `set_project_settings` | Name, seed, export defaults | `path`, `name`, `seed`, `export` | validation |
| `apply_patch` | RFC 6902 JSON Patch on the document, all or nothing | `path`, `operations`, `dry_run` | `saved`, validation |
| `build_project` | Evaluate all LODs; height, crown, bounds, triangles per LOD, warnings (`askrgarden-cli build`) | `path`, `impostor` | stats, `lods[]`, `materials`, `warnings` |
| `render_preview` | PNG picture (orthographic three-quarter view, transparent background) | `path`, `size`, `save_to` | image content + metadata |
| `export_project` | Write GLB / glTF / FBX / OBJ / USDA with textures, atlas, cards, impostor, or a SpeedTree `.spm` (`"spm"` in `formats`: patched copy of the original, or new synthesized project; `spm_write_back: true` overwrites the original; `knowledge/product/spm-export.md`) | `path`, `formats`, `all_formats`, `out_dir`, `textures`, `atlas`, `cards`, `impostor`, `fbx_via`, `spm_write_back` | `files[]`, `warnings`, stats, `spm` report |
| `import_info` | Inspect a mesh, a PBRGenerator manifest or a `.pbrpack` / `.zip` pack; optionally extract it (`askrgarden-cli import`) | `path`, `project`, `extract` | `kind`, `info` |
| `import_speedtree` | Convert a SpeedTree `.spm` / `.stt` file into an editable graph; optionally save it as `.treegen.json` (`knowledge/product/spm-import.md`) | `path`, `out`, `name`, `scale` | `doc`, `report`, `saved` |
| `pack_textures` | Write a `.pbrpack` from a PBRGenerator manifest (`askrgarden-cli pack-textures`) | `manifest`, `out`, `kind`, `name`, `tile_size_m`, `alpha_mode`, `alpha_cutoff`, `double_sided` | `path`, `bytes` |
| `pack_project` | Zip a project and its files into `.treegenz` (`askrgarden-cli pack`) | `path`, `out` | `path`, `bytes` |
| `unpack_project` | Unzip a `.treegenz` (`askrgarden-cli unpack`) | `path`, `out` | `project`, `folder` |
| `list_library` | Projects in the user library | `query`, `limit` | `projects[]`, `total`, `truncated` |
| `list_samples` | Bundled sample projects (read-only) | `query`, `limit` | `projects[]`, `note` |
| `pbrgen_status` | Is PBRGenerator found, which version (`askrgarden-cli pbrgen`) | none | `found`, `version`, `kinds`, `error` |
| `make_textures` | Make a PBR texture set from an image with PBRGenerator (`askrgarden-cli make-textures`) | `image`, `kind`, `name`, `project`, `out`, `input_kind`, `preset`, `size`, `tile_size_m`, `seam_mode`, `normal_strength`, `timeout` | `manifest`, `params`, `files`, `folder` |

Resources: `treegen://guide` (workflow and conventions), `treegen://nodes/catalog` (full node catalog),
`treegen://nodes/{type}` (template, one node type), `treegen://schema/project` (JSON Schema) and
`treegen://samples/<file>` (sample documents). Prompts: `build_tree_from_description` and `tune_tree`.

Typical session: `list_presets` -> `new_project` -> `describe_node` -> `set_params` -> `validate_project` ->
`build_project` -> `render_preview` -> repeat -> `export_project`.

Not exposed (editor-only conveniences with no agent use): settings, file browser, reveal in the file manager,
saved layouts, gallery thumbnails, the impostor preview cache (`build_project` with `impostor: true` bakes and
reports the impostor).

## Client config

Most clients take the same stdio entry: a command and its arguments. Use the absolute path of the released
`askrgarden-cli` (a real executable, so clients that start commands without a shell can run it), and set `--root`
to the folder the agent should work in. When the installer or an `add-to-path` script put it on the PATH, the bare
name `askrgarden-cli` also works in clients that read the PATH.

Windows (per-user install):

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

macOS:

```json
{
  "mcpServers": {
    "askrgarden": {
      "command": "/Applications/AskrGarden.app/Contents/MacOS/askrgarden-cli",
      "args": ["mcp", "--root", "/Users/you/trees", "--allow", "/Users/you/game/Assets/Trees"]
    }
  }
}
```

Claude Code: `claude mcp add askrgarden -- /Applications/AskrGarden.app/Contents/MacOS/askrgarden-cli mcp --root
/Users/you/trees`. From a source checkout: `<repo>/askrgarden-cli.sh`, or on Windows `"command":
"<repo>/.venv/Scripts/python.exe", "args": ["-m", "treegen", "mcp"]` with `PYTHONPATH` set to the repository folder
(the `.cmd` launchers are batch files some clients cannot start). `treegen.cmd` / `treegen.sh` in older set-ups
still work: they are aliases of `askrgarden-cli`.
