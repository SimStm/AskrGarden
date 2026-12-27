// Editor script for scripts/unity_shader_check.py, for every export below Assets/Tree:
//   AskrCheck.Quality  how close the picture of the impostor comes to the tree it stands for, against LOD0 drawn 4 x larger
//                      with MSAA 8 (askr_quality_<export>.png: LOD0, impostor without and with MSAA; reported, not enforced)
//   AskrCheck.Priming  the same picture with and without the depth priming of URP: a pass that cuts other pixels than the
//                      lit pass leaves holes (fails above 0.2 % of the pixels of the tree), with hard leaf edges and with the
//                      soft ones of TAA; and over 63 frames a fully covered pixel is always drawn, an empty one never
using System.IO;
using System.Linq;
using System.Text;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;

public static partial class AskrCheck
{
    static readonly Vector2[] QualityViews = { new Vector2(7f, 23f), new Vector2(3f, 101f), new Vector2(14f, 197f), new Vector2(30f, 290f) }; // pitch, yaw

    public static void Quality() => EachExport((cam, sb) => { sb.AppendLine("outline = error of the outline over the area of the tree (0 = none); likeness = SSIM (1 = the same); detail, light, contrast (inside the crown), flicker (while the camera turns): 1 = as the tree"); return 0; }, QualityOf);

    public static void Priming() => EachExport(SoftEdge, PrimingOf);

    // A card that is solid on its left, empty on its right and has a ramp between: how often each part is drawn in 63 frames.
    static int SoftEdge(Camera cam, StringBuilder sb)
    {
        const int Size = 200;
        var picture = new Texture2D(64, 64, TextureFormat.RGBA32, false, true) { wrapMode = TextureWrapMode.Clamp };
        for (int y = 0; y < 64; y++) for (int x = 0; x < 64; x++) picture.SetPixel(x, y, new Color(1f, 1f, 1f, Mathf.InverseLerp(38f, 26f, x)));
        picture.Apply();
        var card = GameObject.CreatePrimitive(PrimitiveType.Quad);
        var rt = Target(Size, 1);
        var shot = new Texture2D(Size, Size, TextureFormat.RGBAHalf, false, true);
        int errors = 0;
        foreach (string name in new[] { "AskrGarden/Vegetation", "AskrGarden/Graph/Vegetation" })
        {
            var material = new Material(Shader.Find(name)) { mainTexture = picture };
            material.SetTexture("_BaseMap", picture);
            material.SetFloat("_AlphaClip", 1f); material.SetFloat("_AlphaToMask", 1f); material.SetFloat("_Cutoff", 0.5f); material.SetFloat("_Cull", 0f);
            material.EnableKeyword("_ALPHATEST_ON");
            card.GetComponent<Renderer>().sharedMaterial = material;
            cam.orthographic = true; cam.orthographicSize = 0.5f; cam.transform.SetPositionAndRotation(new Vector3(0f, 0f, -5f), Quaternion.identity);
            cam.targetTexture = rt; cam.Render(); cam.Render();
            int holes = 0, extra = 0; double sum = 0;
            for (int frame = 1; frame <= 63; frame++)
            {
                Shader.SetGlobalFloat("_AskrFadeFrame", frame);
                cam.Render();
                var got = Take(cam, rt, shot);
                for (int y = 4; y < Size - 4; y++)
                    for (int x = 4; x < Size - 4; x++)
                    {
                        bool drawn = got[y * Size + x].a > 0.5f;
                        if (drawn) sum++;
                        if (x < Size * 0.36f && !drawn) holes++;
                        if (x > Size * 0.64f && drawn) extra++;
                    }
            }
            Shader.SetGlobalFloat("_AskrFadeFrame", 0f);
            double share = sum / 63 / (Size - 8) / (Size - 8);
            bool bad = holes + extra > 0 || System.Math.Abs(share - 0.5) > 0.02;
            if (bad) errors++;
            sb.AppendLine($"{name}, 63 frames: {holes} holes in the solid part, {extra} dots in the empty part, {share:0.000} of the card drawn (0.5){(bad ? "  <-- wrong" : "")}");
        }
        cam.targetTexture = null; cam.orthographic = false;
        rt.Release();
        Object.DestroyImmediate(card);
        return errors;
    }

