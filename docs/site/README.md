# AskrGarden documentation site

The user documentation of AskrGarden, built with [VitePress](https://vitepress.dev) 1.6.4. English pages sit at the
root of this folder; Brazilian Portuguese pages sit in `pt-BR/` with the **same file tree**.

Nothing is installed globally: `node_modules/` stays in this folder and npm's cache goes to the repository's
`.cache/npm`.

## Run and build

```powershell
cd docs/site
npm install --cache ../../.cache/npm
npm run docs:dev        # local preview with live reload
npm run docs:build      # checks the two locales, then builds into .vitepress/dist
npm run docs:preview    # serves the built site
```

`npm run check` (also run before every build) compares each English page with its `pt-BR/` twin: the page must
exist in both, with the same number of h2/h3 headings and code blocks and the same images. Keep headings' explicit
ids (`## Title {#id}`) identical in both languages so links and anchors work in both.

## Generated pages and pictures

Some pages and pictures are written by scripts in `scripts/` (repository root). Never edit their output by hand;
run the script again after the code changes. From the repository root:

| Script | Writes | From |
| --- | --- | --- |
| `.venv/Scripts/python scripts/docs_nodes.py` | `reference/nodes.md` (both languages) | the node registry |
| `.venv/Scripts/python scripts/docs_cli.py` | `reference/cli.md` (both languages) | the CLI parser; Portuguese help is a table in the script, and missing strings are printed |
| `.venv/Scripts/python scripts/docs_mcp.py` | `mcp/tools.md` (both languages) | the MCP server's tool list |
| `.venv/Scripts/python scripts/docs_renders.py` | `public/images/renders/*.png` | comparison strips rendered on the CPU by the impostor rasteriser |
| `node scripts/docs_screenshots.mjs` | `public/images/editor/*.png` | the editor, driven headless in Edge or Chrome (needs `web/dist`) |

On macOS and Linux use `.venv/bin/python`. `docs_screenshots.mjs` takes `--only name,name` to redo some pictures and
`--lang pt` for Portuguese UI (the site uses the English pictures in both languages).

Other pictures come from the repository: `public/images/*.png` are copies of `docs/images/`, `public/brand/` of
`docs/brand/`, and `public/images/export/` are atlases from one export of `samples/broadleaf_textured.treegen.json`
with `--impostor --cards 3 --card-px 384`.

## Writing pages

- Short sentences, plain words, no marketing. Say when something has not been checked (an engine shader never run).
- Editor labels must match the editor (`web/src/i18n.ts` and the node registry) in each language.
- Code, file names and ids stay in English in both languages.
- Add a page in both languages and add its id to `pages` in both label sets of `.vitepress/config.mts`.
