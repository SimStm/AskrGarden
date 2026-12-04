# Desktop app (planned)

::: warning Planned, not built
There is no installable AskrGarden yet. This page describes the plan (roadmap `desktop-app`), which may change. Today
you run AskrGarden from its source folder: [Install and run](./guide/install).
:::

## What exists today {#today}

The editor already behaves like a desktop program inside the browser: menus, panels, shortcuts, dialogs, your own
folder in `Documents/AskrGarden`. `treegen serve --app` opens it in its own window (Microsoft Edge or Chrome in app
mode), without the browser's bars.

![The editor running as an app window](/images/editor-layout.png)

## The plan {#plan}

Someone with no Python and no Node installs AskrGarden on **Windows, macOS or Linux** and gets two programs in one
package:

| Program | Kind | Does |
| --- | --- | --- |
| `AskrGarden` | a window, no console | starts the local server on a free port and opens the editor; quits it when the window closes |
| `treegen` | the command line | the same commands as today |

Both share one copy of Python and numpy, packaged with PyInstaller (folder mode, so nothing is unpacked to a
temporary folder on every start).

| System | Planned delivery |
| --- | --- |
| Windows | an installer with a Start menu entry, `.treegen.json` / `.treegenz` file association and an option to add `treegen` to the PATH; also a plain zip |
| macOS | `AskrGarden.app` in a `.dmg`; a documented one-line link to put `treegen` on the PATH |
| Linux | a `.tar.gz` (maybe an AppImage), a `.desktop` file and a link in `~/.local/bin` |

The first version only tells you when a newer release exists; it does not update itself. Your trees stay in
`Documents/AskrGarden`, outside the program.
