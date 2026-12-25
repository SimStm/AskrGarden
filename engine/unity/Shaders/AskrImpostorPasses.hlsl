// AskrGarden impostor: the code shared by every pass of AskrImpostor.shader. A pass sets its defines
// (ASKR_SHADOW_PASS, ASKR_SIMPLE_PASS) and then includes this file: an HLSLINCLUDE block would come before them.
//UNITY_SHADER_NO_UPGRADE
#ifndef ASKR_IMPOSTOR_PASSES_INCLUDED
#define ASKR_IMPOSTOR_PASSES_INCLUDED

#include "AskrForest.hlsl" // and URP's Core.hlsl
#include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Lighting.hlsl"
#include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/LODCrossFade.hlsl"

// One block, the same in every pass (SRP Batcher).
CBUFFER_START(UnityPerMaterial)
    float4 _BaseColor;
    float4 _TranslucencyColor;
    float4 _Centre;
    float4 _AxisSign;
    float _Cutoff;
    float _Smoothness;
    float _Translucency;
    float _LeafReflection;
    float _LeafShade;
    float _CrownShading;
    float _Strips;
    float _StripMargin;
    float _Radius;
    float _Grid;
    float _AtlasMaxMip;
    float _FramePx;
    float _Hemi;
    float _MeshStrips;
    float _AskrQuality;
CBUFFER_END
#include "AskrImpostor.hlsl"
#include "AskrLeafLight.hlsl"

TEXTURE2D(_BaseMap);
SAMPLER(sampler_BaseMap);
SAMPLER(sampler_NormalDepthMap);
TEXTURE2D(_NormalDepthMap);
TEXTURE2D(_StripsMap);

#if defined(ASKR_SHADOW_PASS)
float3 _LightDirection;
float3 _LightPosition;
#endif

struct Attributes
{
    float4 positionOS : POSITION;
    float2 uv : TEXCOORD0;
    UNITY_VERTEX_INPUT_INSTANCE_ID
};

struct Varyings
{
    float4 positionCS : SV_POSITION;
    float3 positionTree : TEXCOORD0;
    float fogFactor : TEXCOORD1;
    UNITY_VERTEX_INPUT_INSTANCE_ID
    UNITY_VERTEX_OUTPUT_STEREO
};

struct AskrView
{
    float3 origin;  // camera (or point light) position, tree space
    float3 toView;  // unit direction towards the viewer, tree space (parallel views only)
    bool parallel;  // orthographic camera or directional light
};

// Depth-only style passes use the nearest frame without parallax: cheaper, and the same silhouette.
bool AskrBlendFrames()
{
    #if defined(ASKR_SIMPLE_PASS) || defined(_ASKRQUALITY_LOW)
    return false;
    #else
    return true;
    #endif
}

bool AskrUseParallax()
{
    #if defined(ASKR_SIMPLE_PASS) || defined(_ASKRQUALITY_LOW) || defined(_ASKRQUALITY_MEDIUM)
    return false;
    #else
    return true;
    #endif
}

AskrView AskrGetView()
{
    AskrView v;
    float3 originWS;
    float3 toViewWS;
    #if defined(ASKR_SHADOW_PASS)
        #if defined(_CASTING_PUNCTUAL_LIGHT_SHADOW)
            v.parallel = false;
            originWS = _LightPosition;
            toViewWS = float3(0.0, 1.0, 0.0);
        #else
            v.parallel = true;
            originWS = float3(0.0, 0.0, 0.0);
            toViewWS = _LightDirection;
        #endif
    #else
        v.parallel = unity_OrthoParams.w > 0.5;
        originWS = GetCameraPositionWS();
        toViewWS = -GetViewForwardDir();
    #endif
    v.origin = TransformWorldToObject(originWS) * _AxisSign.xyz;
    v.toView = normalize(TransformWorldToObjectDir(toViewWS, false) * _AxisSign.xyz);
    return v;
}

float3 AskrTreeToWorld(float3 positionTree)
{
    return TransformObjectToWorld(positionTree * _AxisSign.xyz);
}

Varyings AskrVertex(Attributes input)
{
    Varyings output = (Varyings)0;
    UNITY_SETUP_INSTANCE_ID(input);
    UNITY_TRANSFER_INSTANCE_ID(input, output);
    UNITY_INITIALIZE_VERTEX_OUTPUT_STEREO(output);

    AskrView view = AskrGetView();
    float3 toView = view.parallel ? view.toView : normalize(view.origin - _Centre.xyz);
    float2 uvImage = float2(input.uv.x, 1.0 - input.uv.y);
    float3 positionTree = AskrImpostorCard(TEXTURE2D_ARGS(_StripsMap, sampler_PointClamp), uvImage, toView,
        _Centre.xyz, _Radius, _Grid, _Hemi, _MeshStrips, _Strips, _StripMargin, AskrBlendFrames());
    float3 positionWS = AskrTreeToWorld(positionTree);
    output.positionTree = positionTree;

    #if defined(ASKR_SHADOW_PASS)
        float3 normalWS = TransformObjectToWorldDir(toView * _AxisSign.xyz);
        #if defined(_CASTING_PUNCTUAL_LIGHT_SHADOW)
            float3 lightDirWS = normalize(_LightPosition - positionWS);
        #else
            float3 lightDirWS = _LightDirection;
        #endif
        float4 positionCS = TransformWorldToHClip(ApplyShadowBias(positionWS, normalWS, lightDirWS));
        #if UNITY_REVERSED_Z
            positionCS.z = min(positionCS.z, UNITY_NEAR_CLIP_VALUE);
        #else
            positionCS.z = max(positionCS.z, UNITY_NEAR_CLIP_VALUE);
        #endif
        output.positionCS = positionCS;
    #else
        output.positionCS = TransformWorldToHClip(positionWS);
        output.fogFactor = ComputeFogFactor(output.positionCS.z);
    #endif
    return output;
}

// Shared by every fragment stage: sample, alpha test, LOD cross-fade. rd = the view ray in tree space.
AskrImpostorSurface AskrSurface(Varyings input, out float3 rd)
{
    AskrView view = AskrGetView();
    rd = view.parallel ? -view.toView : normalize(input.positionTree - view.origin);
    float3 ro = input.positionTree - rd * (4.0 * _Radius);
    AskrImpostorSurface s = AskrImpostorFragment(TEXTURE2D_ARGS(_BaseMap, sampler_BaseMap),
        TEXTURE2D_ARGS(_NormalDepthMap, sampler_NormalDepthMap), ro, rd,
        ddx(input.positionTree), ddy(input.positionTree),
        _Centre.xyz, _Radius, _Grid, _Hemi, _FramePx, AskrBlendFrames(), AskrUseParallax());
    clip(s.alpha - _Cutoff);
    #if defined(LOD_FADE_CROSSFADE)
    LODFadeCrossFade(input.positionCS);
    #endif
    return s;
}

#endif // ASKR_IMPOSTOR_PASSES_INCLUDED
