---
type: change
title: Unity shaders compile with DXC on DirectX 12 and WebGPU
description: AskrVegetation and AskrImpostor ask for DXC on DX12 and WebGPU (faster builds); Vulkan and Metal stay on FXC because Unity's DXC crashes on their DOTS instancing variants there.
tags: [unity, shaders, dxc, fxc, build-time, dots-instancing]
---

# Unity shaders: DXC on DirectX 12 and WebGPU

- **Date:** 2026-12-16
- **Task:** hub thread `awp-concluir-fluid-grid-and-particles-refinement-e-shoreline` (driver2driving). A GPU test build
  of the MangroveMarina scene spent about 3,300–3,800 s of shader compiler CPU per API on `AskrGarden/Vegetation`; the
  marina's copies of these wrappers (Arcade Weather Physics sample) already used DXC.

## Change

Every `HLSLPROGRAM` of `engine/unity/Shaders/AskrVegetation.shader` and `AskrImpostor.shader` starts with:

```hlsl
#pragma use_dxc dx12 webgpu
```

DirectX 12 and WebGPU compile with DXC; DirectX 11, OpenGL, WebGL, **Vulkan and Metal** keep FXC (Unity's default path,
as URP/Lit). No shader code changed.

## Why not Vulkan and Metal

Both shaders include URP's `DOTS.hlsl` (`DOTS_INSTANCING_ON`, needed by the GPU Resident Drawer). Unity 6000.6's DXC
crashes on those variants for Vulkan and Metal ("Lost connection with shader compiler process. Suspected crash in DXC")
or writes invalid SPIR-V (`UnityDOTSInstancing_BuiltinPropertyMetadata` index out of bounds). Seen in a Vulkan player
build of the marina and reproduced in the Editor with `ShaderData.Pass.CompileVariant`. The Windows SDK / Vulkan SDK dxc
does not crash on the same code, so `scripts/unity_shader_check.py` cannot catch it.

## Verified

- Unity 6000.6.10f1, `ShaderData.Pass.CompileVariant` for every pass, vertex and fragment, on Vulkan, Metal, WebGPU,
  D3D12 and D3D11, with no keyword, with `DOTS_INSTANCING_ON`, and with instancing + cascade shadows + wind + alpha test
  + DOTS: Vegetation 150/150, Impostor 120/120.
- Heaviest Vegetation variant (ForwardLit fragment): 11.7 s on FXC, 0.7 s on DXC (offline check, 145 variants: FXC 204 s,
  DXC 40 s in total).
