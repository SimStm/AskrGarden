// AskrForest on the graphics card: one AskrGpuForest per tree model.
using UnityEngine;

namespace AskrGarden
{
    public sealed partial class AskrForest
    {
        const int ViewCount = 4;      // cameras per frame; more than these draw with plain instancing
        const int MeshLevels = 3;     // that an AskrGpuForest can draw before the impostor
        readonly Camera[] views = new Camera[ViewCount];
        int viewFrame = -1;
        AskrGpuForest[] stands;
        bool cardFailed;

        /// <summary>Why the graphics card does not pick the levels; empty when it does (or was not asked yet).</summary>
        public string WhyInstancing { get; private set; } = "";

        void ReleaseStands()
        {
            if (stands != null)
                foreach (AskrGpuForest stand in stands)
                    if (stand)
                    {
                        stand.Release();
                        if (Application.isPlaying) Destroy(stand.gameObject); else DestroyImmediate(stand.gameObject);
                    }
            stands = null;
            cardFailed = false;
            WhyInstancing = "";
        }

        string MakeStands()
        {
            if (!culling) return "no compute shader is set in Culling";
            if (!AskrGpuForest.Supported) return "this graphics card or API has no compute shaders with indirect drawing";
            if (!culling.HasKernel("CullForest")) return "the compute shader in Culling is not AskrForest.compute";
            stands = new AskrGpuForest[models.Count];
            for (int p = 0; p < models.Count; p++)
            {
                Model model = models[p];
                int last = model.lods.Length - 1, rings = model.edges.Length;
                if (!model.impostor) return model.name + " has no AskrGarden impostor as its last level";
                if (rings < 1 || rings > MeshLevels) return "between one and three distances are needed, and as many meshes in " + model.name;
                Part card = model.lods[last][0];
                if (model.lods[last].Length != 1 || card.material.shader.name != "AskrGarden/Impostor") return model.name + " does not use the shader AskrGarden/Impostor";
                var meshes = new Mesh[rings];
                var materials = new Material[rings][];
                for (int k = 0; k < rings; k++)
                {
                    Part[] parts = model.lods[k];
                    meshes[k] = parts[0].mesh;
                    materials[k] = new Material[meshes[k].subMeshCount];
                    foreach (Part part in parts)
                    {
                        if (part.mesh != meshes[k]) return model.name + " has a level made of more than one mesh";
                        if (part.material.shader.name != "AskrGarden/Vegetation") return model.name + " does not use the shader AskrGarden/Vegetation";
                        if (!Same(part.local, card.local)) return model.name + " has levels in different places";
                        materials[k][part.submesh] = part.material;
                    }
                    foreach (Material m in materials[k]) if (!m) return model.name + " has a mesh part without a material";
                }

                int count = 0;
                foreach (Cell cell in cells) count += cell.trees[p].Count;
                if (count == 0) continue;
                var root = new GameObject(model.name) { hideFlags = HideFlags.HideAndDontSave, layer = gameObject.layer };
                root.SetActive(false);
                AskrGpuForest stand = stands[p] = root.AddComponent<AskrGpuForest>();
                stand.manualViews = ViewCount;
                stand.culling = culling;
                stand.meshShadows = true;
                stand.nearMesh = meshes[rings - 1];
                stand.nearMaterials = materials[rings - 1];
                stand.details = new AskrGpuForest.Detail[rings - 1];
                for (int k = 0; k < rings - 1; k++)
                    stand.details[k] = new AskrGpuForest.Detail { mesh = meshes[k], materials = materials[k], distance = Mathf.Max(model.edges[k], 0.01f) };
                stand.impostorMesh = card.mesh;
                stand.impostorMaterial = card.material;
                stand.radiusFromRoot = model.size * 1.25f; // from the root to the farthest leaf, with room for the wind
                stand.trees = new Vector4[count];
                var authored = new Matrix4x4[count];
                int n = 0;
                foreach (Cell cell in cells)
                    foreach (Matrix4x4 tree in cell.trees[p])
                    {
                        Matrix4x4 m = card.identity ? tree : tree * card.local;
                        Vector4 at = m.GetColumn(3);
                        at.w = ScaleOf(m);
                        stand.trees[n] = at;
                        authored[n++] = m;
                    }
                root.SetActive(true);
                stand.Rebuild(authored);
                if (!stand.Ready) return model.name + " could not be uploaded";
            }
            return "";
        }

        bool DrawOnCard(Camera camera)
        {
            if (drawWith != DrawMode.Automatic || cardFailed) return false;
            if (stands == null)
            {
                string why = MakeStands();
                if (why != "")
                {
                    ReleaseStands();
                    cardFailed = true;
                    WhyInstancing = why;
                    return false;
                }
            }
            if (viewFrame != Time.renderedFrameCount)
            {
                viewFrame = Time.renderedFrameCount;
                System.Array.Clear(views, 0, views.Length);
            }
            int slot = 0; // two cameras of a frame cannot share their lists
            while (slot < ViewCount && views[slot] && views[slot] != camera) slot++;
            if (slot == ViewCount) return false;
            views[slot] = camera;
            for (int p = 0; p < stands.Length; p++)
            {
                AskrGpuForest stand = stands[p];
                if (!stand) continue;
                Model model = models[p];
                int rings = model.edges.Length;
                stand.shadowDistance = shadowDistance;
                stand.crossFadeBand = crossFadeBand;
                stand.meshDistance = model.edges[rings - 1];
                for (int k = 0; k < rings - 1; k++) stand.details[k].distance = Mathf.Max(model.edges[k], 0.01f);
                stand.drawDistance = Mathf.Min(maxDistance, camera.farClipPlane);
                stand.debugColors = debugView == DebugView.Off ? null : new[]
                {
                    DebugColor(model, 0), DebugColor(model, 1), DebugColor(model, rings - 1), DebugColor(model, model.lods.Length - 1),
                };
                stand.SubmitCamera(camera, slot, camera.cameraType != CameraType.Reflection);
            }
            return true;
        }
    }
}
