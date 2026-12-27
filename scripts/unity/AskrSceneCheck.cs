// Editor script for scripts/unity_shader_check.py, for every export below Assets/Tree:
//   AskrCheck.Lights   a point light, and fog, on the mesh and on the impostor: the picture in Forward+ must be the one of
//                      Forward, and full fog must cover the tree
//   AskrCheck.Shadows  the shadow on the ground of the impostor against the one of the mesh, seen from above, with the sun at
//                      several heights (askr_shadows_<export>.png: above the mesh, below the impostor), in every shadow bias mode
//                      that this URP has (askr_shadows_<export>_<mode>.png), each also with a normal bias of 0; ShadowsGraph: the Shader Graph
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;

public static partial class AskrCheck
{
    public static void Lights() => EachExport((cam, sb) => { sb.AppendLine("Unity " + Application.unityVersion + " " + SystemInfo.graphicsDeviceType); return 0; }, LightsOf);

    public static void Shadows() => EachExport((cam, sb) => 0, ShadowsOf);
    public static void ShadowsGraph() { suffix = "_graph"; EachExport((cam, sb) => 0, ShadowsOf); }

    static int LightsOf(string label, GameObject prefab, Camera cam, StringBuilder sb)
    {
        const int W = 200;
        var tree = (GameObject)PrefabUtility.InstantiatePrefab(prefab);
        var group = tree.GetComponent<LODGroup>();
        var bounds = group.GetLODs()[0].renderers[0].bounds;
        var renderer = AssetDatabase.LoadAssetAtPath<UniversalRendererData>("Assets/Settings/Renderer.asset");
        var sun = Object.FindAnyObjectByType<Light>();
        var lamp = new GameObject("Lamp").AddComponent<Light>();
        lamp.type = LightType.Point; lamp.shadows = LightShadows.None;
        var sky = new[] { RenderSettings.ambientSkyColor, RenderSettings.ambientEquatorColor, RenderSettings.ambientGroundColor };
        RenderSettings.ambientSkyColor = RenderSettings.ambientEquatorColor = RenderSettings.ambientGroundColor = Color.black;
        var reflection = RenderSettings.reflectionIntensity; RenderSettings.reflectionIntensity = 0f;
        sun.enabled = false;
        cam.backgroundColor = new Color(0f, 0f, 1f, 0f);
        Look(cam, bounds, 5f, 23f);
        lamp.transform.position = Vector3.Lerp(bounds.center, cam.transform.position, 0.35f) + Vector3.up * bounds.extents.y;
        lamp.range = bounds.extents.magnitude * 8f; lamp.intensity = bounds.extents.sqrMagnitude * 6f;
        var rt = Target(W, 1); cam.targetTexture = rt;
        var shot = new Texture2D(W, W, TextureFormat.RGBAHalf, false, true);
        int errors = 0;
        try
        {
            foreach (int lod in new[] { 0, group.lodCount - 1 })
            {
                group.ForceLOD(lod);
                var mean = new double[3]; double off = 0, fogged = 0;
                for (int mode = 0; mode < 4; mode++) // Forward, Forward+, Forward+ without the lamp, Forward+ in full fog
                {
                    renderer.renderingMode = mode == 0 ? RenderingMode.Forward : RenderingMode.ForwardPlus;
                    lamp.enabled = mode != 2;
                    RenderSettings.fog = mode == 3; RenderSettings.fogMode = FogMode.Linear; RenderSettings.fogColor = Color.red;
                    RenderSettings.fogStartDistance = 0.01f; RenderSettings.fogEndDistance = 0.02f;
                    for (int i = 0; i < 3; i++) cam.Render(); // the shaders may still be compiling
                    var got = Take(cam, rt, shot).Where(p => p.a > 0.5f).ToArray();
                    double g = got.Length == 0 ? 0 : got.Average(p => (double)(p.r + p.g) * 0.5);
                    if (mode < 2) mean[mode] = g; else if (mode == 2) off = g; else fogged = got.Length == 0 ? 0 : got.Average(p => p.r > 0.95f && p.g < 0.05f ? 1.0 : 0.0);
                }
                RenderSettings.fog = false;
                bool bad = mean[0] < 0.01 || System.Math.Abs(mean[1] / mean[0] - 1.0) > 0.05 || off > 0.1 * mean[0] || fogged < 0.98;
                if (bad) errors++;
                sb.AppendLine($"{label} {(lod == 0 ? "mesh" : "impostor")}: lamp in Forward {mean[0]:0.0000}, in Forward+ {mean[1]:0.0000}, lamp off {off:0.0000}, covered by fog {fogged:0.000}{(bad ? "  <-- wrong" : "")}");
            }
        }
        finally
        {
            renderer.renderingMode = RenderingMode.Forward; RenderSettings.fog = false; sun.enabled = true; RenderSettings.reflectionIntensity = reflection;
            RenderSettings.ambientSkyColor = sky[0]; RenderSettings.ambientEquatorColor = sky[1]; RenderSettings.ambientGroundColor = sky[2];
        }
        cam.targetTexture = null; rt.Release();
        Object.DestroyImmediate(lamp.gameObject); Object.DestroyImmediate(tree);
        return errors;
    }

