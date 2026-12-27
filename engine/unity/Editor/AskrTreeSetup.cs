// Turns an AskrGarden export folder into a ready prefab: materials on the AskrGarden shaders, texture import
// settings, the LOD Group with the impostor as its last level. It reads <name>_export.json, written beside the model
// by every AskrGarden export.
//
// Runs by itself when an export is imported (switch it off in Preferences > AskrGarden), and by hand from
// Assets > AskrGarden > Set Up Tree (on the model, the json or a folder) and Tools > AskrGarden.
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.RegularExpressions;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering;

namespace AskrGarden.Editor
{
    public static class AskrTreeSetup
    {
        public const string VegetationShader = "AskrGarden/Vegetation";
        public const string ImpostorShader = "AskrGarden/Impostor";
        public const string VegetationGraph = "AskrGarden/Graph/Vegetation";
        public const string ImpostorGraph = "AskrGarden/Graph/Impostor";
        const string AutoKey = "AskrGarden.AutoSetup";
        const string GraphKey = "AskrGarden.UseShaderGraph";
        static readonly Regex LodName = new Regex(@"_LOD(\d+)", RegexOptions.Compiled);
        static readonly string[] ModelExtensions = { ".fbx", ".glb", ".gltf" };
        // Material property -> key of wind.profile in <name>_export.json.
        static readonly (string property, string field)[] WindProfile =
        {
            ("_SwayAmp", "sway_deg"), ("_SwayFreq", "sway_hz"), ("_BranchAmp", "branch_deg"), ("_BranchFreq", "branch_hz"),
            ("_BranchIndependence", "branch_independence"), ("_FlutterAmp", "flutter_m"), ("_FlutterFreq", "flutter_hz"),
            ("_LeafTwist", "twist_m"),
        };

        public static bool AutoSetup
        {
            get => EditorPrefs.GetBool(AutoKey, true);
            set => EditorPrefs.SetBool(AutoKey, value);
        }

        /// The Shader Graph versions (URP Lit and HDRP Lit targets) instead of the hand-written URP shaders. HDRP always
        /// uses them: the hand-written shaders are URP only.
        public static bool UseShaderGraph
        {
            get => EditorPrefs.GetBool(GraphKey, false);
            set => EditorPrefs.SetBool(GraphKey, value);
        }

        static bool IsHdrp
        {
            get
            {
                RenderPipelineAsset asset = GraphicsSettings.currentRenderPipeline;
                return asset != null && asset.GetType().Name.Contains("HDRenderPipeline");
            }
        }

        static string Pick(string handWritten, string graph) => IsHdrp || UseShaderGraph ? graph : handWritten;

        [MenuItem("Assets/AskrGarden/Set Up Tree", false, 2000)]
        static void SetUpSelected()
        {
            var done = new List<string>();
            foreach (string json in SelectedExports())
            {
                GameObject prefab = SetUp(json);
                if (prefab != null) done.Add(AssetDatabase.GetAssetPath(prefab));
            }
            if (done.Count == 0)
                EditorUtility.DisplayDialog("AskrGarden",
                    "No AskrGarden export found in the selection. Select the model, its <name>_export.json or the folder that holds them.", "OK");
            else
                Selection.objects = done.Select(AssetDatabase.LoadAssetAtPath<UnityEngine.Object>).ToArray();
        }

        [MenuItem("Assets/AskrGarden/Set Up Tree", true)]
        static bool SetUpSelectedValid() => SelectedExports().Any();

        [MenuItem("Tools/AskrGarden/Set Up Every Tree In The Project")]
        static void SetUpAll()
        {
            foreach (string guid in AssetDatabase.FindAssets("_export t:TextAsset"))
            {
                string path = AssetDatabase.GUIDToAssetPath(guid);
                if (IsExport(path)) SetUp(path);
            }
        }

        [MenuItem("Tools/AskrGarden/Set Up Trees When They Are Imported")]
        static void ToggleAuto() => AutoSetup = !AutoSetup;

        [MenuItem("Tools/AskrGarden/Set Up Trees When They Are Imported", true)]
        static bool ToggleAutoValid()
        {
            Menu.SetChecked("Tools/AskrGarden/Set Up Trees When They Are Imported", AutoSetup);
            return true;
        }

