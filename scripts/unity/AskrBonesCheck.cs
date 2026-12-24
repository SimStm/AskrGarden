// Editor script for scripts/unity_shader_check.py --method AskrBonesCheck.Run --tree DIR (an FBX export with bones), and
// --method AskrBonesCheck.Wind (any FBX export): the prefabs of AskrBoneSetup simulated and drawn, and the shader wind over time.
using System.IO;
using System.Linq;
using System.Text;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;

public static class AskrBonesCheck
{
    static readonly StringBuilder log = new StringBuilder();
    static int errors;
    static Camera cam;
    const int Size = 360;

    static void Expect(bool ok, string what)
    {
        if (!ok) errors++;
        log.AppendLine((ok ? "ok    " : "ERROR ") + what);
    }

    static string Begin()
    {
        AskrCheck.EnsurePipeline();
        ShaderUtil.allowAsyncCompilation = false;
        AssetDatabase.Refresh(ImportAssetOptions.ForceUpdate);
        return Directory.GetFiles("Assets/Tree", "*_export.json")[0].Replace('\\', '/');
    }

    static void End()
    {
        log.AppendLine("errors: " + errors);
        File.WriteAllText("askr_check.txt", log.ToString());
        EditorApplication.Exit(errors == 0 ? 0 : 3);
    }

    static void Stage(float height)
    {
        UnityEditor.SceneManagement.EditorSceneManager.NewScene(UnityEditor.SceneManagement.NewSceneSetup.EmptyScene);
        RenderSettings.ambientMode = AmbientMode.Flat;
        RenderSettings.ambientLight = new Color(0.45f, 0.5f, 0.55f);
        var sun = new GameObject("Sun").AddComponent<Light>();
        sun.type = LightType.Directional; sun.intensity = 1.2f; sun.shadows = LightShadows.Soft;
        sun.transform.rotation = Quaternion.Euler(50f, -30f, 0f);
        var ground = GameObject.CreatePrimitive(PrimitiveType.Plane);
        ground.transform.localScale = Vector3.one * 20f;
        ground.GetComponent<Renderer>().sharedMaterial = new Material(Shader.Find("Universal Render Pipeline/Lit")) { color = new Color(0.4f, 0.42f, 0.36f) };
        cam = new GameObject("Camera").AddComponent<Camera>();
        cam.gameObject.AddComponent<UniversalAdditionalCameraData>();
        cam.clearFlags = CameraClearFlags.SolidColor; cam.backgroundColor = new Color(0.55f, 0.7f, 0.9f);
        cam.fieldOfView = 40f; cam.farClipPlane = 500f;
        cam.transform.position = new Vector3(0f, height * 0.6f, -height * 2f);
        cam.transform.LookAt(new Vector3(0f, height * 0.4f, 0f));
        cam.targetTexture = new RenderTexture(Size, Size, 24, RenderTextureFormat.ARGB32);
    }

    // Skinning runs once per editor frame and a batch run has one: the bones are baked into plain meshes for each picture.
    static Color32[] Shot(Texture2D sheet, int column, GameObject tree = null)
    {
        var baked = new System.Collections.Generic.List<Object>();
        if (tree != null)
            foreach (SkinnedMeshRenderer skin in tree.GetComponentsInChildren<SkinnedMeshRenderer>(true))
            {
                skin.enabled = false;
                if (!skin.name.Contains("LOD0")) continue;
                var mesh = new Mesh();
                skin.BakeMesh(mesh, true);
                var copy = new GameObject("baked");
                copy.transform.SetPositionAndRotation(skin.transform.position, skin.transform.rotation);
                copy.transform.localScale = skin.transform.lossyScale;
                copy.AddComponent<MeshFilter>().sharedMesh = mesh;
                copy.AddComponent<MeshRenderer>().sharedMaterials = skin.sharedMaterials;
                baked.Add(mesh); baked.Add(copy);
            }
        cam.Render();
        RenderTexture.active = cam.targetTexture;
        sheet.ReadPixels(new Rect(0, 0, Size, Size), column * Size, 0);
        RenderTexture.active = null;
        sheet.Apply();
        foreach (Object o in baked) Object.DestroyImmediate(o);
        return sheet.GetPixels(column * Size, 0, Size, Size).Select(c => (Color32)c).ToArray();
    }