    static void EachExport(System.Func<Camera, StringBuilder, int> first, System.Func<string, GameObject, Camera, StringBuilder, int> check)
    {
        var sb = new StringBuilder();
        int errors = 0;
        try
        {
            Graphs(suffix == "_graph");
            EnsurePipeline();
            PlayerSettings.colorSpace = ColorSpace.Linear;
            AssetDatabase.Refresh(ImportAssetOptions.ForceUpdate);
            UnityEditor.SceneManagement.EditorSceneManager.NewScene(UnityEditor.SceneManagement.NewSceneSetup.EmptyScene);
            RenderSettings.ambientMode = AmbientMode.Trilight;
            RenderSettings.ambientSkyColor = new Color(0.31f, 0.36f, 0.43f);
            RenderSettings.ambientEquatorColor = new Color(0.27f, 0.29f, 0.29f);
            RenderSettings.ambientGroundColor = new Color(0.15f, 0.15f, 0.13f);
            var sun = new GameObject("Sun").AddComponent<Light>();
            sun.type = LightType.Directional;
            sun.intensity = 1.5f;
            sun.shadows = LightShadows.Soft;
            sun.transform.rotation = Quaternion.Euler(38f, 65f, 0f);
            AskrGarden.AskrWind.Publish(Vector3.right, 0f, 40f, 6f, 0f, 60f, 120f);
            ((UniversalRenderPipelineAsset)GraphicsSettings.currentRenderPipeline).shadowDistance = 600f;
            var cam = new GameObject("Camera").AddComponent<Camera>();
            cam.gameObject.AddComponent<UniversalAdditionalCameraData>();
            cam.clearFlags = CameraClearFlags.SolidColor;
            cam.fieldOfView = 12f;
            cam.farClipPlane = 1000f;
            errors += first(cam, sb);
            foreach (var json in Directory.GetFiles("Assets/Tree", "*_export.json", SearchOption.AllDirectories).OrderBy(p => p))
            {
                var prefab = AskrGarden.Editor.AskrTreeSetup.SetUp(json.Replace('\\', '/'));
                if (prefab == null) { sb.AppendLine("ERROR setup failed: " + json); errors++; continue; }
                errors += check(Path.GetFileName(Path.GetDirectoryName(json)), prefab, cam, sb);
            }
        }
        catch (System.Exception e) { errors++; sb.AppendLine("EXCEPTION " + e); }
        sb.AppendLine("errors: " + errors);
        File.WriteAllText(Report, sb.ToString());
        Quit(errors == 0 ? 0 : 3);
    }

    static void Look(Camera cam, Bounds bounds, float pitch, float yaw)
    {
        var rot = Quaternion.Euler(pitch, yaw, 0f);
        float distance = bounds.extents.y * 1.12f / Mathf.Tan(cam.fieldOfView * 0.5f * Mathf.Deg2Rad);
        cam.transform.SetPositionAndRotation(bounds.center - rot * Vector3.forward * distance, rot);
    }

    static int PrimingOf(string label, GameObject prefab, Camera cam, StringBuilder sb)
    {
        var tree = (GameObject)PrefabUtility.InstantiatePrefab(prefab);
        var group = tree.GetComponent<LODGroup>();
        var bounds = group.GetLODs()[0].renderers[0].bounds;
        var renderer = AssetDatabase.LoadAssetAtPath<UniversalRendererData>("Assets/Settings/Renderer.asset");
        var rt = Target(320, 1);
        var shot = new Texture2D(320, 320, TextureFormat.RGBAHalf, false, true);
        int errors = 0;
        try
        {
            for (int lod = 0; lod < group.lodCount; lod++)
            {
                group.ForceLOD(lod);
                foreach (int frame in new[] { 0, 7 })
                {
                long drawn = 0, other = 0;
                Shader.SetGlobalFloat("_AskrFadeFrame", frame);
                foreach (var view in QualityViews)
                {
                    Look(cam, bounds, view.x, view.y);
                    renderer.depthPrimingMode = DepthPrimingMode.Disabled;
                    cam.targetTexture = rt; cam.Render(); cam.Render();
                    var a = Take(cam, rt, shot);
                    renderer.depthPrimingMode = DepthPrimingMode.Forced;
                    cam.Render();
                    var b = Take(cam, rt, shot);
                    for (int i = 0; i < a.Length; i++)
                    {
                        if (a[i].a > 0.5f) drawn++;
                        if (Mathf.Abs(a[i].a - b[i].a) > 0.5f || Mathf.Abs(a[i].g - b[i].g) > 0.1f) other++;
                    }
                }
                bool bad = other > 0.002 * drawn;
                if (bad) errors++;
                sb.AppendLine($"{label} LOD{lod}, {(frame == 0 ? "hard" : "soft")} edges: {other} of {drawn} pixels change with depth priming{(bad ? "  <-- holes" : "")}");
                }
            }
        }
        finally { renderer.depthPrimingMode = DepthPrimingMode.Disabled; Shader.SetGlobalFloat("_AskrFadeFrame", 0f); }
        cam.targetTexture = null;
        rt.Release();
        Object.DestroyImmediate(tree);
        return errors;
    }

