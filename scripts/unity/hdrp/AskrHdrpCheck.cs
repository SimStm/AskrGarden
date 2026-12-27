// Editor script for scripts/unity_shader_check.py --hdrp --tree DIR: the trees below Assets/Tree drawn by HDRP.
//  1. askr_hdrp_<tree>.png: above the mesh, below the impostor, with the sun around them, and how bright the impostor is
//     against the mesh (reported; the run fails when one of the two is missing or black).
//  2. askr_hdrp_forest.png: trees drawn by their LOD Groups and by AskrForest.
using System.IO;
using System.Linq;
using System.Text;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.HighDefinition;
using AskrGarden;

public static partial class AskrCheck
{
    const int HdW = 256;

    public static void MatchHdrp()
    {
        var sb = new StringBuilder();
        int errors = 0;
        try
        {
            if (!EnsureHdrp()) throw new System.Exception("HDRP is not in the project");
            PlayerSettings.colorSpace = ColorSpace.Linear;
            AssetDatabase.Refresh(ImportAssetOptions.ForceUpdate);
            UnityEditor.SceneManagement.EditorSceneManager.NewScene(UnityEditor.SceneManagement.NewSceneSetup.EmptyScene);
            Look();
            var sun = new GameObject("Sun").AddComponent<Light>();
            sun.type = LightType.Directional;
            sun.gameObject.AddComponent<HDAdditionalLightData>().EnableShadows(true);
            sun.intensity = 4.5f; // lux, at an exposure of EV 0
            AskrWind.Publish(Vector3.right, 0f, 40f, 6f, 0f, 60f, 120f);
            var ground = GameObject.CreatePrimitive(PrimitiveType.Plane);
            ground.transform.localScale = Vector3.one * 20f;
            ground.GetComponent<Renderer>().sharedMaterial = new Material(Shader.Find("HDRP/Lit")) { color = new Color(0.3f, 0.3f, 0.3f) };
            var cam = new GameObject("Camera") { tag = "MainCamera" }.AddComponent<Camera>();
            var hd = cam.gameObject.AddComponent<HDAdditionalCameraData>();
            hd.clearColorMode = HDAdditionalCameraData.ClearColorMode.Color;
            cam.fieldOfView = 12f;
            cam.farClipPlane = 1000f;
            var prefabs = Directory.GetFiles("Assets/Tree", "*_export.json", SearchOption.AllDirectories).OrderBy(p => p)
                .Select(p => AskrGarden.Editor.AskrTreeSetup.SetUp(p.Replace('\\', '/'))).ToArray();
            foreach (GameObject prefab in prefabs) errors += OneTree(prefab, cam, hd, sun, ground, sb);
            errors += HdrpForest(prefabs, cam, hd, sun, sb);
        }
        catch (System.Exception e) { errors++; sb.AppendLine("EXCEPTION " + e); }
        sb.AppendLine("errors: " + errors);
        File.WriteAllText(Report, sb.ToString());
        EditorApplication.Exit(errors == 0 ? 0 : 3);
    }

    // A plain sky and a fixed exposure, and nothing that changes the picture after the lighting.
    static void Look()
    {
        var volume = new GameObject("Look").AddComponent<Volume>();
        volume.isGlobal = true;
        volume.priority = 100f;
        var profile = volume.sharedProfile = ScriptableObject.CreateInstance<VolumeProfile>();
        profile.Add<VisualEnvironment>(true).skyType.Override((int)SkyType.Gradient);
        var sky = profile.Add<GradientSky>(true);
        sky.top.Override(new Color(0.31f, 0.36f, 0.43f));
        sky.middle.Override(new Color(0.27f, 0.29f, 0.29f));
        sky.bottom.Override(new Color(0.15f, 0.15f, 0.13f));
        var exposure = profile.Add<Exposure>(false);
        exposure.mode.Override(ExposureMode.Fixed);
        exposure.fixedExposure.Override(0f);
        profile.Add<Tonemapping>(false).mode.Override(TonemappingMode.None);
        profile.Add<Bloom>(false).intensity.Override(0f);
        profile.Add<Vignette>(false).intensity.Override(0f);
        profile.Add<MotionBlur>(false).intensity.Override(0f);
        profile.Add<HDShadowSettings>(false).maxShadowDistance.Override(300f);
    }