    static double Difference(Color32[] a, Color32[] b) =>
        a.Zip(b, (p, q) => (double)(Mathf.Abs(p.r - q.r) + Mathf.Abs(p.g - q.g) + Mathf.Abs(p.b - q.b))).Average() / 3.0;

    static GameObject Put(GameObject prefab)
    {
        var tree = (GameObject)PrefabUtility.InstantiatePrefab(prefab);
        if (tree.TryGetComponent(out LODGroup group)) group.ForceLOD(0);
        return tree;
    }

    static float Height(string json) => (float)AskrGarden.Editor.AskrJson.Arr(AskrGarden.Editor.AskrJson.Get(AskrGarden.Editor.AskrJson.Parse(File.ReadAllText(json)), "bones"))
        .Max(b => AskrGarden.Editor.AskrJson.Nums(b, "tail")[1]);

    static void Step(float seconds)
    {
        for (int i = 0; i < Mathf.RoundToInt(seconds * 50f); i++) Physics.Simulate(0.02f);
    }

    public static void Run()
    {
        try
        {
            string json = Begin();
            GameObject plain = AskrGarden.Editor.AskrTreeSetup.SetUp(json);
            var group = plain.GetComponent<LODGroup>();
            Expect(group != null && group.lodCount > 1, "a tree with bones gets its LOD Group: " + (group ? group.lodCount : 0));
            Expect(plain.GetComponentsInChildren<SkinnedMeshRenderer>(true).SelectMany(r => r.sharedMaterials).All(m => m && m.shader.name.StartsWith("AskrGarden/")), "and the AskrGarden materials");
            GameObject physics = AskrGarden.Editor.AskrBoneSetup.MakePhysics(json), sway = AskrGarden.Editor.AskrBoneSetup.MakeSway(json);
            Expect(physics != null && sway != null, "both prefabs are made");
            float height = Height(json);
            Physics.simulationMode = SimulationMode.Script;

            Stage(height);
            var sheet = new Texture2D(Size * 6, Size, TextureFormat.RGB24, false);
            var tree = Put(physics);
            var bones = tree.GetComponent<AskrGarden.AskrBones>();
            bones.Prepare();
            Rigidbody[] bodies = tree.GetComponentsInChildren<Rigidbody>();
            log.AppendLine("bodies " + bodies.Length + ", mass " + bodies.Where(b => !b.isKinematic).Sum(b => b.mass).ToString("0") + " kg, height " + height.ToString("0.0"));
            Vector3[] rest = bodies.Select(b => b.worldCenterOfMass).ToArray();
            float Off() => bodies.Select((b, i) => (b.worldCenterOfMass - rest[i]).magnitude).Max();
            Shot(sheet, 0, tree); Shot(sheet, 0, tree);
            Step(5f);
            Expect(Off() < 0.05f, "stands still for 5 s: moved " + Off().ToString("0.0000") + " m");
            Rigidbody limb = bodies.Where(b => !b.isKinematic && b.name.StartsWith("limb")).OrderByDescending(b => b.worldCenterOfMass.y).First();
            bones.Push(limb.worldCenterOfMass, new Vector3(limb.mass * 6f, 0f, 0f));
            float far = 0f;
            for (int i = 0; i < 10; i++) { Step(0.1f); far = Mathf.Max(far, Off()); }
            Shot(sheet, 1, tree);
            for (int i = 0; i < 5; i++) { Step(5f); log.AppendLine("  after " + (i + 1) * 5 + " s: " + Off().ToString("0.000") + " m, fastest " + bodies.Max(b => b.linearVelocity.magnitude).ToString("0.000")); }
            Expect(far > 0.1f && Off() < 0.1f, "a pushed branch moves " + far.ToString("0.00") + " m and comes back to " + Off().ToString("0.000") + " m");
            Rigidbody top = bodies.Where(b => b.name.StartsWith("trunk")).OrderByDescending(b => b.worldCenterOfMass.y).First();
            float before = top.worldCenterOfMass.y;
            bones.Fell(Vector3.right);
            for (int i = 2; i < 6; i++) { Step(i == 5 ? 12f : 1.4f); Shot(sheet, i, tree); log.AppendLine("  highest bone " + bodies.Max(b => b.worldCenterOfMass.y).ToString("0.0") + ", fastest " + bodies.Max(b => b.linearVelocity.magnitude).ToString("0.00")); }
            float speed = bodies.Max(b => b.linearVelocity.magnitude);
            Expect(top.worldCenterOfMass.y < before * 0.7f && Vector3.ProjectOnPlane(top.worldCenterOfMass, Vector3.up).magnitude > before * 0.6f, "felled: the top of the trunk went from " + before.ToString("0.0") + " m to " + top.worldCenterOfMass.y.ToString("0.0") + " m high, " + Vector3.ProjectOnPlane(top.worldCenterOfMass, Vector3.up).ToString("0.0") + " m to the side");
            Expect(bodies.All(b => b.worldCenterOfMass.y > -0.5f && b.worldCenterOfMass.magnitude < height * 3f) && speed < 0.5f, "and lies on the ground: lowest bone " + bodies.Min(b => b.worldCenterOfMass.y).ToString("0.00") + " m, fastest " + speed.ToString("0.00") + " m/s");
            float gap = 0f;
            foreach (ConfigurableJoint j in tree.GetComponentsInChildren<ConfigurableJoint>())
                gap = Mathf.Max(gap, (j.transform.TransformPoint(j.anchor) - j.connectedBody.transform.TransformPoint(j.connectedAnchor)).magnitude);
            Expect(gap < 0.1f, "the joints hold: widest gap " + gap.ToString("0.000") + " m");
            File.WriteAllBytes("askr_bones_physics.png", sheet.EncodeToPNG());

            Stage(height);
            sheet = new Texture2D(Size * 6, Size, TextureFormat.RGB24, false);
            tree = Put(sway);
            AnimationClip clip = tree.GetComponent<Animator>().runtimeAnimatorController.animationClips[0];
            Transform[] parts = tree.GetComponentsInChildren<SkinnedMeshRenderer>()[0].bones;
            Vector3[][] at = new Vector3[6][];
            var pictures = new Color32[6][];
            for (int i = 0; i < 6; i++)
            {
                clip.SampleAnimation(tree, i == 5 ? clip.length : clip.length * i / 5f);
                at[i] = parts.Select(p => p.position).ToArray();
                pictures[i] = Shot(sheet, i, tree);
            }
            float moved = at[0].Zip(at[2], (a, b) => (a - b).magnitude).Max(), seam = at[0].Zip(at[5], (a, b) => (a - b).magnitude).Max();
            Expect(clip.isLooping && seam < 0.002f, "the sway loops: " + clip.length + " s, seam " + seam.ToString("0.0000") + " m");
            Expect(moved > 0.05f && moved < 3f, "a bone sways by " + moved.ToString("0.00") + " m, picture difference " + Difference(pictures[0], pictures[2]).ToString("0.0"));
            File.WriteAllBytes("askr_bones_sway.png", sheet.EncodeToPNG());
        }
        catch (System.Exception e) { errors++; log.AppendLine("EXCEPTION " + e); }
        End();
    }

