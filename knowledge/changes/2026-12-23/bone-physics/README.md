# Physics and sway for trees with bones (Unity)

**Why:** a skeleton alone does nothing; pushing a branch or felling a tree needed joints, colliders and tuning by hand.

- New menu `Assets > AskrGarden > Make Physics And Sway Prefabs`: `AskrBoneSetup.cs` and the component `AskrBones` (push, fell).
- Fix: `Set Up Tree` skipped skinned meshes, so a tree exported with bones got neither its materials nor its LOD Group.
- New checks `AskrBonesCheck.Run` and `AskrBonesCheck.Wind`.

Rules and measures: [bones](../../../product/bones.md).
