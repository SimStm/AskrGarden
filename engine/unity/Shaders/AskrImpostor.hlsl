// AskrGarden octahedral impostor: the display maths, as plain functions.
//
// One source for the hand-written URP shader (AskrImpostor.shader) and for the Shader Graph Custom Function nodes
// (AskrImpostorGraph.hlsl). It mirrors the editor preview (web/src/impostor.ts) and the bake (treegen/impostor.py):
// same grid, same frame order, same blend weights. Method: octahedral impostors with a three-frame blend, a
// virtual frame projection and one depth parallax step (R. Brucks, "Octahedral Impostors", 2018).
//
// Everything here works in TREE space: the space the tree was baked in (metres, right-handed, +Y up). A Unity
// importer mirrors one axis, so callers multiply object-space vectors by _AxisSign (-1, 1, 1) on the way in and on
// the way out.
//
// Needs the SRP core texture macros (TEXTURE2D_PARAM, SAMPLE_TEXTURE2D_GRAD, SAMPLE_TEXTURE2D_LOD), which URP's and
// HDRP's Core.hlsl and every Shader Graph provide.
//UNITY_SHADER_NO_UPGRADE
#ifndef ASKR_IMPOSTOR_INCLUDED
#define ASKR_IMPOSTOR_INCLUDED

#define ASKR_STRIP_ROWS 8.0

// Grid point (i, j) -> unit direction from the tree centre to that frame's camera.
float3 AskrGridDir(float2 ij, float grid, float hemi)
{
    float2 e = ij / max(grid - 1.0, 1.0) * 2.0 - 1.0;
    float3 d;
    if (hemi > 0.5)
    {
        float2 p = float2(e.x + e.y, e.x - e.y) * 0.5;
        d = float3(p.x, 1.0 - abs(p.x) - abs(p.y), -p.y);
    }
    else
    {
        d = float3(e.x, 1.0 - abs(e.x) - abs(e.y), -e.y);
        if (d.y < 0.0)
        {
            float2 s = float2(d.x >= 0.0 ? 1.0 : -1.0, d.z >= 0.0 ? 1.0 : -1.0);
            float2 xz = float2((1.0 - abs(d.z)) * s.x, (1.0 - abs(d.x)) * s.y);
            d.x = xz.x;
            d.z = xz.y;
        }
    }
    return normalize(d);
}

// Inverse: direction (centre -> camera) -> continuous grid coordinates in 0..grid-1.
float2 AskrEncodeDir(float3 d, float grid, float hemi)
{
    if (hemi > 0.5) d.y = max(d.y, 0.0);
    float3 q = d / max(abs(d.x) + abs(d.y) + abs(d.z), 1e-6);
    float2 e;
    if (hemi > 0.5)
    {
        float2 p = float2(q.x, -q.z);
        e = float2(p.x + p.y, p.x - p.y);
    }
    else
    {
        float2 xz = float2(q.x, -q.z);
        if (q.y < 0.0)
        {
            float2 s = float2(xz.x >= 0.0 ? 1.0 : -1.0, xz.y >= 0.0 ? 1.0 : -1.0);
            xz = float2((1.0 - abs(xz.y)) * s.x, (1.0 - abs(xz.x)) * s.y);
        }
        e = xz;
    }
    return (e + 1.0) * 0.5 * (grid - 1.0);
}

// The three frames around a grid position and their weights. blend = false: the nearest frame only.
void AskrViewBlend(float2 g, float grid, bool blend, out float2 f0, out float2 f1, out float2 f2, out float3 w)
{
    g = clamp(g, 0.0, grid - 1.0 - 1e-4);
    f0 = floor(g);
    float2 t = g - f0;
    if (blend)
    {
        f1 = f0 + (t.x > t.y ? float2(1.0, 0.0) : float2(0.0, 1.0));
        f2 = f0 + float2(1.0, 1.0);
        w = float3(1.0 - max(t.x, t.y), abs(t.x - t.y), min(t.x, t.y));
        w *= w; // favour the nearest frame: an even mix of three views blurs the leaves
        w /= w.x + w.y + w.z;
    }
    else
    {
        f0 = floor(g + 0.5);
        f1 = f0;
        f2 = f0;
        w = float3(1.0, 0.0, 0.0);
    }
}

