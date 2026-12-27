// Editor script for scripts/unity_shader_check.py: AskrForest with the exports below Assets/Tree.
//  1. Trees as objects (some lean) drawn by their own LOD Group and by AskrForest, in both of its ways to draw: the same picture.
//  2. 40 000 trees painted on a Terrain: both ways give the same picture, the Terrain is silent, and what the script costs.
//  3. A camera that moves through the distances: how many pixels jump from one picture to the next, with and without dissolve.
//  4. Grass that dissolves before its draw distance.
//  5. Rules: material variants of one mesh, two forests on the same trees, another number of levels while it draws, what comes back when
//     the forest is switched off.
// askr_bulk_*.png: the pictures.
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;
using AskrGarden;

public static partial class AskrCheck
{
    const int BulkW = 960, BulkH = 540;

    public static void Bulk()
    {
        var sb = new StringBuilder();
        int errors = 0;
        try
        {
            EnsurePipeline();
            PlayerSettings.colorSpace = ColorSpace.Linear;
            AssetDatabase.Refresh(ImportAssetOptions.ForceUpdate);
            Graphs(false);
            var prefabs = Directory.GetFiles("Assets/Tree", "*_export.json", SearchOption.AllDirectories).OrderBy(p => p).Take(5)
                .Select(p => AskrGarden.Editor.AskrTreeSetup.SetUp(p.Replace('\\', '/'))).ToArray();
            UnityEditor.SceneManagement.EditorSceneManager.NewScene(UnityEditor.SceneManagement.NewSceneSetup.EmptyScene);
            RenderSettings.ambientMode = AmbientMode.Flat;
            RenderSettings.ambientLight = new Color(0.45f, 0.5f, 0.55f);
            var sun = new GameObject("Sun").AddComponent<Light>();
            sun.type = LightType.Directional;
            sun.shadows = LightShadows.Soft;
            sun.transform.rotation = Quaternion.Euler(50f, -30f, 0f);
            ((UniversalRenderPipelineAsset)GraphicsSettings.currentRenderPipeline).shadowDistance = 150f;
            var cam = new GameObject("Main") { tag = "MainCamera" }.AddComponent<Camera>();
            cam.gameObject.AddComponent<UniversalAdditionalCameraData>();
            cam.clearFlags = CameraClearFlags.SolidColor;
            cam.backgroundColor = new Color(0.55f, 0.7f, 0.9f);
            cam.farClipPlane = 3000f;
            cam.fieldOfView = 50f;
            cam.targetTexture = new RenderTexture(BulkW, BulkH, 24, RenderTextureFormat.ARGB32);

            AskrWind.Publish(Vector3.right, 0f, 40f, 6f, 0f, 60f, 120f); // still air: two pictures may differ only by the way of drawing
            errors += Objects(prefabs, cam, sb);
            errors += Painted(prefabs, cam, sb);
            errors += Grass(cam, sb);
            errors += Rules(prefabs, cam, sb);
        }
        catch (System.Exception e) { errors++; sb.AppendLine("EXCEPTION " + e); }
        sb.AppendLine("errors: " + errors);
        File.WriteAllText(Report, sb.ToString());
        Quit(errors == 0 ? 0 : 3);
    }