    static int OneTree(GameObject prefab, Camera cam, HDAdditionalCameraData hd, Light sun, GameObject ground, StringBuilder sb)
    {
        int errors = 0;
        var tree = (GameObject)PrefabUtility.InstantiatePrefab(prefab);
        var group = tree.GetComponent<LODGroup>();
        Bounds bounds = group.GetLODs()[0].renderers[0].bounds;
        cam.targetTexture = new RenderTexture(HdW, HdW, 24, RenderTextureFormat.ARGBHalf, RenderTextureReadWrite.Linear);
        var views = new[] { new Vector3(0f, 38f, 4f), new Vector3(90f, 38f, 4f), new Vector3(180f, 38f, 4f), new Vector3(90f, 65f, 25f), new Vector3(0f, -90f, 4f) };
        var sheet = new Texture2D(HdW * views.Length, HdW * 2, TextureFormat.RGB24, false);
        sb.AppendLine(prefab.name);
        for (int v = 0; v < views.Length; v++)
        {
            var rot = Quaternion.Euler(views[v].z, 20f, 0f);
            cam.transform.SetPositionAndRotation(bounds.center - rot * Vector3.forward * (bounds.extents.magnitude * 1.05f / Mathf.Sin(cam.fieldOfView * 0.5f * Mathf.Deg2Rad)), rot);
            sun.transform.rotation = Quaternion.Euler(views[v].y, 20f + views[v].x, 0f);
            sun.enabled = views[v].y > 0f;
            var light = new double[2]; var area = new int[2];
            for (int side = 0; side < 2; side++)
            {
                group.ForceLOD(side == 0 ? 0 : group.lodCount - 1);
                ground.SetActive(false);
                Color[] a = HdShot(cam, hd, Color.black, 6), b = HdShot(cam, hd, Color.white, 3);
                ground.SetActive(true);
                Color[] c = HdShot(cam, hd, new Color(0.55f, 0.7f, 0.9f), 3);
                float white = b[0].g - a[0].g; // a corner without a tree
                double sum = 0;
                for (int i = 0; i < a.Length; i++)
                    if (b[i].g - a[i].g < 0.5f * white) { area[side]++; sum += (a[i].r + a[i].g + a[i].b) / 3.0; }
                light[side] = sum / System.Math.Max(area[side], 1);
                sheet.SetPixels(v * HdW, (1 - side) * HdW, HdW, HdW, c.Select(p => new Color(p.r, p.g, p.b).gamma).ToArray());
            }
            bool bad = area[0] < 300 || light[0] < 1e-3 || light[1] < 1e-3 || area[1] < 0.7 * area[0] || area[1] > 1.5 * area[0];
            if (bad) errors++;
            sb.AppendLine($"  sun {views[v].x:000} height {views[v].y:00}: ratio {light[1] / light[0]:0.00}  mesh {light[0]:0.0000}  pixels mesh {area[0]} impostor {area[1]}" + (bad ? "  <-- missing or black" : ""));
        }
        sheet.Apply();
        File.WriteAllBytes("askr_hdrp_" + prefab.name + ".png", sheet.EncodeToPNG());
        Object.DestroyImmediate(tree);
        return errors;
    }

