#ifndef ASKR_FOREST_INCLUDED
#define ASKR_FOREST_INCLUDED
#if defined(UNITY_PROCEDURAL_INSTANCING_ENABLED)
StructuredBuffer<float4> _AskrTrees;
StructuredBuffer<uint> _AskrVisible;
void AskrSetupForest()
{
    float4 t = _AskrTrees[_AskrVisible[unity_InstanceID]];
    float s = t.w;
    float inv = rcp(s);
    float3 p = -t.xyz * inv;
    unity_ObjectToWorld = float4x4(s,0,0,t.x, 0,s,0,t.y, 0,0,s,t.z, 0,0,0,1);
    unity_WorldToObject = float4x4(inv,0,0,p.x, 0,inv,0,p.y, 0,0,inv,p.z, 0,0,0,1);
}
#endif
#endif
