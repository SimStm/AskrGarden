# A tree you can push and fell in Unity

Export a tree with bones and let Unity's physics move it.

## 1. Turn the bones on {#bones}

Go to the **Wind** workspace, open **Skeleton** and turn **Export bones** on. **Down to level** 1 gives bones to the trunk and
the main branches: enough for a tree that falls.

![The Skeleton tab with the bones of an oak](/images/editor/skeleton.png)

## 2. Export FBX {#export}

Press `Ctrl+E`, pick **FBX** and export. Copy the folder into `Assets/` of a project with the
[Unity package](../engines/unity-package).

## 3. Make the prefabs {#prefabs}

Select the FBX in Unity and run **Assets > AskrGarden > Make Physics And Sway Prefabs**. You get a tree with joints and colliders, and
another with a looping sway.

## 4. Try it {#try}

Put the physics prefab on a ground with a collider and press Play. Push it with another body.

Use bones only on trees that need them. For wind on a whole forest, the wind data works without bones and costs much less
([Bones](../export/bones)).
