// Draws the trees of Terrains and of parent objects in bulk, with levels of detail around each camera.
//
// The trees stay ordinary trees: painted on a Terrain, or objects with a LOD Group below a parent. While this component is
// on, their own renderers are silent (Force Rendering Off, which is never saved) and the Terrains do not draw their trees;
// this component draws them all. One call draws up to 1023 trees, where a Terrain makes one call per tree.
//
// Levels: a tree draws LOD0 up to lodDistances[0], LOD1 up to lodDistances[1] and so on, and its last level (the impostor of
// an AskrGarden tree) beyond. Before each distance there is a band where both levels draw and one dissolves into the other,
// pixel by pixel (Shaders/AskrFade.hlsl): no popping, and no cost for the finer level past its distance. The shadows come
// from lighter proxies, which dissolve the same way.
//
// Two ways to draw, same picture:
//  - Graphics card (AskrForest.Gpu.cs): one AskrGpuForest per tree model picks the levels in a compute shader. The script
//    costs next to nothing. Needs URP, the AskrGarden/Vegetation and AskrGarden/Impostor shaders and compute shaders.
//  - Instancing (this file): works in every render pipeline and with any shader that supports instancing. Trees are kept in
//    square cells, far cells merged into blocks whose matrices are ready made; only the cells that touch the last distance
//    pick a level tree by tree.
//
// Grown out of the forest renderer of a real scene with 47 000 trees; what was tried there and why it went:
//  - unity_LODFade cannot be set for instanced draws: the shader read what the last drawn object had left there and whole
//    trees flashed;
//  - fading by raising the alpha cutoff still pops: the alpha of a leaf card is nearly flat, and bark has none;
//  - a band around the distance, and not before it, draws the finer level on a fifth more ground.
using System;
using System.Collections.Generic;
using Unity.Profiling;
using UnityEngine;
using UnityEngine.Rendering;

namespace AskrGarden
{
    [ExecuteAlways, DisallowMultipleComponent, AddComponentMenu("AskrGarden/Askr Forest")]
    public sealed partial class AskrForest : MonoBehaviour
    {
        const int MaxPerCall = 1023;

        // ---- where the trees are ------------------------------------------------------------------------------------
        [Tooltip("Terrains whose painted trees this component draws in place of the Terrain. The trees stay on the Terrain, " +
                 "editable as usual.")]
        public Terrain[] terrains = Array.Empty<Terrain>();
        [Tooltip("Parent objects with trees below them (objects with a LOD Group and AskrGarden materials; anything else is " +
                 "left alone). Place, move and delete those trees as usual.")]
        public Transform[] groups = Array.Empty<Transform>();
        [Tooltip("Editor only: reads the trees again a moment after they change (added, moved, deleted, painted, another " +
                 "material). Off: use the Rebuild button.")]
        public bool autoRebuild = true;

        public enum DrawMode { Automatic, Instancing }
        [Tooltip("Automatic: the graphics card picks the levels where it can (URP with the AskrGarden shaders), else plain " +
                 "instancing. Instancing: always plain instancing.")]
        public DrawMode drawWith = DrawMode.Automatic;
        [Tooltip("Shaders/AskrForest.compute of the package. Empty: plain instancing.")]
        public ComputeShader culling;

        // ---- levels of detail ---------------------------------------------------------------------------------------
        [Tooltip("Distance from the camera (m) where each level ends, for a tree of Reference Size: LOD0 up to the first value, " +
                 "LOD1 up to the second, and so on; beyond the last one the last level (the impostor). Larger values: sharper " +
                 "far trees, more triangles.")]
        public float[] lodDistances = { 40f, 80f, 140f };
        [Tooltip("Height (m) of the tree the distances are written for. Smaller models switch closer and larger ones farther, " +
                 "between 0.3x and 1.25x, as with the screen size of a LOD Group.")]
        [Min(1f)] public float referenceSize = 15f;
        [Tooltip("Width of the dissolve between two levels, as a part of each distance: with 0.2 and 40 m, LOD0 starts to " +
                 "dissolve at 32 m and is gone at 40 m. 0: the level switches in one frame (it pops).")]
        [Range(0f, 0.4f)] public float crossFadeBand = 0.2f;
        [Tooltip("Moves the dots of the dissolve every frame on cameras with temporal anti-aliasing (TAA), which blends them " +
                 "into a smooth fade and into soft leaf edges. Other cameras always get still dots: moving ones would flicker.")]
        public bool animateFadeNoise = true;

