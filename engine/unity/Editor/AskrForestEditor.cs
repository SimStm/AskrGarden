// Inspector of AskrForest: a short explanation, the settings in cards that fold, what the last frame drew, the trees per
// distance and a map of them seen from above.
using System;
using System.IO;
using System.Text;
using UnityEditor;
using UnityEngine;

namespace AskrGarden.Editor
{
    [CustomEditor(typeof(AskrForest))]
    sealed class AskrForestEditor : UnityEditor.Editor
    {
        const string About =
            "Draws the trees below in bulk. Near the camera a tree is a full mesh, farther a lighter one, and past the last distance " +
            "its impostor; between two levels it dissolves instead of popping. The trees stay ordinary trees: paint, place, move and " +
            "delete them as usual, and click one in the Scene view to select it.";

        static readonly (string title, string help, string[] fields)[] Sections =
        {
            ("Trees", "Terrains: trees painted with the Paint Trees tool. Groups: objects with trees below them.",
                new[] { "terrains", "groups", "autoRebuild", "drawWith", "culling" }),
            ("Levels Of Detail", "The distances are for a tree of Reference Size; smaller models switch closer. Turn on Debug View to see them.",
                new[] { "lodDistances", "referenceSize", "crossFadeBand", "animateFadeNoise" }),
            ("Shadows And Light", "Shadows come from lighter meshes than what the camera sees.", new[] { "shadowDistance", "lightProbes" }),
            ("Reach And Grouping", "Only cells near the camera look at each tree in each frame; the rest draw lists made once.",
                new[] { "maxDistance", "cellSize", "blockCells" }),
            ("Debug", "Debug View paints the trees by level in every view. Debug Gizmos draws helpers in the Scene view, while its Gizmos button is on.",
                new[] { "debugView", "debugGizmos", "debugCamera", "customDebugCamera" }),
        };

        const string Prefs = "AskrGarden.Forest.";
        AskrForest.Census census;
        double censusAt, mapAt;
        Texture2D map;
        AskrForestMap.Frame frame;
        bool mapWhole;
        static bool whole, live = true;

        static bool IsOpen(string title) => EditorPrefs.GetBool(Prefs + title, title != "Debug" && title != "Reach And Grouping");

        public override bool RequiresConstantRepaint() => IsOpen("Debug") && live;

        void OnDisable()
        {
            if (map) DestroyImmediate(map);
        }

        public override void OnInspectorGUI()
        {
            var forest = (AskrForest)target;
            serializedObject.Update();
            EditorGUILayout.HelpBox(About, MessageType.None);
            foreach (var section in Sections)
            {
                bool open = EditorGUILayout.BeginFoldoutHeaderGroup(IsOpen(section.title), new GUIContent(section.title, section.help));
                EditorPrefs.SetBool(Prefs + section.title, open);
                EditorGUILayout.EndFoldoutHeaderGroup(); // before the fields: lists may not sit inside a header group
                if (!open) continue;
                using (new EditorGUILayout.VerticalScope(EditorStyles.helpBox))
                {
                    GUILayout.Label(section.help, EditorStyles.wordWrappedMiniLabel);
                    foreach (string field in section.fields)
                        if (field != "customDebugCamera" || forest.debugCamera == AskrForest.DebugCameraSource.Custom)
                            EditorGUILayout.PropertyField(serializedObject.FindProperty(field), true);
                    if (section.title == "Trees") Found(forest);
                    if (section.title == "Debug") { serializedObject.ApplyModifiedProperties(); Readout(forest); }
                }
            }
            serializedObject.ApplyModifiedProperties();
            if (GUILayout.Button(new GUIContent("Rebuild", "Read the trees again.")))
            {
                forest.Rebuild();
                SceneView.RepaintAll();
            }
        }

        static void Found(AskrForest forest)
        {
            if (!forest.isActiveAndEnabled) return;
            GUILayout.Label($"{forest.TreeCount:N0} trees of {forest.ModelCount} models.", EditorStyles.miniLabel);
            if (forest.WithoutInstancing.Count > 0)
            {
                EditorGUILayout.HelpBox($"{forest.WithoutInstancing.Count} materials of these trees have GPU Instancing off. A build then draws those trees one by one.", MessageType.Warning);
                if (GUILayout.Button("Turn On GPU Instancing"))
                {
                    var materials = new System.Collections.Generic.List<Material>(forest.WithoutInstancing).FindAll(m => m).ToArray();
                    Undo.RecordObjects(materials, "Turn On GPU Instancing");
                    foreach (Material m in materials) { m.enableInstancing = true; EditorUtility.SetDirty(m); }
                    AssetDatabase.SaveAssets();
                    forest.Rebuild();
                }
            }
            if (forest.TreeCount == 0)
                EditorGUILayout.HelpBox("No trees found. Add a Terrain with painted trees, or a parent object with AskrGarden trees below it.", MessageType.Info);
            else if (forest.drawWith == AskrForest.DrawMode.Automatic && forest.WhyInstancing != "")
                EditorGUILayout.HelpBox("Drawn with plain instancing, which costs more script time: " + forest.WhyInstancing + ".", MessageType.Info);
        }

        // ---- debug ----------------------------------------------------------------------------------------------------