    static int Rules(GameObject[] prefabs, Camera cam, StringBuilder sb)
    {
        int errors = 0;
        void Say(bool ok, string what) { if (!ok) errors++; sb.AppendLine("rule: " + what + (ok ? "" : "  <-- wrong")); }
        int thrown = 0;
        void Listen(string message, string stack, LogType type) { if (type == LogType.Exception) thrown++; }
        var parent = new GameObject("Rules").transform;
        var plain = (GameObject)PrefabUtility.InstantiatePrefab(prefabs[0], parent);
        var autumn = (GameObject)PrefabUtility.InstantiatePrefab(prefabs[0], parent);
        autumn.transform.position = Vector3.right * 15f;
        var other = new Dictionary<Material, Material>();
        foreach (var r in autumn.GetComponentsInChildren<Renderer>(true))
            r.sharedMaterials = r.sharedMaterials.Select(m => other.TryGetValue(m, out var o) ? o : other[m] = new Material(m) { name = m.name + " autumn", enableInstancing = false }).ToArray();
        cam.transform.SetPositionAndRotation(new Vector3(7f, 6f, -40f), Quaternion.identity);
        Application.logMessageReceived += Listen;
        try
        {
            var first = NewForest(); first.terrains = null; first.groups = new[] { parent }; first.Rebuild();
            Say(first.ModelCount == 2 && first.TreeCount == 2, "the same mesh with other materials is another model: " + first.ModelCount);
            Say(first.WithoutInstancing.Count == other.Count, "materials without GPU Instancing are named: " + first.WithoutInstancing.Count + " of " + other.Count);
            var second = NewForest(); second.terrains = null; second.groups = new[] { parent }; second.Rebuild();
            Say(second.TreeCount == 0, "a second forest leaves the trees of the first alone: " + second.TreeCount);
            Object.DestroyImmediate(second.gameObject);
            foreach (var distances in new[] { new[] { 10f }, new[] { 10f, 20f, 30f, 60f }, new float[0], new[] { 15f, 50f } })
            {
                first.lodDistances = distances;
                cam.Render(); cam.Render();
            }
            Say(thrown == 0, "another number of distances while it draws: " + thrown + " exceptions");
            Say(plain.GetComponentsInChildren<Renderer>().All(r => r.forceRenderingOff), "the trees' own renderers are silent");
            first.enabled = false;
            Say(parent.GetComponentsInChildren<Renderer>().All(r => !r.forceRenderingOff), "switched off, the trees draw themselves again");
            Object.DestroyImmediate(first.gameObject);
        }
        finally { Application.logMessageReceived -= Listen; Object.DestroyImmediate(parent.gameObject); }
        return errors;
    }

    static AskrForest NewForest()
    {
        var forest = new GameObject("Forest").AddComponent<AskrForest>();
        if (!forest.culling) throw new System.Exception("Reset did not find AskrForest.compute");
        return forest;
    }

    static int Objects(GameObject[] prefabs, Camera cam, StringBuilder sb)
    {
        int errors = 0;
        var stand = new GameObject("Stand").transform;
        for (int i = 0; i < 16; i++)
        {
            var tree = ((GameObject)PrefabUtility.InstantiatePrefab(prefabs[i % prefabs.Length], stand)).transform;
            tree.SetPositionAndRotation(new Vector3((i % 4 - 1.5f) * 7f, 0f, i / 4 * 8f), Quaternion.Euler(i % 3 == 0 ? 12f : 0f, 40f * i, i % 5 == 0 ? -9f : 0f));
            tree.localScale = i % 4 == 1 ? new Vector3(1.2f, 0.8f, 1f) : Vector3.one * (0.8f + 0.03f * i);
        }
        GameObject.CreatePrimitive(PrimitiveType.Cube).transform.SetParent(stand); // no tree: it has to stay as it is
        cam.transform.position = new Vector3(3f, 7f, -24f);
        cam.transform.LookAt(new Vector3(0f, 5f, 10f));
        AskrForest forest = NewForest();
        forest.groups = new[] { stand };
        forest.crossFadeBand = 0f;
        for (int last = 0; last < 2; last++)
        {
            forest.lodDistances = last == 0 ? new[] { 9000f, 9001f, 9002f } : new[] { 0.01f, 0.011f, 0.012f };
            forest.enabled = false;
            foreach (var g in stand.GetComponentsInChildren<LODGroup>()) g.ForceLOD(last == 0 ? 0 : g.lodCount - 1);
            for (int i = 0; i < 4; i++) cam.Render(); // the sky of a new scene takes some frames to arrive
            Color32[] own = Picture(cam);
            foreach (AskrForest.DrawMode mode in new[] { AskrForest.DrawMode.Automatic, AskrForest.DrawMode.Instancing })
            {
                forest.enabled = false;
                forest.drawWith = mode;
                forest.enabled = true;
                cam.Render();
                Color32[] bulk = Picture(cam);
                double diff = Difference(own, bulk);
                string name = "askr_bulk_objects_" + (last == 0 ? "mesh_" : "impostor_") + mode;
                Save(name, own, bulk);
                sb.AppendLine($"{name}: {forest.TreeCount} trees, {forest.ModelCount} models, on card: {forest.LastStats.onCard} {forest.WhyInstancing}, mean difference {diff:0.00} /255");
                // the closest level casts its own shadow: with a coarser one the trunks stood in their own shadow (a difference of 1.5 and more)
                if (diff > 1.0 || forest.TreeCount != 16) { errors++; sb.AppendLine("ERROR not the picture of the objects"); }
                if (mode == AskrForest.DrawMode.Automatic && !forest.LastStats.onCard) { errors++; sb.AppendLine("ERROR the graphics card did not draw"); }
            }
        }
        Object.DestroyImmediate(forest.gameObject);
        Object.DestroyImmediate(stand.gameObject);
        return errors;
    }

