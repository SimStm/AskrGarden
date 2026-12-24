// Editor script for scripts/unity_shader_check.py: compiles every AskrGarden shader pass under URP and writes
// askr_check.txt (errors and warnings per shader). With -render it also imports Assets/Tree and renders pictures.
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text;
using UnityEditor;
using UnityEditor.Rendering;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;

public static class AskrCheck
{
    const string Report = "askr_check.txt";

    internal static void EnsurePipeline()
    {
        if (GraphicsSettings.defaultRenderPipeline is UniversalRenderPipelineAsset) return;
        var saved = AssetDatabase.LoadAssetAtPath<UniversalRenderPipelineAsset>("Assets/Settings/URP.asset");
        if (saved != null)
        {
            GraphicsSettings.defaultRenderPipeline = saved;
            QualitySettings.renderPipeline = saved;
            return;
        }
        Directory.CreateDirectory("Assets/Settings");
        var data = ScriptableObject.CreateInstance<UniversalRendererData>();
        AssetDatabase.CreateAsset(data, "Assets/Settings/Renderer.asset");
        ResourceReloader.ReloadAllNullIn(data, UniversalRenderPipelineAsset.packagePath);
        var asset = UniversalRenderPipelineAsset.Create(data);
        AssetDatabase.CreateAsset(asset, "Assets/Settings/URP.asset");
        GraphicsSettings.defaultRenderPipeline = asset;
        QualitySettings.renderPipeline = asset;
        AssetDatabase.SaveAssets();
    }

    public static void Run() => Compile("UniversalPipeline", false);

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

    // The HDRP target of the Shader Graph versions: compile only (the check project has no HDRP scene set up). Needs
    // HDRP in the project: --package com.unity.render-pipelines.high-definition=<version>.
    public static void RunHdrp() => Compile("HDRenderPipeline", true);

