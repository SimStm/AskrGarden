# GPU forest

## Scope

Optional URP component for static, upright stands. Retain world position and scale in one structured buffer, append visible indices in a single compute dispatch per view, copy counts to indexed indirect arguments, and draw each submesh. Only the validation harness reads counters. Keep shadow distance independent of frustum tests. No migration of existing scenes or Shader Graph materials.

## Reproduction

Use the package README setup with a MangroveMarina mangrove LOD2, its two materials and impostor card, and MarinaURP. On Unity 6000.6 DX12 use a 512 square target, 60 degree vertical field of view, forward camera at (0,5,-20) and reverse camera at (0,5,200). Use 6 m spacing on XZ with X centred and Z starting at zero. Set mesh/draw/shadow distances to 50/1500/100 and root radius to 12. Copy argument counters after rendering for validation only.

## Results

An isolated project using those scene assets returned 47 near, 642 far and 336 shadow instances on a 30 by 30 grid. Setting shadow distance to zero removed the caster draw. On a 1000 by 1000 grid, three repeats returned 47 near, 17171 far, 344 shadow, 72 reverse near and 752 reverse far. CPU submission for both cameras after warm-up took 0.1223, 0.1054 and 0.1107 ms, excluding upload, camera rendering and GPU time. This measures submission only. The full game, reflection compositing, GPU frame time, streaming under pressure and other graphics APIs need separate checks.