    static int QualityOf(string label, GameObject prefab, Camera cam, StringBuilder sb)
    {
        var tree = (GameObject)PrefabUtility.InstantiatePrefab(prefab);
        var group = tree.GetComponent<LODGroup>();
        var bounds = group.GetLODs()[0].renderers[0].bounds;
        foreach (int size in new[] { 160, 320 })
        {
            const int Over = 4;
            var big = Target(size * Over, 8);
            var bigShot = new Texture2D(size * Over, size * Over, TextureFormat.RGBAHalf, false, true);
            var shot = new Texture2D(size, size, TextureFormat.RGBAHalf, false, true);
            var targets = new[] { Target(size, 1), Target(size, 4) };
            var score = new double[2, 5];
            var sheet = new Texture2D(size * 3, size, TextureFormat.RGB24, false);
            for (int v = 0; v < QualityViews.Length; v++)
            {
                Look(cam, bounds, QualityViews[v].x, QualityViews[v].y);
                group.ForceLOD(0);
                cam.targetTexture = big;
                if (v == 0) { cam.Render(); cam.Render(); } // the shaders may still be compiling
                var truth = Down(Take(cam, big, bigShot), size * Over, Over);
                if (v == 0) sheet.SetPixels(0, 0, size, size, truth.Select(OnSky).ToArray());
                group.ForceLOD(group.lodCount - 1);
                for (int aa = 0; aa < 2; aa++)
                {
                    cam.targetTexture = targets[aa];
                    if (v == 0) { cam.Render(); cam.Render(); }
                    var got = Take(cam, targets[aa], shot);
                    Compare(truth, got, size, out double outline, out double likeness, out double detail, out double light, out double contrast);
                    var all = new[] { outline, likeness, detail, light, contrast };
                    for (int i = 0; i < all.Length; i++) score[aa, i] += all[i] / QualityViews.Length;
                    if (v == 0) sheet.SetPixels((aa + 1) * size, 0, size, size, got.Select(OnSky).ToArray());
                }
            }
            string flicker = "";
            if (size == 160)
            {
                double Turn() // how much the picture changes while the camera turns by a quarter of a degree a step
                {
                    Color[] last = null;
                    double sum = 0;
                    cam.targetTexture = targets[1];
                    cam.backgroundColor = new Color(0.27f, 0.45f, 0.79f);
                    for (int i = 0; i < 12; i++)
                    {
                        Look(cam, bounds, 7f, 23f + 0.25f * i);
                        var p = Shot(cam, targets[1], shot);
                        if (last != null) for (int q = 0; q < p.Length; q++) sum += Mathf.Abs(p[q].g - last[q].g);
                        last = p;
                    }
                    return sum;
                }
                group.ForceLOD(0);
                double own = Turn();
                group.ForceLOD(group.lodCount - 1);
                flicker = $"  flicker {Turn() / own:0.00}";
            }
            for (int aa = 0; aa < 2; aa++)
                sb.AppendLine($"{label} {size} px MSAA {(aa == 0 ? 1 : 4)}: outline {score[aa, 0]:0.000}  likeness {score[aa, 1]:0.000}  detail {score[aa, 2]:0.00}  light {score[aa, 3]:0.00}  contrast {score[aa, 4]:0.00}{(aa == 1 ? flicker : "")}");
            sheet.Apply();
            if (size == 320) File.WriteAllBytes("askr_quality_" + label + ".png", sheet.EncodeToPNG());
            cam.targetTexture = null;
            big.Release();
            foreach (var t in targets) t.Release();
        }
        Object.DestroyImmediate(tree);
        return 0;
    }

