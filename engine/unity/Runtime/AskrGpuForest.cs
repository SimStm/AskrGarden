// A static stand of one species, culled on the graphics card. One upload per rebuild, a few append lists per camera.
// AskrForest makes one of these per tree model by itself; use this component directly for stands made by a script.
using System;
using UnityEngine;
using UnityEngine.Rendering;

namespace AskrGarden
{
    [DisallowMultipleComponent]
    public sealed class AskrGpuForest : MonoBehaviour
    {
        public ComputeShader culling;
        public Camera view;
        public Camera reflection;
        public Mesh nearMesh, impostorMesh;
        public Material[] nearMaterials;
        public Material impostorMaterial;
        /// <summary>A more detailed mesh for the trees closest to the camera.</summary>
        [Serializable]
        public sealed class Detail
        {
            public Mesh mesh;
            public Material[] materials;
            [Min(0), Tooltip("Used up to this distance, in metres at scale 1. Keep it below Mesh Distance.")]
            public float distance = 25;
        }

        [Tooltip("Up to two meshes more detailed than Near Mesh (LOD0, then LOD1), closest first. Empty: Near Mesh alone.")]
        public Detail[] details = Array.Empty<Detail>();
        [Tooltip("World XYZ and positive uniform scale. Call Rebuild after changing the stand.")]
        public Vector4[] trees = Array.Empty<Vector4>();
        [Tooltip("Turn of each tree around its trunk, in degrees, in the order of Trees. Empty: no tree is turned and the stand looks repeated.")]
        public float[] turns = Array.Empty<float>();
        [Min(0)] public float meshDistance = 50, drawDistance = 1500, shadowDistance = 100;
        [Range(0f, 0.4f), Tooltip("Part of each distance over which a level dissolves into the next one. 0: it switches in one frame.")]
        public float crossFadeBand;
        [Tooltip("Trees drawn as a mesh also cast the shadow of a mesh: the closest ones their own, the others Near Mesh. Off: every shadow comes from the impostor, which is cheaper.")]
        public bool meshShadows;
        [Min(0.01f)] public float radiusFromRoot = 12;
        public static bool Supported => SystemInfo.supportsComputeShaders && SystemInfo.supportsInstancing
            && SystemInfo.supportsIndirectArgumentsBuffer;
        readonly Plane[] planes = new Plane[6];
        readonly Vector4[] equations = new Vector4[6];
        GraphicsBuffer positions, rotations, affineRows, unused;
        Batch[] batches;
        Bounds bounds;
        float maxScale;
        int kernel, count;

        sealed class Batch : IDisposable
        {
            public readonly GraphicsBuffer ids;
            readonly GraphicsBuffer[] args;
            readonly MaterialPropertyBlock properties = new MaterialPropertyBlock();
            readonly Mesh mesh;
            readonly Material[] materials;
            readonly bool[] own;

            public Batch(GraphicsBuffer data, GraphicsBuffer turns, GraphicsBuffer rows, Mesh source, Material[] templates)
            {
                mesh = source;
                ids = new GraphicsBuffer(GraphicsBuffer.Target.Append, data.count, sizeof(uint));
                properties.SetBuffer("_AskrTrees", data);
                properties.SetBuffer("_AskrTurns", turns);
                properties.SetBuffer("_AskrVisible", ids);
                properties.SetBuffer("_AskrAffineRows", rows ?? data); // something must be bound
                args = new GraphicsBuffer[source.subMeshCount];
                materials = new Material[args.Length];
                own = new bool[args.Length];
                for (int i = 0; i < args.Length; i++)
                {
                    own[i] = !templates[i].enableInstancing; // otherwise the material itself: its edits show at once
                    materials[i] = own[i] ? new Material(templates[i]) { enableInstancing = true, hideFlags = HideFlags.HideAndDontSave } : templates[i];
                    args[i] = new GraphicsBuffer(GraphicsBuffer.Target.IndirectArguments, 1, GraphicsBuffer.IndirectDrawIndexedArgs.size);
                    args[i].SetData(new[] { new GraphicsBuffer.IndirectDrawIndexedArgs {
                        indexCountPerInstance = source.GetIndexCount(i), startIndex = source.GetIndexStart(i),
                        baseVertexIndex = source.GetBaseVertex(i) } });
                }
            }

            public void Look(Vector4 fade, Color debug)
            {
                properties.SetVector(FadeId, fade);
                properties.SetVector(FadeColorId, debug);
            }

