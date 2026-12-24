// Editor script for scripts/unity_fbx_check.py: imports the FBX in Assets/Tree and writes fbx_check.txt.
using System.Collections.Generic;
using System.IO;
using System.Text;
using UnityEditor;
using UnityEngine;

public static class FbxCheck
{
    public static void Run()
    {
        var sb = new StringBuilder();
        AssetDatabase.Refresh(ImportAssetOptions.ForceUpdate);
        var guids = AssetDatabase.FindAssets("t:Model", new[] { "Assets/Tree" });
        if (guids.Length == 0) { File.WriteAllText("fbx_check.txt", "no model found in Assets/Tree\n"); return; }
        var path = AssetDatabase.GUIDToAssetPath(guids[0]);
        sb.AppendLine("file: " + path);
        var importer = (ModelImporter)AssetImporter.GetAtPath(path);
        sb.AppendLine("importer: " + (importer != null));
        if (importer != null)
        {
            sb.AppendLine("fileScale: " + importer.fileScale + " useFileScale: " + importer.useFileScale + " globalScale: " + importer.globalScale);
            sb.AppendLine("importedTakeCount: " + importer.importedTakeInfos.Length);
        }
        var go = AssetDatabase.LoadAssetAtPath<GameObject>(path);
        sb.AppendLine("root: " + (go ? go.name : "null"));
        if (go)
        {
            var lodGroup = go.GetComponentInChildren<LODGroup>();
            sb.AppendLine("lodGroup: " + (lodGroup ? lodGroup.lodCount.ToString() : "none"));
            foreach (var mf in go.GetComponentsInChildren<MeshFilter>(true))
            {
                var m = mf.sharedMesh;
                var uv1 = new List<Vector2>(); var uv2 = new List<Vector4>(); var uv3 = new List<Vector4>();
                m.GetUVs(0, uv1); m.GetUVs(1, uv2); m.GetUVs(2, uv3);
                var mats = mf.GetComponent<MeshRenderer>().sharedMaterials;
                var names = new List<string>();
                foreach (var mat in mats)
                {
                    var tex = mat ? mat.mainTexture : null;
                    var bump = mat && mat.HasProperty("_BumpMap") ? mat.GetTexture("_BumpMap") : null;
                    names.Add((mat ? mat.name : "null") + "(" + (mat ? mat.shader.name : "") + ", tex=" + (tex ? tex.name : "none")
                        + ", normal=" + (bump ? bump.name : "none") + ", mode=" + (mat ? mat.GetFloat("_Mode").ToString() : "-") + ")");
                }
                sb.AppendLine(string.Format("mesh {0}: verts={1} tris={2} submeshes={3} uv0={4} uv1={5} uv2={6} colors={7} normals={8} bounds={9} uv1[0]={10} col[0]={11} mats=[{12}]",
                    mf.name, m.vertexCount, m.triangles.Length / 3, m.subMeshCount, uv1.Count, uv2.Count, uv3.Count, m.colors.Length, m.normals.Length,
                    m.bounds.size.ToString("F3"), uv2.Count > 0 ? uv2[0].ToString("F3") : "-", m.colors.Length > 0 ? m.colors[0].ToString("F3") : "-",
                    string.Join(", ", names)));
            }
            var copy = Object.Instantiate(go); // skinned meshes: at rest they must sit where the mesh is, and bend with a bone
            foreach (var r in copy.GetComponentsInChildren<SkinnedMeshRenderer>(true))
            {
                var rest = new Mesh(); r.BakeMesh(rest);
                float off = 0, moved = 0;
                var a = r.sharedMesh.vertices; var b = rest.vertices;
                for (int i = 0; i < a.Length; i++) off = Mathf.Max(off, (r.transform.TransformPoint(a[i]) - r.transform.TransformPoint(b[i])).magnitude);
                float worst = 0; string where = "";
                for (int i = 0; i < r.bones.Length; i++)
                {
                    var rel = r.transform.worldToLocalMatrix * r.bones[i].localToWorldMatrix * r.sharedMesh.bindposes[i];
                    float gap = 0;
                    for (int k = 0; k < 16; k++) gap = Mathf.Max(gap, Mathf.Abs(rel[k] - (k % 5 == 0 ? 1 : 0)));
                    if (gap > worst) { worst = gap; where = r.bones[i].name; }
                }
                var weights = r.sharedMesh.boneWeights; float low = 1;
                foreach (var w in weights) low = Mathf.Min(low, w.weight0 + w.weight1 + w.weight2 + w.weight3);
                sb.AppendLine(string.Format("bind {0}: largest gap from rest {1:F6} at {2}, smallest weight sum {3:F6}", r.name, worst, where, low));
                var bone = r.bones[r.bones.Length / 2];
                var keep = bone.localRotation;
                bone.localRotation = keep * Quaternion.Euler(20, 0, 0);
                var bent = new Mesh(); r.BakeMesh(bent);
                var c = bent.vertices; int n = 0;
                for (int i = 0; i < c.Length; i++) { var d = (c[i] - b[i]).magnitude; moved = Mathf.Max(moved, d); if (d > 0.001f) n++; }
                bone.localRotation = keep;
                sb.AppendLine(string.Format("skin {0}: verts={1} tris={2} bones={3} root={4} restError={5:F5} bent {6}: {7} verts, up to {8:F3} m uv1={9} colors={10} bounds={11}",
                    r.name, a.Length, r.sharedMesh.triangles.Length / 3, r.bones.Length, r.rootBone ? r.rootBone.name : "none", off, bone.name, n, moved,
                    r.sharedMesh.uv2.Length, r.sharedMesh.colors.Length, r.sharedMesh.bounds.size.ToString("F3")));
            }
            Object.DestroyImmediate(copy);
        }
        File.WriteAllText("fbx_check.txt", sb.ToString());
    }
}
