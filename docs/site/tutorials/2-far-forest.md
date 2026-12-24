# A distant forest with impostors

Far away, a tree can be one small card instead of thousands of triangles. Here you bake that card, check it and export it.

## 1. See the impostor {#see}

Open a tree. In the LOD row of the 3D view, click the last button, **Impostor**. The status bar says *Baking impostor…*.

![The mesh (left) and its impostor (right) in the editor](/images/impostor.png)

**Side by side** shows the mesh next to it. Turn the camera: the two should look alike from every direction.

## 2. The graphics card does the work {#card}

The graphics card draws the impostor, in about a second once the card is open; the first one of a session takes a few seconds
more.

If the computer has no compatible card, a window tells you so. The processor then draws the impostor (10 to 25 s), and the option
is turned off for the next ones. To try the card again: **Preferences → General → Draw impostors with the graphics card**.

![The window shown when there is no compatible graphics card](/images/editor/gpu-notice.png)

## 3. Choose the size {#size}

In **Tree output → Impostor**:

| For | Views per side | Pixels per view |
| --- | --- | --- |
| mobile | 6 | 128 |
| most games | 8 | 256 |
| a tree the player gets near | 12 | 512 |

## 4. Export {#export}

Turn **Include impostor** on in the export dialog, or:

```sh
askrgarden-cli export oak.askrgarden -f fbx -o out/oak --impostor
```

The impostor is the last LOD. It takes over when the tree is about 12% of the height of the screen.

## 5. Many trees {#many}

In Unity, the package draws large stands on the graphics card: [Impostors and large forests in
Unity](../engines/unity-impostors).