        // ---- shadows and light --------------------------------------------------------------------------------------
        [Tooltip("Trees closer than this (m) cast shadows. Match the shadow distance of the render pipeline.")]
        [Min(0f)] public float shadowDistance = 150f;
        [Tooltip("How trees read light probes (plain instancing only). Off is much cheaper: Blend Probes looks them up for " +
                 "each tree in each frame.")]
        public LightProbeUsage lightProbes = LightProbeUsage.Off;

        // ---- reach and grouping -------------------------------------------------------------------------------------
        [Tooltip("Trees farther than this (m) are not drawn at all. The camera's far plane also stops them.")]
        [Min(10f)] public float maxDistance = 5000f;
        [Tooltip("Side (m) of the square cells the trees are kept in. Smaller: finer culling, more work per frame.")]
        [Min(20f)] public float cellSize = 160f;
        [Tooltip("Far away, cells are merged into blocks of this many cells per side, drawn with one call per model and material.")]
        [Min(1)] public int blockCells = 4;

        const float MinScale = 0.3f, MaxScale = 1.25f;
        static readonly int FadeId = Shader.PropertyToID("_AskrFade"), FadeColorId = Shader.PropertyToID("_AskrFadeColor");
        static readonly ProfilerMarker DrawMarker = new ProfilerMarker("AskrForest.Draw");
        static readonly ProfilerMarker RebuildMarker = new ProfilerMarker("AskrForest.Rebuild");

        /// <summary>Every enabled AskrForest.</summary>
        public static IReadOnlyList<AskrForest> Active => active;
        static readonly List<AskrForest> active = new List<AskrForest>();

        struct Part
        {
            public Mesh mesh;
            public int submesh;
            public Material material;
            public Matrix4x4 local;
            public bool identity;
        }

        // One tree model. Ring k around the camera shows level chain[k] and ends edges[k] metres away, for a tree of scale 1;
        // the last ring has no end. shadowChain: the level whose mesh casts the shadow in each ring:
        // a lighter one, except for the closest trees, where a coarser trunk would shade the one that is seen.
        sealed class Model
        {
            public string name;
            public float size, reach; // height, and how far the distances are scaled for it
            public Part[][] lods;
            public long[] triangles;
            public bool impostor;   // the last level is an AskrGarden impostor
            public bool fades;      // every material can dissolve
            public int[] chain, shadowChain;
            public float[] edges;
            public MaterialPropertyBlock[] look, shadowLook; // per level: its dissolve range (and debug colour)
            public MaterialPropertyBlock mirrorLook;         // the coarsest mesh in a reflection lasts up to the last distance
        }

        sealed class Cell
        {
            public Bounds bounds;
            public float maxScale;
            public List<Matrix4x4>[] trees;  // per model
            public Matrix4x4[][][] last;     // per model and part of its last level, ready to draw
        }

        sealed class Block
        {
            public Bounds bounds;
            public float maxScale;
            public readonly List<Cell> cells = new List<Cell>();
            public Matrix4x4[][][] last;
        }

        readonly List<Model> models = new List<Model>();
        readonly List<Cell> cells = new List<Cell>();
        readonly List<Block> blocks = new List<Block>();
        readonly List<Renderer> hidden = new List<Renderer>();
        readonly List<Material> copies = new List<Material>(); // of materials without instancing
        readonly List<Terrain> silent = new List<Terrain>();
        readonly Plane[] planes = new Plane[6];
        List<Matrix4x4>[][][] near, shadowNear; // per model, level and part: this frame's trees around the camera
        float rangesKey = float.NaN;

        /// <summary>Trees found by the last Rebuild.</summary>
        public int TreeCount { get; private set; }

        void OnEnable()
        {
            active.Add(this);
            Rebuild();
            RenderPipelineManager.beginContextRendering += DrawAll;
            WatchEditor(true);
        }

        void OnDisable()
        {
            active.Remove(this);
            RenderPipelineManager.beginContextRendering -= DrawAll;
            WatchEditor(false);
            Clear();
        }

        void Clear()
        {
            ReleaseStands();
            foreach (Renderer r in hidden) if (r) r.forceRenderingOff = false;
            hidden.Clear();
            foreach (Terrain t in silent) if (t) DrawTerrainTrees(t, true);
            silent.Clear();
            foreach (Material m in copies)
                if (Application.isPlaying) Destroy(m); else DestroyImmediate(m);
            copies.Clear();
            sources.Clear();
            withoutInstancing.Clear();
            models.Clear();
            cells.Clear();
            blocks.Clear();
            near = shadowNear = null;
            TreeCount = 0;
        }

        // The flag of the Editor's own views is not saved with the scene, unlike the tree distance; in a player nothing is.
        static void DrawTerrainTrees(Terrain terrain, bool on)
        {
            terrain.editorRenderFlags = on ? terrain.editorRenderFlags | TerrainRenderFlags.Trees : terrain.editorRenderFlags & ~TerrainRenderFlags.Trees;
        }