    static void Compile(string pipelineTag, bool graphsOnly)
    {
        var sb = new StringBuilder();
        int errors = 0;
        try
        {
            if (graphsOnly)
            {
                if (!EnsureHdrp()) { sb.AppendLine("ERROR HDRP is not in the project (add it with --package)"); errors++; }
            }
            else EnsurePipeline();
            // no frame has been rendered yet in batch mode, so the pipeline has not announced itself to the shaders
            Shader.globalRenderPipeline = pipelineTag;
            sb.AppendLine("compiling for: " + pipelineTag);
            sb.AppendLine("pipeline: " + (GraphicsSettings.currentRenderPipeline ? GraphicsSettings.currentRenderPipeline.GetType().Name : "none"));
            AssetDatabase.Refresh(ImportAssetOptions.ForceUpdate);
            var shaders = new List<Shader>();
            foreach (var guid in AssetDatabase.FindAssets("t:Shader", new[] { "Packages/com.askrgarden.unity" }))
            {
                var path = AssetDatabase.GUIDToAssetPath(guid);
                var shader = AssetDatabase.LoadAssetAtPath<Shader>(path);
                if (graphsOnly && !path.EndsWith(".shadergraph")) continue;
                if (shader != null) { shaders.Add(shader); sb.AppendLine("shader: " + shader.name + "  (" + path + ")"); }
            }
            if (shaders.Count == 0) { sb.AppendLine("ERROR no shader found in Packages/com.askrgarden.unity"); errors++; }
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

    // Import the export in Assets/Tree, set it up with the package's importer, and render the mesh and the impostor
    // from the same cameras into askr_render_*.png (left: mesh LOD0, right: impostor).
    static string suffix = "";

    // The same pictures with the Shader Graph versions of the shaders (askr_render_*_graph_*.png).
    public static void RenderGraph()
    {
        bool before = AskrGarden.Editor.AskrTreeSetup.UseShaderGraph;
        AskrGarden.Editor.AskrTreeSetup.UseShaderGraph = true;
        suffix = "_graph";
        try { Render(); }
        finally { AskrGarden.Editor.AskrTreeSetup.UseShaderGraph = before; }
    }

    public static void Render()
    {
        var sb = new StringBuilder();
        int errors = 0;
        try
        {
            EnsurePipeline();
            AssetDatabase.Refresh(ImportAssetOptions.ForceUpdate);
            var jsons = Directory.GetFiles("Assets/Tree", "*_export.json");
            if (jsons.Length == 0) { sb.AppendLine("ERROR no *_export.json in Assets/Tree"); errors++; }
            foreach (var json in jsons)
            {
                var prefab = AskrGarden.Editor.AskrTreeSetup.SetUp(json.Replace('\\', '/'));
                if (prefab == null) { sb.AppendLine("ERROR setup failed: " + json); errors++; continue; }
                sb.AppendLine("prefab: " + AssetDatabase.GetAssetPath(prefab));
                var group = prefab.GetComponent<LODGroup>();
                sb.AppendLine("  lodGroup: " + (group ? group.lodCount.ToString() : "none"));
                if (group)
                {
                    foreach (var lod in group.GetLODs())
                        sb.AppendLine("    size " + lod.screenRelativeTransitionHeight.ToString("0.####") + ": " + string.Join(", ", lod.renderers.Select(r => r ? r.name + " [" + string.Join("|", r.sharedMaterials.Select(m => m ? m.name + ":" + m.shader.name : "null")) + "]" : "null")));
                }
                foreach (var mf in prefab.GetComponentsInChildren<MeshFilter>(true))
                {
                    var m = mf.sharedMesh;
                    var c = m.colors;
                    var uv1 = new List<Vector2>(); m.GetUVs(1, uv1);
                    var uv2 = new List<Vector2>(); m.GetUVs(2, uv2);
                    sb.AppendLine("  mesh " + mf.name + ": v=" + m.vertexCount + " sub=" + m.subMeshCount + " colors=" + c.Length + " uv1=" + uv1.Count + " uv2=" + uv2.Count + " bounds=" + m.bounds.center.ToString("0.00") + "/" + m.bounds.size.ToString("0.00")
                        + (c.Length > 0 ? " colMax=" + new Color(c.Max(x => x.r), c.Max(x => x.g), c.Max(x => x.b), c.Max(x => x.a)).ToString("0.00") : "")
                        + (uv1.Count > 0 ? " uv1Max=" + new Vector2(uv1.Max(x => Mathf.Abs(x.x)), uv1.Max(x => x.y)).ToString("0.00") : ""));
                }
                errors += RenderPrefab(prefab, sb);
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

    // The export in Assets/Tree as a small stand drawn by AskrGpuForest, against the same trees as GameObjects: first all
    // meshes, then all impostors. askr_forest_*.png: left GameObjects, right AskrGpuForest.
    public static void Forest()
    {
        var sb = new StringBuilder();
        int errors = 0;
        try
        {
            EnsurePipeline();
            AssetDatabase.Refresh(ImportAssetOptions.ForceUpdate);
            sb.AppendLine("device: " + SystemInfo.graphicsDeviceType + "  forest supported: " + AskrGarden.AskrGpuForest.Supported);
            AskrGarden.Editor.AskrTreeSetup.UseShaderGraph = false;
            var prefab = AskrGarden.Editor.AskrTreeSetup.SetUp(Directory.GetFiles("Assets/Tree", "*_export.json")[0].Replace('\\', '/'));
            UnityEditor.SceneManagement.EditorSceneManager.NewScene(UnityEditor.SceneManagement.NewSceneSetup.EmptyScene);
            RenderSettings.ambientMode = AmbientMode.Flat;
            RenderSettings.ambientLight = new Color(0.45f, 0.5f, 0.55f);
            var sun = new GameObject("Sun").AddComponent<Light>();
            sun.type = LightType.Directional;
            sun.transform.rotation = Quaternion.Euler(50f, -30f, 0f);
            var lods = prefab.GetComponent<LODGroup>().GetLODs();
            Renderer near = lods[0].renderers[0], far = lods[lods.Length - 1].renderers[0];
            var size = near.bounds.size;
            float step = Mathf.Max(size.x, size.z) * 1.1f;
            var stand = new GameObject("Stand");
            var trees = new Vector4[9];
            var turns = new float[9];
            for (int i = 0; i < 9; i++)
            {
                trees[i] = new Vector4((i % 3 - 1) * step, 0.3f * i, (i / 3) * step, 0.7f + 0.05f * i);
                turns[i] = 40f * i;
                var copy = (GameObject)PrefabUtility.InstantiatePrefab(prefab, stand.transform);
                copy.transform.SetPositionAndRotation(trees[i], Quaternion.Euler(0f, turns[i], 0f));
                copy.transform.localScale = Vector3.one * trees[i].w;
            }
            var cam = new GameObject("Camera").AddComponent<Camera>();
            cam.gameObject.AddComponent<UniversalAdditionalCameraData>();
            cam.clearFlags = CameraClearFlags.SolidColor;
            cam.backgroundColor = new Color(0.55f, 0.7f, 0.9f);
            cam.farClipPlane = 1000f;
            cam.transform.position = new Vector3(step * 0.6f, size.y * 0.9f, -step * 2.2f);
            cam.transform.LookAt(new Vector3(0f, size.y * 0.5f, step));
            const int W = 640;
            var rt = new RenderTexture(W, W, 24, RenderTextureFormat.ARGB32);
            cam.targetTexture = rt;
            var forest = new GameObject("Forest").AddComponent<AskrGarden.AskrGpuForest>();
            forest.culling = AssetDatabase.LoadAssetAtPath<ComputeShader>("Packages/com.askrgarden.unity/Shaders/AskrForest.compute");
            forest.view = cam;
            forest.nearMesh = near.GetComponent<MeshFilter>().sharedMesh;
            forest.nearMaterials = near.sharedMaterials;
            forest.impostorMesh = far.GetComponent<MeshFilter>().sharedMesh;
            forest.impostorMaterial = far.sharedMaterial;
            forest.trees = trees;
            forest.turns = turns;
            forest.shadowDistance = 0f;
            forest.radiusFromRoot = size.magnitude;
            foreach (bool mesh in new[] { true, false })
            {
                forest.meshDistance = mesh ? 1000f : 0f;
                forest.Rebuild();
                stand.SetActive(true); // a group forgets its forced LOD while it is off
                cam.Render(); // the first picture has no ambient light yet
                foreach (var g in stand.GetComponentsInChildren<LODGroup>()) g.ForceLOD(mesh ? 0 : lods.Length - 1);
                var tex = new Texture2D(W * 2, W, TextureFormat.RGB24, false);
                for (int side = 0; side < 2; side++)
                {
                    stand.SetActive(side == 0);
                    if (side == 1) forest.Submit();
                    cam.Render();
                    RenderTexture.active = rt;
                    tex.ReadPixels(new Rect(0, 0, W, W), side * W, 0);
                    RenderTexture.active = null;
                }
                tex.Apply();
                var px = tex.GetPixels32();
                var bg = px[0];
                long diff = 0; int left = 0, right = 0;
                for (int y = 0; y < W; y++)
                    for (int x = 0; x < W; x++)
                    {
                        var a = px[y * W * 2 + x]; var b = px[y * W * 2 + x + W];
                        diff += Mathf.Abs(a.r - b.r) + Mathf.Abs(a.g - b.g) + Mathf.Abs(a.b - b.b);
                        if (Mathf.Abs(a.r - bg.r) + Mathf.Abs(a.b - bg.b) > 20) left++;
                        if (Mathf.Abs(b.r - bg.r) + Mathf.Abs(b.b - bg.b) > 20) right++;
                    }
                string file = "askr_forest_" + (mesh ? "mesh" : "impostor") + ".png";
                File.WriteAllBytes(file, tex.EncodeToPNG());
                double mean = diff / (double)(W * W * 3), cover = right / (double)Mathf.Max(left, 1);
                sb.AppendLine(file + ": mean abs diff " + mean.ToString("0.00") + " /255, cover forest/GameObjects " + cover.ToString("0.000"));
                if (left < W * W / 50 || cover < 0.95 || cover > 1.05) { errors++; sb.AppendLine("ERROR the stand does not cover what the GameObjects cover"); }
            }
        }
        catch (System.Exception e) { errors++; sb.AppendLine("EXCEPTION " + e); }
        sb.AppendLine("errors: " + errors);
        File.WriteAllText(Report, sb.ToString());
        EditorApplication.Exit(errors == 0 ? 0 : 3);
    }

    static int RenderPrefab(GameObject prefab, StringBuilder sb)
    {
        const int W = 512, H = 512;
        var scene = UnityEditor.SceneManagement.EditorSceneManager.NewScene(UnityEditor.SceneManagement.NewSceneSetup.EmptyScene);
        RenderSettings.ambientMode = AmbientMode.Flat;
        RenderSettings.ambientLight = new Color(0.45f, 0.5f, 0.55f);
        var lightGo = new GameObject("Sun");
        var light = lightGo.AddComponent<Light>();
        light.type = LightType.Directional;
        light.intensity = 1.2f;
        light.shadows = LightShadows.Soft;
        lightGo.transform.rotation = Quaternion.Euler(50f, -30f, 0f);
        var ground = GameObject.CreatePrimitive(PrimitiveType.Plane);
        ground.transform.localScale = Vector3.one * 10f;
        var groundShader = Shader.Find("Universal Render Pipeline/Lit");
        if (groundShader) ground.GetComponent<Renderer>().sharedMaterial = new Material(groundShader) { color = new Color(0.4f, 0.4f, 0.4f) };

        var tree = (GameObject)PrefabUtility.InstantiatePrefab(prefab);
        var group = tree.GetComponent<LODGroup>();
        var bounds = new Bounds(tree.transform.position, Vector3.zero);
        foreach (var r in tree.GetComponentsInChildren<Renderer>()) bounds.Encapsulate(r.bounds);
        float radius = Mathf.Max(bounds.extents.magnitude, 1f);

        var camGo = new GameObject("Camera");
        var cam = camGo.AddComponent<Camera>();
        cam.clearFlags = CameraClearFlags.SolidColor;
        cam.backgroundColor = new Color(0.55f, 0.7f, 0.9f);
        cam.fieldOfView = 30f;
        cam.nearClipPlane = 0.1f;
        cam.farClipPlane = 1000f;
        camGo.AddComponent<UniversalAdditionalCameraData>();
        var rt = new RenderTexture(W, H, 24, RenderTextureFormat.ARGB32);
        cam.targetTexture = rt;
        var tex = new Texture2D(W * 2, H, TextureFormat.RGB24, false);

        var views = new[] { new Vector2(0f, 10f), new Vector2(60f, 20f), new Vector2(135f, 35f), new Vector2(220f, 5f), new Vector2(300f, 60f), new Vector2(20f, 85f) };
        int lastLod = group ? group.lodCount - 1 : 0;
        int errors = 0;
        for (int v = 0; v < views.Length; v++)
        {
            var rot = Quaternion.Euler(views[v].y, views[v].x, 0f);
            float dist = radius / Mathf.Sin(cam.fieldOfView * 0.5f * Mathf.Deg2Rad) * 1.05f;
            camGo.transform.position = bounds.center - rot * Vector3.forward * dist;
            camGo.transform.rotation = rot;
            long sumMesh = 0, sumImp = 0;
            for (int side = 0; side < 2; side++)
            {
                if (group) group.ForceLOD(side == 0 ? 0 : lastLod);
                cam.Render();
                RenderTexture.active = rt;
                tex.ReadPixels(new Rect(0, 0, W, H), side * W, 0);
                RenderTexture.active = null;
            }
            tex.Apply();
            // how different the two halves are, and how much of each is not background
            var px = tex.GetPixels32();
            int covMesh = 0, covImp = 0; long diff = 0;
            var bg = (Color32)cam.backgroundColor;
            for (int y = 0; y < H; y++)
                for (int x = 0; x < W; x++)
                {
                    var a = px[y * W * 2 + x]; var b = px[y * W * 2 + x + W];
                    diff += Mathf.Abs(a.r - b.r) + Mathf.Abs(a.g - b.g) + Mathf.Abs(a.b - b.b);
                    sumMesh += a.r + a.g + a.b; sumImp += b.r + b.g + b.b;
                }
            string file = "askr_render_" + prefab.name + suffix + "_" + v + ".png";
            File.WriteAllBytes(file, tex.EncodeToPNG());
            sb.AppendLine("  view " + v + " yaw " + views[v].x + " pitch " + views[v].y + ": mean abs diff " + (diff / (double)(W * H * 3)).ToString("0.0") + " /255, mean mesh " + (sumMesh / (double)(W * H * 3)).ToString("0.0") + " impostor " + (sumImp / (double)(W * H * 3)).ToString("0.0") + "  -> " + file);
        }
        cam.targetTexture = null;
        return errors;
    }
}
