// AskrGarden: how a leaf answers to light in URP, shared by the vegetation and the impostor shader.
//
// A leaf is not a small wall. Three things make URP's Lit lighting wrong for it, and all three turn leaves grey:
//  - Its normals are bent towards the outside of the crown, so that the crown is lit as one soft volume. Many of them
//    point away from the viewer, URP then sees the leaf edge-on and mirrors the sky at full strength. The shine
//    follows the surface of the leaf itself here; only the diffuse light follows the crown.
//  - Its neighbours hide most of the sky from it: only _LeafReflection of the mirrored surroundings arrives.
//  - Half of the light it does not absorb comes out on the far side, in a yellower green.
// Measured leaves: Bousquet et al. 2005 (roughness 0.08 to 0.5, broad shine on the front, none to speak of behind) and
// the use of these values in real time by Habel, Kusternig and Wimmer 2007.
//UNITY_SHADER_NO_UPGRADE
#ifndef ASKR_LEAF_LIGHT_INCLUDED
#define ASKR_LEAF_LIGHT_INCLUDED

#include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Lighting.hlsl"
#include "AskrLeafNormal.hlsl"

struct AskrLeaf
{
    half3 shineNormalWS; // the surface that shines
    half reflection;     // share of the mirrored surroundings that arrives
    half3 through;       // colour and strength of the light that comes out on the far side (0 = nothing)
};

// Colour of the light through a leaf. A leaf lets about as much light through as it reflects, in a yellower green;
// amount is the translucency of the material (0.35 in the library).
half3 AskrThroughColour(half3 albedo, half3 tint, half amount)
{
    return albedo * tint * min(amount * 2.5, 1.5);
}

// The same with a map. Maps of photographed leaves hold the colour itself. The atlas of library leaves holds only the
// amount, as a grey: that must tint the leaf's own colour, or grey light would come through.
half3 AskrThroughMap(half3 map, half3 albedo, half3 tint, half strength)
{
    half high = max(map.r, max(map.g, map.b));
    half low = min(map.r, min(map.g, map.b));
    half coloured = smoothstep(0.02, 0.1, (high - low) / max(high, 1e-3));
    // the amount was written as an sRGB value: the square root undoes the decoding closely enough
    return lerp(AskrThroughColour(albedo, tint, sqrt(high)), map, coloured) * strength;
}

// Where to look up the main light's shadow. The side turned away from the sun lies in the shadow of the leaf itself, which
// is thin: step past the leaf, so that only the other leaves shade the light that comes through.
float3 AskrShadowPosition(float3 positionWS, float3 normalWS)
{
    return dot(normalWS, _MainLightPosition.xyz) < 0.0 ? positionWS + _MainLightPosition.xyz * 0.25 : positionWS;
}

// Sunlight on the far side leaves the leaf spread out; it is stronger when one looks towards the light.
half3 AskrThrough(AskrLeaf leaf, Light light, half3 normalWS, half3 viewWS)
{
    half behind = saturate(-dot(normalWS, light.direction));
    half towards = saturate(-dot(viewWS, light.direction));
    towards *= towards * towards;
    return leaf.through * light.color
        * ((0.55 * behind + 0.45 * towards) * light.shadowAttenuation * light.distanceAttenuation);
}

half3 AskrDirect(BRDFData brdf, AskrLeaf leaf, Light light, half3 normalWS, half3 viewWS)
{
    half3 radiance = light.color * (light.distanceAttenuation * light.shadowAttenuation);
    half3 color = brdf.diffuse * radiance * saturate(dot(normalWS, light.direction));
    #if !defined(_SPECULARHIGHLIGHTS_OFF)
    color += brdf.specular * DirectBRDFSpecular(brdf, leaf.shineNormalWS, light.direction, viewWS)
        * radiance * saturate(dot(leaf.shineNormalWS, light.direction));
    #endif
    return color + AskrThrough(leaf, light, normalWS, viewWS);
}

// The leaf counterpart of UniversalFragmentPBR: the same lights, shadows, cookies, layers and occlusion.
half4 AskrLeafFragment(InputData inputData, SurfaceData surfaceData, AskrLeaf leaf)
{
    BRDFData brdf;
    InitializeBRDFData(surfaceData, brdf);
    half4 shadowMask = CalculateShadowMask(inputData);
    AmbientOcclusionFactor aoFactor = CreateAmbientOcclusionFactor(inputData, surfaceData);
    uint meshRenderingLayers = GetMeshRenderingLayer();
    Light mainLight = GetMainLight(inputData, shadowMask, aoFactor);
    MixRealtimeAndBakedGI(mainLight, inputData.normalWS, inputData.bakedGI);
    half3 viewWS = inputData.viewDirectionWS;

    half3 mirrored = GlossyEnvironmentReflection(reflect(-viewWS, leaf.shineNormalWS), inputData.positionWS,
        brdf.perceptualRoughness, 1.0h, inputData.normalizedScreenSpaceUV);
    half fresnel = Pow4(1.0 - saturate(dot(leaf.shineNormalWS, viewWS)));
    half3 color = (inputData.bakedGI * brdf.diffuse
        + mirrored * EnvironmentBRDFSpecular(brdf, fresnel) * leaf.reflection) * aoFactor.indirectAmbientOcclusion;

    #if defined(_LIGHT_LAYERS)
    if (IsMatchingLightLayer(mainLight.layerMask, meshRenderingLayers))
    #endif
    {
        color += AskrDirect(brdf, leaf, mainLight, inputData.normalWS, viewWS);
    }

    #if defined(_ADDITIONAL_LIGHTS)
    uint pixelLightCount = GetAdditionalLightsCount();
    #if USE_CLUSTER_LIGHT_LOOP
    [loop] for (uint lightIndex = 0; lightIndex < min(URP_FP_DIRECTIONAL_LIGHTS_COUNT, MAX_VISIBLE_LIGHTS); lightIndex++)
    {
        CLUSTER_LIGHT_LOOP_SUBTRACTIVE_LIGHT_CHECK
        Light light = GetAdditionalLight(lightIndex, inputData, shadowMask, aoFactor);
        #if defined(_LIGHT_LAYERS)
        if (IsMatchingLightLayer(light.layerMask, meshRenderingLayers))
        #endif
        {
            color += AskrDirect(brdf, leaf, light, inputData.normalWS, viewWS);
        }
    }
    #endif
    LIGHT_LOOP_BEGIN(pixelLightCount)
        Light light = GetAdditionalLight(lightIndex, inputData, shadowMask, aoFactor);
        #if defined(_LIGHT_LAYERS)
        if (IsMatchingLightLayer(light.layerMask, meshRenderingLayers))
        #endif
        {
            color += AskrDirect(brdf, leaf, light, inputData.normalWS, viewWS);
        }
    LIGHT_LOOP_END
    #endif

    #if defined(_ADDITIONAL_LIGHTS_VERTEX)
    color += inputData.vertexLighting * brdf.diffuse;
    #endif
    return half4(color, surfaceData.alpha);
}

#endif // ASKR_LEAF_LIGHT_INCLUDED