        // ---- reading the trees --------------------------------------------------------------------------------------

        /// <summary>Reads the trees again. Call it from a script after adding, moving or removing trees while the game runs.</summary>
        [ContextMenu("Rebuild")]
        public void Rebuild()
        {
            using (RebuildMarker.Auto()) Read();
        }

        void Read()
        {
            Clear();
            var byMesh = new Dictionary<Makeup, int>();
            var byKey = new Dictionary<Vector2Int, Cell>();
            bool draws = GraphicsSettings.currentRenderPipeline;
            if (!draws) Debug.LogWarning("AskrForest draws in URP and HDRP only: the trees keep their own renderers.", this);
            foreach (Terrain terrain in draws && terrains != null ? terrains : Array.Empty<Terrain>())
            {
                if (!terrain || !terrain.isActiveAndEnabled || !terrain.terrainData || silent.Contains(terrain) || !terrain.drawTreesAndFoliage) continue;
                if (Taken(terrain))
                {
                    Debug.LogWarning("AskrForest: another Askr Forest already draws the trees of " + terrain.name + ".", this);
                    continue;
                }
                TreePrototype[] prototypes = terrain.terrainData.treePrototypes;
                TreeInstance[] trees = terrain.terrainData.treeInstances;
                if (trees.Length == 0) continue;
                var map = new int[prototypes.Length];
                bool all = true;
                for (int i = 0; i < map.Length; i++)
                {
                    map[i] = prototypes[i].prefab ? ModelOf(prototypes[i].prefab.transform, byMesh, false) : -1;
                    all &= map[i] >= 0;
                }
                if (!all)
                {
                    // The Terrain draws all of its trees or none of them.
                    Debug.LogWarning("AskrForest: " + terrain.name + " has a tree model that cannot be drawn in bulk (a missing prefab, a Tree Creator tree, or in a build a material with GPU Instancing off): this Terrain keeps drawing its own trees.", terrain);
                    continue;
                }
                Vector3 origin = terrain.transform.position, size = terrain.terrainData.size;
                foreach (TreeInstance tree in trees)
                    Add(byKey, map[tree.prototypeIndex], Matrix4x4.TRS(origin + Vector3.Scale(tree.position, size),
                        Quaternion.Euler(0f, tree.rotation * Mathf.Rad2Deg, 0f), new Vector3(tree.widthScale, tree.heightScale, tree.widthScale)));
                DrawTerrainTrees(terrain, false);
                silent.Add(terrain);
            }

            var taken = new HashSet<LODGroup>();
            foreach (Transform parent in draws && groups != null ? groups : Array.Empty<Transform>())
            {
                if (!parent) continue;
                foreach (LODGroup tree in parent.GetComponentsInChildren<LODGroup>(false))
                {
                    if (!tree.enabled || !taken.Add(tree)) continue;
                    if (IsHidden(tree)) continue; // another Askr Forest draws it
                    int model = ModelOf(tree.transform, byMesh, true);
                    if (model < 0) continue;
                    Add(byKey, model, tree.transform.localToWorldMatrix);
                    foreach (LOD lod in tree.GetLODs())
                        foreach (Renderer r in lod.renderers)
                            if (r && !r.forceRenderingOff) { r.forceRenderingOff = true; hidden.Add(r); }
                }
            }

            foreach (Cell cell in byKey.Values)
            {
                Grow(cell);
                cell.last = LastLevel(new List<Cell> { cell });
                cells.Add(cell);
            }
            MakeBlocks(byKey);
            groundHeight = MedianBase();
            Ranges();
            near = Buckets();
            shadowNear = Buckets();
            RememberState();
        }

        bool Taken(Terrain terrain)
        {
            foreach (AskrForest other in active) if (other != this && other.silent.Contains(terrain)) return true;
            return false;
        }

        static bool IsHidden(LODGroup tree)
        {
            foreach (LOD lod in tree.GetLODs())
                foreach (Renderer r in lod.renderers) if (r) return r.forceRenderingOff;
            return false;
        }

        // What a tree is made of: the meshes and materials of every level. A prefab and its copies in the scene share them; the
        // same mesh with other materials (an autumn variant) is another model.
        readonly struct Makeup : IEquatable<Makeup>
        {
            readonly UnityEngine.Object[] parts;
            readonly int hash;

            public Makeup(List<UnityEngine.Object> of)
            {
                parts = of.ToArray();
                hash = 17;
                foreach (UnityEngine.Object o in parts) hash = unchecked(hash * 31 + (o ? o.GetHashCode() : 0));
            }

            public bool Equals(Makeup other)
            {
                if (hash != other.hash || parts.Length != other.parts.Length) return false;
                for (int i = 0; i < parts.Length; i++) if (parts[i] != other.parts[i]) return false;
                return true;
            }

            public override bool Equals(object other) => other is Makeup made && Equals(made);
            public override int GetHashCode() => hash;
        }

