// AskrForest: ways to see the levels at work, and what the Editor needs (reading the trees again after an edit).
using System;
using System.Collections.Generic;
using UnityEngine;

namespace AskrGarden
{
    public sealed partial class AskrForest
    {
        public enum DebugView { Off, LodColors, LodColorsAndFadeBands }
        [Flags] public enum DebugGizmos { None = 0, Rings = 1, Labels = 2, Cells = 4, Trees = 8 }
        public enum DebugCameraSource { GameCamera, SceneViewCamera, Custom }

        [Tooltip("Paints the trees in the colour of the level they draw, in every view: green LOD0, yellow LOD1, orange LOD2, " +
                 "pink LOD3, blue the last level. With Fade Bands: trees that are dissolving are washed towards white.")]
        public DebugView debugView = DebugView.Off;
        [Tooltip("Scene view helpers around the debug camera: the distances on the ground (thin ring: where the dissolve " +
                 "starts), a label per ring with its trees, the cells (white: level picked per tree) and a dot per tree.")]
        public DebugGizmos debugGizmos = DebugGizmos.None;
        [Tooltip("The camera that the rings, labels, counts and map are worked out for.")]
        public DebugCameraSource debugCamera = DebugCameraSource.GameCamera;
        [Tooltip("The camera used when Debug Camera is Custom.")]
        public Camera customDebugCamera;

        static readonly Color[] Palette =
        {
            new Color(0.24f, 0.86f, 0.35f), new Color(0.97f, 0.84f, 0.22f), new Color(0.97f, 0.55f, 0.16f), new Color(0.89f, 0.28f, 0.50f),
        };
        static readonly Color LastColour = new Color(0.30f, 0.58f, 0.95f);

        static Color LevelColour(int level, bool last) => last ? LastColour : Palette[Mathf.Clamp(level, 0, Palette.Length - 1)];

        /// <summary>The colour of ring k; the last level's for the ring past the last distance (RingCount).</summary>
        public Color RingColour(int ring) => LevelColour(ring, ring >= RingCount);

        Color DebugColor(Model model, int lod)
        {
            if (debugView == DebugView.Off) return Color.clear;
            Color c = LevelColour(lod, lod == model.lods.Length - 1);
            c.a = debugView == DebugView.LodColors ? 0.5f : 1f; // see AskrFade.hlsl
            return c;
        }

        /// <summary>Number of distances. Ring number RingCount is what lies past the last one.</summary>
        public int RingCount => lodDistances == null ? 0 : lodDistances.Length;

        /// <summary>Median height of the feet of the trees, where the rings are drawn.</summary>
        public float GroundHeight => groundHeight;
        float groundHeight;

        /// <summary>Tree models found by the last Rebuild.</summary>
        public int ModelCount => models.Count;

        /// <summary>The camera of the debug view (null: there is none).</summary>
        public Camera DebugCameraResolved
        {
            get
            {
                if (debugCamera == DebugCameraSource.Custom) return customDebugCamera;
#if UNITY_EDITOR
                if (debugCamera == DebugCameraSource.SceneViewCamera)
                    return UnityEditor.SceneView.lastActiveSceneView ? UnityEditor.SceneView.lastActiveSceneView.camera : null;
#endif
                return Camera.main;
            }
        }

        /// <summary>What the last frame drew for the debug camera with plain instancing. A tree in a band counts in both rings.</summary>
        public sealed class FrameStats
        {
            public string camera = "";
            public int frame = -1;
            public bool onCard; // the graphics card picked the levels: its lists are not read back, so there are no counts
            public int[] trees = Array.Empty<int>();       // per ring
            public long[] triangles = Array.Empty<long>(); // per ring
            public int calls, shadowCalls, cellsPerTree, cells, blocks;

            internal void Reset(Camera from, int rings)
            {
                camera = from.name;
                frame = Time.frameCount;
                onCard = false;
                if (trees.Length != rings) { trees = new int[rings]; triangles = new long[rings]; }
                Array.Clear(trees, 0, rings);
                Array.Clear(triangles, 0, rings);
                calls = shadowCalls = cellsPerTree = cells = blocks = 0;
            }
        }

