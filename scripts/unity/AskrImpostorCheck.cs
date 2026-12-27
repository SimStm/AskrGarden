// Editor script for scripts/unity_shader_check.py: is the impostor as bright as the tree it replaces? Every export below
// Assets/Tree is drawn as its last mesh level and as its impostor, with the sun around it. askr_match_<tree>.png: above
// the mesh, below the impostor; columns = turn of the sun against the view (0 = behind the viewer). "ratio" is the light
// of the impostor over the light of the mesh; "top/bottom" compares the two halves of the crown, which shows a hard
// shadow line on the card. The run fails when a ratio leaves 0.55 to 1.45.
using System.IO;
using System.Linq;
using System.Text;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;

public static partial class AskrCheck
{
    static readonly Vector3[] MatchViews = // turn of the sun, height of the sun, pitch of the view
    {
        new Vector3(0f, 38f, 4f), new Vector3(45f, 38f, 4f), new Vector3(90f, 38f, 4f), new Vector3(135f, 38f, 4f),
        new Vector3(180f, 38f, 4f), new Vector3(0f, 15f, 4f), new Vector3(180f, 15f, 4f), new Vector3(90f, 65f, 25f),
        new Vector3(0f, -90f, 4f), // no sun: the light of the sky alone
    };

    public static void Match() { Graphs(false); MatchAll(false); }
    public static void MatchGraph()
    {
        Graphs(true);
        suffix = "_graph";
        MatchAll(true);
    }

    static void MatchAll(bool graph)
    {
        var sb = new StringBuilder();
        int errors = 0;
        try
        {
            EnsurePipeline();
            PlayerSettings.colorSpace = ColorSpace.Linear;
            AssetDatabase.Refresh(ImportAssetOptions.ForceUpdate);
            foreach (var json in Directory.GetFiles("Assets/Tree", "*_export.json", SearchOption.AllDirectories).OrderBy(p => p))
            {
                var prefab = AskrGarden.Editor.AskrTreeSetup.SetUp(json.Replace('\\', '/'));
                if (prefab == null) { sb.AppendLine("ERROR setup failed: " + json); errors++; continue; }
                int bad = MatchOf(prefab, sb);
                if (!graph) errors += bad; // the graphs feed a Lit surface: reported, not enforced
            }
        }
        catch (System.Exception e) { errors++; sb.AppendLine("EXCEPTION " + e); }
        sb.AppendLine("errors: " + errors);
        File.WriteAllText(Report, sb.ToString());
        Quit(errors == 0 ? 0 : 3);
    }