        static readonly List<UnityEngine.Object> lookParts = new List<UnityEngine.Object>();
        static readonly List<Material> lookMaterials = new List<Material>();

        static Makeup MakeupOf(Renderer[][] levels)
        {
            lookParts.Clear();
            foreach (Renderer[] level in levels)
            {
                lookParts.Add(null); // where a level begins
                foreach (Renderer r in level)
                {
                    if (!Shown(r, out MeshFilter filter)) continue;
                    lookParts.Add(filter.sharedMesh);
                    r.GetSharedMaterials(lookMaterials);
                    lookParts.AddRange(lookMaterials);
                }
            }
            return new Makeup(lookParts);
        }

        // A renderer that is switched off, or that sits on an object that is, belongs to the tree but not to its picture.
        static bool Shown(Renderer r, out MeshFilter filter)
        {
            filter = null;
            return r is MeshRenderer && r.enabled && r.gameObject.activeSelf && r.TryGetComponent(out filter) && filter.sharedMesh;
        }

        // One model per tree (see Makeup).
        int ModelOf(Transform root, Dictionary<Makeup, int> byMesh, bool askrOnly)
        {
            Renderer[][] levels;
            float size;
            if (root.TryGetComponent(out LODGroup group))
            {
                LOD[] lods = group.GetLODs();
                levels = new Renderer[lods.Length][];
                for (int i = 0; i < lods.Length; i++) levels[i] = lods[i].renderers;
                size = group.size;
            }
            else
            {
                levels = new Renderer[][] { root.GetComponentsInChildren<MeshRenderer>(true) };
                size = 0f;
            }
            Makeup key = MakeupOf(levels);
            if (byMesh.TryGetValue(key, out int index)) return index;

            var model = new Model { name = root.name, fades = true };
            var parts = new List<Part[]>();
            foreach (Renderer[] level in levels)
            {
                Part[] found = Parts(root, level);
                if (found.Length > 0) parts.Add(found);
            }
            if (parts.Count == 0) return byMesh[key] = -1;
            foreach (Part[] level in parts)
                foreach (Part part in level) model.fades &= part.material.HasProperty(FadeId);
            if (askrOnly && !model.fades) return byMesh[key] = -1; // a prop, not a tree of ours: it keeps its own renderer
            if (!CanInstance(root, parts)) return byMesh[key] = -1;
            model.lods = parts.ToArray();
            for (int l = 0; l < parts.Count; l++)
                for (int i = 0; i < parts[l].Length; i++) model.lods[l][i].material = Instanced(parts[l][i].material);
            Part last = model.lods[parts.Count - 1][0];
            model.impostor = parts.Count > 1 && last.material.HasProperty("_NormalDepthMap");
            if (size <= 0f)
                foreach (Part part in model.lods[0]) size = Mathf.Max(size, (part.local.MultiplyPoint3x4(part.mesh.bounds.max) - part.local.MultiplyPoint3x4(part.mesh.bounds.min)).magnitude);
            model.size = size;
            model.reach = Mathf.Clamp(size / Mathf.Max(1f, referenceSize), MinScale, MaxScale);
            model.triangles = new long[parts.Count];
            for (int l = 0; l < parts.Count; l++)
                foreach (Part part in model.lods[l]) model.triangles[l] += part.mesh.GetIndexCount(part.submesh) / 3;
            int copy = model.name.LastIndexOf(" (", StringComparison.Ordinal); // "oak (12)"
            if (copy > 0 && model.name.EndsWith(")")) model.name = model.name.Substring(0, copy);
            models.Add(model);
            return byMesh[key] = models.Count - 1;
        }

        /// <summary>Materials of the trees without GPU Instancing. The Editor draws them, but a build has no shader variant for them.</summary>
        public IReadOnlyCollection<Material> WithoutInstancing => withoutInstancing;
        readonly HashSet<Material> withoutInstancing = new HashSet<Material>();