        [MenuItem("Tools/AskrGarden/Use The Shader Graph Shaders")]
        static void ToggleGraph() => UseShaderGraph = !UseShaderGraph;

        [MenuItem("Tools/AskrGarden/Use The Shader Graph Shaders", true)]
        static bool ToggleGraphValid()
        {
            Menu.SetChecked("Tools/AskrGarden/Use The Shader Graph Shaders", IsHdrp || UseShaderGraph);
            return !IsHdrp;
        }

        [MenuItem("GameObject/AskrGarden/Wind", false, 10)]
        static void CreateWind()
        {
            var go = new GameObject("Askr Wind");
            go.AddComponent<AskrWind>();
            Undo.RegisterCreatedObjectUndo(go, "Create Askr Wind");
            Selection.activeGameObject = go;
        }

        internal static IEnumerable<string> SelectedExports()
        {
            var found = new HashSet<string>();
            foreach (string guid in Selection.assetGUIDs)
            {
                string path = AssetDatabase.GUIDToAssetPath(guid);
                if (AssetDatabase.IsValidFolder(path))
                {
                    foreach (string g in AssetDatabase.FindAssets("_export t:TextAsset", new[] { path }))
                        found.Add(AssetDatabase.GUIDToAssetPath(g));
                }
                else if (path.EndsWith("_export.json", StringComparison.OrdinalIgnoreCase))
                {
                    found.Add(path);
                }
                else
                {
                    string dir = Path.GetDirectoryName(path)?.Replace('\\', '/');
                    string json = dir + "/" + Path.GetFileNameWithoutExtension(path) + "_export.json";
                    if (File.Exists(json)) found.Add(json);
                }
            }
            return found.Where(IsExport);
        }

        public static bool IsExport(string jsonPath)
        {
            if (!jsonPath.EndsWith("_export.json", StringComparison.OrdinalIgnoreCase) || !File.Exists(jsonPath)) return false;
            try
            {
                // the format tag is in the first bytes of the file
                using var reader = new StreamReader(jsonPath);
                var head = new char[256];
                int n = reader.Read(head, 0, head.Length);
                return new string(head, 0, n).Contains("treegen-export");
            }
            catch (IOException)
            {
                return false;
            }
        }

