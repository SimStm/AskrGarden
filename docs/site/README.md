# AskrGarden documentation site

Use Node.js 22.23.4 or later. Run these commands in this directory.

~~~sh
npm ci
npm run docs:dev
npm run build:forge
npm run docs:preview
~~~

Open /askrgarden/docs/ or /askrgarden/docs/pt-br/ on the local server. Both build commands
(`docs:build` and `build:forge`) run locale checks and render Astro Starlight into `dist/`.
Edit the English Markdown here and the corresponding pages in `pt-BR/`. The preparation
script adapts reference headings, links and callouts into the ignored `src/content/docs/` tree.
Run it again after editing Markdown. Keep explicit heading IDs identical across languages.

## Generated pages and pictures

Some pages and pictures are written by scripts in `scripts/` (repository root). Never edit their output by hand;
run the script again after the code changes. From the repository root:

| Script | Writes | From |
| --- | --- | --- |
| `.venv/Scripts/python scripts/docs_nodes.py` | `reference/nodes.md` and one page per node in `nodes/` (both languages) | the node registry; the first settings, usual links, guides and picture of each node are in `scripts/docs_node_pages.py` |
| `.venv/Scripts/python scripts/docs_cli.py` | `reference/cli.md` (both languages) | the CLI parser; Portuguese help is a table in the script, and missing strings are printed |
| `.venv/Scripts/python scripts/docs_mcp.py` | `mcp/tools.md` (both languages) | the MCP server's tool list |
| `.venv/Scripts/python scripts/docs_renders.py` | `public/images/renders/*.png` | comparison strips rendered on the CPU by the impostor rasteriser |
| `node scripts/docs_screenshots.mjs` | `public/images/editor/*.png` | the editor, driven headless in Edge or Chrome (needs `web/dist`) |

On macOS and Linux use `.venv/bin/python`. `docs_screenshots.mjs` takes `--only name,name` to redo some pictures and
`--lang pt` for Portuguese UI (the site uses the English pictures in both languages).

Other pictures come from the repository: `public/images/*.png` are copies of `docs/images/`, `public/brand/` of
`docs/brand/`, and `public/images/export/` are atlases from one export of `samples/broadleaf_textured.askrgarden`
with `--impostor --cards 3 --card-px 384`.

## Writing pages

- Short sentences, plain words, no marketing. Say when something has not been checked (an engine shader never run).
- Editor labels must match the editor (`web/src/i18n.ts` and the node registry) in each language.
- Code, file names and ids stay in English in both languages.
- Add pages in both languages and list them in `scripts/pages.mjs`: the sidebar and the build follow that file.

### The page layout

Every page starts with a short introduction and `## TL;DR`, a numbered list of 3 to 7 steps that is enough for a reader in a hurry. The site shows it in a highlighted box (`src/styles/docs.css`).

- A **guide** goes on with the tasks and ends with `## Troubleshooting` (a table: What you see, Why, Fix) and `## Related` (3 to 5 links).
- A **node page** goes on with `## How to use`, one section per group of settings (Setting, Default, Range, What it does) and `## Related`.
- In Portuguese the headings are "TL;DR", "Como usar", "Solução de problemas" (O que você vê, Por quê, Solução) and "Relacionados".

`npm run check` fails when a page breaks this layout, when the two languages differ or when a link, anchor or picture is missing. Exceptions are in `exempt`, in `scripts/pages.mjs`. Pages under `pending` only print a warning: bring them to the layout and remove them from the list.
