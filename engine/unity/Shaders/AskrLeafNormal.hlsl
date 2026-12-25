// AskrGarden: the normals of a two-sided leaf. No pipeline includes: the URP shaders and the Shader Graph functions
// (URP and HDRP) share it.
//UNITY_SHADER_NO_UPGRADE
#ifndef ASKR_LEAF_NORMAL_INCLUDED
#define ASKR_LEAF_NORMAL_INCLUDED

// The flat side of the leaf that the viewer sees, from the positions of the neighbouring pixels.
float3 AskrLeafSide(float3 positionWS, float3 viewWS)
{
    float3 side = cross(ddy(positionWS), ddx(positionWS));
    float size = length(side);
    if (size < 1e-12) return viewWS; // edge-on or too small to tell
    side /= size;
    return dot(side, viewWS) < 0.0 ? -side : side;
}

// A normal that lies behind the seen side is mirrored to its front. A flat leaf gets the opposite normal on its back,
// as usual; a normal bent towards the outside of the crown keeps that direction instead of pointing into the crown.
float3 AskrLeafFront(float3 normalWS, float3 side)
{
    return normalWS - side * (2.0 * min(dot(normalWS, side), 0.0));
}

// The smallest turn that keeps a normal from facing away from the viewer.
float3 AskrFaceViewer(float3 normalWS, float3 viewWS)
{
    return normalize(normalWS + viewWS * max(0.2 - dot(normalWS, viewWS), 0.0));
}

#endif // ASKR_LEAF_NORMAL_INCLUDED
