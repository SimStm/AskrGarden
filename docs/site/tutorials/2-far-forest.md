# A distant forest with impostors

Far away, a tree can be one small card instead of thousands of triangles. Here you bake that card, check it and export it.

## TL;DR

1. Open a tree and click **Impostor**, the last button of the LOD row.
2. Turn the camera and compare it with the mesh in **Side by side**.
3. Press `Ctrl+E`, turn **Include impostor** on and pick an **Impostor quality**.
4. Export: the impostor is the last LOD.
5. In Unity, let **Askr Forest** draw thousands of them.

## 1. See the impostor {#see}

Open a tree. In the LOD row of the 3D view, click the last button, **Impostor**. The status bar says *Baking impostor…*.

![The mesh (left) and its impostor (right) in the editor](/images/impostor.png)

**Side by side** shows the mesh next to it. Turn the camera: the two should look alike from every direction.

## 2. The graphics card does the work {#card}

The graphics card draws the impostor, in about a second once the card is open; the first one of a session takes a few seconds more.

If the computer has no compatible card, a window tells you so. The processor then draws the impostor (10 to 25 s), and the option is turned off for the next ones. To try the card again: **Preferences → General → Draw impostors with the graphics card**.

![The window shown when there is no compatible graphics card](/images/editor/gpu-notice.png)

## 3. Choose the size {#size}

In the export dialog, **Impostor quality**:

| For | Quality |
| --- | --- |
| mobile, or trees that are always far away | **Light** |
| most trees | **Standard** |
| trees the player looks at | **High** |
| a few hero trees seen in 4K | **Max** |

To keep a choice in the project, set **Views per side** and **Pixels per view** in **Tree output → Impostor**. The numbers of each quality are in [Sharper impostors](../building/impostors#quality).

## 4. Export {#export}

Turn **Include impostor** on in the export dialog, or:

```sh
askrgarden-cli export oak.askrgarden -f fbx -o out/oak --impostor
```

The impostor is the last LOD. It takes over when the tree is about 12% of the height of the screen.

## 5. Many trees {#many}

In Unity, the package draws large stands on the graphics card: [Impostors and large forests in Unity](../engines/unity-impostors).

## Troubleshooting

| What you see | Why | Fix |
| --- | --- | --- |
| The first impostor takes a few seconds | The graphics card is being opened | The next ones take about a second |
| A window says there is no compatible graphics card | The processor draws instead, in 10 to 25 s | Go on: the impostor works the same way |
| The old impostor stays after an edit | A new one is made only when you ask | Click **Bake impostor again** |
| The export has no impostor | **Include impostor** or **Include textures** is off | Turn both on |

## Related

- [Impostors](../building/impostors.md)
- [Impostors and large forests in Unity](../engines/unity-impostors.md)
- [The export dialog](../export/dialog.md)
