// AskrGarden vegetation wind: three layers driven by the vertex data AskrGarden exports (treegen_wind_v1).
//
// One source for the hand-written URP shader (AskrVegetation.shader) and the Shader Graph Custom Function nodes
// (AskrVegetationGraph.hlsl). The design is our own, shared by the three engines; the concepts come
// from published work:
//   - detail and main bending with smoothed triangle waves: T. Sousa, "Vegetation Procedural Animation and Shading
//     in Crysis", GPU Gems 3, chapter 16 (2007);
//   - trunk / branch / leaf hierarchy and fading the motion out with distance: G. Wojciechowski, "Between Tech and
//     Art: The Vegetation of Horizon Zero Dawn", GDC 2018;
//   - one pivot per branch, stored per vertex: Unity, "Book of the Dead" vegetation (2018).
//
// Vertex data: colour r = flutter weight, g = phase, b = branch bend weight; pivot of the vertex's stem; level in
// the hierarchy (0 trunk, 1 deepest). All positions here are in WORLD space, so instance rotation and scale apply.
//UNITY_SHADER_NO_UPGRADE
#ifndef ASKR_WIND_INCLUDED
#define ASKR_WIND_INCLUDED

#define ASKR_TWO_PI 6.28318530718

// Set by the AskrWind component with Shader.SetGlobal*. Globals stay out of UnityPerMaterial, so the SRP Batcher
// and the GPU Resident Drawer keep working. With no component in the scene they are zero and the material's own
// default wind is used.
float4 _AskrWindDirection; // xyz = direction the wind blows towards (world, unit), w = strength 0..1
float4 _AskrWindGust;      // x = gust size (m), y = gust speed (m/s), z = gust amount 0..1, w = 1 when a component set it
float4 _AskrWindFade;      // x = distance where the motion starts to fade (m), y = distance where it is gone
float4 _AskrWindFlutter;   // x = knee: wind strength at which the flutter is half (0 = off), y = flutter frequency scale (0 = 1)

struct AskrWindSettings
{
    float3 direction;   // world, unit, horizontal
    float strength;     // 0..1
    float gustScale;    // m
    float gustSpeed;    // m/s
    float gustAmount;   // 0..1
    float fadeStart;    // m
    float fadeEnd;      // m
    float swayAmp;      // radians at the crown top, at strength 1
    float swayFreq;     // Hz
    float branchAmp;    // radians at a stem tip, at strength 1
    float branchFreq;   // Hz
    float independence; // 0..1, how far each branch may leave the wind direction
    float flutterAmp;   // m
    float flutterFreq;  // Hz
    float leafTwist;    // m, sideways within the plane of the leaf
    float treeHeight;   // m, world
    float flutterKnee;  // wind strength at which the leaf flutter is half (0 = off)
    float flutterFreqScale;
};

// Scene wind when an AskrWind component is active, else the material's default.
AskrWindSettings AskrSceneWind(float defaultStrength, float fadeStart, float fadeEnd)
{
    AskrWindSettings s = (AskrWindSettings)0;
    s.independence = 0.35;
    s.flutterKnee = _AskrWindFlutter.x;
    s.flutterFreqScale = _AskrWindFlutter.y > 0.0 ? _AskrWindFlutter.y : 1.0;
    if (_AskrWindGust.w > 0.5)
    {
        float3 d = float3(_AskrWindDirection.x, 0.0, _AskrWindDirection.z);
        s.direction = dot(d, d) > 1e-6 ? normalize(d) : float3(1.0, 0.0, 0.0);
        s.strength = _AskrWindDirection.w;
        s.gustScale = max(_AskrWindGust.x, 1.0);
        s.gustSpeed = _AskrWindGust.y;
        s.gustAmount = _AskrWindGust.z;
        s.fadeStart = _AskrWindFade.x;
        s.fadeEnd = max(_AskrWindFade.y, _AskrWindFade.x + 0.01);
    }
    else
    {
        s.direction = float3(1.0, 0.0, 0.0);
        s.strength = defaultStrength;
        s.gustScale = 40.0;
        s.gustSpeed = 6.0;
        s.gustAmount = 0.5;
        s.fadeStart = fadeStart;
        s.fadeEnd = max(fadeEnd, fadeStart + 0.01);
    }
    return s;
}

float AskrSmoothCurve(float x) { return x * x * (3.0 - 2.0 * x); }
float AskrSmoothTriangle(float x) { return AskrSmoothCurve(abs(frac(x + 0.5) * 2.0 - 1.0)); } // 0..1