        /// <summary>Set up the tree described by an export json (an asset path). Returns the prefab, or null.</summary>
        public static GameObject SetUp(string jsonPath)
        {
            jsonPath = jsonPath.Replace('\\', '/');
            object root;
            try
            {
                root = AskrJson.Parse(File.ReadAllText(jsonPath));
            }
            catch (Exception e)
            {
                Debug.LogError("AskrGarden: cannot read " + jsonPath + ": " + e.Message);
                return null;
            }
            string name = AskrJson.Str(root, "name");
            string dir = Path.GetDirectoryName(jsonPath)?.Replace('\\', '/') ?? "Assets";
            string modelPath = ModelExtensions.Select(e => dir + "/" + name + e).FirstOrDefault(File.Exists);
            if (string.IsNullOrEmpty(name) || modelPath == null)
            {
                Debug.LogWarning("AskrGarden: " + jsonPath + " has no model beside it (" + name + ".fbx, .glb or .gltf).");
                return null;
            }
            string format = Path.GetExtension(modelPath).TrimStart('.').ToLowerInvariant();
            PrepareModel(modelPath);
            var modelAsset = AssetDatabase.LoadAssetAtPath<GameObject>(modelPath);
            if (modelAsset == null)
            {
                Debug.LogWarning("AskrGarden: " + modelPath + " is not imported as a model. A .glb or .gltf needs a glTF importer package (glTFast or UnityGLTF).");
                return null;
            }

            string materialDir = dir + "/" + name + "_Materials";
            if (!AssetDatabase.IsValidFolder(materialDir)) AssetDatabase.CreateFolder(dir, name + "_Materials");

            var materials = new Dictionary<string, Material>();
            if (AskrJson.Obj(AskrJson.Get(root, "materials")) is Dictionary<string, object> described)
                foreach (KeyValuePair<string, object> entry in described)
                    materials[entry.Key] = VegetationMaterial(root, entry.Key, entry.Value, dir, materialDir, name, format);

            object impostor = AskrJson.Get(root, "impostor");
            Material impostorMaterial = impostor != null ? ImpostorMaterial(root, impostor, dir, materialDir, name) : null;
            string cardName = impostor == null ? null : AskrJson.Str(AskrJson.Get(impostor, "format_meshes"), format, AskrJson.Str(impostor, "mesh"));
            int impostorLod = impostor == null ? -1 : (int)AskrJson.Num(impostor, "lod", -1);

            var instance = (GameObject)PrefabUtility.InstantiatePrefab(modelAsset);
            try
            {
                var levels = new SortedDictionary<int, List<Renderer>>();
                foreach (Renderer renderer in instance.GetComponentsInChildren<Renderer>(true))
                {
                    if (!(renderer is MeshRenderer || renderer is SkinnedMeshRenderer)) continue; // skinned: exported with bones
                    bool isCard = impostorMaterial != null && renderer is MeshRenderer && IsCard(renderer.transform, cardName);
                    if (isCard)
                    {
                        renderer.sharedMaterials = new[] { impostorMaterial };
                        renderer.shadowCastingMode = ShadowCastingMode.On;
                        var filter = renderer.GetComponent<MeshFilter>();
                        filter.sharedMesh = CardMesh(filter.sharedMesh, impostor, materialDir, name);
                    }
                    else
                    {
                        Material[] slots = renderer.sharedMaterials;
                        for (int i = 0; i < slots.Length; i++)
                            if (slots[i] != null && materials.TryGetValue(CleanName(slots[i].name), out Material made)) slots[i] = made;
                        renderer.sharedMaterials = slots;
                    }
                    int level = isCard && impostorLod >= 0 ? impostorLod : LodOf(renderer.transform);
                    if (!levels.TryGetValue(level, out List<Renderer> list)) levels[level] = list = new List<Renderer>();
                    list.Add(renderer);
                }
                BuildLodGroup(instance, levels, root, impostor, impostorLod);

                string prefabPath = dir + "/" + name + "_Tree.prefab";
                GameObject prefab = PrefabUtility.SaveAsPrefabAsset(instance, prefabPath);
                Debug.Log("AskrGarden: set up " + prefabPath + " (" + levels.Count + " LOD levels" + (impostorMaterial != null ? ", impostor" : "") + ").");
                return prefab;
            }
            finally
            {
                UnityEngine.Object.DestroyImmediate(instance);
            }
        }

        // ---- model ------------------------------------------------------------------------------------------------

        static void PrepareModel(string modelPath)
        {
            // Wind pivots live in UV channels: mesh compression would move them.
            if (AssetImporter.GetAtPath(modelPath) is ModelImporter importer && importer.meshCompression != ModelImporterMeshCompression.Off)
            {
                importer.meshCompression = ModelImporterMeshCompression.Off;
                importer.SaveAndReimport();
            }
        }

        static string CleanName(string materialName) => materialName.Replace(" (Instance)", "").Trim();

        static bool IsCard(Transform t, string cardName)
        {
            for (; t != null; t = t.parent)
                if (t.name == cardName || t.name.EndsWith("_Impostor", StringComparison.Ordinal)) return true;
            return false;
        }

        static int LodOf(Transform t)
        {
            for (; t != null; t = t.parent)
            {
                Match m = LodName.Match(t.name);
                if (m.Success) return int.Parse(m.Groups[1].Value);
            }
            return 0;
        }

        // Part of a level's distance where the GPU Resident Drawer dissolves it into the next, as in AskrForest.
        const float LodFadeBand = 0.2f;