            public void Draw(Camera camera, Bounds area, int layer, ShadowCastingMode shadows)
            {
                for (int i = 0; i < args.Length; i++)
                {
                    GraphicsBuffer.CopyCount(ids, args[i], sizeof(uint));
                    var rp = new RenderParams(materials[i]) { camera = camera, worldBounds = area, layer = layer,
                        matProps = properties, shadowCastingMode = shadows, receiveShadows = true,
                        lightProbeUsage = LightProbeUsage.Off, motionVectorMode = MotionVectorGenerationMode.Camera };
                    Graphics.RenderMeshIndirect(rp, mesh, args[i]);
                }
            }

            public void Dispose()
            {
                ids.Dispose();
                foreach (var a in args) a.Dispose();
                for (int i = 0; i < materials.Length; i++)
                    if (!own[i]) continue;
                    else if (Application.isPlaying) UnityEngine.Object.Destroy(materials[i]);
                    else UnityEngine.Object.DestroyImmediate(materials[i]);
            }
        }

        void OnEnable()
        {
            if (manualViews == 0) Rebuild();
        }

        void OnDisable() => Release();

        /// <summary>Frees the buffers. Rebuild makes them again.</summary>
        public void Release()
        {
            if (batches != null) foreach (var b in batches) b?.Dispose();
            batches = null;
            positions?.Dispose();
            positions = null;
            rotations?.Dispose();
            rotations = null;
            affineRows?.Dispose();
            affineRows = null;
            unused?.Dispose();
            unused = null;
        }

        public void Rebuild() => Rebuild(null);

        /// <summary>
        /// Uploads the stand again. authored: the whole matrix of each tree, in the order of Trees (whose positions and scales
        /// must agree), for trees that lean or have an uneven scale. Only those take extra memory.
        /// </summary>
        public void Rebuild(Matrix4x4[] authored)
        {
            Release();
            if (!Supported || !culling || !nearMesh || !impostorMesh || !impostorMaterial ||
                trees == null || trees.Length == 0 || nearMaterials == null ||
                nearMaterials.Length < nearMesh.subMeshCount || impostorMesh.subMeshCount != 1) return;
            for (int i = 0; i < nearMesh.subMeshCount; i++) if (!nearMaterials[i]) return;
            count = trees.Length;
            if (turns != null && turns.Length != 0 && turns.Length != count) throw new ArgumentException("Turns needs one value per tree, or none.");
            if (authored != null && authored.Length != count) throw new ArgumentException("One matrix per tree is needed, or none.");
            if (count > 65535 * 128) throw new ArgumentException("Split this stand into smaller cells.");
            bounds = new Bounds((Vector3)trees[0], Vector3.zero);
            maxScale = 0f;
            foreach (var t in trees)
            {
                if (!(t.w > 0)) throw new ArgumentException("Tree scale must be positive.");
                bounds.Encapsulate(new Bounds((Vector3)t, Vector3.one * (2 * radiusFromRoot * t.w)));
                maxScale = Mathf.Max(maxScale, t.w);
            }
            kernel = culling.FindKernel("CullForest");
            positions = new GraphicsBuffer(GraphicsBuffer.Target.Structured, count, 16);
            positions.SetData(trees);
            var packed = new uint[count];
            var rows = new System.Collections.Generic.List<Vector4>();
            for (int i = 0; i < count; i++)
            {
                float angle = turns != null && turns.Length == count ? turns[i] * Mathf.Deg2Rad : 0f;
                if (authored != null)
                {
                    if (!Upright(authored[i], trees[i].w))
                    {
                        // the upper byte 0x7f never occurs in the half-float sine of a turn: it marks an index into the rows
                        packed[i] = 0x7f000000u | (uint)(rows.Count / 6);
                        var inverse = authored[i].inverse;
                        for (int row = 0; row < 3; row++) rows.Add(authored[i].GetRow(row));
                        for (int row = 0; row < 3; row++) rows.Add(inverse.GetRow(row));
                        continue;
                    }
                    angle = Mathf.Atan2(authored[i].m02, authored[i].m22);
                }
                packed[i] = Mathf.FloatToHalf(Mathf.Cos(angle)) | (uint)Mathf.FloatToHalf(Mathf.Sin(angle)) << 16;
            }
            rotations = new GraphicsBuffer(GraphicsBuffer.Target.Structured, count, sizeof(uint));
            rotations.SetData(packed);
            if (rows.Count > 0)
            {
                affineRows = new GraphicsBuffer(GraphicsBuffer.Target.Structured, rows.Count, 16);
                affineRows.SetData(rows);
            }
            // Per view: near mesh, impostors, impostor shadows, the two closer meshes when there are any, mesh shadows, shadows of the closest mesh.
            batches = new Batch[Mathf.Max(manualViews, reflection ? 2 : 1) * Lists];
            unused = new GraphicsBuffer(GraphicsBuffer.Target.Append, 1, sizeof(uint));
            for (int i = 0; i < batches.Length; i++)
            {
                int list = i % Lists;
                if (list == 0 || list == 5 && meshShadows) batches[i] = new Batch(positions, rotations, affineRows, nearMesh, nearMaterials);
                else if (list < 3) batches[i] = new Batch(positions, rotations, affineRows, impostorMesh, new[] { impostorMaterial });
                else if (list < 5 && HasDetail(list - 3)) batches[i] = new Batch(positions, rotations, affineRows, details[list - 3].mesh, details[list - 3].materials);
                else if (list == 6 && meshShadows && HasDetail(0)) batches[i] = new Batch(positions, rotations, affineRows, details[0].mesh, details[0].materials);
            }
        }

