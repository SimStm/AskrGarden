// The top-down map in the debug section of AskrForest: every tree as a dot in the colour of the level it draws from the
// debug camera (dim: outside its view; pale: dissolving), the distances on the ground, the camera and its field of view,
// and a scale bar.
using System.Collections.Generic;
using UnityEngine;

namespace AskrGarden.Editor
{
    static class AskrForestMap
    {
        static readonly Color32 Background = new Color32(24, 26, 30, 255);

        /// <summary>The map's square on the ground (x, z of the lower-left corner and the side in metres).</summary>
        public struct Frame { public float x, z, side; }

        public static Texture2D Build(AskrForest forest, Camera cam, bool wholeForest, int size, Texture2D reuse, out Frame frame)
        {
            frame = default;
            var trees = new List<AskrForest.TreeInfo>();
            forest.ForEachTree(cam, trees.Add);
            Vector3 eye = cam.transform.position;
            int rings = forest.RingCount;
            float last = rings > 0 ? forest.lodDistances[rings - 1] : 100f;

            if (wholeForest && trees.Count > 0)
            {
                float minX = eye.x, maxX = eye.x, minZ = eye.z, maxZ = eye.z;
                foreach (var t in trees)
                {
                    minX = Mathf.Min(minX, t.position.x); maxX = Mathf.Max(maxX, t.position.x);
                    minZ = Mathf.Min(minZ, t.position.z); maxZ = Mathf.Max(maxZ, t.position.z);
                }
                float side = Mathf.Max(maxX - minX, maxZ - minZ) * 1.04f + 10f;
                frame = new Frame { x = (minX + maxX - side) * 0.5f, z = (minZ + maxZ - side) * 0.5f, side = side };
            }
            else
            {
                float half = last * 1.35f;
                frame = new Frame { x = eye.x - half, z = eye.z - half, side = 2f * half };
            }

            var tex = reuse != null && reuse.width == size ? reuse : new Texture2D(size, size, TextureFormat.RGBA32, false) { filterMode = FilterMode.Bilinear, hideFlags = HideFlags.HideAndDontSave };
            var px = new Color32[size * size];
            for (int i = 0; i < px.Length; i++) px[i] = Background;
            float scale = size / frame.side;
            int dot = Mathf.Clamp(Mathf.RoundToInt(2.5f * scale), 1, 3);

            // outside the view first, so the trees the camera sees are drawn on top
            for (int pass = 0; pass < 2; pass++)
                foreach (var t in trees)
                {
                    if (t.inView != (pass == 1)) continue;
                    Color c = forest.RingColour(t.ring);
                    if (t.inBand) c = Color.Lerp(c, Color.white, 0.5f);
                    if (!t.inView) c *= wholeForest ? 0.6f : 0.4f;
                    c.a = 1f;
                    Dot(px, size, (t.position.x - frame.x) * scale, (t.position.z - frame.z) * scale, dot, c);
                }

            // the rings where the ground meets the LOD distances around the camera (a tree of Reference Size)
            float h = eye.y - forest.GroundHeight;
            var centre = new Vector2((eye.x - frame.x) * scale, (eye.z - frame.z) * scale);
            for (int k = 0; k < rings; k++)
            {
                Color c = forest.RingColour(k);
                Ring(px, size, centre, AskrForest.OnGround(forest.lodDistances[k], h) * scale, c);
                if (forest.crossFadeBand > 0f)
                    Ring(px, size, centre, AskrForest.OnGround(forest.lodDistances[k] * (1f - forest.crossFadeBand), h) * scale, c * 0.55f);
            }

            // the camera and its horizontal field of view
            Vector3 f = Vector3.ProjectOnPlane(cam.transform.forward, Vector3.up);
            var forward = f.sqrMagnitude > 1e-4f ? new Vector2(f.x, f.z).normalized : Vector2.up;
            float hfov = Camera.VerticalToHorizontalFieldOfView(cam.fieldOfView, cam.aspect) * 0.5f * Mathf.Deg2Rad;
            float reach = size * 1.5f;
            foreach (float a in new[] { -hfov, hfov })
            {
                Vector2 dir = Rotate(forward, a);
                Line(px, size, centre, centre + dir * reach, new Color(1f, 1f, 1f, 0.85f));
            }
            Dot(px, size, centre.x, centre.y, 4, Color.white);

            // 100 m scale bar, lower left
            float bar = 100f * scale;
            if (bar > size * 0.6f) bar = 10f * scale;
            var from = new Vector2(16f, 16f);
            Line(px, size, from, from + Vector2.right * bar, Color.white);
            Line(px, size, from + Vector2.up * 4f, from - Vector2.up * 4f, Color.white);
            Line(px, size, from + new Vector2(bar, 4f), from + new Vector2(bar, -4f), Color.white);

            tex.SetPixels32(px);
            tex.Apply(false);
            return tex;
        }

        /// <summary>Length (m) of the scale bar the map drew.</summary>
        public static float ScaleBarMetres(Frame frame, int size) => 100f * size / frame.side > size * 0.6f ? 10f : 100f;

        static Vector2 Rotate(Vector2 v, float a) => new Vector2(v.x * Mathf.Cos(a) - v.y * Mathf.Sin(a), v.x * Mathf.Sin(a) + v.y * Mathf.Cos(a));

        static void Dot(Color32[] px, int size, float x, float y, int r, Color c)
        {
            int cx = Mathf.RoundToInt(x), cy = Mathf.RoundToInt(y);
            Color32 c32 = c;
            for (int dy = -r + 1; dy < r; dy++)
                for (int dx = -r + 1; dx < r; dx++)
                {
                    int px0 = cx + dx, py0 = cy + dy;
                    if (px0 < 0 || py0 < 0 || px0 >= size || py0 >= size) continue;
                    px[py0 * size + px0] = c32;
                }
        }

        static void Ring(Color32[] px, int size, Vector2 centre, float radius, Color c)
        {
            if (radius <= 0f) return;
            int steps = Mathf.Clamp(Mathf.CeilToInt(radius * 6f), 32, 4096);
            Vector2 prev = centre + new Vector2(radius, 0f);
            for (int i = 1; i <= steps; i++)
            {
                float a = i * Mathf.PI * 2f / steps;
                Vector2 next = centre + new Vector2(Mathf.Cos(a), Mathf.Sin(a)) * radius;
                Line(px, size, prev, next, c);
                prev = next;
            }
        }

        static void Line(Color32[] px, int size, Vector2 a, Vector2 b, Color c)
        {
            Color32 c32 = c;
            float len = Vector2.Distance(a, b);
            int steps = Mathf.Max(1, Mathf.CeilToInt(len));
            for (int i = 0; i <= steps; i++)
            {
                Vector2 p = Vector2.Lerp(a, b, i / (float)steps);
                int x = Mathf.RoundToInt(p.x), y = Mathf.RoundToInt(p.y);
                if (x < 0 || y < 0 || x >= size || y >= size) continue;
                px[y * size + x] = c32;
            }
        }
    }
}