    static int Painted(GameObject[] prefabs, Camera cam, StringBuilder sb)
    {
        int errors = 0;
        const float side = 2400f;
        var data = new TerrainData { heightmapResolution = 129, size = new Vector3(side, 60f, side) };
        var heights = new float[129, 129];
        for (int y = 0; y < 129; y++) for (int x = 0; x < 129; x++) heights[y, x] = Mathf.PerlinNoise(x * 0.06f, y * 0.06f);
        data.SetHeights(0, 0, heights);
        data.treePrototypes = prefabs.Select(p => new TreePrototype { prefab = p }).ToArray();
        var random = new System.Random(7);
        var trees = new TreeInstance[40000];
        for (int i = 0; i < trees.Length; i++)
        {
            float s = 0.7f + 0.6f * (float)random.NextDouble();
            float x = (float)random.NextDouble(), z = (float)random.NextDouble();
            trees[i] = new TreeInstance { position = new Vector3(x, data.GetInterpolatedHeight(x, z) / data.size.y, z), prototypeIndex = i % prefabs.Length, widthScale = s, heightScale = s, rotation = 6.28f * (float)random.NextDouble(), color = Color.white, lightmapColor = Color.white };
        }
        data.SetTreeInstances(trees, false);
        var terrain = Terrain.CreateTerrainGameObject(data).GetComponent<Terrain>();
        terrain.materialTemplate = new Material(Shader.Find("Universal Render Pipeline/Terrain/Lit"));
        terrain.treeDistance = 5000f;
        terrain.treeBillboardDistance = 5000f;
        terrain.treeMaximumFullLODCount = 100000;
        float ground = data.GetInterpolatedHeight(0.5f, 0.3f);
        cam.transform.SetPositionAndRotation(new Vector3(side * 0.5f, ground + 9f, side * 0.3f), Quaternion.Euler(6f, 10f, 0f));

        AskrForest forest = NewForest();
        forest.enabled = false;
        cam.Render();
        Color32[] own = Picture(cam);
        var watch = System.Diagnostics.Stopwatch.StartNew();
        forest.enabled = true;
        sb.AppendLine($"40 000 painted trees: read in {watch.ElapsedMilliseconds} ms, {forest.TreeCount} trees");
        if (forest.TreeCount != 40000) { errors++; sb.AppendLine("ERROR trees are missing"); }

        // is the Terrain silent? With no level to draw, only the ground is left.
        forest.maxDistance = 10f;
        cam.Render();
        Color32[] bare = Picture(cam);
        forest.maxDistance = 5000f;
        if (Difference(own, bare) < 5.0) { errors++; sb.AppendLine("ERROR the Terrain still draws its trees"); }

        List<Color32[]> pictures = new List<Color32[]>(), unshaded = new List<Color32[]>();
        foreach (AskrForest.DrawMode mode in new[] { AskrForest.DrawMode.Automatic, AskrForest.DrawMode.Instancing })
        {
            forest.enabled = false;
            forest.drawWith = mode;
            forest.enabled = true;
            cam.Render();
            cam.Render();
            pictures.Add(Picture(cam));
            forest.shadowDistance = 0f; // beyond the closest level the graphics card draws shadows with the lightest mesh, plain instancing one level coarser
            cam.Render();
            unshaded.Add(Picture(cam));
            forest.shadowDistance = 150f;
            var draw = typeof(AskrForest).GetMethod("DrawAll", System.Reflection.BindingFlags.NonPublic | System.Reflection.BindingFlags.Instance);
            var call = new object[] { default(ScriptableRenderContext), new List<Camera> { cam } };
            var times = new List<double>();
            for (int i = 0; i < 25; i++)
            {
                watch.Restart();
                draw.Invoke(forest, call);
                times.Add(watch.Elapsed.TotalMilliseconds);
                if (i % 5 == 4) cam.Render(); // lets go of the queued draws
            }
            times.Sort();
            sb.AppendLine($"  {mode}: on card {forest.LastStats.onCard} {forest.WhyInstancing}, script {times[12]:0.00} ms per frame (median of 25), {forest.LastStats.calls} calls, {forest.LastStats.shadowCalls} for shadows");
            if (times[12] > 2.0) { errors++; sb.AppendLine("ERROR more than 2 ms"); }
        }
        double diff = Difference(unshaded[0], unshaded[1]);
        Save("askr_bulk_painted", pictures[0], pictures[1]);
        Save("askr_bulk_terrain", own, pictures[0]);
        sb.AppendLine($"  difference between the two ways: {diff:0.00} /255 without shadows, {Difference(pictures[0], pictures[1]):0.00} with them; between the Terrain and the forest: {Difference(own, pictures[0]):0.00}");
        if (diff > 1.5) { errors++; sb.AppendLine("ERROR the two ways do not give the same picture"); }

        forest.debugView = AskrForest.DebugView.LodColorsAndFadeBands;
        cam.Render();
        Color32[] colours = Picture(cam);
        Texture2D map = null;
        var build = System.Type.GetType("AskrGarden.Editor.AskrForestMap, AskrGarden.Editor").GetMethod("Build");
        map = (Texture2D)build.Invoke(null, new object[] { forest, cam, false, 768, null, null });
        File.WriteAllBytes("askr_bulk_map.png", map.EncodeToPNG());
        Save("askr_bulk_colours", pictures[0], colours);
        forest.debugView = AskrForest.DebugView.Off;

        // Popping: the camera stands still and the distances grow by 1 % a step, so only trees that change level change the picture.
        foreach (AskrForest.DrawMode mode in new[] { AskrForest.DrawMode.Automatic, AskrForest.DrawMode.Instancing })
        {
            forest.enabled = false; forest.drawWith = mode; forest.enabled = true;
            var pops = new double[2];
            for (int k = 0; k < 2; k++)
            {
                forest.crossFadeBand = k == 0 ? 0f : 0.2f;
                Color32[] before = null, beforeThat = null;
                float[] start = (float[])forest.lodDistances.Clone();
                for (int i = 0; i < 24; i++)
                {
                    forest.lodDistances = start.Select(d => d * (1f + 0.01f * i)).ToArray();
                    cam.Render();
                    Color32[] now = Picture(cam);
                    if (beforeThat != null) pops[k] += Pops(beforeThat, before, now);
                    beforeThat = before; before = now;
                }
                forest.lodDistances = start;
            }
            sb.AppendLine($"  {mode}: jumping blocks while the distances grow by 1 % in 24 steps: {pops[0]:0} without dissolve, {pops[1]:0} with it");
            if (pops[1] > pops[0] * 0.6) { errors++; sb.AppendLine("ERROR the dissolve does not soften the switch"); }
        }
        return errors;
    }