        // A build keeps the instanced variants of a shader only for materials that have GPU Instancing on. Without them the trees
        // would be gone, so there such a tree keeps its own renderer.
        bool CanInstance(Transform root, List<Part[]> levels)
        {
            string names = "";
            foreach (Part[] level in levels)
                foreach (Part part in level)
                    if (!part.material.enableInstancing && withoutInstancing.Add(part.material)) names += (names == "" ? "" : ", ") + part.material.name;
            bool all = true;
            foreach (Part[] level in levels) foreach (Part part in level) all &= part.material.enableInstancing;
            if (names != "")
                Debug.LogWarning("AskrForest: turn on GPU Instancing in the materials of " + root.name + " (" + names + "). " + (Application.isEditor
                    ? "They are drawn in bulk here, but not in a build. The Inspector of Askr Forest has a button for it." : "Until then these trees are drawn one by one."), this);
            return all || Application.isEditor;
        }

        static Part[] Parts(Transform root, Renderer[] renderers)
        {
            var parts = new List<Part>();
            foreach (Renderer r in renderers)
            {
                if (!Shown(r, out MeshFilter filter)) continue;
                Matrix4x4 local = root.worldToLocalMatrix * r.transform.localToWorldMatrix;
                bool same = Same(local, Matrix4x4.identity);
                Material[] materials = r.sharedMaterials;
                for (int s = 0; s < filter.sharedMesh.subMeshCount && materials.Length > 0; s++)
                {
                    Material material = materials[Mathf.Min(s, materials.Length - 1)];
                    if (material) parts.Add(new Part { mesh = filter.sharedMesh, submesh = s, material = material, local = local, identity = same });
                }
            }
            return parts.ToArray();
        }

        static bool Same(Matrix4x4 a, Matrix4x4 b)
        {
            for (int i = 0; i < 16; i++) if (Mathf.Abs(a[i] - b[i]) > 1e-4f) return false;
            return true;
        }

        // The materials themselves are drawn, so an edit shows at once. One without instancing needs a copy that has it.
        Material Instanced(Material material)
        {
            if (material.enableInstancing) return material;
            foreach (Material known in copies) if (known.name == material.name + CopySuffix && sources[known] == material) return known;
            var copy = new Material(material) { name = material.name + CopySuffix, enableInstancing = true, hideFlags = HideFlags.DontSave };
            copies.Add(copy);
            sources[copy] = material;
            return copy;
        }

        const string CopySuffix = " (instanced)";
        readonly Dictionary<Material, Material> sources = new Dictionary<Material, Material>();

        void Add(Dictionary<Vector2Int, Cell> byKey, int model, Matrix4x4 tree)
        {
            Vector3 position = tree.GetColumn(3);
            float scale = ScaleOf(tree);
            if (!(scale > 0f)) return;
            var key = new Vector2Int(Mathf.FloorToInt(position.x / cellSize), Mathf.FloorToInt(position.z / cellSize));
            if (!byKey.TryGetValue(key, out Cell cell))
                byKey.Add(key, cell = new Cell { trees = Array.Empty<List<Matrix4x4>>(), bounds = new Bounds(position, Vector3.zero) });
            Grow(cell);
            cell.trees[model].Add(tree);
            cell.maxScale = Mathf.Max(cell.maxScale, scale);
            float s = models[model].size * scale; // the size of a LOD Group is about the longest side of the tree
            Vector3 up = ((Vector3)tree.GetColumn(1)).normalized;
            cell.bounds.Encapsulate(new Bounds(position + up * (s * 0.5f), new Vector3(s, s, s)));
            TreeCount++;
        }

        void Grow(Cell cell)
        {
            int had = cell.trees.Length;
            if (had >= models.Count) return;
            Array.Resize(ref cell.trees, models.Count);
            for (int i = had; i < models.Count; i++) cell.trees[i] = new List<Matrix4x4>();
        }

        /// <summary>The length of the longest axis, as in the shader (AskrMatrixScale).</summary>
        static float ScaleOf(Matrix4x4 m) => Mathf.Sqrt(Mathf.Max(m.m00 * m.m00 + m.m10 * m.m10 + m.m20 * m.m20,
            Mathf.Max(m.m01 * m.m01 + m.m11 * m.m11 + m.m21 * m.m21, m.m02 * m.m02 + m.m12 * m.m12 + m.m22 * m.m22)));

        Matrix4x4[][][] LastLevel(List<Cell> from)
        {
            var all = new Matrix4x4[models.Count][][];
            for (int p = 0; p < all.Length; p++)
            {
                Part[] parts = models[p].lods[models[p].lods.Length - 1];
                all[p] = new Matrix4x4[parts.Length][];
                int count = 0;
                foreach (Cell cell in from) count += cell.trees[p].Count;
                for (int i = 0; i < parts.Length; i++)
                {
                    var list = all[p][i] = new Matrix4x4[count];
                    int n = 0;
                    foreach (Cell cell in from)
                        foreach (Matrix4x4 tree in cell.trees[p]) list[n++] = parts[i].identity ? tree : tree * parts[i].local;
                }
            }
            return all;
        }