        static void BuildLodGroup(GameObject instance, SortedDictionary<int, List<Renderer>> levels, object root, object impostor, int impostorLod)
        {
            if (levels.Count < 2) return;
            // Screen height below which each level hands over to the next one, from the export.
            var sizes = new Dictionary<int, float>();
            if (AskrJson.Arr(AskrJson.Get(root, "lods")) is List<object> lods)
                foreach (object lod in lods)
                    sizes[(int)AskrJson.Num(lod, "index")] = (float)AskrJson.Num(lod, "screen_size", 0.1);
            if (impostor != null && impostorLod >= 0) sizes[impostorLod] = (float)AskrJson.Num(impostor, "screen_size", 0.005);

            LODGroup group = instance.GetComponent<LODGroup>();
            if (group == null) group = instance.AddComponent<LODGroup>();
            var result = new List<LOD>();
            float previous = 1f;
            foreach (KeyValuePair<int, List<Renderer>> level in levels)
            {
                float size = sizes.TryGetValue(level.Key, out float s) ? s : previous * 0.5f;
                size = Mathf.Clamp(Mathf.Min(size, previous * 0.99f), 0.0001f, 0.99f);
                // The timed fade below ignores this width, but the GPU Resident Drawer has no timed fade: it reads only the
                // width, and with 0 the tree pops. This one dissolves over the last fifth of the level's distance.
                float start = size / (1f - LodFadeBand);
                float width = Mathf.Clamp01((start - size) / (previous - size));
                result.Add(new LOD(size, level.Value.ToArray()) { fadeTransitionWidth = width });
                previous = size;
            }
            group.SetLODs(result.ToArray());
            group.fadeMode = LODFadeMode.CrossFade;
            group.animateCrossFading = true;
            group.RecalculateBounds();
        }

        // The card is flat, but the shader turns it to face the camera inside the tree's sphere: give the mesh the
        // sphere's bounds, or Unity culls it while it is still on screen.
        static Mesh CardMesh(Mesh source, object impostor, string materialDir, string name)
        {
            if (source == null) return null;
            string path = materialDir + "/" + name + "_ImpostorCard.asset";
            Mesh mesh = UnityEngine.Object.Instantiate(source);
            mesh.name = name + "_ImpostorCard";
            Vector3 centre = TreeToObject(AskrJson.Nums(impostor, "centre"));
            float radius = (float)AskrJson.Num(impostor, "radius", 1) * 1.05f;
            mesh.bounds = new Bounds(centre, Vector3.one * (2f * radius));
            var existing = AssetDatabase.LoadAssetAtPath<Mesh>(path);
            if (existing != null)
            {
                EditorUtility.CopySerialized(mesh, existing);
                UnityEngine.Object.DestroyImmediate(mesh);
                return existing;
            }
            AssetDatabase.CreateAsset(mesh, path);
            return mesh;
        }

        // Unity's importers mirror X to go from the tree's right-handed space to Unity's left-handed one.
        internal static Vector3 TreeToObject(double[] v) =>
            v.Length >= 3 ? new Vector3(-(float)v[0], (float)v[1], (float)v[2]) : Vector3.zero;

        // ---- materials ----------------------------------------------------------------------------------------------

        static Material LoadOrCreate(string path, string shaderName)
        {
            Shader shader = Shader.Find(shaderName);
            if (shader == null)
            {
                Debug.LogError("AskrGarden: shader '" + shaderName + "' not found. Is the AskrGarden package installed?");
                return null;
            }
            var material = AssetDatabase.LoadAssetAtPath<Material>(path);
            if (material == null)
            {
                material = new Material(shader);
                AssetDatabase.CreateAsset(material, path);
            }
            else if (material.shader != shader)
            {
                material.shader = shader;
            }
            return material;
        }

        // What the pipelines' own material inspectors would set: Shader Graph materials keep their surface options in
        // pipeline properties. URP uses _AlphaClip and _Cull (the names of the hand-written shader, set by the caller);
        // HDRP has its own names and derives keywords and passes in HDMaterial.ValidateMaterial (found by name: this
        // package does not depend on HDRP).
        static void PipelineOptions(Material material, bool cutout, bool doubleSided)
        {
            if (material.HasProperty("_AlphaCutoffEnable")) material.SetFloat("_AlphaCutoffEnable", cutout ? 1f : 0f);
            if (material.HasProperty("_DoubleSidedEnable")) material.SetFloat("_DoubleSidedEnable", doubleSided ? 1f : 0f);
            if (!IsHdrp) return;
            Type hd = Type.GetType("UnityEngine.Rendering.HighDefinition.HDMaterial, Unity.RenderPipelines.HighDefinition.Runtime");
            hd?.GetMethod("ValidateMaterial", new[] { typeof(Material) })?.Invoke(null, new object[] { material });
        }

