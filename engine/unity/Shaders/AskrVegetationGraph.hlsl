// AskrGarden: the Custom Function entry points of the vegetation Shader Graph (Shaders/Graph/Vegetation.shadergraph).
//
// The graph has a URP Lit and an HDRP Lit target and shares its maths with the hand-written URP shader
// (AskrVegetation.shader, through AskrWind.hlsl). Material values are read by their reference names: the graph
// declares the same property names as the
// hand-written shader, and Shader Graph declares properties before this include. So the graph only wires mesh data
// in and surface values out: put your own nodes between a function and the master stack to change the look.
// (HLSL checks every function of an included file, so the two graphs cannot share one file: each would meet the
// other's property names.)
//
// "WS" below is absolute world space. HDRP renders relative to the camera, so positions go through
// GetAbsolutePositionWS / GetCameraRelativePositionWS (both do nothing in URP).
//UNITY_SHADER_NO_UPGRADE
#ifndef ASKR_VEGETATION_GRAPH_INCLUDED
#define ASKR_VEGETATION_GRAPH_INCLUDED

#include "AskrWind.hlsl"
#include "AskrLeafNormal.hlsl"
#include "AskrFade.hlsl"

// PivotXY = UV1, PivotZLevel = UV2 (treegen_wind_v1), Color = vertex colour, Time = the Time node (so the motion
// vector pass can ask for the previous frame).
void AskrVegetationVertex_float(float3 PositionOS, float3 NormalOS, float4 PivotXY, float4 PivotZLevel, float4 Color,
    float Time, out float3 OutPosition, out float3 OutNormal)
{
    OutPosition = PositionOS;
    OutNormal = NormalOS;
    #ifndef SHADERGRAPH_PREVIEW
    if (_Wind > 0.5)
    {
        float4x4 m = GetObjectToWorldMatrix();
        float3 positionWS = GetAbsolutePositionWS(TransformObjectToWorld(PositionOS));
        float3 normalWS = TransformObjectToWorldNormal(NormalOS);
        float3 pivotOS = float3(PivotXY.x, PivotXY.y, PivotZLevel.x) * _AxisSign.xyz;
        float3 pivotWS = GetAbsolutePositionWS(TransformObjectToWorld(pivotOS));
        float3 originWS = GetAbsolutePositionWS(float3(m._m03, m._m13, m._m23));

        AskrWindSettings w = AskrSceneWind(_WindDefaultStrength, _WindFadeStart, _WindFadeEnd);
        w.swayAmp = radians(_SwayAmp);
        w.swayFreq = _SwayFreq;
        w.branchAmp = radians(_BranchAmp);
        w.branchFreq = _BranchFreq;
        w.independence = _BranchIndependence;
        w.flutterAmp = _FlutterAmp;
        w.flutterFreq = _FlutterFreq;
        w.leafTwist = _LeafTwist;
        w.treeHeight = _TreeHeight * length(float3(m._m01, m._m11, m._m21));

        AskrApplyWind(positionWS, normalWS, pivotWS, originWS, Color, PivotZLevel.y, Time, _WorldSpaceCameraPos.xyz, w);
        OutPosition = TransformWorldToObject(GetCameraRelativePositionWS(positionWS));
        OutNormal = TransformWorldToObjectNormal(normalWS);
    }
    #endif
}

// NormalWS, TangentWS, BitangentWS, PositionWS, ViewWS = the nodes of those names in World space; Pixel = the Screen
// Position node (Pixel). The normal goes out in
// tangent space, on the side of the leaf that the viewer sees and never facing away from the viewer: a Lit master stack
// has one normal for light and shine, and it mirrors the sky at full strength where that normal faces away (grey leaves).
void AskrVegetationSurface_float(float4 UV, float4 Color, float3 PositionWS, float3 NormalWS, float3 TangentWS,
    float3 BitangentWS, float3 ViewWS, float4 Pixel, out float3 BaseColor, out float Alpha,
    out float AlphaClipThreshold, out float3 NormalTS, out float Metallic, out float Smoothness, out float Occlusion)
{
    float2 uv = UV.xy;
    float4 base = SAMPLE_TEXTURE2D(_BaseMap, sampler_BaseMap, uv) * _BaseColor;
    Alpha = base.a;
    AlphaClipThreshold = _Cutoff;

    float vary = 0.0;
    #ifndef SHADERGRAPH_PREVIEW
    float4x4 m = GetObjectToWorldMatrix();
    float3 originWS = GetAbsolutePositionWS(float3(m._m03, m._m13, m._m23));
    vary = frac(dot(originWS.xz, float2(0.371, 0.613))) * _HueVariation.a;
    #endif
    BaseColor = lerp(base.rgb, base.rgb * _HueVariation.rgb * 1.5, vary);
    #ifndef SHADERGRAPH_PREVIEW
    #if !((defined(SHADERPASS_SHADOWCASTER) && SHADERPASS == SHADERPASS_SHADOWCASTER) || (defined(SHADERPASS_SHADOWS) && SHADERPASS == SHADERPASS_SHADOWS))
    Alpha = AskrSoftEdge(Alpha, _Cutoff, Pixel.xy);
    #endif
    if (AskrFadeKeep(_AskrFade, originWS, AskrMatrixScale(m), _WorldSpaceCameraPos.xyz, Pixel.xy) < 0.0) Alpha = -1.0;
    if (AskrFadeOut(_FadeOut, originWS, _WorldSpaceCameraPos.xyz, Pixel.xy) < 0.0) Alpha = -1.0;
    BaseColor = AskrFadeTint(BaseColor, _AskrFadeColor, _AskrFade, originWS, AskrMatrixScale(m), _WorldSpaceCameraPos.xyz);
    #endif

    float3 normalTS = float3(0.0, 0.0, 1.0);
    if (_NormalMap > 0.5)
        normalTS = UnpackNormalScale(SAMPLE_TEXTURE2D(_BumpMap, sampler_BumpMap, uv), _BumpScale);
    #if !defined(SHADERGRAPH_PREVIEW) && defined(SHADER_STAGE_FRAGMENT)
    float3 viewWS = normalize(ViewWS);
    float3 normalWS = normalize(normalTS.x * TangentWS + normalTS.y * BitangentWS + normalTS.z * NormalWS);
    normalWS = AskrFaceViewer(AskrLeafFront(normalWS, AskrLeafSide(PositionWS, viewWS)), viewWS);
    normalTS = float3(dot(normalWS, TangentWS), dot(normalWS, BitangentWS), dot(normalWS, NormalWS));
    #endif
    NormalTS = normalTS;

    Occlusion = lerp(1.0, Color.a, _VertexOcclusion);
    Smoothness = _Smoothness;
    Metallic = _Metallic;
    if (_OrmMapOn > 0.5)
    {
        float3 orm = SAMPLE_TEXTURE2D(_OrmMap, sampler_OrmMap, uv).rgb;
        Occlusion *= lerp(1.0, orm.r, _OcclusionStrength);
        Smoothness = 1.0 - orm.g * (1.0 - _Smoothness); // the material scales the map, as in glTF
        Metallic = orm.b;
    }
    Smoothness *= sqrt(_LeafReflection); // the master stack has no share of the mirrored surroundings: less shine instead
}

#endif // ASKR_VEGETATION_GRAPH_INCLUDED
