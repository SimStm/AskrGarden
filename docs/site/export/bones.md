# Bones

Bones are for physics and animation in the engine: a tree that falls, a branch that is pushed, a keyframed motion. For wind you do not need them: the [wind data](../building/lods-and-wind#wind) works without bones and costs much less.

## TL;DR

1. Go to the **Wind** workspace and open **Skeleton**.
2. Turn **Export bones** on and set **Down to level**: 0 for the trunk, 1 for the main branches too.
3. Export **FBX**, **GLB** or **glTF**.
4. In Unity, run **Assets > AskrGarden > Make Physics And Sway Prefabs** for the joints.

## Turn them on {#on}

![The Skeleton tab with the bones of an oak](/images/editor/skeleton.png)

In the **Wind** workspace, open the **Skeleton** tab (or the **Bones** group of the **Tree output** node):

| Field | What it does |
| --- | --- |
| **Export bones** | writes the skeleton with the model |
| **Down to level** | 0 = trunk only, 1 = also the main branches, and so on |
| **Bones per branch** | on the longest one; shorter ones get fewer |
| **At most** | the total; the biggest branches come first |

The tab lists the branches with bones. Pick one to see it in the 3D view. Twigs and leaves without bones follow the branch they grow on.

## Formats {#formats}

FBX, GLB and glTF carry the skeleton and the weights, the same in every LOD. OBJ, USD and FBX through Blender do not, and the export says so. Animation clips, joints and colliders are not in the files: in Unity, **Assets > AskrGarden > Make Physics And Sway Prefabs** makes a tree you can push and fell, and one with a looping sway.

Checked in Unity 6000.6 with FBX, and in Godot 4.8 and Blender 5.3 with GLB and FBX. Not checked in Unreal.

## Troubleshooting

| What you see | Why | Fix |
| --- | --- | --- |
| The model has no bones | OBJ, USD and FBX through Blender do not carry them | Export FBX, GLB or glTF |
| A branch has no bone | It is below **Down to level**, or past the total | Raise **Down to level** or **At most** |
| The tree does not fall | The file has no joints or colliders | Make them in the engine; in Unity, with the prefab command |

## Related

- [A tree you can push and fell in Unity](../tutorials/6-falling-tree.md)
- [LODs and wind data](../building/lods-and-wind.md)
- [Unity package](../engines/unity-package.md)