        public FrameStats LastStats { get; } = new FrameStats();
        FrameStats stats; // LastStats while the debug camera is drawn, else null

        void CountNear(int p, int l)
        {
            int n = near[p][l][0].Count;
            if (n == 0) return;
            int ring = l == models[p].lods.Length - 1 ? RingCount : Mathf.Min(l, RingCount);
            stats.trees[ring] += n;
            stats.triangles[ring] += n * models[p].triangles[l];
        }

        /// <summary>One tree as a camera sees it. ring: 0 = LOD0 ... RingCount = the last level.</summary>
        public struct TreeInfo
        {
            public Vector3 position;
            public float distance, height;
            public int model, lod, ring;
            public bool inView, inBand;
        }

        /// <summary>All trees per ring from a camera, in view or not.</summary>
        public sealed class Census
        {
            public string camera = "";
            public Vector3 eye;
            public int[] trees, inView, inBand;
            public long[] trianglesInView;
            public int total;
        }

        /// <summary>Calls visit for every tree, with the level it draws from the camera, worked out as the drawing does.</summary>
        public void ForEachTree(Camera camera, Action<TreeInfo> visit)
        {
            if (!camera || visit == null || cells.Count == 0) return;
            if (rangesKey != RangesKey()) Ranges();
            Plane[] view = GeometryUtility.CalculateFrustumPlanes(camera);
            Vector3 eye = camera.transform.position;
            foreach (Cell cell in cells)
                for (int p = 0; p < cell.trees.Length; p++)
                {
                    Model model = models[p];
                    int rings = model.edges.Length;
                    foreach (Matrix4x4 tree in cell.trees[p])
                    {
                        float scale = ScaleOf(tree);
                        var info = new TreeInfo { position = tree.GetColumn(3), model = p, height = model.size * scale };
                        info.distance = Vector3.Distance(info.position, eye);
                        int ring = 0;
                        while (ring < rings && info.distance >= model.edges[ring] * scale) ring++;
                        info.lod = model.chain[ring];
                        info.ring = info.lod == model.lods.Length - 1 ? RingCount : info.lod;
                        info.inBand = Fades(model) && ring < rings && info.distance > model.edges[ring] * scale * (1f - crossFadeBand);
                        info.inView = GeometryUtility.TestPlanesAABB(view, new Bounds(info.position + Vector3.up * (0.5f * info.height), Vector3.one * info.height));
                        visit(info);
                    }
                }
        }

        /// <summary>Counts the trees per ring as seen from a camera.</summary>
        public Census TakeCensus(Camera camera)
        {
            int rings = RingCount + 1;
            var census = new Census { trees = new int[rings], inView = new int[rings], inBand = new int[rings], trianglesInView = new long[rings] };
            if (!camera) return census;
            census.camera = camera.name;
            census.eye = camera.transform.position;
            ForEachTree(camera, t =>
            {
                census.total++;
                census.trees[t.ring]++;
                if (t.inBand) census.inBand[t.ring]++;
                if (!t.inView) return;
                census.inView[t.ring]++;
                census.trianglesInView[t.ring] += models[t.model].triangles[t.lod];
            });
            return census;
        }

        /// <summary>The radius of the circle where a sphere around a camera meets the ground, h metres below it.</summary>
        public static float OnGround(float radius, float h) => radius > Mathf.Abs(h) ? Mathf.Sqrt(radius * radius - h * h) : 0f;

#if !UNITY_EDITOR
        void WatchEditor(bool on) { }
        void RememberState() { }
        bool RebuildWhenDue() => false;
        void SyncCopies() { }
#else
        void Reset()
        {
            groups = new[] { transform };
            var painted = new List<Terrain>();
            foreach (Terrain t in Terrain.activeTerrains)
                if (t.terrainData && t.terrainData.treeInstanceCount > 0) painted.Add(t);
            terrains = painted.ToArray();
            foreach (string guid in UnityEditor.AssetDatabase.FindAssets("AskrForest t:ComputeShader"))
                culling = UnityEditor.AssetDatabase.LoadAssetAtPath<ComputeShader>(UnityEditor.AssetDatabase.GUIDToAssetPath(guid));
            if (isActiveAndEnabled) Rebuild();
        }

        int settingsKey;

