// AskrGarden: the keywords of the URP lit pass that changed their name between Unity 6.0 and 6.1. Include it with
// #include_with_pragmas, before any other file.
//   6.0 (URP 17.0): #pragma multi_compile_fog, _FORWARD_PLUS
//   6.1 and newer:  Fog.hlsl (fog can be a dynamic branch), _CLUSTER_LIGHT_LOOP
#ifndef ASKR_PIPELINE_INCLUDED
#define ASKR_PIPELINE_INCLUDED

#if (UNITY_VERSION >= 600010 && UNITY_VERSION < 1000000) || UNITY_VERSION >= 60000100
    #pragma multi_compile _ _CLUSTER_LIGHT_LOOP
    #include_with_pragmas "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Fog.hlsl"
#else
    #pragma multi_compile _ _FORWARD_PLUS
    #pragma multi_compile_fog
#endif

#endif // ASKR_PIPELINE_INCLUDED