        void MakeBlocks(Dictionary<Vector2Int, Cell> byKey)
        {
            var byBlock = new Dictionary<Vector2Int, Block>();
            float n = Mathf.Max(1, blockCells);
            foreach (KeyValuePair<Vector2Int, Cell> pair in byKey)
            {
                var key = new Vector2Int(Mathf.FloorToInt(pair.Key.x / n), Mathf.FloorToInt(pair.Key.y / n));
                if (!byBlock.TryGetValue(key, out Block block))
                {
                    byBlock.Add(key, block = new Block { bounds = pair.Value.bounds });
                    blocks.Add(block);
                }
                block.bounds.Encapsulate(pair.Value.bounds);
                block.maxScale = Mathf.Max(block.maxScale, pair.Value.maxScale);
                block.cells.Add(pair.Value);
            }
            foreach (Block block in blocks) block.last = LastLevel(block.cells);
        }

        List<Matrix4x4>[][][] Buckets()
        {
            var buckets = new List<Matrix4x4>[models.Count][][];
            for (int p = 0; p < buckets.Length; p++)
            {
                buckets[p] = new List<Matrix4x4>[models[p].lods.Length][];
                for (int l = 0; l < buckets[p].Length; l++)
                {
                    buckets[p][l] = new List<Matrix4x4>[models[p].lods[l].Length];
                    for (int i = 0; i < buckets[p][l].Length; i++) buckets[p][l][i] = new List<Matrix4x4>();
                }
            }
            return buckets;
        }

        float MedianBase()
        {
            var heights = new List<float>(TreeCount);
            foreach (Cell cell in cells)
                foreach (List<Matrix4x4> trees in cell.trees)
                    foreach (Matrix4x4 tree in trees) heights.Add(tree.m13);
            if (heights.Count == 0) return transform.position.y;
            heights.Sort();
            return heights[heights.Count / 2];
        }

        // ---- distances ----------------------------------------------------------------------------------------------

        float RangesKey()
        {
            float key = crossFadeBand * 7919f + (int)debugView * 104729f;
            if (lodDistances != null) foreach (float d in lodDistances) key = key * 31f + d;
            return key;
        }

        // The rings of each model and the dissolve range of each of its levels. The shadow proxies are one level coarser, so
        // theirs begin and end elsewhere, and one level can last two rings.
        void Ranges()
        {
            rangesKey = RangesKey();
            int given = lodDistances == null ? 0 : lodDistances.Length;
            foreach (Model model in models)
            {
                int last = model.lods.Length - 1, rings = Mathf.Min(last, given);
                if (model.edges != null && model.edges.Length != rings) ReleaseStands(); // made for another number of levels
                model.chain = new int[rings + 1];
                model.shadowChain = new int[rings + 1];
                model.edges = new float[rings];
                for (int k = 0; k < rings; k++)
                {
                    model.chain[k] = k;
                    model.edges[k] = Mathf.Max(lodDistances[k], k > 0 ? lodDistances[k - 1] : 0f) * model.reach;
                    if (k > 0) model.edges[k] = Mathf.Max(model.edges[k], model.edges[k - 1]);
                }
                model.chain[rings] = last;
                int coarsest = model.impostor ? last - 1 : last;
                for (int k = 0; k <= rings; k++)
                {
                    int lod = model.chain[k];
                    model.shadowChain[k] = k > 0 && lod < coarsest ? lod + 1 : lod;
                }
                model.look = Looks(model, model.chain, true);
                model.shadowLook = Looks(model, model.shadowChain, false);
                model.mirrorLook = Look(0f, rings > 0 ? model.edges[rings - 1] : 0f, model, Mathf.Max(0, coarsest), true);
            }
        }

        MaterialPropertyBlock[] Looks(Model model, int[] chain, bool debug)
        {
            var looks = new MaterialPropertyBlock[model.lods.Length];
            int rings = model.edges.Length;
            for (int first = 0; first <= rings;)
            {
                int end = first;
                while (end < rings && chain[end + 1] == chain[first]) end++;
                looks[chain[first]] = Look(first > 0 ? model.edges[first - 1] : 0f, end < rings ? model.edges[end] : 0f, model, chain[first], debug);
                first = end + 1;
            }
            return looks;
        }

        MaterialPropertyBlock Look(float start, float end, Model model, int lod, bool debug)
        {
            var block = new MaterialPropertyBlock();
            block.SetVector(FadeId, Fades(model) ? AskrForestMath.Range(start, end, 1f - crossFadeBand) : Vector4.zero);
            block.SetVector(FadeColorId, debug ? DebugColor(model, lod) : Color.clear);
            return block;
        }