        int SettingsKey()
        {
            unchecked
            {
                int key = 17;
                foreach (Terrain t in terrains ?? Array.Empty<Terrain>()) key = key * 31 + (t ? t.GetHashCode() : 1);
                foreach (Transform g in groups ?? Array.Empty<Transform>()) key = key * 37 + (g ? g.GetHashCode() : 1);
                key = key * 31 + cellSize.GetHashCode();
                key = key * 31 + blockCells;
                key = key * 31 + referenceSize.GetHashCode();
                key = key * 31 + (culling ? culling.GetHashCode() : 0);
                return key * 31 + RingCount;
            }
        }

        void OnValidate()
        {
            if (isActiveAndEnabled && settingsKey != SettingsKey()) rebuildAt = 0; // not here: OnValidate may not make objects
        }

        // ---- reading the trees again after an edit ---------------------------------------------------------------------

        double rebuildAt = -1;
        long treesKey;

        void WatchEditor(bool on)
        {
            UnityEditor.ObjectChangeEvents.changesPublished -= OnEdit;
            UnityEditor.EditorApplication.update -= OnEditorTick;
            if (!on) return;
            UnityEditor.ObjectChangeEvents.changesPublished += OnEdit;
            UnityEditor.EditorApplication.update += OnEditorTick;
        }

        // Any edit in the scene: look a moment later, once, whether it was about our trees.
        void OnEdit(ref UnityEditor.ObjectChangeEventStream stream)
        {
            if (autoRebuild && !Application.isPlaying && rebuildAt < 0) rebuildAt = UnityEditor.EditorApplication.timeSinceStartup + 0.4;
        }

        // An Editor that nobody touches draws nothing: ask for a picture once the trees were read again.
        void OnEditorTick()
        {
            if (rebuildAt >= 0 && RebuildWhenDue()) UnityEditor.SceneView.RepaintAll();
        }

        void RememberState()
        {
            settingsKey = SettingsKey();
            treesKey = TreesKey();
            rebuildAt = -1;
        }

        bool RebuildWhenDue()
        {
            if (rebuildAt < 0 || UnityEditor.EditorApplication.timeSinceStartup < rebuildAt) return false;
            rebuildAt = -1;
            if (settingsKey == SettingsKey() && (Application.isPlaying || treesKey == TreesKey())) return false;
            Rebuild();
            return true;
        }

        // A number that changes with any tree: place, model, materials.
        long TreesKey()
        {
            unchecked
            {
                long key = 17;
                foreach (Terrain t in terrains ?? Array.Empty<Terrain>())
                {
                    if (!t || !t.isActiveAndEnabled || !t.terrainData) continue;
                    key = key * 31 + t.transform.position.GetHashCode();
                    key = key * 31 + t.terrainData.size.GetHashCode();
                    foreach (TreePrototype prototype in t.terrainData.treePrototypes) key = key * 31 + (prototype.prefab ? prototype.prefab.GetHashCode() : 1);
                    foreach (TreeInstance i in t.terrainData.treeInstances)
                        key = key * 31 + (i.position.GetHashCode() * 7 + i.prototypeIndex) * 13 + i.rotation.GetHashCode() + i.heightScale.GetHashCode() * 3 + i.widthScale.GetHashCode() * 5;
                }
                foreach (Transform g in groups ?? Array.Empty<Transform>())
                {
                    if (!g) continue;
                    foreach (LODGroup tree in g.GetComponentsInChildren<LODGroup>(false))
                    {
                        key = key * 31 + tree.transform.localToWorldMatrix.GetHashCode();
                        key = key * 31 + (tree.enabled ? 1 : 0);
                        foreach (LOD lod in tree.GetLODs())
                            foreach (Renderer r in lod.renderers)
                                if (r) foreach (Material m in r.sharedMaterials) key = key * 31 + (m ? m.GetHashCode() + m.shader.GetHashCode() : 1);
                    }
                }
                return key;
            }
        }

        // The copies of materials without instancing follow their sources.
        void SyncCopies()
        {
            if (Time.frameCount % 16 != 0) return;
            foreach (Material copy in copies)
            {
                if (!copy || !sources.TryGetValue(copy, out Material source) || !source || copy.ComputeCRC() == source.ComputeCRC()) continue;
                copy.shader = source.shader;
                copy.CopyPropertiesFromMaterial(source);
                copy.enableInstancing = true;
            }
        }