    static readonly Vector2[] ShadowSuns = { new Vector2(0f, 20f), new Vector2(90f, 20f), new Vector2(0f, 40f), new Vector2(120f, 40f), new Vector2(30f, 65f), new Vector2(200f, 65f), new Vector2(0f, 88f) }; // turn, height

    // Unity 6000.7 has URPShadowBiasSettings, which decides what _ShadowBias holds; older versions do not, hence the reflection.
    // Every enum of that class counts, so a mode that a later URP adds is tested too.
    static int ShadowsOf(string label, GameObject prefab, Camera cam, StringBuilder sb)
    {
        var urp = (UniversalRenderPipelineAsset)GraphicsSettings.currentRenderPipeline;
        float normalBias = urp.shadowNormalBias;
        var type = typeof(UniversalRenderPipelineAsset).Assembly.GetType("UnityEngine.Rendering.Universal.URPShadowBiasSettings");
        var settings = type == null ? null : typeof(GraphicsSettings).GetMethods().First(m => m.Name == "GetRenderPipelineSettings" && m.IsGenericMethodDefinition && m.GetParameters().Length == 0).MakeGenericMethod(type).Invoke(null, null);
        var options = settings == null ? new System.Reflection.PropertyInfo[0] : type.GetProperties().Where(p => p.PropertyType.IsEnum && p.CanRead && p.CanWrite).ToArray();
        if (type != null && options.Length == 0) { sb.AppendLine("ERROR the shadow bias modes of this URP were not found"); return 1; }
        var own = options.Select(p => p.GetValue(settings)).ToArray();
        var modes = new List<object[]> { new object[0] };
        foreach (var p in options) modes = modes.SelectMany(m => System.Enum.GetValues(p.PropertyType).Cast<object>().Select(v => m.Append(v).ToArray())).ToList();
        int errors = 0;
        try
        {
            foreach (var mode in modes.OrderBy(m => m.SequenceEqual(own) ? 0 : 1)) // first the mode of the project
                foreach (float normal in new[] { normalBias, 0f }.Distinct())
                {
                    for (int i = 0; i < options.Length; i++) options[i].SetValue(settings, mode[i]);
                    urp.shadowNormalBias = normal;
                    string name = string.Concat(mode.Select(v => "_" + v)) + (normal == normalBias ? "" : "_normal0");
                    sb.AppendLine($"{label} bias mode:{(mode.Length == 0 ? " the only one" : string.Concat(mode.Select(v => " " + v)))}, depth bias {urp.shadowDepthBias:0.##}, normal bias {normal:0.##}");
                    errors += ShadowsIn(mode.SequenceEqual(own) && normal == normalBias ? "" : name, label, prefab, cam, sb);
                }
        }
        finally
        {
            for (int i = 0; i < options.Length; i++) options[i].SetValue(settings, own[i]);
            urp.shadowNormalBias = normalBias;
        }
        return errors;
    }

