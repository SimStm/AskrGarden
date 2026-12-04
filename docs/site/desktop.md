# Desktop programs

AskrGarden ships as two programs in one folder, for **Windows, Linux and macOS**. You need no Python, no Node and no
installer: download, unzip, double-click.

## Download {#download}

Open the [releases page](https://github.com/SimStm/TreeGenerator/releases) and pick the zip for your system:

| File | System |
| --- | --- |
| `askrgarden-<version>-windows-x64.zip` | Windows 10 or 11, 64-bit |
| `askrgarden-<version>-linux-x64.zip` | Linux, 64-bit |
| `askrgarden-<version>-macos-arm64.zip` | macOS on Apple Silicon (M1 or newer) |

`SHA256SUMS.txt` next to them lets you check that a download is complete. Unzip the folder anywhere you like, for
example `D:\Programs\AskrGarden`.

## The two programs {#programs}

| Program | What it does |
| --- | --- |
| `askrgarden` (`askrgarden.exe` on Windows) | the editor in its own window (Edge or Chrome in app mode, else your browser). Closing the window stops it. Starting it again while it is open just opens another window on the same editor. |
| `askrgarden-cli` (`askrgarden-cli.exe`) | the command line: every command of the [command-line reference](./reference/cli), with `askrgarden-cli` in place of `treegen` |

```powershell
.\askrgarden-cli.exe --version
.\askrgarden-cli.exe new D:\Trees\oak.treegen.json --preset broadleaf
.\askrgarden-cli.exe export D:\Trees\oak.treegen.json -f glb,fbx -o D:\Trees\oak
```

The examples, the editor and the engine packages travel inside the folder (`_internal`). Your trees, exports and
settings live outside it (`Documents/AskrGarden` and your system's settings folder), so a new version can simply
replace the old folder.

### First start on Windows and macOS {#first-start}

The programs are not signed yet, so the system asks once:

- **Windows:** SmartScreen shows "Windows protected your PC": click **More info**, then **Run anyway**.
- **macOS:** right click `askrgarden` > **Open**, then **Open** again. If macOS still refuses, remove the download
  mark once in Terminal: `xattr -dr com.apple.quarantine <the unzipped folder>`.

## Running from source {#from-source}

From a source checkout ([Install and run](./guide/install)) the same two programs start with `askrgarden.cmd` and
`askrgarden-cli.cmd` (`askrgarden.sh` and `askrgarden-cli.sh` on macOS and Linux). `treegen.cmd` and
`python -m treegen` keep working as before.

## How a release is made {#releases}

A release is made by a GitHub Actions workflow started by hand (**Actions > Release > Run workflow**, choosing
`patch`, `minor` or `major`). It decides the version, builds the editor, runs the tests, builds and smoke-tests the
three systems, and only when all of them pass tags the version and publishes the zips with the notes from the
CHANGELOG.

## Not there yet {#not-yet}

No installer (Start menu entry, file association, PATH), no code signing, no update check, and macOS gets a plain
folder rather than an `.app`. The Linux and macOS builds are tested by the release workflow but have not been opened
on a desktop yet.
