# An autumn oak in Unity

Start from a ready oak, dress it for autumn and see it in a scene, with wind and levels of detail.

You need the editor and a Unity 6 project with URP.

## 1. Open the oak {#open}

Press `Ctrl+O`, open **Templates** and pick **english_oak** from the broadleaf trees. Save it with `Ctrl+S`: the copy in your
library is yours to change.

## 2. Pick the season {#season}

Open **Season** in the bar over the 3D view and choose **Autumn**. The leaves change colour and part of them falls.

![The Season menu and an oak in autumn](/images/editor/seasons.png)

To change the colours, select the leaf material and open **Leaves by season** ([Seasons](../building/seasons)).

## 3. Prepare Unity {#unity}

**File > Install engine support…**, choose **Unity** and your project folder. You do this once per project.

## 4. Export {#export}

Press `Ctrl+E`. Pick **FBX**, keep **Include textures** on, turn **Include impostor** on and export to a folder. Or use the command
line:

```sh
askrgarden-cli export oak.askrgarden -f fbx -o out/oak_autumn --season autumn --impostor
```

## 5. Place it {#place}

Copy the whole folder into `Assets/`. The package makes the materials, the LOD Group and a prefab beside the model. Drag the
prefab into the scene, then add **GameObject > AskrGarden > Wind** and press Play.

## If something looks wrong {#wrong}

- **White or solid leaves:** the textures were not copied with the FBX.
- **No wind:** there is no Wind object in the scene.
- More in [Unity package](../engines/unity-package).