    // Every component of a kind in the open scene, switched off or not (the arguments of FindObjectsByType changed after Unity 6000.0).
    static T[] Placed<T>() where T : Component =>
        UnityEngine.SceneManagement.SceneManager.GetActiveScene().GetRootGameObjects().SelectMany(o => o.GetComponentsInChildren<T>(true)).ToArray();

    // One upright card at a time in front of the camera: whole, half dissolved, gone; and Terrain grass with the same material.
    static int Grass(Camera cam, StringBuilder sb)
    {
        int errors = 0;
        foreach (Terrain t in Placed<Terrain>()) Object.DestroyImmediate(t.gameObject);
        foreach (AskrForest f in Placed<AskrForest>()) Object.DestroyImmediate(f.gameObject);
        var material = new Material(Shader.Find("AskrGarden/Vegetation")) { enableInstancing = true };
        material.SetFloat("_Cull", 0f);
        material.SetFloat("_FadeOut", 30f);
        cam.transform.SetPositionAndRotation(new Vector3(0f, 1f, 0f), Quaternion.identity);
        var card = GameObject.CreatePrimitive(PrimitiveType.Quad);
        card.GetComponent<MeshRenderer>().sharedMaterial = material;
        var share = new List<double>();
        foreach (float z in new[] { 10f, 27f, 31f })
        {
            card.transform.position = new Vector3(0f, 1f, z);
            card.transform.localScale = Vector3.one * (z * 0.2f);
            card.SetActive(false);
            cam.Render();
            Color32[] empty = Picture(cam);
            card.SetActive(true);
            cam.Render();
            Color32[] now = Picture(cam);
            int n = 0;
            for (int i = 0; i < now.Length; i++) if (Mathf.Abs(now[i].g - empty[i].g) + Mathf.Abs(now[i].b - empty[i].b) > 12) n++;
            share.Add(n);
        }
        double half = share[1] / System.Math.Max(share[0], 1.0);
        sb.AppendLine($"grass that dissolves before 30 m: {share[0]:0} pixels at 10 m, {half:0.00} of them at 27 m, {share[2]:0} pixels at 31 m");
        if (share[0] < 1000 || half < 0.35 || half > 0.65 || share[2] > 0) { errors++; sb.AppendLine("ERROR the dissolve of the grass"); }

        card.SetActive(false);
        var blade = Object.Instantiate(card);
        blade.SetActive(true);
        blade.transform.position = Vector3.zero;
        blade.transform.localScale = Vector3.one;
        AssetDatabase.CreateAsset(material, "Assets/Grass.mat");
        GameObject prefab = PrefabUtility.SaveAsPrefabAsset(blade, "Assets/Grass.prefab");
        Object.DestroyImmediate(blade);
        var data = new TerrainData { heightmapResolution = 33, size = new Vector3(200f, 10f, 200f) };
        data.SetDetailResolution(256, 16);
        data.SetDetailScatterMode(DetailScatterMode.InstanceCountMode);
        data.detailPrototypes = new[] { new DetailPrototype { prototype = prefab, usePrototypeMesh = true, useInstancing = true, renderMode = DetailRenderMode.VertexLit, minWidth = 1f, maxWidth = 1f, minHeight = 1f, maxHeight = 1f, density = 1f, healthyColor = Color.white, dryColor = Color.white } };
        var cells = new int[256, 256];
        for (int y = 0; y < 256; y++) for (int x = 0; x < 256; x++) cells[y, x] = 1;
        data.SetDetailLayer(0, 0, 0, cells);
        Terrain ground = Terrain.CreateTerrainGameObject(data).GetComponent<Terrain>();
        ground.materialTemplate = new Material(Shader.Find("Universal Render Pipeline/Terrain/Lit"));
        ground.detailObjectDistance = 40f;
        cam.transform.SetPositionAndRotation(new Vector3(100f, 6f, 60f), Quaternion.Euler(18f, 0f, 0f));
        var pictures = new List<Color32[]>();
        foreach (float end in new[] { 0f, 40f })
        {
            material.SetFloat("_FadeOut", end);
            for (int i = 0; i < 3; i++) cam.Render();
            pictures.Add(Picture(cam));
        }
        ground.drawTreesAndFoliage = false;
        cam.Render();
        Color32[] bare = Picture(cam);
        Save("askr_bulk_grass", pictures[0], pictures[1]);
        sb.AppendLine($"  Terrain grass: {Difference(pictures[0], bare):0.00} /255 from the bare ground, {Difference(pictures[0], pictures[1]):0.00} changed by the dissolve");
        if (Difference(pictures[0], bare) < 1.0 || Difference(pictures[0], pictures[1]) < 0.05) { errors++; sb.AppendLine("ERROR the Terrain grass"); }
        return errors;
    }

