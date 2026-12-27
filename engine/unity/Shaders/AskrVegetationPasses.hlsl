// AskrGarden vegetation: the code shared by every pass of AskrVegetation.shader. A pass sets its defines
// (ASKR_PASS_FORWARD, ASKR_PASS_SHADOW, ASKR_PASS_DEPTH, ASKR_PASS_DEPTHNORMALS, ASKR_PASS_MOTION) and then includes
// this file: an HLSLINCLUDE block would come before them.
//UNITY_SHADER_NO_UPGRADE
#ifndef ASKR_VEGETATION_PASSES_INCLUDED
#define ASKR_VEGETATION_PASSES_INCLUDED

#include "AskrForest.hlsl" // and URP's Core.hlsl
#include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Lighting.hlsl"
#include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/LODCrossFade.hlsl"
#if defined(ASKR_PASS_MOTION)
#include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/MotionVectorsCommon.hlsl"
#endif
#include "AskrWind.hlsl"
#include "AskrLeafLight.hlsl"
#include "AskrFade.hlsl"

// One block, the same in every pass (SRP Batcher).
CBUFFER_START(UnityPerMaterial)
    float4 _BaseMap_ST;
    float4 _BaseColor;
    float4 _TranslucencyColor;
    float4 _HueVariation;
    float4 _AxisSign;
    float4 _AskrFade;
    float4 _AskrFadeColor;
    float _FadeOut;
    float _Cutoff;
    float _BumpScale;
    float _Smoothness;
    float _Metallic;
    float _OcclusionStrength;
    float _VertexOcclusion;
    float _Translucency;
    float _LeafReflection;
    float _SwayAmp;
    float _SwayFreq;
    float _BranchAmp;
    float _BranchFreq;
    float _BranchIndependence;
    float _FlutterAmp;
    float _FlutterFreq;
    float _LeafTwist;
    float _TreeHeight;
    float _WindDefaultStrength;
    float _WindFadeStart;
    float _WindFadeEnd;
    float _Cull;
    float _AlphaClip;
    float _AlphaToMask;
    float _Wind;
    float _NormalMap;
    float _OrmMapOn;
    float _TranslucencyMapOn;
CBUFFER_END

TEXTURE2D(_BaseMap);
SAMPLER(sampler_BaseMap);
TEXTURE2D(_BumpMap);
SAMPLER(sampler_BumpMap);
TEXTURE2D(_OrmMap);
SAMPLER(sampler_OrmMap);
TEXTURE2D(_TranslucencyMap);
SAMPLER(sampler_TranslucencyMap);

// The dissolve of trees drawn in bulk (see AskrFade.hlsl). Call after UNITY_SETUP_INSTANCE_ID, in every fragment stage.
void AskrDistanceFade(float4 positionCS)
{
    float4x4 m = GetObjectToWorldMatrix();
    clip(AskrFadeKeep(_AskrFade, AskrMatrixOrigin(m), AskrMatrixScale(m), GetCameraPositionWS(), positionCS.xy));
    clip(AskrFadeOut(_FadeOut, AskrMatrixOrigin(m), GetCameraPositionWS(), positionCS.xy));
}

half3 AskrDebugTint(half3 color)
{
    float4x4 m = GetObjectToWorldMatrix();
    return AskrFadeTint(color, _AskrFadeColor, _AskrFade, AskrMatrixOrigin(m), AskrMatrixScale(m), GetCameraPositionWS());
}

#if defined(ASKR_PASS_SHADOW)
float3 _LightDirection;
float3 _LightPosition;
#endif

struct Attributes
{
    float4 positionOS : POSITION;
    float3 normalOS : NORMAL;
    float4 tangentOS : TANGENT;
    float2 uv : TEXCOORD0;
    float2 pivotXY : TEXCOORD1;      // treegen_wind_v1: pivot x, y (tree space, metres)
    float2 pivotZLevel : TEXCOORD2;  // pivot z, hierarchy level
    float4 color : COLOR;            // r flutter, g phase, b bend, a ambient occlusion
    UNITY_VERTEX_INPUT_INSTANCE_ID
};