        bool Fades(Model model) => model.fades && crossFadeBand > 0f;

        // ---- drawing ------------------------------------------------------------------------------------------------

        // Before any camera of the frame is culled: beginCameraRendering is too late to queue draws for its camera.
        void DrawAll(ScriptableRenderContext context, List<Camera> cameras)
        {
            RebuildWhenDue();
            if (cells.Count == 0) return;
            if (rangesKey != RangesKey()) Ranges();
            SyncCopies();
            Camera watched = DebugCameraResolved;
            foreach (Camera camera in cameras)
            {
                if (!camera || camera.cameraType == CameraType.Preview || (camera.cullingMask & 1 << gameObject.layer) == 0) continue;
                stats = camera == watched ? LastStats : null;
                stats?.Reset(camera, RingCount + 1);
                using (DrawMarker.Auto())
                    if (DrawOnCard(camera)) { if (stats != null) stats.onCard = true; }
                    else Draw(camera);
                stats = null;
            }
        }

        bool anyNear;
        Bounds nearBounds;

        void Draw(Camera camera)
        {
            bool mirror = camera.cameraType == CameraType.Reflection;
            GeometryUtility.CalculateFrustumPlanes(camera, planes);
            Vector3 eye = camera.transform.position;
            float circle = RingCount > 0 ? Mathf.Max(lodDistances) * MaxScale : 0f; // the farthest any model changes level, at scale 1
            float far = Mathf.Min(maxDistance, camera.farClipPlane), far2 = far * far;
            float shadow2 = mirror ? 0f : shadowDistance * shadowDistance;
            anyNear = false;
            foreach (Block block in blocks)
            {
                float d2 = block.bounds.SqrDistance(eye);
                if (d2 > far2) continue;
                float reach = circle * block.maxScale;
                if (d2 < reach * reach || d2 < shadow2)
                {
                    foreach (Cell cell in block.cells) DrawCell(camera, cell, eye, circle, far2, shadow2, mirror);
                    continue;
                }
                if (!GeometryUtility.TestPlanesAABB(planes, block.bounds)) continue;
                if (stats != null) stats.blocks++;
                DrawLast(camera, block.last, block.bounds, false);
            }
            if (!anyNear) return;

            for (int p = 0; p < near.Length; p++)
            {
                Model model = models[p];
                int coarsest = model.impostor ? model.lods.Length - 2 : model.lods.Length - 1;
                for (int l = 0; l < near[p].Length; l++)
                {
                    if (stats != null) CountNear(p, l);
                    MaterialPropertyBlock look = mirror && l == coarsest ? model.mirrorLook : model.look[l];
                    for (int i = 0; i < near[p][l].Length; i++)
                    {
                        Submit(camera, model.lods[l][i], look, nearBounds, ShadowCastingMode.Off, near[p][l][i]);
                        Submit(camera, model.lods[l][i], model.shadowLook[l], nearBounds, ShadowCastingMode.ShadowsOnly, shadowNear[p][l][i]);
                    }
                }
            }
        }

        void DrawCell(Camera camera, Cell cell, Vector3 eye, float circle, float far2, float shadow2, bool mirror)
        {
            float d2 = cell.bounds.SqrDistance(eye);
            if (d2 > far2) return;
            // A cell that can throw a shadow into the picture is left to Unity's own culling, per camera and per cascade.
            bool shadows = d2 < shadow2;
            if (!shadows && !GeometryUtility.TestPlanesAABB(planes, cell.bounds)) return;
            float reach = circle * cell.maxScale;
            if (d2 >= reach * reach)
            {
                if (stats != null) stats.cells++;
                DrawLast(camera, cell.last, cell.bounds, shadows);
                return;
            }
            if (stats != null) stats.cellsPerTree++;
            PickLevels(cell, eye, mirror, shadows);
            if (anyNear) nearBounds.Encapsulate(cell.bounds); else { nearBounds = cell.bounds; anyNear = true; }
        }