// How far a vertex swings with its leaf. The exported weight is at most 0.35 on wood, 0.5 where a leaf leaves its twig and 1
// at the tip: from 0.5 on, the leaf turns about the place it grows on and never slides off its twig, however strong the wind.
float AskrLeafHinge(float weight) { return saturate(2.0 * weight - 1.0); }

// Rotate v around a unit axis (Rodrigues' formula).
float3 AskrRotate(float3 v, float3 axis, float angle)
{
    float s, c;
    sincos(angle, s, c);
    return v * c + cross(axis, v) * s + axis * (dot(axis, v) * (1.0 - c));
}

// positionWS, normalWS: the vertex, changed in place. pivotWS: the base of the vertex's stem. originWS: the object's
// origin (the tree base). colour: the exported vertex colour. level: 0 trunk .. 1 deepest. cameraWS: for the fade.
void AskrApplyWind(inout float3 positionWS, inout float3 normalWS, float3 pivotWS, float3 originWS, float4 colour,
    float level, float time, float3 cameraWS, AskrWindSettings w)
{
    float flutter = AskrLeafHinge(colour.r);
    float phase = colour.g;
    float bend = colour.b;
    float3 up = float3(0.0, 1.0, 0.0);
    float3 dir = w.direction;
    float3 side = float3(-dir.z, 0.0, dir.x);

    // Per instance: a phase from the origin, and a gust that travels across the ground with the wind.
    float phase0 = frac(dot(originWS.xz, float2(0.371, 0.613)));
    float k = ASKR_TWO_PI / w.gustScale;
    float gust = 0.5 + 0.5 * (0.6 * sin(dot(originWS.xz, dir.xz) * k - time * w.gustSpeed * k)
        + 0.4 * sin(dot(originWS.xz, side.xz) * k * 1.7 - time * w.gustSpeed * k * 0.7 + 1.3));
    float local = w.strength * lerp(1.0, 2.0 * gust, w.gustAmount);
    float dist = distance(cameraWS, originWS);
    float fade = 1.0 - smoothstep(w.fadeStart, w.fadeEnd, dist);
    float fadeFlutter = 1.0 - smoothstep(0.5 * w.fadeStart, 0.5 * w.fadeEnd, dist);

    // Layer 1, flutter: small and fast, the tip of each leaf along its normal; the twist swings the leaf sideways in its plane.
    // A knee above 0 saturates the amplitude with the wind (a strong wind makes the cards tremble, not tear apart).
    float flutterFreq = w.flutterFreq * (w.flutterFreqScale > 0.0 ? w.flutterFreqScale : 1.0);
    float knee = 1.0 / (1.0 + (w.flutterKnee > 0.0 ? w.strength / w.flutterKnee : 0.0));
    float a = AskrSmoothTriangle(time * flutterFreq * 1.975 + phase + phase0) * 2.0 - 1.0;
    float c = AskrSmoothTriangle(time * flutterFreq * 0.793 + phase * 1.7 + phase0) * 2.0 - 1.0;
    float3 across = cross(normalWS, up);
    float acrossLength = length(across);
    across = acrossLength > 1e-3 ? across / acrossLength : side;
    positionWS += (flutter * knee * local * fadeFlutter)
        * (w.flutterAmp * (a * normalWS + 0.5 * c * up) + w.leafTwist * c * across);

    // Layer 2, branch bend: a rigid rotation about the stem's pivot, each stem a little off the wind direction.
    float3 branchDir = normalize(lerp(dir, side, w.independence * sin(ASKR_TWO_PI * phase)));
    float w2 = 0.6 + 0.4 * AskrSmoothTriangle(time * w.branchFreq * (1.0 + 0.8 * level) + phase + phase0);
    float branchAngle = w.branchAmp * local * fade * bend * bend * w2;
    float3 branchAxis = normalize(cross(up, branchDir));
    positionWS = pivotWS + AskrRotate(positionWS - pivotWS, branchAxis, branchAngle);
    normalWS = AskrRotate(normalWS, branchAxis, branchAngle);

    // Layer 3, main sway: a rotation about the base that grows with height, applied last so it carries the rest.
    float h = saturate((positionWS.y - originWS.y) / max(w.treeHeight, 0.01));
    float swayAngle = w.swayAmp * local * fade * h * (0.75 + 0.25 * sin(ASKR_TWO_PI * (w.swayFreq * time + phase0)));
    float3 swayAxis = normalize(cross(up, dir));
    positionWS = originWS + AskrRotate(positionWS - originWS, swayAxis, swayAngle);
    normalWS = AskrRotate(normalWS, swayAxis, swayAngle);
}

#endif // ASKR_WIND_INCLUDED