struct Varyings
{
    float4 positionCS : SV_POSITION;
    float2 uv : TEXCOORD0;
    float3 positionWS : TEXCOORD1;
    float3 normalWS : TEXCOORD2;
    float4 tangentWS : TEXCOORD3;
    float4 fogAndOcclusion : TEXCOORD4; // x fog factor, y vertex occlusion, z per-instance hash
    #if defined(ASKR_PASS_MOTION)
    float4 positionCSNoJitter : POSITION_CS_NO_JITTER;
    float4 previousPositionCSNoJitter : PREV_POSITION_CS_NO_JITTER;
    #endif
    UNITY_VERTEX_INPUT_INSTANCE_ID
    UNITY_VERTEX_OUTPUT_STEREO
};

AskrWindSettings AskrMaterialWind(float4x4 objectToWorld)
{
    AskrWindSettings w = AskrSceneWind(_WindDefaultStrength, _WindFadeStart, _WindFadeEnd);
    w.swayAmp = radians(_SwayAmp);
    w.swayFreq = _SwayFreq;
    w.branchAmp = radians(_BranchAmp);
    w.branchFreq = _BranchFreq;
    w.independence = _BranchIndependence;
    w.flutterAmp = _FlutterAmp;
    w.flutterFreq = _FlutterFreq;
    w.leafTwist = _LeafTwist;
    w.treeHeight = _TreeHeight * length(float3(objectToWorld._m01, objectToWorld._m11, objectToWorld._m21));
    return w;
}

// World position and normal of a vertex at a given time, with a given object matrix (current or previous frame).
void AskrVegetationPosition(Attributes input, float4x4 objectToWorld, float time, out float3 positionWS,
    out float3 normalWS)
{
    positionWS = mul(objectToWorld, float4(input.positionOS.xyz, 1.0)).xyz;
    normalWS = TransformObjectToWorldNormal(input.normalOS);
    #if defined(_ASKR_WIND)
    float3 pivotOS = float3(input.pivotXY.x, input.pivotXY.y, input.pivotZLevel.x) * _AxisSign.xyz;
    float3 pivotWS = mul(objectToWorld, float4(pivotOS, 1.0)).xyz;
    float3 originWS = float3(objectToWorld._m03, objectToWorld._m13, objectToWorld._m23);
    AskrApplyWind(positionWS, normalWS, pivotWS, originWS, input.color, input.pivotZLevel.y, time,
        GetCameraPositionWS(), AskrMaterialWind(objectToWorld));
    #endif
}

Varyings AskrVertex(Attributes input)
{
    Varyings output = (Varyings)0;
    UNITY_SETUP_INSTANCE_ID(input);
    UNITY_TRANSFER_INSTANCE_ID(input, output);
    UNITY_INITIALIZE_VERTEX_OUTPUT_STEREO(output);

    float3 positionWS;
    float3 normalWS;
    float4x4 objectToWorld = GetObjectToWorldMatrix();
    AskrVegetationPosition(input, objectToWorld, _TimeParameters.x, positionWS, normalWS);

    output.uv = TRANSFORM_TEX(input.uv, _BaseMap);
    output.positionWS = positionWS;
    output.normalWS = normalWS;
    float3 tangentWS = TransformObjectToWorldDir(input.tangentOS.xyz);
    output.tangentWS = float4(tangentWS, input.tangentOS.w * GetOddNegativeScale());
    float3 originWS = float3(objectToWorld._m03, objectToWorld._m13, objectToWorld._m23);
    output.fogAndOcclusion.y = lerp(1.0, input.color.a, _VertexOcclusion);
    output.fogAndOcclusion.z = frac(dot(originWS.xz, float2(0.371, 0.613)));

    #if defined(ASKR_PASS_SHADOW)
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
        output.fogAndOcclusion.x = ComputeFogFactor(output.positionCS.z);
    #endif

    #if defined(ASKR_PASS_MOTION)
        // The same wind at the previous frame's time and transform (URP's own pass ignores vertex animation).
        float3 previousWS;
        float3 previousNormalWS;
        #if defined(UNITY_PROCEDURAL_INSTANCING_ENABLED)
            // Static roots have no per-renderer previous transform.
            AskrVegetationPosition(input, objectToWorld, _LastTimeParameters.x, previousWS, previousNormalWS);
        #else
            AskrVegetationPosition(input, UNITY_PREV_MATRIX_M, _LastTimeParameters.x, previousWS, previousNormalWS);
        #endif
        output.positionCSNoJitter = mul(_NonJitteredViewProjMatrix, float4(positionWS, 1.0));
        output.previousPositionCSNoJitter = mul(_PrevViewProjMatrix, float4(previousWS, 1.0));
    #endif
    return output;
}