    static int ShadowsIn(string mode, string label, GameObject prefab, Camera cam, StringBuilder sb)
    {
        const int W = 256;
        var urp = (UniversalRenderPipelineAsset)GraphicsSettings.currentRenderPipeline;
        float distance = urp.shadowDistance;
        var tree = (GameObject)PrefabUtility.InstantiatePrefab(prefab);
        var group = tree.GetComponent<LODGroup>();
        var bounds = group.GetLODs()[0].renderers[0].bounds;
        foreach (var r in tree.GetComponentsInChildren<Renderer>()) r.shadowCastingMode = ShadowCastingMode.ShadowsOnly;
        var ground = GameObject.CreatePrimitive(PrimitiveType.Plane);
        ground.transform.localScale = Vector3.one * 40f;
        ground.GetComponent<Renderer>().sharedMaterial = new Material(Shader.Find("Universal Render Pipeline/Lit")) { color = Color.gray };
        var sun = Object.FindAnyObjectByType<Light>();
        var before = sun.transform.rotation;
        var rt = Target(W, 1); cam.targetTexture = rt;
        var shot = new Texture2D(W, W, TextureFormat.RGBAHalf, false, true);
        var sheet = new Texture2D(W * ShadowSuns.Length, W * 2, TextureFormat.RGB24, false);
        cam.orthographic = true;
        int errors = 0;
        foreach (float reach in new[] { 60f, 250f }) // sharp and coarse shadow maps
        {
            urp.shadowDistance = reach;
            for (int s = 0; s < ShadowSuns.Length; s++)
            {
                sun.transform.rotation = Quaternion.Euler(ShadowSuns[s].y, ShadowSuns[s].x, 0f);
                float tall = bounds.max.y / Mathf.Tan(ShadowSuns[s].y * Mathf.Deg2Rad), wide = Mathf.Max(bounds.extents.x, bounds.extents.z);
                var along = Vector3.ProjectOnPlane(sun.transform.forward, Vector3.up).normalized;
                cam.orthographicSize = tall * 0.5f + wide * 1.3f;
                cam.transform.SetPositionAndRotation(along * tall * 0.5f + Vector3.up * 30f, Quaternion.Euler(90f, 0f, 0f));
                var dark = new bool[2][];
                for (int side = 0; side < 2; side++)
                {
                    group.ForceLOD(side == 0 ? 0 : group.lodCount - 1);
                    cam.Render(); if (s == 0) { cam.Render(); cam.Render(); }
                    var got = Take(cam, rt, shot);
                    float lit = got.Max(p => p.g), shade = got.Min(p => p.g);
                    tree.SetActive(false); cam.Render(); var empty = Take(cam, rt, shot); tree.SetActive(true);
                    dark[side] = got.Select((p, i) => p.g < 0.7f * empty[i].g).ToArray();
                    if (reach < 100f) sheet.SetPixels(s * W, (1 - side) * W, W, W, got.Select(p => new Color(p.r, p.g, p.b).gamma).ToArray());
                }
                double mesh = dark[0].Count(d => d), card = dark[1].Count(d => d), both = 0, any = 0;
                for (int i = 0; i < dark[0].Length; i++) { if (dark[0][i] && dark[1][i]) both++; if (dark[0][i] || dark[1][i]) any++; }
                double area = card / System.Math.Max(mesh, 1), same = both / System.Math.Max(any, 1);
                bool bad = mesh > 200 && (area < 0.6 || area > 1.6);
                if (bad) errors++;
                sb.AppendLine($"{label} shadows to {reach:0} m, sun turn {ShadowSuns[s].x:000} height {ShadowSuns[s].y:00}: area {area:0.00} of the mesh, overlap {same:0.00}{(bad ? "  <-- wrong" : "")}");
            }
        }
        sheet.Apply();
        File.WriteAllBytes("askr_shadows_" + label + mode + suffix + ".png", sheet.EncodeToPNG());
        urp.shadowDistance = distance; sun.transform.rotation = before; cam.orthographic = false; cam.targetTexture = null; rt.Release();
        Object.DestroyImmediate(ground); Object.DestroyImmediate(tree);
        return errors;
    }
}
