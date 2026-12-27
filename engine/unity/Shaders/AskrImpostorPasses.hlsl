// AskrGarden impostor: the code shared by every pass of AskrImpostor.shader. A pass sets its defines
// (ASKR_SHADOW_PASS, ASKR_SIMPLE_PASS) and then includes this file: an HLSLINCLUDE block would come before them.
//UNITY_SHADER_NO_UPGRADE
#ifndef ASKR_IMPOSTOR_PASSES_INCLUDED
#define ASKR_IMPOSTOR_PASSES_INCLUDED

#define _ALPHATEST_ON // URP declares its alpha to coverage functions only with it
#include "AskrForest.hlsl" // and URP's Core.hlsl
#include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Lighting.hlsl"
#include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/LODCrossFade.hlsl"

// One block, the same in every pass (SRP Batcher).
CBUFFER_START(UnityPerMaterial)
    float4 _BaseColor;
    float4 _TranslucencyColor;
    float4 _Centre;
    float4 _AxisSign;
    float4 _AskrFade;
    float4 _AskrFadeColor;
    float _Cutoff;
    float _Smoothness;
    float _Translucency;
    float _LeafReflection;
    float _SunShade;
    float _CrownShading;
    float _CrownShadow;
    float _AtlasSharpness;
    float _Strips;
    float _StripMargin;
    float _Radius;
    float _CrownRadius;
    float _Grid;
    float _AtlasMaxMip;
    float _FramePx;
    float _Hemi;
    float _MeshStrips;
    float _AskrQuality;
CBUFFER_END
#include "AskrImpostor.hlsl"
#include "AskrLeafLight.hlsl"
#include "AskrFade.hlsl"

TEXTURE2D(_BaseMap);
SAMPLER(sampler_BaseMap);
SAMPLER(sampler_NormalDepthMap);
TEXTURE2D(_NormalDepthMap);
TEXTURE2D(_StripsMap);

// The dissolve of trees drawn in bulk (see AskrFade.hlsl). Call after UNITY_SETUP_INSTANCE_ID, in every fragment stage.
void AskrDistanceFade(float4 positionCS)
{
    float4x4 m = GetObjectToWorldMatrix();
    clip(AskrFadeKeep(_AskrFade, AskrMatrixOrigin(m), AskrMatrixScale(m), GetCameraPositionWS(), positionCS.xy));
}

half3 AskrDebugTint(half3 color)
{
    float4x4 m = GetObjectToWorldMatrix();
    return AskrFadeTint(color, _AskrFadeColor, _AskrFade, AskrMatrixOrigin(m), AskrMatrixScale(m), GetCameraPositionWS());
}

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

// The shadow map uses the nearest frame without parallax: cheaper, and the same silhouette. The depth passes must cut the
// leaves exactly as the lit pass does: with depth priming, a pixel that only one of them draws is a hole.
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

float AskrCrownRadius()
{
    return _CrownRadius > 0.0 ? _CrownRadius : 0.5 * _Radius; // a material set up by an older package does not have it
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
    #if defined(ASKR_SHADOW_PASS)
    positionTree = AskrUprightCard(positionTree, view.parallel ? toView : normalize(view.origin - positionTree), _Centre.xyz,
        _Radius, 1.15, max(0.02 * _Radius, AskrShadowLift(toView.y) / max(AskrMatrixScale(GetObjectToWorldMatrix()), 1e-4)));
    #endif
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
    #if !defined(ASKR_SHADOW_PASS)
    s.alpha = AskrSoftEdge(s.alpha, _Cutoff, input.positionCS.xy);
    #endif
    #if defined(ASKR_LIT_PASS)
    s.alpha = AlphaClip(s.alpha, _Cutoff); // with MSAA the edge of a leaf covers part of a pixel (AlphaToMask)
    #else
    clip(s.alpha - _Cutoff);
    #endif
    #if defined(LOD_FADE_CROSSFADE)
    LODFadeCrossFade(input.positionCS);
    #endif
    AskrDistanceFade(input.positionCS);
    return s;
}

#endif // ASKR_IMPOSTOR_PASSES_INCLUDED
