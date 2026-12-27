# An autumn oak in Unity

Start from a ready oak, dress it for autumn and see it in a scene, with wind and levels of detail.

You need the editor and a Unity 6 project with URP.

## TL;DR

1. Open **english_oak** from **Templates** and save it.
2. Pick **Autumn** in **Season**, in the bar over the 3D view.
3. Install the Unity package with **File > Install engine support…**.
4. Export **FBX** with textures and the impostor.
5. Copy the folder into `Assets/`, drag the prefab into the scene and add **GameObject > AskrGarden > Wind**.

## 1. Open the oak {#open}

Press `Ctrl+O`, open **Templates** and pick **english_oak** from the broadleaf trees. Save it with `Ctrl+S`: the copy in your library is yours to change.

## 2. Pick the season {#season}

Open **Season** in the bar over the 3D view and choose **Autumn**. The leaves change colour and part of them falls.

![The Season menu and an oak in autumn](/images/editor/seasons.png)

To change the colours, select the leaf material and open **Leaves by season** ([Seasons](../building/seasons)).

## 3. Prepare Unity {#unity}

**File > Install engine support…**, choose **Unity** and your project folder. You do this once per project.

## 4. Export {#export}

Press `Ctrl+E`. Pick **FBX**, keep **Include textures** on, turn **Include impostor** on and export to a folder. Or use the command line:

```sh
askrgarden-cli export oak.askrgarden -f fbx -o out/oak_autumn --season autumn --impostor
```

## 5. Place it {#place}

Copy the whole folder into `Assets/`. The package makes the materials, the LOD Group and a prefab beside the model. Drag the prefab into the scene, then add **GameObject > AskrGarden > Wind** and press Play.

## Troubleshooting {#wrong}

| What you see | Why | Fix |
| --- | --- | --- |
| White or solid leaves | The textures were not copied with the FBX | Copy the whole export folder |
| No wind | There is no Wind object in the scene | **GameObject > AskrGarden > Wind** |
| No prefab beside the model | The Unity package is not installed | Install it and import the folder again |

## Related

- [Seasons](../building/seasons.md)
- [Unity package](../engines/unity-package.md)
- [A distant forest with impostors](2-far-forest.md)