// Right and up axes of the frame whose camera looks along -d.
void AskrFrameBasis(float3 d, out float3 right, out float3 up)
{
    right = normalize(abs(d.y) > 0.9999 ? float3(1.0, 0.0, 0.0) : cross(float3(0.0, 1.0, 0.0), d));
    up = cross(d, right);
}

// Frame-local uv (v from the top of the frame) -> atlas uv in Unity's convention (v from the bottom of the image).
float2 AskrAtlasUV(float2 cell, float2 uv, float grid)
{
    float2 a = (cell + uv) / grid;
    return float2(a.x, 1.0 - a.y);
}

// One frame: project the view ray onto the frame's plane (virtual projection), then shift by the baked depth, read again
// where the shift lands (three steps: one alone puts a leaf far from the trunk beside itself, and the blend breaks it). ro, rd: the view ray in tree space. dpx, dpy: screen derivatives of the tree-space position,
// used for the texture gradients (taken before the per-frame maths, so frame borders leave no seams).
// Returns colour + coverage; nd = baked normal (rgb, 0..1) + depth (a).
float4 AskrFrameSample(TEXTURE2D_PARAM(colorMap, colorSampler), TEXTURE2D_PARAM(normalDepthMap, normalDepthSampler),
    float2 cell, float3 ro, float3 rd, float3 dpx, float3 dpy,
    float3 centre, float radius, float grid, float hemi, float framePx, bool parallax, out float4 nd)
{
    float3 d = AskrGridDir(cell, grid, hemi);
    float3 right, up;
    AskrFrameBasis(d, right, up);
    float denom = min(dot(rd, d), -0.05);
    float3 hit = ro + rd * (dot(centre - ro, d) / denom);
    float3 rel = hit - centre;
    float scale = 1.0 / (2.0 * radius);
    float2 uv = float2(dot(rel, right), -dot(rel, up)) * scale + 0.5;
    // gradients in atlas uv; the v flip of AskrAtlasUV changes the sign only
    float2 gx = float2(dot(dpx, right), dot(dpx, up)) * (scale / grid);
    float2 gy = float2(dot(dpy, right), dot(dpy, up)) * (scale / grid);
    // Bound the footprint in original atlas texels, including the initial depth lookup.
    float span = exp2(_AtlasMaxMip);
    float edge = 0.5 * span / framePx;
    if (_AtlasMaxMip > 0.0)
    {
        float limit = span / (framePx * grid);
        float factor = min(1.0, limit * rsqrt(max(1e-20, max(dot(gx, gx), dot(gy, gy)))));
        gx *= factor;
        gy *= factor;
    }
    float sharp = exp2(-_AtlasSharpness); // the smaller copies blur more than a crown made of leaves does at that size
    gx *= sharp;
    gy *= sharp;
    if (parallax)
    {
        float2 flat = uv;
        float2 off = float2(dot(rd, right), -dot(rd, up)) / denom;
        for (int i = 0; i < 3; i++)
        {
            float depth = SAMPLE_TEXTURE2D_GRAD(normalDepthMap, normalDepthSampler,
                AskrAtlasUV(cell, clamp(uv, edge, 1.0 - edge), grid), gx, gy).a;
            uv = flat + off * (0.5 - depth);
        }
    }
    if (uv.x < 0.0 || uv.y < 0.0 || uv.x > 1.0 || uv.y > 1.0)
    {
        nd = float4(0.5, 1.0, 0.5, 0.5);
        return float4(0.0, 0.0, 0.0, 0.0);
    }

    float2 a = AskrAtlasUV(cell, clamp(uv, edge, 1.0 - edge), grid);
    nd = SAMPLE_TEXTURE2D_GRAD(normalDepthMap, normalDepthSampler, a, gx, gy);
    return SAMPLE_TEXTURE2D_GRAD(colorMap, colorSampler, a, gx, gy);
}

struct AskrImpostorSurface
{
    float3 albedo;   // linear
    float alpha;     // blended coverage, compare with the cutoff
    float3 normal;   // tree space, unit
    float depth;     // 0..1, 0.5 = the plane through the centre; larger = farther from the camera
};

