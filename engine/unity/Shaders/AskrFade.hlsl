// AskrGarden: the dissolve between two levels of detail of a tree, by distance.
//
// A LOD Group tells the shader how far its cross-fade is (unity_LODFade), one value per renderer. Trees drawn in bulk
// (AskrForest, AskrGpuForest, Graphics.RenderMeshInstanced) have no renderer, so the shader works the amount out itself:
// the distance from the camera to the origin of the tree, which is in its matrix, against the range of its level. A
// pattern of dots picks the pixels. Both levels of a band use the same dots and the same distance, so together they cover
// the tree exactly once, bark included. The shadow pass does the same with the dots of the shadow map.
//
// range: x..y = where this level appears, z..w = where it goes, in metres for a tree of scale 1; w = 0 turns it off.
// colour: rgb = the colour of the level in the debug view; a = 0 off, 0.5 colours, 1 colours and pale bands.
// No pipeline includes: the URP shaders and the Shader Graph functions share it.
//UNITY_SHADER_NO_UPGRADE
#ifndef ASKR_FADE_INCLUDED
#define ASKR_FADE_INCLUDED

// Set per camera by AskrTemporal: moves the dots every frame where temporal anti-aliasing blends them, else 0 (still dots).
float _AskrFadeFrame;

float AskrDots(float2 pixel) // 0..1, another value for each pixel
{
    float2 p = floor(pixel) + _AskrFadeFrame * float2(32.665, 11.815);
    return frac(52.9829189 * frac(dot(p, float2(0.06711056, 0.00583715)))); // J. Jimenez, SIGGRAPH 2014
}

// Soft edges of cut-out leaves where temporal anti-aliasing (TAA) runs, as alpha to coverage gives with MSAA: a pixel that a
// leaf covers by a third is drawn in a third of the frames. Returns the alpha to compare with the cutoff. Every camera pass
// must use it, or a pixel that only some of them draw is a hole; shadow maps have no TAA and keep the hard edge.
float AskrSoftEdge(float alpha, float cutoff, float2 pixel)
{
    #if defined(SHADER_STAGE_FRAGMENT)
    if (_AskrFadeFrame > 0.0)
    {
        float cover = saturate((alpha - cutoff) / max(fwidth(alpha), 1e-4) + 0.5);
        // A fully covered pixel is drawn in every frame: every leaf behind it has the same dots, so one that is left out is a
        // hole through the whole wood, down to the sky.
        return cover < 1.0 ? cutoff + cover - AskrDots(pixel + 37.0) - 1e-3 : 1.0 + cutoff;
    }
    #endif
    return alpha;
}

// x: how much of this level has appeared, y: how much of it is left.
float2 AskrFadeAmounts(float4 range, float3 originWS, float scale, float3 cameraWS)
{
    float d = distance(originWS, cameraWS) / max(scale, 1e-4);
    return float2(saturate((d - range.x) / max(range.y - range.x, 1e-3)), 1.0 - saturate((d - range.z) / max(range.w - range.z, 1e-3)));
}

// Below 0: this pixel belongs to the other level.
float AskrFadeKeep(float4 range, float3 originWS, float scale, float3 cameraWS, float2 pixel)
{
    if (range.w <= 0.0) return 1.0;
    float2 amount = AskrFadeAmounts(range, originWS, scale, cameraWS);
    float dots = AskrDots(pixel);
    return min(dots - (1.0 - amount.x), amount.y - dots);
}

// The same dots at the end of the draw distance: a plant dissolves over the last fifth of ``end`` metres (0 = off). For grass
// and small plants that a Terrain or a LOD Group stops drawing there.
float AskrFadeOut(float end, float3 originWS, float3 cameraWS, float2 pixel)
{
    return AskrFadeKeep(float4(-1.0, 0.0, 0.8 * end, end), originWS, 1.0, cameraWS, pixel);
}

// The lit colour becomes the colour of the level, and keeps enough light and shade to read the tree.
float3 AskrFadeTint(float3 lit, float4 colour, float4 range, float3 originWS, float scale, float3 cameraWS)
{
    if (colour.a <= 0.0) return lit;
    float light = dot(lit, float3(0.299, 0.587, 0.114));
    float3 tinted = colour.rgb * (0.5 + 1.2 * light);
    if (colour.a > 0.75 && range.w > 0.0)
    {
        float2 amount = AskrFadeAmounts(range, originWS, scale, cameraWS);
        if (min(amount.x, amount.y) < 1.0) tinted = lerp(tinted, (0.55 + light).xxx, 0.65);
    }
    return tinted;
}

float3 AskrMatrixOrigin(float4x4 m) { return float3(m._m03, m._m13, m._m23); }

float AskrMatrixScale(float4x4 m) // of the longest axis
{
    float3x3 a = transpose((float3x3)m);
    return sqrt(max(dot(a[0], a[0]), max(dot(a[1], a[1]), dot(a[2], a[2]))));
}

#endif // ASKR_FADE_INCLUDED