    static RenderTexture Target(int w, int aa) => new RenderTexture(w, w, 24, RenderTextureFormat.ARGBHalf, RenderTextureReadWrite.Linear) { antiAliasing = aa };

    // rgb = light (over black), a = cover
    static Color[] Take(Camera cam, RenderTexture rt, Texture2D shot)
    {
        cam.targetTexture = rt;
        cam.backgroundColor = Color.black; var a = Shot(cam, rt, shot);
        cam.backgroundColor = Color.white; var b = Shot(cam, rt, shot);
        for (int i = 0; i < a.Length; i++) a[i].a = 1f - Mathf.Clamp01(b[i].g - a[i].g);
        return a;
    }

    static Color OnSky(Color c) => new Color(c.r + (1 - c.a) * 0.27f, c.g + (1 - c.a) * 0.45f, c.b + (1 - c.a) * 0.79f).gamma;

    static Color[] Down(Color[] a, int w, int n)
    {
        int s = w / n; var o = new Color[s * s];
        for (int y = 0; y < w; y++) for (int x = 0; x < w; x++) o[y / n * s + x / n] += a[y * w + x];
        for (int i = 0; i < o.Length; i++) o[i] /= n * n;
        return o;
    }

    // cover: mean error of the outline over the area of the tree; ssim of the picture on a sky; detail: how much fine contrast against the truth.
    static void Compare(Color[] t, Color[] g, int w, out double cover, out double ssim, out double detail, out double ratio, out double contrast)
    {
        double err = 0, area = 0, lt = 0, lg = 0; var a = new float[t.Length]; var b = new float[t.Length];
        for (int i = 0; i < t.Length; i++)
        {
            err += Mathf.Abs(t[i].a - g[i].a); area += t[i].a; lt += t[i].g; lg += g[i].g;
            a[i] = OnSky(t[i]).g; b[i] = OnSky(g[i]).g;
        }
        cover = err / area; ratio = lg / lt; ssim = 0; int n = 0; double da = 0, db = 0;
        for (int y = 0; y + 8 <= w; y += 4) for (int x = 0; x + 8 <= w; x += 4)
        {
            double ma = 0, mb = 0, aa = 0, bb = 0, ab = 0, c = 0;
            for (int j = 0; j < 8; j++) for (int i = 0; i < 8; i++)
            { int p = (y + j) * w + x + i; ma += a[p]; mb += b[p]; aa += a[p] * a[p]; bb += b[p] * b[p]; ab += a[p] * b[p]; c += t[p].a; }
            if (c < 6) continue;
            ma /= 64; mb /= 64; aa = aa / 64 - ma * ma; bb = bb / 64 - mb * mb; ab = ab / 64 - ma * mb;
            ssim += (2 * ma * mb + 1e-4) * (2 * ab + 9e-4) / ((ma * ma + mb * mb + 1e-4) * (aa + bb + 9e-4)); n++;
        }
        ssim /= n;
        for (int y = 1; y < w; y++) for (int x = 1; x < w; x++)
        { int p = y * w + x; da += Mathf.Abs(a[p] - a[p - 1]) + Mathf.Abs(a[p] - a[p - w]); db += Mathf.Abs(b[p] - b[p - 1]) + Mathf.Abs(b[p] - b[p - w]); }
        detail = db / da;
        double st = 0, st2 = 0, sg = 0, sg2 = 0, m = 0; // spread of the light inside the crown, over 4 x 4 pixels
        for (int y = 0; y + 4 <= w; y += 4) for (int x = 0; x + 4 <= w; x += 4)
        {
            double c = 0, p1 = 0, p2 = 0;
            for (int j = 0; j < 4; j++) for (int i = 0; i < 4; i++) { int p = (y + j) * w + x + i; c += Mathf.Min(t[p].a, g[p].a); p1 += a[p]; p2 += b[p]; }
            if (c < 14) continue;
            p1 /= 16; p2 /= 16; m++; st += p1; st2 += p1 * p1; sg += p2; sg2 += p2 * p2;
        }
        contrast = System.Math.Sqrt(System.Math.Max(0, sg2 / m - sg / m * sg / m) / System.Math.Max(1e-9, st2 / m - st / m * st / m));
    }
}