    static int MatchOf(GameObject prefab, StringBuilder sb)
    {
        const int W = 256;
        UnityEditor.SceneManagement.EditorSceneManager.NewScene(UnityEditor.SceneManagement.NewSceneSetup.EmptyScene);
        RenderSettings.ambientMode = AmbientMode.Trilight;
        RenderSettings.ambientSkyColor = new Color(0.31f, 0.36f, 0.43f);
        RenderSettings.ambientEquatorColor = new Color(0.27f, 0.29f, 0.29f);
        RenderSettings.ambientGroundColor = new Color(0.15f, 0.15f, 0.13f);
        RenderSettings.defaultReflectionMode = DefaultReflectionMode.Custom;
        RenderSettings.customReflectionTexture = Sky();
        var sun = new GameObject("Sun").AddComponent<Light>();
        sun.type = LightType.Directional;
        sun.intensity = 1.5f;
        sun.shadows = LightShadows.Soft;
        var ground = GameObject.CreatePrimitive(PrimitiveType.Plane);
        ground.transform.localScale = Vector3.one * 20f;
        ground.GetComponent<Renderer>().sharedMaterial = new Material(Shader.Find("Universal Render Pipeline/Lit")) { color = new Color(0.3f, 0.3f, 0.3f) };
        var tree = (GameObject)PrefabUtility.InstantiatePrefab(prefab);
        var group = tree.GetComponent<LODGroup>();
        var bounds = group.GetLODs()[0].renderers[0].bounds;
        var cam = new GameObject("Camera").AddComponent<Camera>();
        cam.gameObject.AddComponent<UniversalAdditionalCameraData>();
        cam.clearFlags = CameraClearFlags.SolidColor;
        cam.fieldOfView = 12f;
        cam.farClipPlane = 1000f;
        var rt = new RenderTexture(W, W, 24, RenderTextureFormat.ARGBHalf, RenderTextureReadWrite.Linear) { antiAliasing = 4 };
        cam.targetTexture = rt;
        ((UniversalRenderPipelineAsset)GraphicsSettings.currentRenderPipeline).shadowDistance = 300f;
        var sheet = new Texture2D(W * MatchViews.Length, W * 2, TextureFormat.RGB24, false);
        var shot = new Texture2D(W, W, TextureFormat.RGBAHalf, false, true);
        int errors = 0;
        for (int i = 0; i < 4; i++) { group.ForceLOD(i % 2 == 0 ? 0 : group.lodCount - 1); cam.Render(); } // the shaders may still be compiling
        sb.AppendLine(prefab.name);
        for (int v = 0; v < MatchViews.Length; v++)
        {
            var rot = Quaternion.Euler(MatchViews[v].z, 20f, 0f);
            float distance = bounds.extents.magnitude * 1.05f / Mathf.Sin(cam.fieldOfView * 0.5f * Mathf.Deg2Rad);
            cam.transform.SetPositionAndRotation(bounds.center - rot * Vector3.forward * distance, rot);
            sun.transform.rotation = Quaternion.Euler(MatchViews[v].y, 20f + MatchViews[v].x, 0f);
            sun.intensity = MatchViews[v].y < 0f ? 0f : 1.5f;
            var light = new double[2]; var half = new double[2];
            for (int side = 0; side < 2; side++)
            {
                group.ForceLOD(side == 0 ? 0 : group.lodCount - 1);
                // the pixels of the tree: where the picture without a ground changes with the colour behind it
                ground.SetActive(false);
                cam.backgroundColor = Color.black; var a = Shot(cam, rt, shot);
                cam.backgroundColor = Color.white; var b = Shot(cam, rt, shot);
                ground.SetActive(true);
                cam.backgroundColor = new Color(0.55f, 0.7f, 0.9f); var c = Shot(cam, rt, shot);
                double sum = 0, area = 0, up = 0, upArea = 0, low = 0, lowArea = 0;
                int first = W, last = 0;
                for (int i = 0; i < a.Length; i++) if (b[i].g - a[i].g < 0.5f) { first = Mathf.Min(first, i / W); last = Mathf.Max(last, i / W); }
                for (int i = 0; i < a.Length; i++)
                {
                    double cover = 1.0 - Mathf.Clamp01(b[i].g - a[i].g);
                    if (cover < 0.5) continue;
                    double g = (a[i].r + a[i].g + a[i].b) / 3.0;
                    sum += g; area += cover;
                    if (i / W > (first + last) / 2) { up += g; upArea += cover; } else { low += g; lowArea += cover; }
                }
                light[side] = sum / area;
                half[side] = up / upArea / (low / lowArea);
                sheet.SetPixels(v * W, (1 - side) * W, W, W, c.Select(p => new Color(p.r, p.g, p.b).gamma).ToArray());
            }
            double ratio = light[1] / light[0];
            bool bad = ratio < 0.55 || ratio > 1.45;
            if (bad) errors++;
            sb.AppendLine("  sun " + MatchViews[v].x.ToString("000") + " height " + MatchViews[v].y.ToString("00") + " pitch " + MatchViews[v].z.ToString("00") + ": ratio " + ratio.ToString("0.00") + "  mesh " + light[0].ToString("0.0000")
                + "  top/bottom mesh " + half[0].ToString("0.00") + " impostor " + half[1].ToString("0.00") + (bad ? "  <-- out of range" : ""));
        }
        sheet.Apply();
        File.WriteAllBytes("askr_match_" + prefab.name + suffix + ".png", sheet.EncodeToPNG());
        return errors;
    }

    static Color[] Shot(Camera cam, RenderTexture rt, Texture2D shot)
    {
        cam.Render();
        RenderTexture.active = rt;
        shot.ReadPixels(new Rect(0, 0, shot.width, shot.height), 0, 0);
        RenderTexture.active = null;
        return shot.GetPixels();
    }
}
