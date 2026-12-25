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
    OutPosition = positionTree * _AxisSign.xyz;
    OutNormal = toView * _AxisSign.xyz;
    float3 right;
    float3 up;
    AskrFrameBasis(toView, right, up);
    OutTangent = right * _AxisSign.xyz;
    #endif
}

// PositionOS = the Position node in Object space (the point of the card under the pixel). The normal is in object
// space: the graph's Fragment Normal Space is Object.
void AskrImpostorSurface_float(float3 PositionOS, out float3 BaseColor, out float Alpha, out float AlphaClipThreshold,
    out float3 NormalOS, out float Smoothness)
{
    BaseColor = _BaseColor.rgb;
    Alpha = 1.0;
    AlphaClipThreshold = _Cutoff;
    NormalOS = float3(0.0, 0.0, 1.0);
    Smoothness = _Smoothness;
    #ifndef SHADERGRAPH_PREVIEW
    AskrGraphView view = AskrGraphGetView();
    float3 positionTree = PositionOS * _AxisSign.xyz;
    float3 rd = view.parallel ? -view.toView : normalize(positionTree - view.origin);
    float3 ro = positionTree - rd * (4.0 * _Radius);
    AskrImpostorSurface s = AskrImpostorFragment(TEXTURE2D_ARGS(_BaseMap, sampler_BaseMap),
        TEXTURE2D_ARGS(_NormalDepthMap, sampler_NormalDepthMap), ro, rd, ddx(positionTree), ddy(positionTree),
        _Centre.xyz, _Radius, _Grid, _Hemi, _FramePx, _AskrQuality < 1.5, _AskrQuality < 0.5);
    BaseColor = s.albedo * _BaseColor.rgb * (1.0 - _LeafShade);
    Alpha = s.alpha;
    NormalOS = AskrFaceViewer(s.normal, -rd) * _AxisSign.xyz; // facing away it would mirror the sky (grey leaves)
    #endif
}

#endif // ASKR_IMPOSTOR_GRAPH_INCLUDED