        static void Toggle(Material material, string property, string keyword, bool on)
        {
            material.SetFloat(property, on ? 1f : 0f);
            if (keyword == null) return;
            if (on) material.EnableKeyword(keyword);
            else material.DisableKeyword(keyword);
        }

        static Material VegetationMaterial(object root, string key, object described, string dir, string materialDir, string name, string format)
        {
            Material material = LoadOrCreate(materialDir + "/" + key + ".mat", Pick(VegetationShader, VegetationGraph));
            if (material == null) return null;

            material.enableInstancing = true; // for AskrForest, which draws these materials themselves
            double[] colour = AskrJson.Nums(described, "base_color_factor");
            if (colour.Length >= 3)
                material.SetColor("_BaseColor", new Color((float)colour[0], (float)colour[1], (float)colour[2], colour.Length > 3 ? (float)colour[3] : 1f));
            bool cutout = AskrJson.Str(described, "alpha_mode") == "mask";
            float cutoff = (float)AskrJson.Num(described, "alpha_cutoff", 0.5);
            Toggle(material, "_AlphaClip", "_ALPHATEST_ON", cutout);
            material.SetFloat("_Cutoff", cutoff);
            if (material.HasProperty("_AlphaToMask")) material.SetFloat("_AlphaToMask", cutout ? 1f : 0f); // smooth leaf edges with MSAA or TAA; no effect without
            bool doubleSided = AskrJson.Bool(described, "double_sided");
            material.SetFloat("_Cull", doubleSided ? (float)CullMode.Off : (float)CullMode.Back);
            material.SetFloat("_Smoothness", 1f - (float)AskrJson.Num(described, "roughness_factor", 0.8));
            material.SetFloat("_Metallic", (float)AskrJson.Num(described, "metallic_factor", 0));
            material.SetFloat("_BumpScale", (float)AskrJson.Num(described, "normal_scale", 1));
            material.SetFloat("_OcclusionStrength", (float)AskrJson.Num(described, "occlusion_strength", 1));
            material.SetFloat("_Translucency", (float)AskrJson.Num(described, "translucency_factor", 0));
            // Neighbours hide most of the sky from a leaf, not from bark.
            bool leaf = cutout || AskrJson.Num(described, "translucency_factor", 0) > 0;
            if (material.HasProperty("_LeafReflection")) material.SetFloat("_LeafReflection", leaf ? 0.25f : 1f);
            material.SetFloat("_TreeHeight", Mathf.Max(0.1f, (float)AskrJson.Num(root, "height_m", 10)));
            material.SetVector("_AxisSign", new Vector4(-1f, 1f, 1f, 0f));
            material.renderQueue = cutout ? (int)RenderQueue.AlphaTest : (int)RenderQueue.Geometry;
            material.SetOverrideTag("RenderType", cutout ? "TransparentCutout" : "Opaque");

            // Texture files of this material, for this model format (each format may pack channels its own way).
            var files = new Dictionary<string, string>();
            if (AskrJson.Arr(AskrJson.Get(root, "textures")) is List<object> textures)
                foreach (object t in textures)
                {
                    if (AskrJson.Str(t, "material") != key) continue;
                    string textureFormat = AskrJson.Str(t, "format", format);
                    bool sameFamily = textureFormat == format || (textureFormat.StartsWith("gl") && format.StartsWith("gl"));
                    string slot = AskrJson.Str(t, "slot");
                    string file = dir + "/" + AskrJson.Str(t, "file");
                    if (File.Exists(file) && (sameFamily || !files.ContainsKey(slot))) files[slot] = file;
                }

            if (files.TryGetValue("base_color", out string basePath))
                material.SetTexture("_BaseMap", ColourTexture(basePath, cutout, cutoff));
            bool hasNormal = files.TryGetValue("normal", out string normalPath);
            Toggle(material, "_NormalMap", "_NORMALMAP", hasNormal);
            if (hasNormal) material.SetTexture("_BumpMap", NormalTexture(normalPath));
            string ormPath = PackOrm(files, materialDir, name + "_" + key);
            Toggle(material, "_OrmMapOn", "_ASKR_ORM", ormPath != null);
            if (ormPath != null) material.SetTexture("_OrmMap", DataTexture(ormPath, true, FilterMode.Trilinear, TextureWrapMode.Repeat, false));

            // The colour that comes out on the far side of a lit leaf (exports from before 2026-12-22 have no such file
            // beside an FBX: the shader then tints the leaf's own colour).
            if (material.HasProperty("_TranslucencyMap"))
            {
                bool hasThrough = files.TryGetValue("translucency", out string throughPath);
                Toggle(material, "_TranslucencyMapOn", "_ASKR_THROUGH", hasThrough);
                if (hasThrough) material.SetTexture("_TranslucencyMap", ColourTexture(throughPath, false, 0f));
            }

            object wind = AskrJson.Get(root, "wind");
            Toggle(material, "_Wind", "_ASKR_WIND", wind != null);
            // How far and how fast this tree moves (exports from before 2026-12-22 have no profile: keep the defaults).
            object profile = AskrJson.Get(wind, "profile");
            if (profile != null)
                foreach ((string property, string field) in WindProfile)
                    if (material.HasProperty(property))
                        material.SetFloat(property, (float)AskrJson.Num(profile, field, material.GetFloat(property)));
            PipelineOptions(material, cutout, doubleSided);
            EditorUtility.SetDirty(material);
            return material;
        }