        // ---- Scene view ----------------------------------------------------------------------------------------------

        Census labels;
        double labelsAt;
        static GUIStyle labelStyle;

        void OnDrawGizmos()
        {
            Camera camera = debugGizmos == DebugGizmos.None || cells.Count == 0 || !isActiveAndEnabled ? null : DebugCameraResolved;
            if (!camera) return;
            Vector3 eye = camera.transform.position, centre = new Vector3(eye.x, groundHeight, eye.z);
            float h = eye.y - groundHeight;
            int rings = RingCount;
            float reach = rings > 0 ? Mathf.Max(lodDistances) * MaxScale : 0f;

            if ((debugGizmos & DebugGizmos.Rings) != 0)
                for (int k = 0; k < rings; k++)
                {
                    Color c = RingColour(k);
                    UnityEditor.Handles.color = c;
                    UnityEditor.Handles.DrawWireDisc(centre, Vector3.up, OnGround(lodDistances[k], h), 2f);
                    c.a = 0.4f;
                    UnityEditor.Handles.color = c;
                    if (crossFadeBand > 0f) UnityEditor.Handles.DrawWireDisc(centre, Vector3.up, OnGround(lodDistances[k] * (1f - crossFadeBand), h));
                }

            if ((debugGizmos & DebugGizmos.Cells) != 0)
                foreach (Cell cell in cells)
                {
                    float r = reach * cell.maxScale;
                    Gizmos.color = cell.bounds.SqrDistance(eye) < r * r ? new Color(1f, 1f, 1f, 0.7f) : new Color(0.6f, 0.6f, 0.6f, 0.2f);
                    Gizmos.DrawWireCube(cell.bounds.center, cell.bounds.size);
                }

            if ((debugGizmos & DebugGizmos.Trees) != 0)
            {
                int drawn = 0;
                ForEachTree(camera, t =>
                {
                    if (t.distance > reach * 1.15f || ++drawn > 12000) return;
                    Gizmos.color = RingColour(t.ring);
                    float s = Mathf.Clamp(t.height * 0.05f, 0.1f, 2f);
                    Gizmos.DrawCube(t.position + Vector3.up * s, new Vector3(s, 2f * s, s));
                });
            }

            if ((debugGizmos & DebugGizmos.Labels) == 0) return;
            double now = UnityEditor.EditorApplication.timeSinceStartup;
            if (labels == null || now - labelsAt > 0.25 || labels.trees.Length != rings + 1) { labels = TakeCensus(camera); labelsAt = now; }
            labelStyle ??= new GUIStyle(UnityEditor.EditorStyles.helpBox) { richText = true, fontSize = 11, alignment = TextAnchor.MiddleCenter };
            Vector3 forward = Vector3.ProjectOnPlane(camera.transform.forward, Vector3.up);
            forward = forward.sqrMagnitude > 1e-4f ? forward.normalized : Vector3.forward;
            for (int k = 0; k <= rings; k++)
            {
                float inner = k == 0 ? 0f : OnGround(lodDistances[k - 1], h), outer = k < rings ? OnGround(lodDistances[k], h) : inner + Mathf.Max(40f, inner * 0.25f);
                UnityEditor.Handles.Label(centre + forward * (0.5f * (inner + outer)),
                    $"<color=#{ColorUtility.ToHtmlStringRGB(RingColour(k))}><b>{RingName(k)}</b></color>\n{labels.trees[k]:N0} trees, {labels.inView[k]:N0} in view\n" +
                    $"{labels.trianglesInView[k] / 1000000f:0.00} M triangles in view", labelStyle);
            }
        }
#endif

        /// <summary>"LOD1, 40 to 80 m", or "Last level, past 140 m".</summary>
        public string RingName(int ring)
        {
            int rings = RingCount;
            float from = ring == 0 || rings == 0 ? 0f : lodDistances[ring - 1];
            return ring >= rings ? $"Last level, past {from:0} m" : $"LOD{ring}, {from:0} to {lodDistances[ring]:0} m";
        }
    }
}
