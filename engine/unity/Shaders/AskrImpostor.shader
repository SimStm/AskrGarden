// AskrGarden octahedral impostor for URP (Unity 6). The maths lives in AskrImpostor.hlsl; this file wires it into
// URP's passes. Draws the card exported as <name>_LOD<n>_Impostor (GLB) / <name>_LOD<n> (FBX).
Shader "AskrGarden/Impostor"
{
    Properties
    {
        [MainTexture][NoScaleOffset] _BaseMap("Base Color Atlas (RGB) Coverage (A)", 2D) = "white" {}
        [NoScaleOffset] _NormalDepthMap("Normal (RGB) Depth (A) Atlas", 2D) = "gray" {}
        [NoScaleOffset] _StripsMap("Strip Bounds", 2D) = "gray" {}
        [MainColor] _BaseColor("Tint", Color) = (1, 1, 1, 1)
        _Cutoff("Alpha Cutoff", Range(0, 1)) = 0.5
        _Smoothness("Smoothness", Range(0, 1)) = 0.4
        _LeafReflection("Surroundings Mirrored By Leaves", Range(0, 1)) = 0.25
        _Translucency("Translucency", Range(0, 1)) = 0.3
        _CrownShading("Soft Crown Shading (0 = every leaf, 1 = the whole crown)", Range(0, 1)) = 0.3
        _SunShade("Shade Between Leaves (darker, like the crown made of leaves)", Range(0, 1)) = 0.37
        _CrownShadow("Shade Of The Crown On Itself", Range(0, 12)) = 2.2
        _TranslucencyColor("Translucency Color", Color) = (0.8, 1.0, 0.4, 1)

        [Header(Quality)]
        [KeywordEnum(High, Medium, Low)] _AskrQuality("Quality (High = 3 frames + parallax, Medium = 3 frames, Low = 1 frame)", Float) = 0
        _AtlasSharpness("Sharpness Of Small Copies", Range(0, 1.5)) = 0.7
        [Enum(Eight, 8, Four, 4, Two, 2, One, 1)] _Strips("Strips Drawn", Float) = 8
        _StripMargin("Strip Margin", Range(0, 0.25)) = 0.03125

        [Header(Bake data, set by the importer)]
        _Centre("Centre (tree space)", Vector) = (0, 0, 0, 0)
        _Radius("Radius", Float) = 1
        _CrownRadius("Crown Radius (0 = half the radius)", Float) = 0
        _Grid("Grid", Float) = 8
        _AtlasMaxMip("Safe Atlas Mip", Float) = 0
        _FramePx("Frame Size (px)", Float) = 256
        [Toggle] _Hemi("Hemisphere Layout", Float) = 1
        _MeshStrips("Strips In The Card Mesh", Float) = 8
        _AxisSign("Tree To Object Axis Sign", Vector) = (-1, 1, 1, 0)
        [HideInInspector] _AskrFade("Distance Fade (set by AskrForest)", Vector) = (0, 0, 0, 0)
        [HideInInspector] _AskrFadeColor("Debug Color (set by AskrForest)", Vector) = (0, 0, 0, 0)
    }

    SubShader
    {
        PackageRequirements { "com.unity.render-pipelines.universal" }
        Tags
        {
            "RenderType" = "TransparentCutout"
            "Queue" = "AlphaTest"
            "RenderPipeline" = "UniversalPipeline"
            "UniversalMaterialType" = "Lit"
            "IgnoreProjector" = "True"
            // static and dynamic batching bake the object transform into the vertices; the card needs its own space
            "DisableBatching" = "True"
        }
        LOD 200
        Cull Off

        HLSLINCLUDE
        #pragma target 4.5
        #pragma shader_feature_local _ASKRQUALITY_HIGH _ASKRQUALITY_MEDIUM _ASKRQUALITY_LOW
        #pragma multi_compile _ LOD_FADE_CROSSFADE
        #pragma multi_compile_instancing
        #pragma instancing_options renderinglayer procedural:AskrSetupForest

        ENDHLSL

        Pass
        {
            Name "ForwardLit"
            // ForwardOnly: also drawn (as forward) by the Deferred paths, which have no GBuffer pass here
            Tags { "LightMode" = "UniversalForwardOnly" }
            ZWrite On
            AlphaToMask On

            HLSLPROGRAM
            // DXC on DX12 and WebGPU only: Unity's DXC crashes on DOTS_INSTANCING_ON for Vulkan and Metal, which keep FXC like URP/Lit.
            #pragma use_dxc dx12 webgpu
            #pragma vertex AskrVertex
            #pragma fragment Frag

            #pragma multi_compile _ _MAIN_LIGHT_SHADOWS _MAIN_LIGHT_SHADOWS_CASCADE _MAIN_LIGHT_SHADOWS_SCREEN
            #pragma multi_compile _ _ADDITIONAL_LIGHTS_VERTEX _ADDITIONAL_LIGHTS
            #pragma multi_compile_fragment _ _ADDITIONAL_LIGHT_SHADOWS
            #pragma multi_compile_fragment _ _SHADOWS_SOFT _SHADOWS_SOFT_LOW _SHADOWS_SOFT_MEDIUM _SHADOWS_SOFT_HIGH
            #pragma multi_compile_fragment _ _SCREEN_SPACE_OCCLUSION
            #pragma multi_compile _ _LIGHT_LAYERS
            #pragma multi_compile_fragment _ _LIGHT_COOKIES
            #include_with_pragmas "AskrPipeline.hlsl"
            #include_with_pragmas "Packages/com.unity.render-pipelines.universal/ShaderLibrary/DOTS.hlsl"

            #define ASKR_LIT_PASS
            #include "AskrImpostorPasses.hlsl"

            half4 Frag(Varyings input) : SV_Target
            {
                UNITY_SETUP_INSTANCE_ID(input);
                UNITY_SETUP_STEREO_EYE_INDEX_POST_VERTEX(input);
                float3 rd;
                AskrImpostorSurface s = AskrSurface(input, rd);

                // The point on the tree this pixel shows: the card point pushed along the ray by the baked depth,
                // so shadows and fog land on the crown and not on the flat card.
                float3 positionTree = input.positionTree + rd * ((s.depth - 0.5) * 2.0 * _Radius);
                float3 positionWS = AskrTreeToWorld(positionTree);
                // Light the leaves partly as one round crown: leaf normals smaller than a pixel only add hard speckles.
                float3 crown = normalize((positionTree - _Centre.xyz) / _Radius + float3(0.0, 0.35, 0.0));
                float3 normalTree = lerp(s.normal, crown, _CrownShading);
                float3 normalWS = normalize(TransformObjectToWorldNormal(normalTree * _AxisSign.xyz));

                InputData inputData = (InputData)0;
                inputData.positionWS = positionWS;
                inputData.positionCS = input.positionCS;
                inputData.normalWS = normalWS;
                inputData.viewDirectionWS = GetWorldSpaceNormalizeViewDir(positionWS);
                inputData.normalizedScreenSpaceUV = GetNormalizedScreenSpaceUV(input.positionCS);
                #if defined(_MAIN_LIGHT_SHADOWS_SCREEN)
                    inputData.shadowCoord = float4(inputData.normalizedScreenSpaceUV, 0.0, 1.0);
                #elif defined(MAIN_LIGHT_CALCULATE_SHADOWS)
                    inputData.shadowCoord = TransformWorldToShadowCoord(positionWS);
                #else
                    inputData.shadowCoord = float4(0.0, 0.0, 0.0, 0.0);
                #endif
                inputData.fogCoord = InitializeInputDataFog(float4(positionWS, 1.0), input.fogFactor);
                inputData.bakedGI = SampleSH(normalWS);
                inputData.shadowMask = half4(1.0, 1.0, 1.0, 1.0);

                SurfaceData surfaceData = (SurfaceData)0;
                surfaceData.albedo = s.albedo * _BaseColor.rgb;
                surfaceData.alpha = 1.0;
                surfaceData.smoothness = _Smoothness;
                float3 out3 = (positionTree - _Centre.xyz) / float3(AskrCrownRadius(), _Radius, AskrCrownRadius());
                surfaceData.occlusion = 0.75 * (0.35 + 0.65 * pow(saturate(length(out3)), 0.8)); // as in the vertices of the meshes

                AskrLeaf leaf;
                leaf.shineNormalWS = AskrFaceViewer(normalWS, inputData.viewDirectionWS);
                leaf.reflection = _LeafReflection;
                float3 toSun = normalize(TransformWorldToObjectDir(_MainLightPosition.xyz, false) * _AxisSign.xyz);
                leaf.crowd = 1.0;
                float leaves = AskrLeafShare(surfaceData.albedo, positionTree, AskrCrownRadius()); // no leaves around the trunk shade it
                leaf.sun = (1.0 - _SunShade * leaves) * exp(-_CrownShadow * AskrCrownInFront(TEXTURE2D_ARGS(_NormalDepthMap, sampler_NormalDepthMap), positionTree,
                    toSun, ddx(input.positionTree), ddy(input.positionTree), _Centre.xyz, _Radius, _Grid, _Hemi, _FramePx, AskrUseParallax()));
                leaf.through = AskrThroughColour(surfaceData.albedo, _TranslucencyColor.rgb, _Translucency)
                    * (surfaceData.occlusion * leaves);
                half4 color = AskrLeafFragment(inputData, surfaceData, leaf);

                color.rgb = AskrDebugTint(MixFog(color.rgb, inputData.fogCoord));
                return half4(color.rgb, IsAlphaToMaskAvailable() ? s.alpha : 1.0);
            }
            ENDHLSL
        }

        Pass
        {
            Name "ShadowCaster"
            Tags { "LightMode" = "ShadowCaster" }
            ZWrite On
            ZTest LEqual
            ColorMask 0

            HLSLPROGRAM
            // DXC on DX12 and WebGPU only: Unity's DXC crashes on DOTS_INSTANCING_ON for Vulkan and Metal, which keep FXC like URP/Lit.
            #pragma use_dxc dx12 webgpu
            #define ASKR_SHADOW_PASS
            #define ASKR_SIMPLE_PASS
            #pragma vertex AskrVertex
            #pragma fragment Frag
            #pragma multi_compile_vertex _ _CASTING_PUNCTUAL_LIGHT_SHADOW
            #include_with_pragmas "Packages/com.unity.render-pipelines.universal/ShaderLibrary/DOTS.hlsl"

            #include "AskrImpostorPasses.hlsl"

            half4 Frag(Varyings input) : SV_Target
            {
                UNITY_SETUP_INSTANCE_ID(input);
                float3 rd;
                AskrSurface(input, rd);
                return 0;
            }
            ENDHLSL
        }

        Pass
        {
            Name "DepthOnly"
            Tags { "LightMode" = "DepthOnly" }
            ZWrite On
            ColorMask R

            HLSLPROGRAM
            // DXC on DX12 and WebGPU only: Unity's DXC crashes on DOTS_INSTANCING_ON for Vulkan and Metal, which keep FXC like URP/Lit.
            #pragma use_dxc dx12 webgpu
            #pragma vertex AskrVertex
            #pragma fragment Frag
            #include_with_pragmas "Packages/com.unity.render-pipelines.universal/ShaderLibrary/DOTS.hlsl"

            #include "AskrImpostorPasses.hlsl"

            half4 Frag(Varyings input) : SV_Target
            {
                UNITY_SETUP_INSTANCE_ID(input);
                UNITY_SETUP_STEREO_EYE_INDEX_POST_VERTEX(input);
                float3 rd;
                AskrSurface(input, rd);
                return input.positionCS.z;
            }
            ENDHLSL
        }

        Pass
        {
            Name "DepthNormals"
            Tags { "LightMode" = "DepthNormalsOnly" }
            ZWrite On

            HLSLPROGRAM
            // DXC on DX12 and WebGPU only: Unity's DXC crashes on DOTS_INSTANCING_ON for Vulkan and Metal, which keep FXC like URP/Lit.
            #pragma use_dxc dx12 webgpu
            #pragma vertex AskrVertex
            #pragma fragment Frag
            #include_with_pragmas "Packages/com.unity.render-pipelines.universal/ShaderLibrary/DOTS.hlsl"

            #include "AskrImpostorPasses.hlsl"

            half4 Frag(Varyings input) : SV_Target
            {
                UNITY_SETUP_INSTANCE_ID(input);
                UNITY_SETUP_STEREO_EYE_INDEX_POST_VERTEX(input);
                float3 rd;
                AskrImpostorSurface s = AskrSurface(input, rd);
                float3 normalWS = normalize(TransformObjectToWorldNormal(s.normal * _AxisSign.xyz));
                return half4(normalWS, 0.0);
            }
            ENDHLSL
        }
    }

    FallBack "Hidden/Universal Render Pipeline/FallbackError"
}
