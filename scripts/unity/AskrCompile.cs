// Editor script for scripts/unity_shader_check.py: compiles every AskrGarden shader pass and writes askr_check.txt (errors
// and warnings per shader). Uses no pipeline by name, so it also compiles in a project that has only HDRP.
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text;
using UnityEditor;
using UnityEditor.Rendering;
using UnityEngine;
using UnityEngine.Rendering;

public static partial class AskrCheck
{
    const string Report = "askr_check.txt";

    // Makes an HDRP asset the active pipeline. By name: this file must also compile in a project without HDRP.
    static bool EnsureHdrp()
    {
        var type = System.Type.GetType("UnityEngine.Rendering.HighDefinition.HDRenderPipelineAsset, Unity.RenderPipelines.HighDefinition.Runtime");
        if (type == null) return false;
        var asset = AssetDatabase.LoadAssetAtPath<RenderPipelineAsset>("Assets/Settings/HDRP.asset");
        if (asset == null)
        {
            Directory.CreateDirectory("Assets/Settings");
            asset = (RenderPipelineAsset)ScriptableObject.CreateInstance(type);
            AssetDatabase.CreateAsset(asset, "Assets/Settings/HDRP.asset");
        }
        GraphicsSettings.defaultRenderPipeline = asset;
        QualitySettings.renderPipeline = asset;
        AssetDatabase.SaveAssets();
        return true;
    }

    // The HDRP target of the Shader Graph versions: compile only (the check project has no HDRP scene set up). Needs a
    // project with HDRP: --hdrp makes one without URP, where the URP shaders must stay quiet too.
    public static void RunHdrp() => Compile("HDRenderPipeline", true, null);

    static void Compile(string pipelineTag, bool graphsOnly, System.Action ensurePipeline)
    {
        var sb = new StringBuilder();
        int errors = 0;
        try
        {
            if (graphsOnly)
            {
                if (!EnsureHdrp()) { sb.AppendLine("ERROR HDRP is not in the project (add it with --package)"); errors++; }
            }
            else ensurePipeline();
            // no frame has been rendered yet in batch mode, so the pipeline has not announced itself to the shaders
            Shader.globalRenderPipeline = pipelineTag;
            sb.AppendLine("compiling for: " + pipelineTag);
            sb.AppendLine("pipeline: " + (GraphicsSettings.currentRenderPipeline ? GraphicsSettings.currentRenderPipeline.GetType().Name : "none"));
            AssetDatabase.Refresh(ImportAssetOptions.ForceUpdate);
            var shaders = new List<Shader>();
            foreach (var guid in AssetDatabase.FindAssets("t:Shader", new[] { "Packages/br.dev.sims.askrgarden.forest" }))
            {
                var path = AssetDatabase.GUIDToAssetPath(guid);
                var shader = AssetDatabase.LoadAssetAtPath<Shader>(path);
                if (graphsOnly && !path.EndsWith(".shadergraph"))
                {
                    // compiling is what an editor does as soon as the shader is drawn or built
                    if (shader != null)
                    {
                        var probe = new Material(shader);
                        for (int p = 0; p < probe.passCount; p++) ShaderUtil.CompilePass(probe, p, true);
                        sb.AppendLine(shader.name + ": " + shader.subshaderCount + " subshaders, " + probe.passCount + " passes without URP");
                        Object.DestroyImmediate(probe);
                    }
                    foreach (var m in shader ? ShaderUtil.GetShaderMessages(shader) : new ShaderMessage[0])
                        if (m.severity == ShaderCompilerMessageSeverity.Error) { errors++; sb.AppendLine("ERROR " + path + ": " + m.message); }
                    continue;
                }
                if (shader != null) { shaders.Add(shader); sb.AppendLine("shader: " + shader.name + "  (" + path + ")"); }
            }
            if (shaders.Count == 0) { sb.AppendLine("ERROR no shader found in Packages/br.dev.sims.askrgarden.forest"); errors++; }
            foreach (var shader in shaders)
            {
                var mat = new Material(shader);
                int passes = mat.passCount;
                for (int p = 0; p < passes; p++) sb.AppendLine("    pass " + p + ": " + mat.GetPassName(p));
                // the default variant, each local keyword alone, then all of them with the common global ones
                var local = shader.keywordSpace.keywordNames.Where(k => k.StartsWith("_ASKR") || k == "_ALPHATEST_ON" || k == "_NORMALMAP").ToArray();
                var sets = new List<string[]> { new string[0] };
                foreach (var k in local) sets.Add(new[] { k });
                sets.Add(local.Where(k => !k.StartsWith("_ASKRQUALITY")).Concat(new[] { "LOD_FADE_CROSSFADE", "_MAIN_LIGHT_SHADOWS_CASCADE", "_ADDITIONAL_LIGHTS", "_CLUSTER_LIGHT_LOOP", "_SHADOWS_SOFT", "FOG_EXP2", "_CASTING_PUNCTUAL_LIGHT_SHADOW" }).ToArray());
                sets.Add(new[] { "_MAIN_LIGHT_SHADOWS_SCREEN", "_SCREEN_SPACE_OCCLUSION", "_LIGHT_COOKIES", "_LIGHT_LAYERS", "DOTS_INSTANCING_ON", "INSTANCING_ON" });
                if (!graphsOnly) sets.Add(new[] { "PROCEDURAL_INSTANCING_ON", "_ALPHATEST_ON", "LOD_FADE_CROSSFADE" }); // AskrGpuForest
                if (graphsOnly) sets.Add(new[] { "_ALPHATEST_ON", "_DOUBLESIDED_ON", "LOD_FADE_CROSSFADE", "SHADOW_MEDIUM" });
                int seen = 0;
                foreach (var set in sets)
                {
                    mat.shaderKeywords = set;
                    for (int p = 0; p < passes; p++)
                    {
                        ShaderUtil.CompilePass(mat, p, true);
                        int now = ShaderUtil.GetShaderMessages(shader).Length;
                        if (now != seen) sb.AppendLine("  messages first seen in pass " + p + " (" + mat.GetPassName(p) + ") with [" + string.Join(" ", set) + "]");
                        seen = now;
                    }
                }
                sb.AppendLine("  keyword sets compiled: " + sets.Count + "  (local: " + string.Join(" ", local) + ")");
                var msgs = ShaderUtil.GetShaderMessages(shader);
                sb.AppendLine("  passes: " + passes + "  supported: " + shader.isSupported + "  messages: " + msgs.Length);
                foreach (var m in msgs)
                {
                    bool err = m.severity == ShaderCompilerMessageSeverity.Error;
                    if (err) errors++;
                    sb.AppendLine("  " + (err ? "ERROR " : "warn  ") + m.file + ":" + m.line + "  " + m.message + "  [" + m.platform + "]");
                }
                if (ShaderUtil.ShaderHasError(shader)) { errors++; sb.AppendLine("  ERROR ShaderHasError"); }
                if (graphsOnly && passes < 5) { errors++; sb.AppendLine("  ERROR the HDRP subshader was not selected (" + passes + " pass)"); }
                Object.DestroyImmediate(mat);
            }
        }
        catch (System.Exception e)
        {
            errors++;
            sb.AppendLine("EXCEPTION " + e);
        }
        sb.AppendLine("errors: " + errors);
        File.WriteAllText(Report, sb.ToString());
        EditorApplication.Exit(errors == 0 ? 0 : 3);
    }
}
