// Editor script for scripts/unity_shader_check.py: imports the exports in Assets/Tree under URP and renders pictures.
// AskrCompile.cs has the part that compiles the shaders.
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text;
using UnityEditor;
using UnityEditor.Rendering;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;

public static partial class AskrCheck
{
    internal static void EnsurePipeline()
    {
        Pipeline();
        // Without this data the renderer runs no post-processing, so no FXAA, SMAA or TAA either, and says nothing about it.
        var renderer = AssetDatabase.LoadAssetAtPath<UniversalRendererData>("Assets/Settings/Renderer.asset");
        if (GraphicsSettings.defaultRenderPipeline is UniversalRenderPipelineAsset urp) urp.msaaSampleCount = 4; // off in a new asset of Unity 6.0, and then no camera has MSAA
        if (renderer == null || renderer.postProcessData != null) return;
        renderer.postProcessData = AssetDatabase.LoadAssetAtPath<PostProcessData>(UniversalRenderPipelineAsset.packagePath + "/Runtime/Data/PostProcessData.asset");
        EditorUtility.SetDirty(renderer);
        AssetDatabase.SaveAssets();
    }

    static void Pipeline()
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

    public static void Run() => Compile("UniversalPipeline", false, EnsurePipeline);

    // Import the export in Assets/Tree, set it up with the package's importer, and render the mesh and the impostor
    // from the same cameras into askr_render_*.png (left: mesh LOD0, right: impostor).
    static string suffix = "";

    // "Use The Shader Graph Shaders" is a preference of every Unity editor of this user: Quit gives it back.
    static bool? graphsBefore;
    internal static void Graphs(bool on)
    {
        graphsBefore = graphsBefore ?? AskrGarden.Editor.AskrTreeSetup.UseShaderGraph;
        AskrGarden.Editor.AskrTreeSetup.UseShaderGraph = on;
    }

    internal static void Quit(int code)
    {
        if (graphsBefore.HasValue) AskrGarden.Editor.AskrTreeSetup.UseShaderGraph = graphsBefore.Value;
        EditorApplication.Exit(code);
    }

    // The same pictures with the Shader Graph versions of the shaders (askr_render_*_graph_*.png).
    public static void RenderGraph()
    {
        Graphs(true);
        suffix = "_graph";
        Render();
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
        Quit(errors == 0 ? 0 : 3);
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
            Graphs(false);
            var prefab = AskrGarden.Editor.AskrTreeSetup.SetUp(Directory.GetFiles("Assets/Tree", "*_export.json", SearchOption.AllDirectories).OrderBy(p => p).First().Replace('\\', '/'));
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
            forest.culling = AssetDatabase.LoadAssetAtPath<ComputeShader>("Packages/br.dev.sims.askrgarden.forest/Shaders/AskrForest.compute");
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
        Quit(errors == 0 ? 0 : 3);
    }

    // How leaves look under a sky: every export below Assets/Tree, with and without its roughness map, the sun behind the
    // viewer, at the side and behind the tree. askr_leaves_<tree>.png: columns = sun and height of the viewer, rows =
    // roughness map on, off, impostor. A leaf must not turn grey by mirroring the sky, so each picture is also drawn
    // without reflections: "sky" is the light the reflection adds, "grey" the share of pixels with hardly any colour.
    public static void Leaves()
    {
        var sb = new StringBuilder();
        int errors = 0;
        try
        {
            EnsurePipeline();
            PlayerSettings.colorSpace = ColorSpace.Linear;
            AssetDatabase.Refresh(ImportAssetOptions.ForceUpdate);
            foreach (var json in Directory.GetFiles("Assets/Tree", "*_export.json", SearchOption.AllDirectories))
            {
                var prefab = AskrGarden.Editor.AskrTreeSetup.SetUp(json.Replace('\\', '/'));
                if (prefab == null) { sb.AppendLine("ERROR setup failed: " + json); errors++; continue; }
                errors += LeavesOf(prefab, sb);
            }
        }
        catch (System.Exception e) { errors++; sb.AppendLine("EXCEPTION " + e); }
        sb.AppendLine("errors: " + errors);
        File.WriteAllText(Report, sb.ToString());
        Quit(errors == 0 ? 0 : 3);
    }