        static Material ImpostorMaterial(object root, object impostor, string dir, string materialDir, string name)
        {
            Material material = LoadOrCreate(materialDir + "/" + name + "_impostor.mat", Pick(ImpostorShader, ImpostorGraph));
            if (material == null) return null;
            material.enableInstancing = true;
            string prefix = dir + "/" + name + "_Impostor_";
            int padding = (int)AskrJson.Num(impostor, "padding_px", 0);
            int maxMip = (int)AskrJson.Num(impostor, "max_mip", 0);
            bool mips = maxMip > 0 && maxMip <= 8 && padding >= (1 << maxMip) && material.HasProperty("_AtlasMaxMip");
            if (material.HasProperty("_AtlasMaxMip")) material.SetFloat("_AtlasMaxMip", mips ? maxMip : 0);
            float cutoff = material.GetFloat("_Cutoff");
            if (File.Exists(prefix + "BaseColor.png"))
                material.SetTexture("_BaseMap", AtlasTexture(prefix + "BaseColor.png", true, mips, cutoff));
            if (File.Exists(prefix + "NormalDepth.png"))
                material.SetTexture("_NormalDepthMap", AtlasTexture(prefix + "NormalDepth.png", false, mips, cutoff));
            if (File.Exists(prefix + "Strips.png"))
                material.SetTexture("_StripsMap", DataTexture(prefix + "Strips.png", false, FilterMode.Point, TextureWrapMode.Clamp, true));
            else
                Debug.LogWarning("AskrGarden: " + prefix + "Strips.png is missing (export made by an older AskrGarden): the impostor card will not be cut per view. Export again.");

            double[] centre = AskrJson.Nums(impostor, "centre");
            if (centre.Length >= 3) material.SetVector("_Centre", new Vector4((float)centre[0], (float)centre[1], (float)centre[2], 0f));
            material.SetFloat("_Radius", (float)AskrJson.Num(impostor, "radius", 1));
            float radius = (float)AskrJson.Num(impostor, "radius", 1);
            if (material.HasProperty("_CrownRadius"))
                material.SetFloat("_CrownRadius", Mathf.Clamp((float)AskrJson.Num(root, "crown_radius_m", radius), 0.1f * radius, radius));
            if (Mathf.Approximately(material.GetFloat("_Smoothness"), 0.1f)) material.SetFloat("_Smoothness", 0.4f); // the default of older packages
            material.SetFloat("_Grid", (float)AskrJson.Num(impostor, "grid", 8));
            material.SetFloat("_FramePx", (float)AskrJson.Num(impostor, "frame_px", 256));
            material.SetFloat("_Hemi", AskrJson.Str(impostor, "layout", "hemi") == "full" ? 0f : 1f);
            float meshStrips = (float)AskrJson.Num(impostor, "card_strips", 8);
            material.SetFloat("_MeshStrips", meshStrips);
            if (material.GetFloat("_Strips") > meshStrips) material.SetFloat("_Strips", meshStrips);
            material.SetVector("_AxisSign", new Vector4(-1f, 1f, 1f, 0f));
            PipelineOptions(material, true, false);
            EditorUtility.SetDirty(material);
            return material;
        }