// The whole fragment side. blend: three frames or the nearest one. parallax: the depth step.
AskrImpostorSurface AskrImpostorFragment(TEXTURE2D_PARAM(colorMap, colorSampler),
    TEXTURE2D_PARAM(normalDepthMap, normalDepthSampler), float3 ro, float3 rd, float3 dpx, float3 dpy,
    float3 centre, float radius, float grid, float hemi, float framePx, bool blend, bool parallax)
{
    float2 g = AskrEncodeDir(-rd, grid, hemi);
    float2 f0, f1, f2;
    float3 w;
    AskrViewBlend(g, grid, blend, f0, f1, f2, w);
    float4 n0, n1, n2;
    float4 c0 = AskrFrameSample(TEXTURE2D_ARGS(colorMap, colorSampler),
        TEXTURE2D_ARGS(normalDepthMap, normalDepthSampler), f0, ro, rd, dpx, dpy, centre, radius, grid, hemi, framePx,
        parallax, n0);
    float4 c1 = float4(0.0, 0.0, 0.0, 0.0);
    float4 c2 = float4(0.0, 0.0, 0.0, 0.0);
    n1 = n0;
    n2 = n0;
    if (w.y > 0.0)
        c1 = AskrFrameSample(TEXTURE2D_ARGS(colorMap, colorSampler),
            TEXTURE2D_ARGS(normalDepthMap, normalDepthSampler), f1, ro, rd, dpx, dpy, centre, radius, grid, hemi,
            framePx, parallax, n1);
    if (w.z > 0.0)
        c2 = AskrFrameSample(TEXTURE2D_ARGS(colorMap, colorSampler),
            TEXTURE2D_ARGS(normalDepthMap, normalDepthSampler), f2, ro, rd, dpx, dpy, centre, radius, grid, hemi,
            framePx, parallax, n2);

    AskrImpostorSurface s;
    s.alpha = c0.a * w.x + c1.a * w.y + c2.a * w.z;
    // weight by coverage, so a frame that misses this texel does not darken it
    float3 wc = w * float3(c0.a, c1.a, c2.a);
    // where the frames show different leaves, the one in front hides the others
    float3 seen = float3(n0.a, n1.a, n2.a) + (1.0 - step(0.3, float3(c0.a, c1.a, c2.a)));
    wc *= exp(-20.0 * (seen - min(seen.x, min(seen.y, seen.z))));
    float ws = max(wc.x + wc.y + wc.z, 1e-4);
    s.albedo = (c0.rgb * wc.x + c1.rgb * wc.y + c2.rgb * wc.z) / ws;
    float3 n = (n0.rgb * 2.0 - 1.0) * wc.x + (n1.rgb * 2.0 - 1.0) * wc.y + (n2.rgb * 2.0 - 1.0) * wc.z;
    s.normal = dot(n, n) > 1e-6 ? normalize(n) : -rd;
    s.depth = (n0.a * wc.x + n1.a * wc.y + n2.a * wc.z) / ws;
    return s;
}

// How much of the crown lies between a point of the tree and the sun, 0 to 2 capture radii. The atlas already holds the
// crown as seen from every side, with its depth: the frame that looks from the sun is a shadow map of this tree that is
// always there, also past the shadow distance. toSun: unit direction towards the light, tree space.
float AskrCrownInFront(TEXTURE2D_PARAM(normalDepthMap, normalDepthSampler), float3 positionTree, float3 toSun,
    float3 dpx, float3 dpy, float3 centre, float radius, float grid, float hemi, float framePx, bool blend)
{
    float2 cell[3];
    float3 w;
    AskrViewBlend(AskrEncodeDir(toSun, grid, hemi), grid, blend, cell[0], cell[1], cell[2], w);
    float3 rel = (positionTree - centre) / radius;
    float span = exp2(_AtlasMaxMip);
    float edge = 0.5 * span / framePx;
    float limit = span / (framePx * grid);
    float amount = 0.0;
    [unroll] for (int i = 0; i < (blend ? 3 : 1); i++)
    {
        float3 d = AskrGridDir(cell[i], grid, hemi);
        float3 right, up;
        AskrFrameBasis(d, right, up);
        float2 uv = float2(dot(rel, right), -dot(rel, up)) * 0.5 + 0.5;
        float2 gx = float2(dot(dpx, right), dot(dpx, up)) * (0.5 / (radius * grid));
        float2 gy = float2(dot(dpy, right), dot(dpy, up)) * (0.5 / (radius * grid));
        float factor = min(1.0, limit * rsqrt(max(1e-20, max(dot(gx, gx), dot(gy, gy)))));
        float front = SAMPLE_TEXTURE2D_GRAD(normalDepthMap, normalDepthSampler,
            AskrAtlasUV(cell[i], clamp(uv, edge, 1.0 - edge), grid), gx * factor, gy * factor).a;
        amount += w[i] * max(0.5 - 0.5 * dot(rel, d) - front, 0.0) * 2.0;
    }
    return amount;
}

