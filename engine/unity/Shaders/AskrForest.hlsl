// Places the trees of AskrGpuForest. Includes URP's Core.hlsl itself, because the matrices of a tree have to be in
// place before the functions of Core.hlsl that read them: use this file instead of Core.hlsl, first in a pass.
#ifndef ASKR_FOREST_INCLUDED
#define ASKR_FOREST_INCLUDED
#if defined(PROCEDURAL_INSTANCING_ON)
// Unity's own matrices are constants, and the Direct3D 12 compiler refuses to write them. Declare them first, then send
// every later use of their names to two variables of ours.
#include "Packages/com.unity.render-pipelines.core/ShaderLibrary/Common.hlsl"
#include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/UnityInput.hlsl"
static float4x4 _AskrObjectToWorld, _AskrWorldToObject;
#define unity_ObjectToWorld _AskrObjectToWorld
#define unity_WorldToObject _AskrWorldToObject
#endif
#include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
#if defined(UNITY_PROCEDURAL_INSTANCING_ENABLED)
StructuredBuffer<float4> _AskrTrees;
StructuredBuffer<uint> _AskrVisible;
StructuredBuffer<uint> _AskrTurns; // cosine and sine of the turn around Y, two half floats
void AskrSetupForest()
{
    uint tree = _AskrVisible[unity_InstanceID];
    float4 t = _AskrTrees[tree];
    uint turn = _AskrTurns[tree];
    float c = f16tof32(turn);
    float n = f16tof32(turn >> 16);
    float s = t.w;
    float inv = rcp(s);
    float3 p = -float3(c * t.x - n * t.z, t.y, n * t.x + c * t.z) * inv;
    unity_ObjectToWorld = float4x4(s*c,0,s*n,t.x, 0,s,0,t.y, -s*n,0,s*c,t.z, 0,0,0,1);
    unity_WorldToObject = float4x4(inv*c,0,-inv*n,p.x, 0,inv,0,p.y, inv*n,0,inv*c,p.z, 0,0,0,1);
}
#endif
#endif