    // The same with the Shader Graph versions.
    public static void LeavesGraph()
    {
        Graphs(true);
        suffix = "_graph";
        Leaves();
    }

    static Cubemap Sky()
    {
        const int N = 64;
        var sky = new Cubemap(N, TextureFormat.RGBAHalf, true);
        for (int f = 0; f < 6; f++)
        {
            var px = new Color[N * N];
            for (int y = 0; y < N; y++)
                for (int x = 0; x < N; x++)
                {
                    float u = (x + 0.5f) / N * 2f - 1f, v = (y + 0.5f) / N * 2f - 1f;
                    float up = f == 2 ? 1f : f == 3 ? -1f : -v;
                    float h = up / Mathf.Sqrt(1f + u * u + v * v);
                    px[y * N + x] = h > 0f ? Color.Lerp(new Color(0.85f, 0.95f, 1.1f), new Color(0.3f, 0.5f, 0.95f), Mathf.Sqrt(h)) : new Color(0.22f, 0.2f, 0.16f);
                }
            sky.SetPixels(px, (CubemapFace)f);
        }
        sky.Apply(true);
        return sky;
    }

    static int LeavesOf(GameObject prefab, StringBuilder sb)
    {
        const int W = 448;
        UnityEditor.SceneManagement.EditorSceneManager.NewScene(UnityEditor.SceneManagement.NewSceneSetup.EmptyScene);
        RenderSettings.ambientMode = AmbientMode.Trilight;
        RenderSettings.ambientSkyColor = new Color(0.62f, 0.72f, 0.86f);
        RenderSettings.ambientEquatorColor = new Color(0.55f, 0.58f, 0.58f);
        RenderSettings.ambientGroundColor = new Color(0.3f, 0.29f, 0.25f);
        RenderSettings.defaultReflectionMode = DefaultReflectionMode.Custom;
        RenderSettings.customReflectionTexture = Sky();
        var sun = new GameObject("Sun").AddComponent<Light>();
        sun.type = LightType.Directional;
        sun.color = new Color(1f, 0.96f, 0.88f);
        sun.intensity = 1.5f;
        sun.shadows = LightShadows.Soft;
        var tree = (GameObject)PrefabUtility.InstantiatePrefab(prefab);
        var group = tree.GetComponent<LODGroup>();
        var bounds = group.GetLODs()[0].renderers[0].bounds; // the card of the impostor is larger than the tree
        var cam = new GameObject("Camera").AddComponent<Camera>();
        cam.gameObject.AddComponent<UniversalAdditionalCameraData>();
        cam.clearFlags = CameraClearFlags.SolidColor;
        var back = new Color(1f, 0f, 1f);
        cam.backgroundColor = back;
        cam.fieldOfView = 30f;
        cam.farClipPlane = 1000f;
        var rt = new RenderTexture(W, W, 24, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB) { antiAliasing = 4 };
        cam.targetTexture = rt;
        ((UniversalRenderPipelineAsset)GraphicsSettings.currentRenderPipeline).shadowDistance = 200f;
        // x = pitch of the view, y = turn of the sun against the view, z = share of the tree in the picture
        var views = new[] { new Vector3(4f, 30f, 1f), new Vector3(4f, 100f, 1f), new Vector3(4f, 170f, 1f), new Vector3(35f, 100f, 1f), new Vector3(4f, 30f, 0.25f), new Vector3(4f, 170f, 0.25f) };
        var sheet = new Texture2D(W * views.Length, W * 3, TextureFormat.RGB24, false);
        var shot = new Texture2D(W, W, TextureFormat.RGB24, false);
        var materials = tree.GetComponentsInChildren<Renderer>(true).SelectMany(r => r.sharedMaterials).Where(m => m).Distinct().ToArray();
        bool hasOrm = materials.Any(m => m.HasProperty("_OrmMapOn") && m.GetFloat("_OrmMapOn") > 0.5f);
        sb.AppendLine(prefab.name + "  colour space " + QualitySettings.activeColorSpace);
        foreach (var m in materials)
            if (m.HasProperty("_OrmMapOn"))
                sb.AppendLine("  " + m.name + ": " + m.shader.name + " smoothness " + m.GetFloat("_Smoothness").ToString("0.00") + " map " + m.GetFloat("_OrmMapOn") + (m.HasProperty("_Translucency") ? " translucency " + m.GetFloat("_Translucency").ToString("0.00") + " map " + m.GetFloat("_TranslucencyMapOn") : ""));
        int errors = 0;
        cam.Render(); // the first picture has no ambient light yet
        for (int row = 0; row < 3; row++)
        {
            string label = row == 0 ? "map on  " : row == 1 ? "map off " : "impostor";
            if (row == 1 && !hasOrm) continue;
            foreach (var m in materials)
                if (m.HasProperty("_OrmMapOn") && hasOrm)
                {
                    if (row == 1) { m.SetFloat("_OrmMapOn", 0f); m.DisableKeyword("_ASKR_ORM"); }
                    else if (m.GetTexture("_OrmMap")) { m.SetFloat("_OrmMapOn", 1f); m.EnableKeyword("_ASKR_ORM"); }
                }
            group.ForceLOD(row == 2 ? group.lodCount - 1 : 0);
            cam.Render(); // the shaders of this level may still be compiling
            System.Threading.Thread.Sleep(200);
            for (int v = 0; v < views.Length; v++)
            {
                var rot = Quaternion.Euler(views[v].x, 20f, 0f);
                float distance = bounds.extents.magnitude * views[v].z / Mathf.Sin(cam.fieldOfView * 0.5f * Mathf.Deg2Rad);
                var target = bounds.center + Vector3.up * (views[v].z < 1f ? bounds.extents.y * 0.1f : 0f);
                var side = rot * Vector3.forward; side.y = 0f;
                if (views[v].z < 1f) target -= side.normalized * Mathf.Min(bounds.extents.x, bounds.extents.z) * 0.7f;
                cam.transform.position = target - rot * Vector3.forward * distance;
                cam.transform.rotation = rot;
                sun.transform.rotation = Quaternion.Euler(38f, 20f + views[v].y, 0f);
                double[] light = new double[2];
                int covered = 0, grey = 0; double r0 = 0, g0 = 0, b0 = 0;
                for (int mirror = 0; mirror < 2; mirror++)
                {
                    RenderSettings.reflectionIntensity = mirror;
                    cam.Render();
                    RenderTexture.active = rt;
                    shot.ReadPixels(new Rect(0, 0, W, W), 0, 0);
                    RenderTexture.active = null;
                    covered = 0;
                    foreach (var c in shot.GetPixels32())
                    {
                        if (c.r > 150 && c.b > 150 && c.g < 100) continue; // background
                        covered++;
                        var lin = ((Color)c).linear;
                        light[mirror] += (lin.r + lin.g + lin.b) / 3.0;
                        if (mirror == 0) continue;
                        int hi = Mathf.Max(c.r, Mathf.Max(c.g, c.b)), lo = Mathf.Min(c.r, Mathf.Min(c.g, c.b));
                        if (hi > 40 && hi - lo < 0.15f * hi) grey++;
                        r0 += lin.r; g0 += lin.g; b0 += lin.b;
                    }
                }
                shot.Apply();
                sheet.SetPixels(v * W, (2 - row) * W, W, W, shot.GetPixels());
                sb.AppendLine("  " + label + " pitch " + views[v].x + " sun " + views[v].y + " zoom " + views[v].z + ": sky " + (100.0 * (light[1] - light[0]) / light[1]).ToString("0.0")
                    + "%  grey " + (100.0 * grey / covered).ToString("0.0") + "%  mean rgb " + new Vector3((float)(r0 / covered), (float)(g0 / covered), (float)(b0 / covered)).ToString("0.000"));
            }
        }
        sheet.Apply();
        File.WriteAllBytes("askr_leaves_" + prefab.name + suffix + ".png", sheet.EncodeToPNG());
        return errors;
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
            long diff = 0;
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