// The card stands across the line of sight through the centre of the capture sphere; the crown stands upright around its
// trunk. This moves a point of the card along the line of sight to where the crown is: the picture stays the same, and the
// depth that a camera or a shadow map writes is right. behind: how far past the trunk, in widths of the crown at this
// row (0 = the trunk, 1 = the far side). A shadow map takes the far side, or the flat card would shade its own crown.
// lift: a shadow stays this far above the ground, more than the bias of the shadow map, or the ground swallows it.
float3 AskrUprightCard(float3 positionTree, float3 toView, float3 centre, float radius, float behind, float lift)
{
    float3 rel = positionTree - centre;
    float flat = max(length(toView.xz), 0.1);
    float3 right, up;
    AskrFrameBasis(toView, right, up);
    float away = dot(rel, toView) + (-dot(rel, up) * max(toView.y, 0.0) + behind * abs(dot(rel, right))) / flat;
    away = clamp(away, -radius, radius);
    if (behind > 0.0 && toView.y > 0.01) away = max(min(away, (positionTree.y - max(0.1 * positionTree.y, lift)) / toView.y), -radius);
    return positionTree - toView * away;
}

#if defined(UNIVERSAL_SHADOWS_INCLUDED) // URP; a Shader Graph includes its shadow file before this one
// Metres that a shadow card must stay above the ground, or the bias of the shadow map pushes it below. sunHeight: the sine of the
// height of the light. Too much is wrong as well: the card then comes out in front of its own crown and darkens it.
// _ShadowBias.x = the depth bias in texels of the soft filter, and that is enough to go by. Not so with the slope-scale bias, which
// Unity 6000.7 gives to new projects: there it is always 0.05 texel, and URP pushes by up to 5 texels times the slope of the card
// against the light. The normal bias (y, whole texels in both modes) tells the two apart; without it, the width of the shadow map
// does (1024 texels, the medium filter).
float AskrShadowLift(float sunHeight)
{
    float2 bias = abs(_ShadowBias.xy);
    #if (UNITY_VERSION >= 600070 && UNITY_VERSION < 1000000) || UNITY_VERSION >= 60000700
        float width = 2.0 * abs(mul(GetWorldToHClipMatrix(), float4(TransformObjectToWorld(float3(0.0, 0.0, 0.0)), 1.0)).w) / max(abs(UNITY_MATRIX_P[0][0]), 1e-6);
        float texel = 20.0 * bias.x;
        if (bias.y > 8.0 * bias.x || texel < 2.5 * (2.5 * width / 1024.0))
        {
            float across = sqrt(saturate(1.0 - sunHeight * sunHeight));
            return texel * min(1.0 + 5.0 * max(across, sunHeight * sunHeight / max(across, 0.1)), 8.0);
        }
    #endif
    return 6.0 * bias.x;
}
#endif

// Left / right edge of one strip row of one frame, as fractions of the frame width; z = the frame's silhouette
// radius. The strips texture is 8 texels wide (rows from the top of the frame), one line per frame from the top.
float3 AskrStripEdges(TEXTURE2D_PARAM(stripsMap, stripsSampler), float2 cell, float row, float grid)
{
    float frames = grid * grid;
    float k = cell.y * grid + cell.x;
    float2 uv = float2((row + 0.5) / ASKR_STRIP_ROWS, 1.0 - (k + 0.5) / frames);
    return SAMPLE_TEXTURE2D_LOD(stripsMap, stripsSampler, uv, 0).rgb;
}

