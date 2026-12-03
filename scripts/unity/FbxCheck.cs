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
        }
        File.WriteAllText("fbx_check.txt", sb.ToString());
    }
}