    static int HdrpForest(GameObject[] prefabs, Camera cam, HDAdditionalCameraData hd, Light sun, StringBuilder sb)
    {
        int errors = 0;
        const int W = 960, H = 540;
        cam.targetTexture = new RenderTexture(W, H, 24, RenderTextureFormat.ARGBHalf, RenderTextureReadWrite.Linear);
        cam.fieldOfView = 50f;
        cam.transform.position = new Vector3(3f, 8f, -26f);
        cam.transform.LookAt(new Vector3(0f, 6f, 20f));
        sun.enabled = true;
        sun.transform.rotation = Quaternion.Euler(45f, -40f, 0f);
        var stand = new GameObject("Stand").transform;
        for (int i = 0; i < 25; i++)
        {
            var tree = ((GameObject)PrefabUtility.InstantiatePrefab(prefabs[i % prefabs.Length], stand)).transform;
            tree.SetPositionAndRotation(new Vector3((i % 5 - 2f) * 9f, 0f, i / 5 * 14f), Quaternion.Euler(0f, 40f * i, 0f));
        }
        var forest = new GameObject("Forest").AddComponent<AskrForest>();
        forest.groups = new[] { stand };
        var sky = new Color(0.55f, 0.7f, 0.9f);
        for (int last = 0; last < 2; last++)
        {
            forest.enabled = false;
            forest.crossFadeBand = 0f;
            forest.shadowDistance = 0f;
            forest.lodDistances = last == 0 ? new[] { 9000f, 9001f, 9002f } : new[] { 0.01f, 0.011f, 0.012f };
            var groups = stand.GetComponentsInChildren<LODGroup>();
            foreach (var g in groups) { g.ForceLOD(last == 0 ? 0 : g.lodCount - 1); foreach (var r in g.GetComponentsInChildren<Renderer>()) r.shadowCastingMode = ShadowCastingMode.Off; }
            Color[] own = HdShot(cam, hd, sky, 6);
            forest.enabled = true;
            Color[] bulk = HdShot(cam, hd, sky, 6);
            double diff = 0;
            for (int i = 0; i < own.Length; i++) diff += Mathf.Abs(own[i].r - bulk[i].r) + Mathf.Abs(own[i].g - bulk[i].g) + Mathf.Abs(own[i].b - bulk[i].b);
            diff *= 255.0 / (3.0 * own.Length);
            sb.AppendLine($"forest, {(last == 0 ? "meshes" : "impostors")}: {forest.TreeCount} trees, on card {forest.LastStats.onCard} ({forest.WhyInstancing}), mean difference from the objects {diff:0.00} /255");
            if (diff > 4.0 || forest.TreeCount != 25) { errors++; sb.AppendLine("ERROR not the picture of the objects"); }
        }
        forest.enabled = false;
        forest.shadowDistance = 150f;
        forest.crossFadeBand = 0.2f;
        forest.lodDistances = new[] { 30f, 50f, 70f };
        forest.enabled = true;
        Color[] lit = HdShot(cam, hd, sky, 6);
        forest.debugView = AskrForest.DebugView.LodColorsAndFadeBands;
        Color[] levels = HdShot(cam, hd, sky, 6);
        var tex = new Texture2D(W * 2, H, TextureFormat.RGB24, false);
        tex.SetPixels(0, 0, W, H, lit.Select(p => p.gamma).ToArray());
        tex.SetPixels(W, 0, W, H, levels.Select(p => p.gamma).ToArray());
        File.WriteAllBytes("askr_hdrp_forest.png", tex.EncodeToPNG());
        return errors;
    }

    static Color[] HdShot(Camera cam, HDAdditionalCameraData hd, Color back, int frames)
    {
        hd.backgroundColorHDR = back;
        for (int i = 0; i < frames; i++) cam.Render();
        RenderTexture rt = cam.targetTexture;
        var shot = new Texture2D(rt.width, rt.height, TextureFormat.RGBAHalf, false, true);
        RenderTexture.active = rt;
        shot.ReadPixels(new Rect(0, 0, rt.width, rt.height), 0, 0);
        RenderTexture.active = null;
        Color[] pixels = shot.GetPixels();
        Object.DestroyImmediate(shot);
        return pixels;
    }
}