// The vertex side: where a card vertex goes for this view, in tree space.
//
// uvImage: the card's UV0 with v from the top of the image (1 - uv.y in Unity). The exporter nudges v by 1/64 of a
// strip row into its strip, so row and edge come from UV0 alone, the one attribute every format keeps.
// dirToCam: unit direction from the tree centre to the camera (or to the light, in a shadow pass).
// meshStrips: strips in the exported card (8, 4, 2 or 1). strips: strips to draw (same set, never more than the
// mesh has); the rows in between collapse to nothing. margin: widening of each strip, in frame widths.
float3 AskrImpostorCard(TEXTURE2D_PARAM(stripsMap, stripsSampler), float2 uvImage, float3 dirToCam,
    float3 centre, float radius, float grid, float hemi, float meshStrips, float strips, float margin, bool blend)
{
    float2 c = uvImage * grid;
    float t = c.y * ASKR_STRIP_ROWS;
    float row = clamp(floor(t), 0.0, ASKR_STRIP_ROWS - 1.0);
    bool top = frac(t) < 0.5;
    bool rightSide = c.x > 0.5;

    float meshPer = ASKR_STRIP_ROWS / clamp(meshStrips, 1.0, ASKR_STRIP_ROWS);
    float drawPer = max(meshPer, ASKR_STRIP_ROWS / clamp(strips, 1.0, ASKR_STRIP_ROWS));
    float stripStart = floor(row / meshPer) * meshPer;
    float groupStart = floor(row / drawPer) * drawPer;
    bool drawer = abs(stripStart - groupStart) < 0.5; // the first mesh strip of a group draws the whole group

    float2 f0, f1, f2;
    float3 w;
    AskrViewBlend(AskrEncodeDir(dirToCam, grid, hemi), grid, blend, f0, f1, f2, w);

    float lo = 1.0;
    float hi = 0.0;
    float silhouette = 0.0;
    for (int r = 0; r < 8; r++)
    {
        if (r >= groupStart && r < groupStart + drawPer)
        {
            float3 e0 = AskrStripEdges(TEXTURE2D_ARGS(stripsMap, stripsSampler), f0, r, grid);
            float3 e1 = AskrStripEdges(TEXTURE2D_ARGS(stripsMap, stripsSampler), f1, r, grid);
            float3 e2 = AskrStripEdges(TEXTURE2D_ARGS(stripsMap, stripsSampler), f2, r, grid);
            lo = min(lo, min(e0.x, min(e1.x, e2.x)));
            hi = max(hi, max(e0.y, max(e1.y, e2.y)));
            silhouette = max(silhouette, max(e0.z, max(e1.z, e2.z)));
        }
    }
    // Near the pole the frames' own axes turn quickly from one frame to the next, so their row bounds do not line
    // up: use the silhouette circle there.
    if (abs(dirToCam.y) > 0.85)
    {
        lo = 0.5 - 0.5 * silhouette;
        hi = 0.5 + 0.5 * silhouette;
    }
    lo = saturate(lo - margin);
    hi = saturate(hi + margin);

    float u = rightSide ? hi : lo;
    float v = (top ? groupStart : groupStart + drawPer) / ASKR_STRIP_ROWS;
    if (!drawer)
    {
        u = lo;
        v = groupStart / ASKR_STRIP_ROWS;
    }
    float3 right, up;
    AskrFrameBasis(dirToCam, right, up);
    return centre + ((u * 2.0 - 1.0) * right + (1.0 - v * 2.0) * up) * radius;
}

// 0 = bark, 1 = leaf: the atlas does not say it, but the trunk stands in the middle and is greyer than leaves.
float AskrLeafShare(float3 albedo, float3 positionTree, float crownRadius)
{
    float high = max(albedo.r, max(albedo.g, albedo.b));
    float colour = (high - min(albedo.r, min(albedo.g, albedo.b))) / max(high, 1e-3);
    float side = length(positionTree.xz) / crownRadius;
    return max(smoothstep(0.1, 0.2, side), smoothstep(0.3, 0.5, colour));
}

#endif // ASKR_IMPOSTOR_INCLUDED
