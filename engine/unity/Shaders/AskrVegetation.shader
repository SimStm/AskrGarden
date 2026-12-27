// AskrGarden vegetation shader for URP (Unity 6): bark, leaves, bushes, grass and vegetation cards made with
// AskrGarden. Wind from the exported vertex data (AskrWind.hlsl), alpha test or alpha to coverage, two-sided leaves,
// light through leaves, vertex ambient occlusion, per-instance colour variation, LOD cross-fade, motion vectors.
Shader "AskrGarden/Vegetation"
{
    Properties
    {
        [MainTexture] _BaseMap("Base Color (RGB) Opacity (A)", 2D) = "white" {}
        [MainColor] _BaseColor("Color", Color) = (1, 1, 1, 1)
        [Toggle(_ALPHATEST_ON)] _AlphaClip("Alpha Clipping", Float) = 0
        _Cutoff("Alpha Cutoff", Range(0, 1)) = 0.5
        [Toggle] _AlphaToMask("Soft Leaf Edges (cameras with MSAA or TAA)", Float) = 0
        [Enum(UnityEngine.Rendering.CullMode)] _Cull("Cull (Off = two sided)", Float) = 2

        [Toggle(_NORMALMAP)] _NormalMap("Use Normal Map", Float) = 0
        [NoScaleOffset][Normal] _BumpMap("Normal Map", 2D) = "bump" {}
        _BumpScale("Normal Strength", Range(0, 2)) = 1
        [Toggle(_ASKR_ORM)] _OrmMapOn("Use Occlusion Roughness Metallic Map", Float) = 0
        [NoScaleOffset] _OrmMap("Occlusion (R) Roughness (G) Metallic (B)", 2D) = "white" {}
        _Smoothness("Smoothness (scales the map)", Range(0, 1)) = 0.2
        _Metallic("Metallic", Range(0, 1)) = 0
        _OcclusionStrength("Occlusion Strength", Range(0, 1)) = 1
        _VertexOcclusion("Crown Occlusion (vertex)", Range(0, 1)) = 1

        [Header(Leaves)]
        _LeafReflection("Surroundings Mirrored By Leaves", Range(0, 1)) = 0.25
        _Translucency("Light Through Leaves", Range(0, 2)) = 0
        _TranslucencyColor("Translucency Color (without a map)", Color) = (0.8, 1.0, 0.4, 1)
        [Toggle(_ASKR_THROUGH)] _TranslucencyMapOn("Use Translucency Map", Float) = 0
        [NoScaleOffset] _TranslucencyMap("Translucency Color Map", 2D) = "white" {}
        _HueVariation("Color Variation (RGB) Amount (A)", Color) = (1.0, 0.6, 0.2, 0.0)

        [Header(Grass and small plants)]
        _FadeOut("Dissolve Before This Distance (m, 0 = off)", Float) = 0

        [Header(Wind)]
        [Toggle(_ASKR_WIND)] _Wind("Wind", Float) = 1
        _SwayAmp("Trunk Sway (degrees)", Range(0, 30)) = 3
        _SwayFreq("Trunk Sway Frequency (Hz)", Range(0.02, 3)) = 0.25
        _BranchAmp("Branch Bend (degrees)", Range(0, 60)) = 12
        _BranchFreq("Branch Frequency (Hz)", Range(0.02, 5)) = 0.6
        _BranchIndependence("Branch Independence", Range(0, 1)) = 0.35
        _FlutterAmp("Leaf Flutter (m)", Range(0, 0.3)) = 0.03
        _FlutterFreq("Leaf Flutter Frequency (Hz)", Range(0.1, 12)) = 2.5
        _LeafTwist("Leaf Swing (m)", Range(0, 0.3)) = 0
        _TreeHeight("Tree Height (m)", Float) = 10
        _WindDefaultStrength("Strength Without An AskrWind Component", Range(0, 1)) = 0.3
        _WindFadeStart("Fade Start Without A Component (m)", Float) = 60
        _WindFadeEnd("Fade End Without A Component (m)", Float) = 120

        [Header(Import data, set by the importer)]
        _AxisSign("Tree To Object Axis Sign", Vector) = (-1, 1, 1, 0)
        [HideInInspector] _AskrFade("Distance Fade (set by AskrForest)", Vector) = (0, 0, 0, 0)
        [HideInInspector] _AskrFadeColor("Debug Color (set by AskrForest)", Vector) = (0, 0, 0, 0)
    }

    SubShader
    {
        PackageRequirements { "com.unity.render-pipelines.universal" }
        Tags
        {
            "RenderType" = "Opaque"
            "RenderPipeline" = "UniversalPipeline"
            "UniversalMaterialType" = "Lit"
            "IgnoreProjector" = "True"
            // static and dynamic batching bake the object transform into the vertices; the wind needs the pivots
            "DisableBatching" = "True"
        }
        LOD 300
        Cull [_Cull]

        HLSLINCLUDE
        #pragma target 4.5
        #pragma shader_feature_local_fragment _ALPHATEST_ON
        #pragma shader_feature_local_vertex _ASKR_WIND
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
            AlphaToMask [_AlphaToMask]

            HLSLPROGRAM
            // DXC on DX12 and WebGPU only: Unity's DXC crashes on DOTS_INSTANCING_ON for Vulkan and Metal, which keep FXC like URP/Lit.
            #pragma use_dxc dx12 webgpu
            #define ASKR_PASS_FORWARD
            #pragma vertex AskrVertex
            #pragma fragment Frag

            #pragma shader_feature_local_fragment _NORMALMAP
            #pragma shader_feature_local_fragment _ASKR_ORM
            #pragma shader_feature_local_fragment _ASKR_THROUGH
            #pragma multi_compile _ _MAIN_LIGHT_SHADOWS _MAIN_LIGHT_SHADOWS_CASCADE _MAIN_LIGHT_SHADOWS_SCREEN
            #pragma multi_compile _ _ADDITIONAL_LIGHTS_VERTEX _ADDITIONAL_LIGHTS
            #pragma multi_compile_fragment _ _ADDITIONAL_LIGHT_SHADOWS
            #pragma multi_compile_fragment _ _SHADOWS_SOFT _SHADOWS_SOFT_LOW _SHADOWS_SOFT_MEDIUM _SHADOWS_SOFT_HIGH
            #pragma multi_compile_fragment _ _SCREEN_SPACE_OCCLUSION
            #pragma multi_compile _ _LIGHT_LAYERS
            #pragma multi_compile_fragment _ _LIGHT_COOKIES
            #pragma multi_compile_fragment _ _REFLECTION_PROBE_BLENDING
            #pragma multi_compile_fragment _ _REFLECTION_PROBE_BOX_PROJECTION
            #include_with_pragmas "AskrPipeline.hlsl"
            #include_with_pragmas "Packages/com.unity.render-pipelines.universal/ShaderLibrary/DOTS.hlsl"
            #include "AskrVegetationPasses.hlsl"

            half4 Frag(Varyings input, FRONT_FACE_TYPE facing : FRONT_FACE_SEMANTIC) : SV_Target
            {
                UNITY_SETUP_INSTANCE_ID(input);
                UNITY_SETUP_STEREO_EYE_INDEX_POST_VERTEX(input);
                half4 base = AskrBaseColor(input);
                half3 viewWS = GetWorldSpaceNormalizeViewDir(input.positionWS);
                float3 shineNormalWS;
                float3 normalWS = AskrSurfaceNormals(input, IS_FRONT_VFACE(facing, true, false), viewWS, shineNormalWS);

                // Per-instance colour variation, from the object origin (no per-instance property needed).
                half vary = input.fogAndOcclusion.z * _HueVariation.a;
                half3 albedo = lerp(base.rgb, base.rgb * _HueVariation.rgb * 1.5, vary);

                half occlusion = input.fogAndOcclusion.y;
                half smoothness = _Smoothness;
                half metallic = _Metallic;
                #if defined(_ASKR_ORM)
                    half3 orm = SAMPLE_TEXTURE2D(_OrmMap, sampler_OrmMap, input.uv).rgb;
                    occlusion *= lerp(1.0, orm.r, _OcclusionStrength);
                    smoothness = 1.0 - orm.g * (1.0 - _Smoothness); // the material scales the map, as in glTF
                    metallic = orm.b;
                #endif

                InputData inputData = (InputData)0;
                inputData.positionWS = input.positionWS;
                inputData.positionCS = input.positionCS;
                inputData.normalWS = normalWS;
                inputData.viewDirectionWS = viewWS;
                inputData.normalizedScreenSpaceUV = GetNormalizedScreenSpaceUV(input.positionCS);
                #if defined(_MAIN_LIGHT_SHADOWS_SCREEN)
                    inputData.shadowCoord = float4(inputData.normalizedScreenSpaceUV, 0.0, 1.0);
                #elif defined(MAIN_LIGHT_CALCULATE_SHADOWS)
                    inputData.shadowCoord = TransformWorldToShadowCoord(
                        AskrIsLeaf() ? AskrShadowPosition(input.positionWS, normalWS) : input.positionWS);
                #else
                    inputData.shadowCoord = float4(0.0, 0.0, 0.0, 0.0);
                #endif
                inputData.fogCoord = InitializeInputDataFog(float4(input.positionWS, 1.0), input.fogAndOcclusion.x);
                inputData.bakedGI = SampleSH(normalWS);
                inputData.shadowMask = half4(1.0, 1.0, 1.0, 1.0);

                SurfaceData surfaceData = (SurfaceData)0;
                surfaceData.albedo = albedo;
                surfaceData.alpha = base.a;
                surfaceData.smoothness = smoothness;
                surfaceData.metallic = metallic;
                surfaceData.occlusion = occlusion;

                half4 color;
                if (AskrIsLeaf())
                {
                    surfaceData.metallic = 0.0;
                    AskrLeaf leaf;
                    leaf.shineNormalWS = shineNormalWS;
                    leaf.reflection = _LeafReflection;
                    leaf.sun = 1.0;
                    leaf.crowd = 0.0;
                    #if defined(_ASKR_THROUGH)
                        half3 map = SAMPLE_TEXTURE2D(_TranslucencyMap, sampler_TranslucencyMap, input.uv).rgb;
                        leaf.through = AskrThroughMap(map, albedo, _TranslucencyColor.rgb, _Translucency) * occlusion;
                    #else
                        leaf.through = AskrThroughColour(albedo, _TranslucencyColor.rgb, _Translucency) * occlusion;
                    #endif
                    color = AskrLeafFragment(inputData, surfaceData, leaf);
                }
                else
                {
                    color = UniversalFragmentPBR(inputData, surfaceData);
                }

                color.rgb = AskrDebugTint(MixFog(color.rgb, inputData.fogCoord));
                #if defined(_ALPHATEST_ON)
                    // Vulkan also thins by this alpha without MSAA: a chequered leaf.
                    return half4(color.rgb, IsAlphaToMaskAvailable() ? base.a : 1.0);
                #else
                    return half4(color.rgb, 1.0);
                #endif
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
            #define ASKR_PASS_SHADOW
            #pragma vertex AskrVertex
            #pragma fragment Frag
            #pragma multi_compile_vertex _ _CASTING_PUNCTUAL_LIGHT_SHADOW
            #include_with_pragmas "Packages/com.unity.render-pipelines.universal/ShaderLibrary/DOTS.hlsl"
            #include "AskrVegetationPasses.hlsl"

            half4 Frag(Varyings input) : SV_Target
            {
                UNITY_SETUP_INSTANCE_ID(input);
                AskrBaseColor(input);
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
            #define ASKR_PASS_DEPTH
            #pragma vertex AskrVertex
            #pragma fragment Frag
            #include_with_pragmas "Packages/com.unity.render-pipelines.universal/ShaderLibrary/DOTS.hlsl"
            #include "AskrVegetationPasses.hlsl"

            half4 Frag(Varyings input) : SV_Target
            {
                UNITY_SETUP_INSTANCE_ID(input);
                UNITY_SETUP_STEREO_EYE_INDEX_POST_VERTEX(input);
                AskrBaseColor(input);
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
            #define ASKR_PASS_DEPTHNORMALS
            #pragma vertex AskrVertex
            #pragma fragment Frag
            #pragma shader_feature_local_fragment _NORMALMAP
            #include_with_pragmas "Packages/com.unity.render-pipelines.universal/ShaderLibrary/DOTS.hlsl"
            #include "AskrVegetationPasses.hlsl"

            half4 Frag(Varyings input, FRONT_FACE_TYPE facing : FRONT_FACE_SEMANTIC) : SV_Target
            {
                UNITY_SETUP_INSTANCE_ID(input);
                UNITY_SETUP_STEREO_EYE_INDEX_POST_VERTEX(input);
                AskrBaseColor(input);
                return half4(AskrSurfaceNormal(input, IS_FRONT_VFACE(facing, true, false)), 0.0);
            }
            ENDHLSL
        }

        Pass
        {
            Name "MotionVectors"
            Tags { "LightMode" = "MotionVectors" }
            ColorMask RG

            HLSLPROGRAM
            // DXC on DX12 and WebGPU only: Unity's DXC crashes on DOTS_INSTANCING_ON for Vulkan and Metal, which keep FXC like URP/Lit.
            #pragma use_dxc dx12 webgpu
            #define ASKR_PASS_MOTION
            #pragma vertex AskrVertex
            #pragma fragment Frag
            #include_with_pragmas "Packages/com.unity.render-pipelines.universal/ShaderLibrary/DOTS.hlsl"
            #include "AskrVegetationPasses.hlsl"

            float4 Frag(Varyings input) : SV_Target
            {
                UNITY_SETUP_INSTANCE_ID(input);
                UNITY_SETUP_STEREO_EYE_INDEX_POST_VERTEX(input);
                AskrBaseColor(input);
                return float4(CalcNdcMotionVectorFromCsPositions(input.positionCSNoJitter,
                    input.previousPositionCSNoJitter), 0.0, 0.0);
            }
            ENDHLSL
        }
    }

    FallBack "Hidden/Universal Render Pipeline/FallbackError"
}