        void Readout(AskrForest forest)
        {
            if (!forest.isActiveAndEnabled) return;
            Camera camera = forest.DebugCameraResolved;
            if (!camera)
            {
                EditorGUILayout.HelpBox("No debug camera: tag the game camera MainCamera, open a Scene view, or set a custom camera.", MessageType.Info);
                return;
            }
            int rings = forest.RingCount + 1;
            AskrForest.FrameStats stats = forest.LastStats;
            GUILayout.Label("Last frame drawn for " + (stats.frame >= 0 ? stats.camera : camera.name), EditorStyles.boldLabel);
            if (stats.onCard) GUILayout.Label("The graphics card picked the levels, so there are no counts. Set Draw With to Instancing to see them.", EditorStyles.wordWrappedMiniLabel);
            else if (stats.trees.Length != rings) GUILayout.Label("Nothing yet.", EditorStyles.miniLabel);
            else
            {
                Row(null, "", "Trees", "Triangles", "", true);
                for (int k = 0; k < rings; k++) Row(forest.RingColour(k), forest.RingName(k), stats.trees[k].ToString("N0"), Millions(stats.triangles[k]), "", false);
                GUILayout.Label($"{stats.calls:N0} draw calls, {stats.shadowCalls:N0} for shadows. {stats.cellsPerTree} cells with a level per tree, " +
                                $"{stats.cells} cells and {stats.blocks} blocks of the last level. A tree that dissolves counts twice.", EditorStyles.wordWrappedMiniLabel);
            }

            double now = EditorApplication.timeSinceStartup;
            if (census == null || census.trees.Length != rings || live && now - censusAt > 0.5) { census = forest.TakeCensus(camera); censusAt = now; }
            GUILayout.Label($"All {census.total:N0} trees, seen from {census.camera}", EditorStyles.boldLabel);
            Row(null, "", "Trees", "In view", "Triangles", true);
            for (int k = 0; k < rings; k++) Row(forest.RingColour(k), forest.RingName(k), census.trees[k].ToString("N0"), census.inView[k].ToString("N0"), Millions(census.trianglesInView[k]), false);

            using (new EditorGUILayout.HorizontalScope())
            {
                whole = GUILayout.Toolbar(whole ? 1 : 0, new[] { "Around the camera", "Whole forest" }, EditorStyles.miniButton) == 1;
                live = GUILayout.Toggle(live, new GUIContent("Live", "Work the counts and the map out again every second."), EditorStyles.miniButton, GUILayout.Width(44));
            }
            if (!map || mapWhole != whole || live && now - mapAt > 1.0)
            {
                map = AskrForestMap.Build(forest, camera, whole, 768, map, out frame);
                mapAt = now;
                mapWhole = whole;
            }
            Rect r = GUILayoutUtility.GetAspectRect(1f);
            GUI.DrawTexture(r, map, ScaleMode.ScaleToFit, false);
            GUI.Label(new Rect(r.x + 12f, r.yMax - 36f, 80f, 16f), AskrForestMap.ScaleBarMetres(frame, map.width).ToString("0") + " m", EditorStyles.whiteMiniLabel);
            GUILayout.Label("One dot per tree, in the colour of its level: dim outside the view, pale while it dissolves. Up is +Z.", EditorStyles.wordWrappedMiniLabel);
            if (GUILayout.Button("Save Map And Counts...")) Save(forest, camera);
        }

        static string Millions(long n) => n >= 100000 ? (n / 1000000.0).ToString("0.00") + " M" : n.ToString("N0");

        static void Row(Color? colour, string a, string b, string c, string d, bool header)
        {
            GUIStyle style = header ? EditorStyles.miniBoldLabel : EditorStyles.miniLabel;
            using (new EditorGUILayout.HorizontalScope())
            {
                Rect swatch = GUILayoutUtility.GetRect(12f, 12f, GUILayout.Width(12f));
                if (colour.HasValue) EditorGUI.DrawRect(new Rect(swatch.x, swatch.y + 2f, 10f, 10f), colour.Value);
                GUILayout.Label(a, style, GUILayout.MinWidth(110f));
                GUILayout.Label(b, style, GUILayout.Width(62f));
                GUILayout.Label(c, style, GUILayout.Width(62f));
                if (d != "") GUILayout.Label(d, style, GUILayout.Width(62f));
            }
        }

        static void Save(AskrForest forest, Camera camera)
        {
            string path = EditorUtility.SaveFilePanel("Save the map", "", "askr-forest-map.png", "png");
            if (path == "") return;
            Texture2D big = AskrForestMap.Build(forest, camera, whole, 2048, null, out AskrForestMap.Frame at);
            File.WriteAllBytes(path, big.EncodeToPNG());
            DestroyImmediate(big);
            AskrForest.Census c = forest.TakeCensus(camera);
            var text = new StringBuilder();
            text.AppendLine($"{forest.name}, seen from {c.camera} at {c.eye}. Map: {at.side:0} m across, lower left corner x {at.x:0}, z {at.z:0}.");
            text.AppendLine("Level\tTrees\tIn view\tDissolving\tTriangles in view");
            for (int k = 0; k < c.trees.Length; k++) text.AppendLine($"{forest.RingName(k)}\t{c.trees[k]}\t{c.inView[k]}\t{c.inBand[k]}\t{c.trianglesInView[k]}");
            text.AppendLine($"Total\t{c.total}");
            File.WriteAllText(Path.ChangeExtension(path, ".txt"), text.ToString());
            EditorUtility.RevealInFinder(path);
        }

        [MenuItem("GameObject/AskrGarden/Askr Forest", false, 10)]
        static void Create(MenuCommand command)
        {
            var made = new GameObject("Askr Forest");
            GameObjectUtility.SetParentAndAlign(made, command.context as GameObject);
            made.AddComponent<AskrForest>();
            Undo.RegisterCreatedObjectUndo(made, "Create Askr Forest");
            Selection.activeObject = made;
        }
    }
}