    // 8 x 8 blocks whose mean jumps in one step and stays there: that is a level that switched, not a leaf that moved.
    static int Pops(Color32[] a, Color32[] b, Color32[] c)
    {
        int n = 0;
        for (int y = 0; y + 8 <= BulkH; y += 8)
            for (int x = 0; x + 8 <= BulkW; x += 8)
            {
                int ab = 0, bc = 0;
                for (int j = 0; j < 8; j++)
                    for (int i = 0; i < 8; i++)
                    {
                        int k = (y + j) * BulkW + x + i;
                        ab += b[k].g - a[k].g;
                        bc += c[k].g - b[k].g;
                    }
                if (Mathf.Abs(bc) > 64 * 12 && Mathf.Abs(ab) < 64 * 4) n++;
            }
        return n;
    }

    static Color32[] Picture(Camera cam)
    {
        var shot = new Texture2D(BulkW, BulkH, TextureFormat.RGBA32, false);
        RenderTexture.active = cam.targetTexture;
        shot.ReadPixels(new Rect(0, 0, BulkW, BulkH), 0, 0);
        RenderTexture.active = null;
        var pixels = shot.GetPixels32();
        Object.DestroyImmediate(shot);
        return pixels;
    }

    static double Difference(Color32[] a, Color32[] b)
    {
        long sum = 0;
        for (int i = 0; i < a.Length; i++) sum += Mathf.Abs(a[i].r - b[i].r) + Mathf.Abs(a[i].g - b[i].g) + Mathf.Abs(a[i].b - b[i].b);
        return sum / (3.0 * a.Length);
    }

    static void Save(string name, Color32[] left, Color32[] right)
    {
        var tex = new Texture2D(BulkW * 2, BulkH, TextureFormat.RGB24, false);
        tex.SetPixels32(0, 0, BulkW, BulkH, left);
        tex.SetPixels32(BulkW, 0, BulkW, BulkH, right);
        File.WriteAllBytes(name + ".png", tex.EncodeToPNG());
        Object.DestroyImmediate(tex);
    }
}
