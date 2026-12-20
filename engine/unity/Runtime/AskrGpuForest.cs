// A static stand of one species. One upload per rebuild, three append lists per camera.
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
        [Min(0.01f)] public float radiusFromRoot = 12;
        public static bool Supported => SystemInfo.supportsComputeShaders && SystemInfo.supportsInstancing
            && SystemInfo.supportsIndirectArgumentsBuffer;
        readonly Plane[] planes = new Plane[6];
        readonly Vector4[] equations = new Vector4[6];
        GraphicsBuffer positions, rotations, unused;
        Batch[] batches;
        Bounds bounds;
        int kernel, count;

        sealed class Batch : IDisposable
        {
            public readonly GraphicsBuffer ids;
            readonly GraphicsBuffer[] args;
            readonly MaterialPropertyBlock properties = new MaterialPropertyBlock();
            readonly Mesh mesh;
            readonly Material[] materials;

            public Batch(GraphicsBuffer data, GraphicsBuffer turns, Mesh source, Material[] templates)
            {
                mesh = source;
                ids = new GraphicsBuffer(GraphicsBuffer.Target.Append, data.count, sizeof(uint));
                properties.SetBuffer("_AskrTrees", data);
                properties.SetBuffer("_AskrTurns", turns);
                properties.SetBuffer("_AskrVisible", ids);
                args = new GraphicsBuffer[source.subMeshCount];
                materials = new Material[args.Length];
                for (int i = 0; i < args.Length; i++)
                {
                    materials[i] = new Material(templates[i]) { enableInstancing = true, hideFlags = HideFlags.HideAndDontSave };
                    args[i] = new GraphicsBuffer(GraphicsBuffer.Target.IndirectArguments, 1, GraphicsBuffer.IndirectDrawIndexedArgs.size);
                    args[i].SetData(new[] { new GraphicsBuffer.IndirectDrawIndexedArgs {
                        indexCountPerInstance = source.GetIndexCount(i), startIndex = source.GetIndexStart(i),
                        baseVertexIndex = source.GetBaseVertex(i) } });
                }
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
                foreach (var m in materials)
                    if (Application.isPlaying) UnityEngine.Object.Destroy(m);
                    else UnityEngine.Object.DestroyImmediate(m);
            }
        }

        void OnEnable() => Rebuild();
        void OnDisable()
        {
            if (batches != null) foreach (var b in batches) b?.Dispose();
            batches = null;
            positions?.Dispose();
            positions = null;
            rotations?.Dispose();
            rotations = null;
            unused?.Dispose();
            unused = null;
        }

        public void Rebuild()
        {
            OnDisable();
            if (!Supported || !culling || !nearMesh || !impostorMesh || !impostorMaterial ||
                trees == null || trees.Length == 0 || nearMaterials == null ||
                nearMaterials.Length < nearMesh.subMeshCount || impostorMesh.subMeshCount != 1) return;
            for (int i = 0; i < nearMesh.subMeshCount; i++) if (!nearMaterials[i]) return;
            count = trees.Length;
            if (turns != null && turns.Length != 0 && turns.Length != count) throw new ArgumentException("Turns needs one value per tree, or none.");
            if (count > 65535 * 128) throw new ArgumentException("Split this stand into smaller cells.");
            bounds = new Bounds((Vector3)trees[0], Vector3.zero);
            foreach (var t in trees)
            {
                if (!(t.w > 0)) throw new ArgumentException("Tree scale must be positive.");
                bounds.Encapsulate(new Bounds((Vector3)t, Vector3.one * (2 * radiusFromRoot * t.w)));
            }
            kernel = culling.FindKernel("CullForest");
            positions = new GraphicsBuffer(GraphicsBuffer.Target.Structured, count, 16);
            positions.SetData(trees);
            var packed = new uint[count];
            for (int i = 0; i < count; i++)
            {
                float angle = turns != null && turns.Length == count ? turns[i] * Mathf.Deg2Rad : 0f;
                packed[i] = Mathf.FloatToHalf(Mathf.Cos(angle)) | (uint)Mathf.FloatToHalf(Mathf.Sin(angle)) << 16;
            }
            rotations = new GraphicsBuffer(GraphicsBuffer.Target.Structured, count, sizeof(uint));
            rotations.SetData(packed);
            // Per view: near mesh, impostors, shadow casters, then the two closer meshes when there are any.
            batches = new Batch[reflection ? 2 * Lists : Lists];
            unused = new GraphicsBuffer(GraphicsBuffer.Target.Append, 1, sizeof(uint));
            for (int i = 0; i < batches.Length; i++)
            {
                int list = i % Lists;
                if (list == 0) batches[i] = new Batch(positions, rotations, nearMesh, nearMaterials);
                else if (list < 3) batches[i] = new Batch(positions, rotations, impostorMesh, new[] { impostorMaterial });
                else if (HasDetail(list - 3)) batches[i] = new Batch(positions, rotations, details[list - 3].mesh, details[list - 3].materials);
            }
        }

        const int Lists = 5;

        bool HasDetail(int i)
        {
            if (details == null || i >= details.Length || details[i] == null || !details[i].mesh || details[i].distance <= 0
                || details[i].materials == null || details[i].materials.Length < details[i].mesh.subMeshCount) return false;
            for (int k = 0; k < details[i].mesh.subMeshCount; k++) if (!details[i].materials[k]) return false;
            return true;
        }

        void LateUpdate() => Submit();

        public void Submit()
        {
            if (batches == null) return;
            if (view) DrawView(view, 0);
            if (reflection && reflection != view && batches.Length == 2 * Lists) DrawView(reflection, Lists);
        }

        void DrawView(Camera camera, int offset)
        {
            GeometryUtility.CalculateFrustumPlanes(camera, planes);
            if ((offset != 0 || shadowDistance <= 0) && !GeometryUtility.TestPlanesAABB(planes, bounds)) return;
            for (int i = 0; i < 6; i++)
            {
                equations[i] = planes[i].normal;
                equations[i].w = planes[i].distance;
            }
            culling.SetVectorArray("_Planes", equations);
            culling.SetVector("_Eye", camera.transform.position);
            culling.SetVector("_Ranges", new Vector4(meshDistance * meshDistance, drawDistance * drawDistance,
                offset == 0 ? shadowDistance * shadowDistance : 0, radiusFromRoot));
            Batch first = batches[offset + 3], second = batches[offset + 4];
            culling.SetVector("_Details", new Vector4(first != null ? details[0].distance * details[0].distance : 0,
                second != null ? details[1].distance * details[1].distance : 0, 0, 0));
            culling.SetInt("_Count", count);
            culling.SetBuffer(kernel, "_Trees", positions);
            for (int i = offset; i < offset + Lists; i++) batches[i]?.ids.SetCounterValue(0);
            culling.SetBuffer(kernel, "_Near", batches[offset].ids);
            culling.SetBuffer(kernel, "_Far", batches[offset + 1].ids);
            culling.SetBuffer(kernel, "_Casters", batches[offset + 2].ids);
            culling.SetBuffer(kernel, "_Detail0", first != null ? first.ids : unused);
            culling.SetBuffer(kernel, "_Detail1", second != null ? second.ids : unused);
            culling.Dispatch(kernel, (count + 127) / 128, 1, 1);
            first?.Draw(camera, bounds, gameObject.layer, ShadowCastingMode.Off);
            second?.Draw(camera, bounds, gameObject.layer, ShadowCastingMode.Off);
            batches[offset].Draw(camera, bounds, gameObject.layer, ShadowCastingMode.Off);
            batches[offset + 1].Draw(camera, bounds, gameObject.layer, ShadowCastingMode.Off);
            if (offset == 0 && shadowDistance > 0)
                batches[offset + 2].Draw(camera, bounds, gameObject.layer, ShadowCastingMode.ShadowsOnly);
        }
    }
}