        // ---- textures -----------------------------------------------------------------------------------------------

        static Texture2D ColourTexture(string path, bool cutout, float cutoff)
        {
            if (AssetImporter.GetAtPath(path) is TextureImporter importer)
            {
                bool change = !importer.sRGBTexture || importer.mipMapsPreserveCoverage != cutout
                    || (cutout && !Mathf.Approximately(importer.alphaTestReferenceValue, cutoff));
                if (change)
                {
                    importer.sRGBTexture = true;
                    // keep thin leaves from vanishing in the distance: each mip keeps the coverage of the cutoff
                    importer.mipMapsPreserveCoverage = cutout;
                    importer.alphaTestReferenceValue = cutoff;
                    importer.SaveAndReimport();
                }
            }
            return AssetDatabase.LoadAssetAtPath<Texture2D>(path);
        }

        static Texture2D NormalTexture(string path)
        {
            if (AssetImporter.GetAtPath(path) is TextureImporter importer && importer.textureType != TextureImporterType.NormalMap)
            {
                importer.textureType = TextureImporterType.NormalMap;
                importer.SaveAndReimport();
            }
            return AssetDatabase.LoadAssetAtPath<Texture2D>(path);
        }

        // An impostor atlas: mips only for padded exports, clamped, never resized.
        static Texture2D AtlasTexture(string path, bool srgb, bool mips, float cutoff)
        {
            if (AssetImporter.GetAtPath(path) is TextureImporter importer)
            {
                bool change = importer.sRGBTexture != srgb || importer.mipmapEnabled != mips
                    || importer.streamingMipmaps != mips || importer.mipMapsPreserveCoverage != (mips && srgb)
                    || (mips && (importer.filterMode != FilterMode.Trilinear || importer.anisoLevel != 1
                        || importer.mipmapFilter != TextureImporterMipFilter.BoxFilter
                        || (srgb && !Mathf.Approximately(importer.alphaTestReferenceValue, cutoff))))
                    || importer.wrapMode != TextureWrapMode.Clamp
                    || importer.alphaIsTransparency || importer.maxTextureSize < 8192
                    || importer.textureCompression != TextureImporterCompression.CompressedHQ
                    || importer.npotScale != TextureImporterNPOTScale.None;
                if (change)
                {
                    importer.sRGBTexture = srgb;
                    importer.mipmapEnabled = mips;
                    importer.streamingMipmaps = mips;
                    importer.mipMapsPreserveCoverage = mips && srgb;
                    if (mips)
                    {
                        importer.filterMode = FilterMode.Trilinear;
                        importer.anisoLevel = 1;
                        importer.mipmapFilter = TextureImporterMipFilter.BoxFilter;
                        if (srgb) importer.alphaTestReferenceValue = cutoff;
                    }
                    importer.wrapMode = TextureWrapMode.Clamp;
                    importer.alphaIsTransparency = false;
                    importer.maxTextureSize = 8192;
                    importer.textureCompression = TextureImporterCompression.CompressedHQ;
                    importer.npotScale = TextureImporterNPOTScale.None;
                    importer.SaveAndReimport();
                }
            }
            return AssetDatabase.LoadAssetAtPath<Texture2D>(path);
        }

        // Numbers stored in a texture (strip bounds, packed masks): linear; exact values when 'exact' is set.
        static Texture2D DataTexture(string path, bool mips, FilterMode filter, TextureWrapMode wrap, bool exact)
        {
            if (AssetImporter.GetAtPath(path) is TextureImporter importer)
            {
                TextureImporterCompression compression = exact ? TextureImporterCompression.Uncompressed : TextureImporterCompression.Compressed;
                bool change = importer.sRGBTexture || importer.mipmapEnabled != mips || importer.filterMode != filter
                    || importer.wrapMode != wrap || importer.textureCompression != compression
                    || importer.npotScale != TextureImporterNPOTScale.None;
                if (change)
                {
                    importer.sRGBTexture = false;
                    importer.mipmapEnabled = mips;
                    importer.filterMode = filter;
                    importer.wrapMode = wrap;
                    importer.textureCompression = compression;
                    importer.npotScale = TextureImporterNPOTScale.None;
                    importer.SaveAndReimport();
                }
            }
            return AssetDatabase.LoadAssetAtPath<Texture2D>(path);
        }

