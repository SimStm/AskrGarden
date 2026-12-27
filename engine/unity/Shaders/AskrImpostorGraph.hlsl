// AskrGarden: the Custom Function entry points of the impostor Shader Graph (Shaders/Graph/Impostor.shadergraph).
//
// The graph has a URP Lit and an HDRP Lit target and shares its maths with the hand-written URP shader
// (AskrImpostor.shader, through AskrImpostor.hlsl). Material values are read by their reference names: the graph
// declares the same property names as the
// hand-written shader, and Shader Graph declares properties before this include. So the graph only wires mesh data
// in and surface values out: put your own nodes between a function and the master stack to change the look.
// (HLSL checks every function of an included file, so the two graphs cannot share one file: each would meet the
// other's property names.)
//
// "WS" below is absolute world space. HDRP renders relative to the camera, so positions go through
// GetAbsolutePositionWS / GetCameraRelativePositionWS (both do nothing in URP).
//UNITY_SHADER_NO_UPGRADE
#ifndef ASKR_IMPOSTOR_GRAPH_INCLUDED
#define ASKR_IMPOSTOR_GRAPH_INCLUDED

#include "AskrImpostor.hlsl"
#include "AskrLeafNormal.hlsl"
#include "AskrFade.hlsl"

struct AskrGraphView
{
    float3 origin;  // viewer position, tree space
    float3 toView;  // unit direction towards the viewer, tree space (parallel views only)
    bool parallel;  // orthographic camera or directional light
};

// The viewer is whoever renders this pass: the camera, or the light in a shadow pass. Both come from the view
// matrix alone, which every pipeline sets for every pass (the inverse matrix and the light globals are not always
// there), so one code path serves the lit, depth and shadow passes of URP and HDRP.
AskrGraphView AskrGraphGetView()
{
    AskrGraphView g;
    float4x4 v = UNITY_MATRIX_V;
    float3 originWS = -mul(float3(v._m03, v._m13, v._m23), (float3x3)v); // -R^T t
    float3 toViewWS = float3(v._m20, v._m21, v._m22);                    // the view's back axis
    g.parallel = UNITY_MATRIX_P._m33 > 0.5;
    g.origin = TransformWorldToObject(originWS) * _AxisSign.xyz;
    g.toView = normalize(TransformWorldToObjectDir(toViewWS, false) * _AxisSign.xyz);
    return g;
}

// UV = UV0 of the card (which strip row and side the vertex is). The card is rebuilt every frame to face the viewer.
void AskrImpostorVertex_float(float3 PositionOS, float4 UV, out float3 OutPosition, out float3 OutNormal,
    out float3 OutTangent)
{
    OutPosition = PositionOS;
    OutNormal = float3(0.0, 0.0, 1.0);
    OutTangent = float3(1.0, 0.0, 0.0);
    #ifndef SHADERGRAPH_PREVIEW
    AskrGraphView view = AskrGraphGetView();
    float3 toView = view.parallel ? view.toView : normalize(view.origin - _Centre.xyz);
    float2 uvImage = float2(UV.x, 1.0 - UV.y);
    float3 positionTree = AskrImpostorCard(TEXTURE2D_ARGS(_StripsMap, sampler_StripsMap), uvImage, toView,
        _Centre.xyz, _Radius, _Grid, _Hemi, _MeshStrips, _Strips, _StripMargin, _AskrQuality < 1.5);
    // Stand the card up where the crown is. The shadow map takes the far side of the crown, or the card would shade itself.
    #if (defined(SHADERPASS_SHADOWCASTER) && SHADERPASS == SHADERPASS_SHADOWCASTER) || (defined(SHADERPASS_SHADOWS) && SHADERPASS == SHADERPASS_SHADOWS)
    float behind = 1.15;
        #if defined(UNIVERSAL_SHADOWS_INCLUDED)
        float lift = max(0.02 * _Radius, AskrShadowLift(toView.y) / max(AskrMatrixScale(GetObjectToWorldMatrix()), 1e-4));
        #else
        float lift = 0.15 * _Radius;
        #endif
    #else
    float behind = 0.0;
    float lift = 0.0;
    #endif
    positionTree = AskrUprightCard(positionTree, view.parallel ? toView : normalize(view.origin - positionTree), _Centre.xyz,
        _Radius, behind, lift);
    OutPosition = positionTree * _AxisSign.xyz;
    OutNormal = toView * _AxisSign.xyz;
    float3 right;
    float3 up;
    AskrFrameBasis(toView, right, up);
    OutTangent = right * _AxisSign.xyz;
    #endif
}