        void DrawLast(Camera camera, Matrix4x4[][][] last, Bounds bounds, bool shadows)
        {
            for (int p = 0; p < last.Length; p++)
            {
                Model model = models[p];
                int level = model.lods.Length - 1;
                if (stats != null && last[p][0].Length > 0)
                {
                    stats.trees[RingCount] += last[p][0].Length;
                    stats.triangles[RingCount] += last[p][0].Length * model.triangles[level];
                }
                for (int i = 0; i < last[p].Length; i++)
                {
                    Matrix4x4[] list = last[p][i];
                    if (list.Length == 0) continue;
                    RenderParams look = Params(camera, model.lods[level][i], model.look[level], bounds, shadows ? ShadowCastingMode.On : ShadowCastingMode.Off);
                    for (int start = 0; start < list.Length; start += MaxPerCall)
                        Graphics.RenderMeshInstanced(look, model.lods[level][i].mesh, model.lods[level][i].submesh, list, Mathf.Min(MaxPerCall, list.Length - start), start);
                    if (stats != null) stats.calls += (list.Length + MaxPerCall - 1) / MaxPerCall;
                }
            }
        }

        // Puts each tree of the cell into the bucket of its level; inside a band also into the bucket of the next one.
        void PickLevels(Cell cell, Vector3 eye, bool mirror, bool shadows)
        {
            for (int p = 0; p < cell.trees.Length; p++)
            {
                List<Matrix4x4> trees = cell.trees[p];
                if (trees.Count == 0) continue;
                Model model = models[p];
                int rings = model.edges.Length, lastLevel = model.lods.Length - 1;
                int coarsest = model.impostor ? lastLevel - 1 : lastLevel;
                float end = rings > 0 ? model.edges[rings - 1] : 0f, inside = Fades(model) ? 1f - crossFadeBand : 1f;
                Matrix4x4[][] ready = cell.last[p];
                List<Matrix4x4>[] farther = near[p][lastLevel], fartherShadow = shadowNear[p][lastLevel];
                for (int k = 0; k < trees.Count; k++)
                {
                    Matrix4x4 tree = trees[k];
                    float x = tree.m03 - eye.x, y = tree.m13 - eye.y, z = tree.m23 - eye.z;
                    float scale = ScaleOf(tree), d2 = x * x + y * y + z * z;
                    if (d2 >= end * end * scale * scale)
                    {
                        for (int i = 0; i < ready.Length; i++)
                        {
                            farther[i].Add(ready[i][k]);
                            if (shadows) fartherShadow[i].Add(ready[i][k]);
                        }
                        continue;
                    }
                    float d = Mathf.Sqrt(d2) / scale; // the same distance the shader measures
                    if (mirror)
                    {
                        // The impostor is baked from above and a mirror looks from below: the coarsest mesh inside all distances.
                        Add(near[p][coarsest], model.lods[coarsest], tree);
                        if (coarsest != lastLevel && d >= end * inside)
                            for (int i = 0; i < ready.Length; i++) farther[i].Add(ready[i][k]);
                        continue;
                    }
                    int ring = 0;
                    while (d >= model.edges[ring]) ring++;
                    int shown = model.chain[ring], shadow = model.shadowChain[ring];
                    Add(near[p][shown], model.lods[shown], tree);
                    if (shadows) Add(shadowNear[p][shadow], model.lods[shadow], tree);
                    if (d < model.edges[ring] * inside) continue;
                    int next = model.chain[ring + 1], nextShadow = model.shadowChain[ring + 1];
                    Add(near[p][next], model.lods[next], tree);
                    if (shadows && nextShadow != shadow) Add(shadowNear[p][nextShadow], model.lods[nextShadow], tree);
                }
            }
        }

        static void Add(List<Matrix4x4>[] bucket, Part[] parts, Matrix4x4 tree)
        {
            for (int i = 0; i < parts.Length; i++) bucket[i].Add(parts[i].identity ? tree : tree * parts[i].local);
        }

        void Submit(Camera camera, Part part, MaterialPropertyBlock look, Bounds bounds, ShadowCastingMode shadows, List<Matrix4x4> list)
        {
            if (list.Count == 0) return;
            RenderParams rp = Params(camera, part, look, bounds, shadows);
            for (int start = 0; start < list.Count; start += MaxPerCall)
            {
                Graphics.RenderMeshInstanced(rp, part.mesh, part.submesh, list, Mathf.Min(MaxPerCall, list.Count - start), start);
                if (stats == null) continue;
                if (shadows == ShadowCastingMode.ShadowsOnly) stats.shadowCalls++; else stats.calls++;
            }
            list.Clear();
        }

        RenderParams Params(Camera camera, Part part, MaterialPropertyBlock look, Bounds bounds, ShadowCastingMode shadows) => new RenderParams(part.material)
        {
            camera = camera, layer = gameObject.layer, worldBounds = bounds, matProps = look, shadowCastingMode = shadows, receiveShadows = true,
            lightProbeUsage = lightProbes, reflectionProbeUsage = ReflectionProbeUsage.BlendProbes, motionVectorMode = MotionVectorGenerationMode.Camera,
        };
    }
}