    /// The shader wind: the same view over three seconds, calm and windy, near and beyond the fade.
    public static void Wind()
    {
        try
        {
            string json = Begin();
            AskrGarden.Editor.AskrTreeSetup.UseShaderGraph = false;
            GameObject prefab = AskrGarden.Editor.AskrTreeSetup.SetUp(json);
            Stage(20f);
            GameObject tree = Put(prefab);
            var wind = new GameObject("Wind").AddComponent<AskrGarden.AskrWind>();
            wind.transform.rotation = Quaternion.Euler(0f, 90f, 0f);
            foreach (float strength in new[] { 0f, 0.3f, 1f })
            {
                wind.strength = strength; wind.gustAmount = 0f; wind.Publish();
                var sheet = new Texture2D(Size * 6, Size, TextureFormat.RGB24, false);
                Shot(sheet, 0); Shot(sheet, 0);
                var frames = new Color32[6][];
                for (int i = 0; i < 6; i++) { frames[i] = Shot(sheet, i); System.Threading.Thread.Sleep(500); }
                double most = Enumerable.Range(1, 5).Max(i => Difference(frames[0], frames[i]));
                Expect(strength == 0f ? most < 0.05 : most > 0.3, "strength " + strength + ": largest picture difference " + most.ToString("0.00"));
                File.WriteAllBytes("askr_wind_" + strength.ToString(System.Globalization.CultureInfo.InvariantCulture) + ".png", sheet.EncodeToPNG());
            }
        }
        catch (System.Exception e) { errors++; log.AppendLine("EXCEPTION " + e); }
        End();
    }
}