// PositionOS = the Position node in Object space (the point of the card under the pixel). LightWS = the Main Light Direction
// node (the way the light travels), Pixel = the Screen Position node (Pixel). The normal is in object space: the graph's Fragment Normal Space is Object.
void AskrImpostorSurface_float(float3 PositionOS, float3 LightWS, float4 Pixel, out float3 BaseColor, out float Alpha, out float AlphaClipThreshold,
    out float3 NormalOS, out float Smoothness, out float Occlusion)
{
    BaseColor = _BaseColor.rgb;
    Alpha = 1.0;
    AlphaClipThreshold = _Cutoff;
    NormalOS = float3(0.0, 0.0, 1.0);
    Smoothness = _Smoothness;
    Occlusion = 1.0;
    #ifndef SHADERGRAPH_PREVIEW
    AskrGraphView view = AskrGraphGetView();
    float3 positionTree = PositionOS * _AxisSign.xyz;
    float3 rd = view.parallel ? -view.toView : normalize(positionTree - view.origin);
    float3 ro = positionTree - rd * (4.0 * _Radius);
    AskrImpostorSurface s = AskrImpostorFragment(TEXTURE2D_ARGS(_BaseMap, sampler_BaseMap),
        TEXTURE2D_ARGS(_NormalDepthMap, sampler_NormalDepthMap), ro, rd, ddx(positionTree), ddy(positionTree),
        _Centre.xyz, _Radius, _Grid, _Hemi, _FramePx, _AskrQuality < 1.5, _AskrQuality < 0.5);
    // A Lit surface takes no shade for the sun alone, so the shade of the crown on itself goes into its colour, as far as the
    // sun is what lights this point: the light of the sky stays (0.3 = the sky against the sun on a clear day). 1.4: a crown
    // turned away from the sun still has single leaves that catch it, which the mean normal of a pixel hides.
    float3 onTree = positionTree + rd * ((s.depth - 0.5) * 2.0 * _Radius + dot(_Centre.xyz - positionTree, rd));
    float3 toSun = normalize(TransformWorldToObjectDir(-LightWS + float3(0.0, 1e-4, 0.0), false) * _AxisSign.xyz);
    float sun = exp(-_CrownShadow * AskrCrownInFront(TEXTURE2D_ARGS(_NormalDepthMap, sampler_NormalDepthMap), onTree, toSun,
        ddx(positionTree), ddy(positionTree), _Centre.xyz, _Radius, _Grid, _Hemi, _FramePx, _AskrQuality < 0.5));
    float sunlit = saturate(dot(s.normal, toSun));
    float side = _CrownRadius > 0.0 ? _CrownRadius : 0.5 * _Radius;
    BaseColor = saturate(s.albedo * _BaseColor.rgb);
    float leaves = AskrLeafShare(BaseColor, onTree, side); // no leaves around the trunk shade it
    BaseColor *= lerp(lerp(1.0, 1.4, leaves), (1.0 - _SunShade * leaves) * sun, sunlit / (sunlit + 0.3));
    Smoothness = 0.5 * _Smoothness; // the leaves around hide most of the sky a leaf mirrors, as in the vegetation graph
    Occlusion = 0.35 + 0.65 * pow(saturate(length((onTree - _Centre.xyz) / float3(side, _Radius, side))), 0.8);
    Alpha = s.alpha;
    #if !((defined(SHADERPASS_SHADOWCASTER) && SHADERPASS == SHADERPASS_SHADOWCASTER) || (defined(SHADERPASS_SHADOWS) && SHADERPASS == SHADERPASS_SHADOWS))
    Alpha = AskrSoftEdge(Alpha, _Cutoff, Pixel.xy);
    #endif
    float4x4 m = GetObjectToWorldMatrix();
    float3 originWS = GetAbsolutePositionWS(AskrMatrixOrigin(m));
    if (AskrFadeKeep(_AskrFade, originWS, AskrMatrixScale(m), _WorldSpaceCameraPos.xyz, Pixel.xy) < 0.0) Alpha = -1.0;
    BaseColor = AskrFadeTint(BaseColor, _AskrFadeColor, _AskrFade, originWS, AskrMatrixScale(m), _WorldSpaceCameraPos.xyz);
    NormalOS = AskrFaceViewer(s.normal, -rd) * _AxisSign.xyz; // facing away it would mirror the sky (grey leaves)
    #endif
}

#endif // ASKR_IMPOSTOR_GRAPH_INCLUDED
