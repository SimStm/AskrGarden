# Run from source

For prebuilt downloads, see [Desktop programs](../desktop). To change the project, build it from the repository.

## TL;DR

1. Install Python 3.12 or newer and Node.js 22 or newer, then clone the repository.
2. Make the Python environment and build the editor once with the commands for [Windows](#windows) or [macOS and Linux](#macos-linux).
3. Run `askrgarden-cli serve --open`. The editor opens at `http://127.0.0.1:8770`.
4. Run `npm run build` in `web/` again after you update the source.

## Get the source {#get}

Clone the repository and enter its directory.

~~~sh
git clone https://github.com/SimStm/AskrGarden.git
cd AskrGarden
~~~

## What you need {#requirements}

| Tool | Version | Used for |
| --- | --- | --- |
| Python | 3.12 or newer (developed on 3.13) | the core, the command line, the local server |
| Node.js | 22 or newer | building the editor once (`web/dist`) |
| A browser | Edge, Chrome or Firefox | the editor; Edge or Chrome for the app window (`--app`) |

The core needs only one Python package, **numpy**.

## Install on Windows {#windows}

Open PowerShell in the repository folder:

```powershell
py -3.13 -m venv .venv
$env:PIP_CACHE_DIR = "$PWD\.cache\pip"
.venv\Scripts\python -m pip install -r requirements.txt
cd web; npm install; npm run build; cd ..
```

The first line makes a private Python environment in `.venv`. The last line builds the editor into `web/dist`; do it again after you update the source.

## Install on macOS or Linux {#macos-linux}

```sh
python3 -m venv .venv
PIP_CACHE_DIR="$PWD/.cache/pip" .venv/bin/python -m pip install -r requirements.txt
(cd web && npm install && npm run build)
```

## Open the editor {#open-the-editor}

```powershell
.\askrgarden-cli.cmd serve --open
```

The editor opens at `http://127.0.0.1:8770`. On macOS and Linux use `./askrgarden-cli.sh` the same way. `.\askrgarden.cmd` (`./askrgarden.sh`) starts it the way the released program does: in its own window, stopping when the window is closed.

| Option | What it does |
| --- | --- |
| `--open` | opens your default browser on the editor |
| `--app` | opens the editor in its own window, without the browser's bars (Edge or Chrome; otherwise the browser) |
| `--port 8780` | another port, if 8770 is taken |
| `--library D:\Trees` | use this folder for your trees and exports for this run |
| `--exit-when-closed` | stop the server once the editor window is closed |

The server listens only on your own computer (`127.0.0.1`). It has no accounts and is not meant to be put on a network.

## Try the command line {#try-the-cli}

```powershell
.\askrgarden-cli.cmd new out\oak.askrgarden --preset broadleaf
.\askrgarden-cli.cmd export out\oak.askrgarden -f glb -o out\oak
```

The first command writes a project from a preset; the second builds it and writes `out\oak\oak.glb` with its textures and `oak_export.json`. Every command is listed in the [command-line reference](../reference/cli).

## Run the tests (optional) {#tests}

```powershell
.venv\Scripts\python -m pytest -q tests
```

## Troubleshooting {#troubleshooting}

| What you see | Why | Fix |
| --- | --- | --- |
| The browser shows a blank page or "not found" | The editor is not built | Run `npm run build` in `web/` |
| `py` is not found | Python is not installed, or came without the launcher | Install Python 3.12+ from python.org, or use `python` instead of `py -3.13` |
| Port 8770 is in use | Another program, or another AskrGarden, uses it | `serve --port 8780` |
| `--app` opens a normal browser tab | Edge or Chrome was not found | Use the tab: the editor works the same |

## Related

- [Desktop programs](../desktop.md)
- [Your first tree](first-tree.md)
- [Command line](../reference/cli.md)