        // One mask texture for the shader: R occlusion, G roughness, B metallic, from whatever the export has
        // (separate grey maps in FBX exports, a packed metallic-roughness map in glTF ones). Returns its path or null.
        static string PackOrm(Dictionary<string, string> files, string materialDir, string prefix)
        {
            files.TryGetValue("occlusion", out string occlusion);
            files.TryGetValue("roughness", out string roughness);
            files.TryGetValue("metallic", out string metallic);
            files.TryGetValue("metallic_roughness", out string packed);
            if (occlusion == null && roughness == null && metallic == null && packed == null) return null;

            Texture2D o = Load(occlusion), r = Load(roughness), m = Load(metallic), p = Load(packed);
            Texture2D size = r ?? p ?? o ?? m;
            if (size == null) return null;
            int w = size.width, h = size.height;
            var pixels = new Color32[w * h];
            Color32[] po = Resampled(o, w, h), pr = Resampled(r, w, h), pm = Resampled(m, w, h), pp = Resampled(p, w, h);
            for (int i = 0; i < pixels.Length; i++)
            {
                byte ao = po != null ? po[i].r : (byte)255;
                byte rough = pr != null ? pr[i].r : pp != null ? pp[i].g : (byte)255;
                byte metal = pm != null ? pm[i].r : pp != null ? pp[i].b : (byte)0;
                pixels[i] = new Color32(ao, rough, metal, 255);
            }
            var result = new Texture2D(w, h, TextureFormat.RGBA32, false, true);
            result.SetPixels32(pixels);
            string path = materialDir + "/" + prefix + "_ORM.png";
            byte[] png = result.EncodeToPNG();
            foreach (Texture2D t in new[] { o, r, m, p, result })
                if (t != null) UnityEngine.Object.DestroyImmediate(t);
            if (!File.Exists(path) || !File.ReadAllBytes(path).SequenceEqual(png))
            {
                File.WriteAllBytes(path, png);
                AssetDatabase.ImportAsset(path);
            }
            return path;
        }

        // Read the PNG itself, so the result does not depend on the texture's import settings.
        static Texture2D Load(string path)
        {
            if (path == null) return null;
            var texture = new Texture2D(2, 2, TextureFormat.RGBA32, false, true);
            if (texture.LoadImage(File.ReadAllBytes(path))) return texture;
            UnityEngine.Object.DestroyImmediate(texture);
            return null;
        }

        static Color32[] Resampled(Texture2D texture, int w, int h)
        {
            if (texture == null) return null;
            if (texture.width == w && texture.height == h) return texture.GetPixels32();
            var result = new Color32[w * h];
            Color32[] source = texture.GetPixels32();
            for (int y = 0; y < h; y++)
            {
                int sy = y * texture.height / h;
                for (int x = 0; x < w; x++) result[y * w + x] = source[sy * texture.width + x * texture.width / w];
            }
            return result;
        }
    }

    // Sets a tree up as soon as its export lands in the project.
    sealed class AskrExportPostprocessor : AssetPostprocessor
    {
        static readonly HashSet<string> Pending = new HashSet<string>();

        static void OnPostprocessAllAssets(string[] imported, string[] deleted, string[] moved, string[] movedFrom)
        {
            if (!AskrTreeSetup.AutoSetup) return;
            foreach (string path in imported)
                if (AskrTreeSetup.IsExport(path)) Pending.Add(path);
            if (Pending.Count == 0) return;
            // after this import batch: the model and its textures beside the json are imported in the same batch
            EditorApplication.delayCall -= Flush;
            EditorApplication.delayCall += Flush;
        }

        static void Flush()
        {
            string[] todo = Pending.ToArray();
            Pending.Clear();
            foreach (string json in todo) AskrTreeSetup.SetUp(json);
        }
    }
}