        // A turn around the trunk and one scale: position, scale and turn say it all.
        static bool Upright(Matrix4x4 m, float scale)
        {
            float epsilon = scale * 0.0001f;
            return Mathf.Abs(m.m11 - scale) <= epsilon && Mathf.Abs(m.m00 - m.m22) <= epsilon && Mathf.Abs(m.m02 + m.m20) <= epsilon
                && Mathf.Abs(m.m01) + Mathf.Abs(m.m21) + Mathf.Abs(m.m10) + Mathf.Abs(m.m12) <= epsilon
                && Mathf.Abs(((Vector3)m.GetColumn(0)).magnitude - scale) <= epsilon;
        }

        const int Lists = 7;
        static readonly int FadeId = Shader.PropertyToID("_AskrFade"), FadeColorId = Shader.PropertyToID("_AskrFadeColor");
        [NonSerialized] public Color[] debugColors; // detail 0, detail 1, near mesh, impostor (see AskrFade.hlsl); null: off

        bool HasDetail(int i)
        {
            if (details == null || i >= details.Length || details[i] == null || !details[i].mesh || details[i].distance <= 0
                || details[i].materials == null || details[i].materials.Length < details[i].mesh.subMeshCount) return false;
            for (int k = 0; k < details[i].mesh.subMeshCount; k++) if (!details[i].materials[k]) return false;
            return true;
        }

        /// <summary>Above 0: nothing is drawn by itself; a script calls SubmitCamera for up to this many cameras per frame. Set it before the component is enabled.</summary>
        [NonSerialized] public int manualViews;
        public bool Ready => batches != null;

        /// <summary>Draws the stand for one camera in this frame. Each camera of a frame needs its own slot, from 0 to manualViews - 1.</summary>
        public void SubmitCamera(Camera camera, int slot, bool shadows = true)
        {
            if (!camera || batches == null || slot < 0 || slot >= batches.Length / Lists) return;
            DrawView(camera, slot * Lists, shadows);
        }

        void LateUpdate()
        {
            if (manualViews == 0) Submit();
        }

        public void Submit()
        {
            if (batches == null) return;
            if (view) DrawView(view, 0, true);
            if (reflection && reflection != view && batches.Length == 2 * Lists) DrawView(reflection, Lists, false);
        }

        // Where each level appears and goes, for the shader (the same edges as in AskrForest.compute).
        void Look(int offset, float inside)
        {
            float start = 0f;
            for (int k = 0; k < 4; k++)
            {
                Batch batch = batches[offset + (k < 2 ? 3 + k : k - 2)];
                if (batch == null) continue;
                float end = k < 2 ? details[k].distance : k == 2 ? meshDistance : 0f;
                Vector4 range = AskrForestMath.Range(start, end, inside);
                Color colour = debugColors != null && k < debugColors.Length ? debugColors[k] : Color.clear;
                batch.Look(inside < 1f ? range : Vector4.zero, colour);
                start = Mathf.Max(start, end);
            }
            batches[offset + 2].Look(meshShadows && inside < 1f ? AskrForestMath.Range(meshDistance, 0f, inside) : Vector4.zero, Color.clear);
            Batch close = batches[offset + 6];
            batches[offset + 5]?.Look(inside < 1f ? AskrForestMath.Range(close != null ? details[0].distance : 0f, meshDistance, inside) : Vector4.zero, Color.clear);
            close?.Look(inside < 1f ? AskrForestMath.Range(0f, details[0].distance, inside) : Vector4.zero, Color.clear);
        }