// Shared by every fragment stage: base colour, alpha test, LOD cross-fade.
half4 AskrBaseColor(Varyings input)
{
    half4 base = SAMPLE_TEXTURE2D(_BaseMap, sampler_BaseMap, input.uv) * _BaseColor;
    #if defined(_ALPHATEST_ON)
    #if !defined(ASKR_PASS_SHADOW)
    if (_AlphaToMask > 0.5) base.a = AskrSoftEdge(base.a, _Cutoff, input.positionCS.xy);
    #endif
    // AlphaDiscard keeps half a pixel more around the leaf for alpha to coverage to thin out. Without that state the extra
    // half pixel stays: fat leaves with a dark rim on every camera with MSAA.
    if (_AlphaToMask > 0.5) base.a = AlphaDiscard(base.a, _Cutoff);
    else clip(base.a - _Cutoff);
    #endif
    #if defined(LOD_FADE_CROSSFADE)
    LODFadeCrossFade(input.positionCS);
    #endif
    AskrDistanceFade(input.positionCS);
    return base;
}

// Leaves are cut out of a picture or let light through; the rest is bark.
bool AskrIsLeaf()
{
    return _AlphaClip > 0.5 || _Translucency > 0.0;
}

// The normal that catches the diffuse light, and the one of the surface that shines (see AskrLeafLight.hlsl).
float3 AskrSurfaceNormals(Varyings input, bool frontFace, float3 viewWS, out float3 shineNormalWS)
{
    float3 vertexNormalWS = normalize(input.normalWS);
    float3 normalWS = vertexNormalWS;
    #if defined(_NORMALMAP)
        half3 normalTS = UnpackNormalScale(SAMPLE_TEXTURE2D(_BumpMap, sampler_BumpMap, input.uv), _BumpScale);
        float3 tangentWS = normalize(input.tangentWS.xyz);
        float3 bitangentWS = cross(normalWS, tangentWS) * input.tangentWS.w;
        normalWS = normalize(normalTS.x * tangentWS + normalTS.y * bitangentWS + normalTS.z * normalWS);
    #endif
    if (AskrIsLeaf())
    {
        float3 side = AskrLeafSide(input.positionWS, viewWS);
        shineNormalWS = AskrFaceViewer(normalize(side + (normalWS - vertexNormalWS)), viewWS); // the relief of the map
        return AskrLeafFront(normalWS, side);
    }
    normalWS = frontFace ? normalWS : -normalWS;
    shineNormalWS = normalWS;
    return normalWS;
}

float3 AskrSurfaceNormal(Varyings input, bool frontFace)
{
    float3 shineNormalWS;
    return AskrSurfaceNormals(input, frontFace, GetWorldSpaceNormalizeViewDir(input.positionWS), shineNormalWS);
}

#endif // ASKR_VEGETATION_PASSES_INCLUDED
