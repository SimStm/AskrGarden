// Tells the shaders which cameras blend their frames with temporal anti-aliasing (TAA, STP). Only there the dots of a dissolve
// and of a leaf edge may move every frame (AskrFade.hlsl): the blend makes them smooth, any other camera would show them flicker.
// Runs by itself in Play Mode and in a player; no component is needed.
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;

namespace AskrGarden
{
    static class AskrTemporal
    {
        static readonly int FrameId = Shader.PropertyToID("_AskrFadeFrame");
        static readonly List<Camera> rendering = new List<Camera>(); // innermost last

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.BeforeSceneLoad)]
        static void Start()
        {
            rendering.Clear();
            RenderPipelineManager.beginCameraRendering -= Begin; // still there when Play Mode does not reload the scripts
            RenderPipelineManager.endCameraRendering -= End;
            RenderPipelineManager.beginCameraRendering += Begin;
            RenderPipelineManager.endCameraRendering += End;
        }

        static void Begin(ScriptableRenderContext context, Camera camera)
        {
            rendering.Add(camera);
            Set(camera);
        }

        // A camera can render inside another one's turn (a planar reflection): the outer one gets its value back.
        static void End(ScriptableRenderContext context, Camera camera)
        {
            int i = rendering.LastIndexOf(camera);
            if (i >= 0) rendering.RemoveRange(i, rendering.Count - i);
            if (rendering.Count > 0 && rendering[rendering.Count - 1]) Set(rendering[rendering.Count - 1]);
            else Shader.SetGlobalFloat(FrameId, 0f);
        }

        static void Set(Camera camera)
        {
            bool moves = Blends(camera);
            for (int i = 0; i < AskrForest.Active.Count; i++) moves &= AskrForest.Active[i].animateFadeNoise;
            Shader.SetGlobalFloat(FrameId, moves ? 1 + Time.frameCount % 63 : 0);
        }

#if ASKR_URP
        // A renderer without its "Post Processing" data runs no post-processing at all, whatever the camera says.
        static bool PostProcesses(UnityEngine.Rendering.Universal.UniversalRenderPipelineAsset asset,
            UnityEngine.Rendering.Universal.UniversalAdditionalCameraData camera)
        {
            var renderers = asset.rendererDataList;
            for (int i = 0; i < renderers.Length; i++)
                if (renderers[i] is UnityEngine.Rendering.Universal.UniversalRendererData data && asset.GetRenderer(i) == camera.scriptableRenderer)
                    return data.postProcessData != null;
            return true;
        }
#endif

        // The pipelines drop TAA without a word when one of its conditions is missing, so all of them are asked here.
        static bool Blends(Camera camera)
        {
            if (camera.cameraType != CameraType.Game) return false;
#if ASKR_URP
            if (GraphicsSettings.currentRenderPipeline is UnityEngine.Rendering.Universal.UniversalRenderPipelineAsset asset
                && camera.TryGetComponent(out UnityEngine.Rendering.Universal.UniversalAdditionalCameraData urp))
            {
                bool wanted = urp.antialiasing == UnityEngine.Rendering.Universal.AntialiasingMode.TemporalAntiAliasing
                    || asset.upscalingFilter == UnityEngine.Rendering.Universal.UpscalingFilterSelection.STP;
                bool msaa = asset.msaaSampleCount > 1 && camera.allowMSAA;
                return wanted && urp.renderPostProcessing && !msaa && !camera.allowDynamicResolution && PostProcesses(asset, urp)
                    && urp.renderType == UnityEngine.Rendering.Universal.CameraRenderType.Base && (urp.cameraStack == null || urp.cameraStack.Count == 0);
            }
#endif
#if ASKR_HDRP
            if (camera.TryGetComponent(out UnityEngine.Rendering.HighDefinition.HDAdditionalCameraData hd))
                return hd.antialiasing == UnityEngine.Rendering.HighDefinition.HDAdditionalCameraData.AntialiasingMode.TemporalAntialiasing;
#endif
            return false;
        }
    }
}