        // Unity sorts opaque draws by how far the middle of their bounds is from the camera. All the lists of a stand share one
        // box, so the order was chance. This box holds every tree of the level, and its middle lies where the level starts.
        Bounds Ring(Camera camera, float end, ref float start)
        {
            Vector3 middle = camera.transform.position + camera.transform.forward * start;
            Vector3 whole = Vector3.Max(middle - bounds.min, bounds.max - middle); // reaches every tree of the stand from there
            float reach = Mathf.Min(end, drawDistance) * maxScale + start + radiusFromRoot * maxScale;
            start = Mathf.Max(start, Mathf.Min(end, drawDistance));
            return new Bounds(middle, 2f * Vector3.Max(Vector3.one * 0.1f, Vector3.Min(whole, Vector3.one * reach)));
        }

        void DrawView(Camera camera, int offset, bool shadows)
        {
            GeometryUtility.CalculateFrustumPlanes(camera, planes);
            shadows &= shadowDistance > 0;
            if (!shadows && !GeometryUtility.TestPlanesAABB(planes, bounds)) return;
            for (int i = 0; i < 6; i++)
            {
                equations[i] = planes[i].normal;
                equations[i].w = planes[i].distance;
            }
            culling.SetVectorArray("_Planes", equations);
            culling.SetVector("_Eye", camera.transform.position);
            culling.SetVector("_Ranges", new Vector4(meshDistance * meshDistance, drawDistance * drawDistance,
                shadows ? shadowDistance * shadowDistance : 0, radiusFromRoot));
            Batch first = batches[offset + 3], second = batches[offset + 4];
            culling.SetVector("_Details", new Vector4(first != null ? details[0].distance * details[0].distance : 0,
                second != null ? details[1].distance * details[1].distance : 0, 0, 0));
            culling.SetInt("_Count", count);
            float inside = 1f - Mathf.Clamp01(crossFadeBand);
            Batch meshCasters = batches[offset + 5], closeCasters = batches[offset + 6];
            culling.SetVector("_Fade", new Vector4(inside * inside, meshShadows ? 1f : 0f, closeCasters != null ? details[0].distance * details[0].distance : 0f, 0f));
            Look(offset, inside);
            culling.SetBuffer(kernel, "_Trees", positions);
            culling.SetBuffer(kernel, "_MeshCasters", meshCasters != null ? meshCasters.ids : unused);
            culling.SetBuffer(kernel, "_CloseCasters", closeCasters != null ? closeCasters.ids : unused);
            for (int i = offset; i < offset + Lists; i++) batches[i]?.ids.SetCounterValue(0);
            culling.SetBuffer(kernel, "_Near", batches[offset].ids);
            culling.SetBuffer(kernel, "_Far", batches[offset + 1].ids);
            culling.SetBuffer(kernel, "_Casters", batches[offset + 2].ids);
            culling.SetBuffer(kernel, "_Detail0", first != null ? first.ids : unused);
            culling.SetBuffer(kernel, "_Detail1", second != null ? second.ids : unused);
            culling.Dispatch(kernel, (count + 127) / 128, 1, 1);
            float level = 0f; // closest level first, over all the stands: what stands in front hides the leaves behind it
            if (first != null) first.Draw(camera, Ring(camera, details[0].distance, ref level), gameObject.layer, ShadowCastingMode.Off);
            if (second != null) second.Draw(camera, Ring(camera, details[1].distance, ref level), gameObject.layer, ShadowCastingMode.Off);
            batches[offset].Draw(camera, Ring(camera, meshDistance, ref level), gameObject.layer, ShadowCastingMode.Off);
            batches[offset + 1].Draw(camera, Ring(camera, Mathf.Infinity, ref level), gameObject.layer, ShadowCastingMode.Off);
            if (shadows)
            {
                batches[offset + 2].Draw(camera, bounds, gameObject.layer, ShadowCastingMode.ShadowsOnly);
                meshCasters?.Draw(camera, bounds, gameObject.layer, ShadowCastingMode.ShadowsOnly);
                closeCasters?.Draw(camera, bounds, gameObject.layer, ShadowCastingMode.ShadowsOnly);
            }
        }
    }

    static class AskrForestMath
    {
        /// <summary>The _AskrFade range of a level that starts at one distance and ends at another (0 = no start, no end).</summary>
        public static Vector4 Range(float start, float end, float inside) => new Vector4(
            start > 0f ? start * inside : -2f, start > 0f ? start : -1f, end > 0f ? end * inside : 1e9f, end > 0f ? end : 2e9f);
    }
}
