// Clicking a tree that AskrForest draws selects it.
//
// The Scene view picks what a renderer drew, and those trees have silent renderers. This adds a pass: the ray of the click
// against the rough box of every tree, nearest first. A tree object is selected itself; for a tree painted on a Terrain, the
// Terrain is. Whatever Unity picks by itself wins when it is in front of the tree.
using System;
using UnityEditor;
using UnityEngine;

namespace AskrGarden.Editor
{
    [InitializeOnLoad]
    static class AskrForestPicker
    {
        const float Tightness = 0.7f; // a crown does not fill the corners of the cube of its LOD Group
        static bool busy;

        static AskrForestPicker()
        {
            HandleUtility.pickGameObjectCustomPasses += Pick;
            SceneView.duringSceneGui += DrawSelection;
        }

        static GameObject Pick(Camera camera, int layers, Vector2 position, GameObject[] ignore, GameObject[] filter, out int materialIndex)
        {
            materialIndex = -1;
            if (busy || !camera || Event.current == null || AskrForest.Active.Count == 0 || filter != null && filter.Length > 0) return null;
            Ray ray = camera.ScreenPointToRay(position);
            GameObject best = Nearest(ray, layers, ignore ?? Array.Empty<GameObject>(), out float distance);
            if (!best) return null;
            busy = true;
            GameObject usual;
            try { usual = HandleUtility.PickGameObject(Event.current.mousePosition, false, ignore, filter); }
            finally { busy = false; }
            if (!usual || usual == best) return best;
            if (usual.TryGetComponent(out Terrain _)) // the ground is in front only when it stops the ray before the tree
                return usual.TryGetComponent(out Collider ground) && ground.Raycast(ray, out RaycastHit _, distance) ? null : best;
            return usual.TryGetComponent(out Renderer renderer) && renderer.bounds.IntersectRay(ray, out float d) && d > distance ? best : null;
        }

        /// <summary>The first tree on the ray: its object, or its Terrain.</summary>
        internal static GameObject Nearest(Ray ray, int layers, GameObject[] ignore, out float distance)
        {
            GameObject best = null;
            distance = float.MaxValue;
            foreach (AskrForest forest in AskrForest.Active)
            {
                if ((layers & 1 << forest.gameObject.layer) == 0) continue;
                foreach (Transform parent in forest.groups ?? Array.Empty<Transform>())
                {
                    if (!parent) continue;
                    foreach (LODGroup tree in parent.GetComponentsInChildren<LODGroup>(false))
                        if (Array.IndexOf(ignore, tree.gameObject) < 0 && Hit(ray, Box(tree, Tightness), ref distance)) best = tree.gameObject;
                }
                foreach (Terrain terrain in forest.terrains ?? Array.Empty<Terrain>())
                {
                    if (!terrain || !terrain.terrainData || Array.IndexOf(ignore, terrain.gameObject) >= 0) continue;
                    TreePrototype[] prototypes = terrain.terrainData.treePrototypes;
                    var sizes = new float[prototypes.Length];
                    for (int i = 0; i < sizes.Length; i++)
                        sizes[i] = prototypes[i].prefab && prototypes[i].prefab.TryGetComponent(out LODGroup lod) ? lod.size : 0f;
                    Vector3 origin = terrain.transform.position, size = terrain.terrainData.size;
                    foreach (TreeInstance tree in terrain.terrainData.treeInstances)
                    {
                        float s = sizes[tree.prototypeIndex];
                        if (s <= 0f) continue;
                        Vector3 foot = origin + Vector3.Scale(tree.position, size);
                        var box = new Bounds(foot + Vector3.up * (0.5f * s * tree.heightScale), new Vector3(s * tree.widthScale, s * tree.heightScale, s * tree.widthScale) * Tightness);
                        if (Hit(ray, box, ref distance)) best = terrain.gameObject;
                    }
                }
            }
            return best;
        }

        static Bounds Box(LODGroup tree, float share) =>
            new Bounds(tree.transform.TransformPoint(tree.localReferencePoint), Vector3.one * (tree.size * tree.transform.lossyScale.y * share));

        static bool Hit(Ray ray, Bounds box, ref float best)
        {
            if (!box.IntersectRay(ray, out float d) || d < 0f || d >= best) return false;
            best = d;
            return true;
        }

        // Silent renderers draw no outline: a box shows the selected trees.
        static void DrawSelection(SceneView view)
        {
            if (Event.current.type != EventType.Repaint || AskrForest.Active.Count == 0) return;
            foreach (Transform t in Selection.transforms)
            {
                if (!t.TryGetComponent(out LODGroup tree) || !Drawn(t)) continue;
                Bounds box = Box(tree, 1f);
                Handles.color = new Color(1f, 0.55f, 0.1f);
                Handles.DrawWireCube(box.center, box.size);
            }
        }

        static bool Drawn(Transform tree)
        {
            foreach (AskrForest forest in AskrForest.Active)
                foreach (Transform parent in forest.groups ?? Array.Empty<Transform>())
                    if (parent && tree != parent && tree.IsChildOf(parent)) return true;
            return false;
        }
    }
}
