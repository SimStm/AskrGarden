// Prefabs for a tree exported with bones, made from <name>_Tree.prefab and the "bones" of <name>_export.json:
//   <name>_Physics.prefab  rigid bodies, spring joints and capsule colliders, with AskrBones (push, fell)
//   <name>_Sway.prefab     an Animator that loops <name>_Sway.anim, a sway baked into the bones
// Both use copies of the materials with the shader wind off: bones and shader must not move the same tree twice.
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEditor.Animations;
using UnityEngine;

namespace AskrGarden.Editor
{
    public static class AskrBoneSetup
    {
        const float Density = 800f;       // green wood, kg/m3
        const float SwayStrength = 0.4f;  // of the largest angles in wind.profile
        const float SwaySeconds = 8f;
        const int SwayKeys = 15;          // per second

        sealed class Bone
        {
            public string name;
            public int parent, level;
            public Vector3 head, tail; // world, with the tree at the origin
            public float radius, tip;
            public Transform transform;
            public float mass;
            public Vector3 centre;
        }

        [MenuItem("Assets/AskrGarden/Make Physics And Sway Prefabs", false, 2001)]
        static void MakeSelected()
        {
            var made = new List<Object>();
            foreach (string json in AskrTreeSetup.SelectedExports().ToList())
            {
                GameObject physics = MakePhysics(json), sway = MakeSway(json);
                if (physics != null) made.Add(physics);
                if (sway != null) made.Add(sway);
            }
            if (made.Count == 0)
                EditorUtility.DisplayDialog("AskrGarden", "No tree with bones in the selection. Export it as FBX with Export bones on.", "OK");
            else
                Selection.objects = made.ToArray();
        }

        [MenuItem("Assets/AskrGarden/Make Physics And Sway Prefabs", true)]
        static bool MakeSelectedValid() => AskrTreeSetup.SelectedExports().Any();

        /// <summary>The tree as spring-held rigid bodies. Returns the prefab, or null when the export has no bones.</summary>
        public static GameObject MakePhysics(string jsonPath)
        {
            GameObject tree = Open(jsonPath, out object root, out List<Bone> bones, out string stem);
            if (tree == null) return null;
            try
            {
                object profile = AskrJson.Get(AskrJson.Get(root, "wind"), "profile");
                float swayHz = (float)AskrJson.Num(profile, "sway_hz", 0.25), branchHz = (float)AskrJson.Num(profile, "branch_hz", 0.6);
                var children = bones.Select(_ => new List<int>()).ToArray();
                for (int i = 0; i < bones.Count; i++)
                    if (bones[i].parent >= 0) children[bones[i].parent].Add(i);

                var trunk = new List<ConfigurableJoint>();
                for (int i = 0; i < bones.Count; i++)
                {
                    Bone bone = bones[i];
                    var body = bone.transform.gameObject.AddComponent<Rigidbody>();
                    body.useGravity = false;
                    if (bone.parent < 0) { body.isKinematic = true; continue; }

                    float girth = Mathf.Max((bone.radius + 2f * bone.tip) / 3f, 0.01f), length = (bone.tail - bone.head).magnitude;
                    Vector3 along = bone.transform.InverseTransformPoint(bone.tail);
                    float scale = Mathf.Max(bone.transform.lossyScale.x, 1e-6f);
                    var capsule = bone.transform.gameObject.AddComponent<CapsuleCollider>();
                    capsule.direction = Mathf.Abs(along.x) > Mathf.Abs(along.y)
                        ? (Mathf.Abs(along.x) > Mathf.Abs(along.z) ? 0 : 2) : (Mathf.Abs(along.y) > Mathf.Abs(along.z) ? 1 : 2);
                    capsule.radius = girth / scale;
                    capsule.height = Mathf.Max(length, 2f * girth) / scale;
                    capsule.center = along * 0.5f;

                    body.mass = bone.mass;
                    body.solverIterations = 20;
                    body.solverVelocityIterations = 4;
                    body.maxAngularVelocity = 20f;
                    body.angularDamping = 0.4f;
                    body.maxDepenetrationVelocity = 1f;

                    // The spring that makes everything beyond this joint swing at the frequency of the wind profile.
                    float inertia = Inertia(bones, children, i, bone.head);
                    float omega = 2f * Mathf.PI * (bone.level == 0 ? Mathf.Max(swayHz, 0.2f) * (trunk.Count == 0 ? 2f : 8f) : Mathf.Max(branchHz, 0.3f) * 1.5f);
                    var joint = bone.transform.gameObject.AddComponent<ConfigurableJoint>();
                    joint.connectedBody = bones[bone.parent].transform.GetComponent<Rigidbody>();
                    joint.anchor = Vector3.zero;
                    joint.axis = along.normalized;
                    joint.secondaryAxis = Vector3.Cross(along, Mathf.Abs(along.normalized.x) < 0.7f ? Vector3.right : Vector3.up).normalized;
                    if (bone.level == 0) joint.angularXMotion = ConfigurableJointMotion.Locked; // a trunk bends, it does not twist
                    joint.xMotion = joint.yMotion = joint.zMotion = ConfigurableJointMotion.Locked;
                    joint.rotationDriveMode = RotationDriveMode.Slerp;
                    joint.slerpDrive = new JointDrive
                    {
                        positionSpring = inertia * omega * omega,
                        positionDamper = 2f * 0.3f * inertia * omega,
                        maximumForce = float.MaxValue,
                    };
                    joint.projectionMode = JointProjectionMode.PositionAndRotation;
                    joint.projectionDistance = 0.02f;
                    joint.enablePreprocessing = false;
                    if (bone.level == 0) trunk.Add(joint);
                }
                tree.AddComponent<AskrBones>().trunk = trunk.ToArray();
                foreach (SkinnedMeshRenderer skin in tree.GetComponentsInChildren<SkinnedMeshRenderer>(true)) skin.updateWhenOffscreen = true;
                return PrefabUtility.SaveAsPrefabAsset(tree, stem + "_Physics.prefab");
            }
            finally
            {
                Object.DestroyImmediate(tree);
            }
        }

        /// <summary>The tree with a looping sway in its bones. Returns the prefab, or null when the export has no bones.</summary>
        public static GameObject MakeSway(string jsonPath)
        {
            GameObject tree = Open(jsonPath, out object root, out List<Bone> bones, out string stem);
            if (tree == null) return null;
            try
            {
                var clip = new AnimationClip { name = Path.GetFileName(stem) + "_Sway", frameRate = 30f };
                Sway(clip, tree.transform, bones, AskrJson.Get(AskrJson.Get(root, "wind"), "profile"));
                AnimationClipSettings settings = AnimationUtility.GetAnimationClipSettings(clip);
                settings.loopTime = true;
                AnimationUtility.SetAnimationClipSettings(clip, settings);
                string clipPath = stem + "_Sway.anim", controllerPath = stem + "_Sway.controller";
                clip = Save(clip, clipPath);
                AssetDatabase.DeleteAsset(controllerPath);
                AnimatorController controller = AnimatorController.CreateAnimatorControllerAtPathWithClip(controllerPath, clip);
                Animator animator = tree.GetComponent<Animator>();
                if (animator == null) animator = tree.AddComponent<Animator>();
                animator.runtimeAnimatorController = controller;
                animator.applyRootMotion = false;
                animator.cullingMode = AnimatorCullingMode.CullCompletely;
                return PrefabUtility.SaveAsPrefabAsset(tree, stem + "_Sway.prefab");
            }
            finally
            {
                Object.DestroyImmediate(tree);
            }
        }

        static void Sway(AnimationClip clip, Transform tree, List<Bone> bones, object profile)
        {
            float swayDeg = (float)AskrJson.Num(profile, "sway_deg", 3) * SwayStrength, branchDeg = (float)AskrJson.Num(profile, "branch_deg", 12) * SwayStrength;
            // whole turns in the clip, so that the end meets the start
            int swayTurns = Mathf.Max(1, Mathf.RoundToInt((float)AskrJson.Num(profile, "sway_hz", 0.25) * SwaySeconds));
            int branchTurns = Mathf.Max(1, Mathf.RoundToInt((float)AskrJson.Num(profile, "branch_hz", 0.6) * SwaySeconds));
            Dictionary<string, int> chain = bones.GroupBy(b => Stem(b.name)).ToDictionary(g => g.Key, g => g.Count());
            int keys = Mathf.RoundToInt(SwaySeconds * SwayKeys);
            foreach (Bone bone in bones.Where(b => b.parent >= 0))
            {
                bool trunk = bone.level == 0;
                string stem = Stem(bone.name);
                float phase = trunk ? 0f : Mathf.Repeat(Animator.StringToHash(stem) * 0.000137f, 1f) * 2f * Mathf.PI;
                int turns = trunk ? swayTurns : branchTurns + Mathf.Abs(Animator.StringToHash(stem)) % 2;
                float amount = (trunk ? swayDeg : branchDeg / Mathf.Max(1, bone.level)) / chain[stem];
                Quaternion rest = bone.transform.localRotation, parent = bone.transform.parent.rotation;
                Vector3 bend = Quaternion.Inverse(parent) * tree.TransformDirection(Vector3.back);  // leans towards +X
                Vector3 side = Quaternion.Inverse(parent) * tree.TransformDirection(trunk ? Vector3.right : Vector3.up);
                var x = new Keyframe[keys + 1]; var y = new Keyframe[keys + 1]; var z = new Keyframe[keys + 1]; var w = new Keyframe[keys + 1];
                for (int k = 0; k <= keys; k++)
                {
                    float t = 2f * Mathf.PI * k / keys, time = SwaySeconds * k / keys;
                    float lean = 0.4f + 0.6f * Mathf.Sin(turns * t + phase) * (0.75f + 0.25f * Mathf.Sin(t));
                    float cross = 0.35f * Mathf.Sin((turns + 1) * t + phase * 1.7f);
                    Quaternion q = Quaternion.AngleAxis(amount * lean, bend) * Quaternion.AngleAxis(amount * cross, side) * rest;
                    x[k] = new Keyframe(time, q.x); y[k] = new Keyframe(time, q.y); z[k] = new Keyframe(time, q.z); w[k] = new Keyframe(time, q.w);
                }
                string path = AnimationUtility.CalculateTransformPath(bone.transform, tree);
                clip.SetCurve(path, typeof(Transform), "localRotation.x", new AnimationCurve(x));
                clip.SetCurve(path, typeof(Transform), "localRotation.y", new AnimationCurve(y));
                clip.SetCurve(path, typeof(Transform), "localRotation.z", new AnimationCurve(z));
                clip.SetCurve(path, typeof(Transform), "localRotation.w", new AnimationCurve(w));
            }
            clip.EnsureQuaternionContinuity();
        }

        static string Stem(string bone) => bone.Contains("_") ? bone.Substring(0, bone.LastIndexOf('_')) : bone;

        // Moment of inertia about a point of a bone and everything it carries.
        static float Inertia(List<Bone> bones, List<int>[] children, int first, Vector3 point)
        {
            float sum = 0f;
            var open = new Stack<int>();
            open.Push(first);
            while (open.Count > 0)
            {
                Bone b = bones[open.Pop()];
                float length = (b.tail - b.head).magnitude;
                sum += b.mass * ((b.centre - point).sqrMagnitude + length * length / 12f);
                foreach (int c in children[bones.IndexOf(b)]) open.Push(c);
            }
            return Mathf.Max(sum, 1e-4f);
        }

        // An instance of <name>_Tree.prefab at the origin, with calm materials, and its bones.
        static GameObject Open(string jsonPath, out object root, out List<Bone> bones, out string stem)
        {
            jsonPath = jsonPath.Replace('\\', '/');
            root = AskrJson.Parse(File.ReadAllText(jsonPath));
            stem = jsonPath.Substring(0, jsonPath.Length - "_export.json".Length);
            bones = new List<Bone>();
            if (!(AskrJson.Arr(AskrJson.Get(root, "bones")) is List<object> listed) || listed.Count < 2) return null;
            GameObject prefab = AssetDatabase.LoadAssetAtPath<GameObject>(stem + "_Tree.prefab");
            if (prefab == null) prefab = AskrTreeSetup.SetUp(jsonPath);
            if (prefab == null) return null;
            var tree = (GameObject)PrefabUtility.InstantiatePrefab(prefab);
            tree.transform.SetPositionAndRotation(Vector3.zero, Quaternion.identity);
            var byName = new Dictionary<string, Transform>();
            foreach (SkinnedMeshRenderer skin in tree.GetComponentsInChildren<SkinnedMeshRenderer>(true))
                foreach (Transform t in skin.bones)
                    if (t != null) byName[t.name] = t;
            foreach (Transform t in tree.GetComponentsInChildren<Transform>(true))
                if (!byName.ContainsKey(t.name)) byName[t.name] = t;
            foreach (object o in listed)
            {
                var bone = new Bone
                {
                    name = AskrJson.Str(o, "name"), parent = (int)AskrJson.Num(o, "parent", -1), level = (int)AskrJson.Num(o, "level"),
                    tail = tree.transform.TransformPoint(AskrTreeSetup.TreeToObject(AskrJson.Nums(o, "tail"))), radius = (float)AskrJson.Num(o, "radius", 0.05),
                };
                if (!byName.TryGetValue(bone.name, out bone.transform))
                {
                    Debug.LogWarning("AskrGarden: the model has no bone " + bone.name + "; export it again with its json.");
                    Object.DestroyImmediate(tree);
                    return null;
                }
                bone.head = bone.transform.position;
                bone.tip = bone.radius * 0.6f;
                bones.Add(bone);
            }
            foreach (Bone bone in bones) // the next bone of the same stem says how thick this one ends
            {
                Bone from = bone.parent >= 0 ? bones[bone.parent] : null;
                if (from != null && Stem(from.name) == Stem(bone.name)) from.tip = bone.radius;
            }
            foreach (Bone bone in bones)
            {
                float a = bone.radius, b = bone.tip, length = (bone.tail - bone.head).magnitude, sum = a * a + a * b + b * b;
                bone.mass = Mathf.Max(Density * Mathf.PI * length * sum / 3f, 0.05f);
                bone.centre = Vector3.Lerp(bone.head, bone.tail, (a * a + 2f * a * b + 3f * b * b) / Mathf.Max(4f * sum, 1e-9f));
            }
            Calm(tree, stem);
            return tree;
        }

        static void Calm(GameObject tree, string stem)
        {
            string folder = stem + "_Materials";
            var made = new Dictionary<Material, Material>();
            foreach (SkinnedMeshRenderer skin in tree.GetComponentsInChildren<SkinnedMeshRenderer>(true))
            {
                Material[] slots = skin.sharedMaterials;
                for (int i = 0; i < slots.Length; i++)
                {
                    Material source = slots[i];
                    if (source == null || !source.HasProperty("_Wind") || !AssetDatabase.IsValidFolder(folder)) continue;
                    if (!made.TryGetValue(source, out Material calm))
                    {
                        calm = new Material(source) { name = source.name + "_Bones" };
                        calm.SetFloat("_Wind", 0f);
                        calm.DisableKeyword("_ASKR_WIND");
                        made[source] = calm = Save(calm, folder + "/" + calm.name + ".mat");
                    }
                    slots[i] = calm;
                }
                skin.sharedMaterials = slots;
            }
        }

        // Write over an existing asset, so that references to it stay.
        static T Save<T>(T asset, string path) where T : Object
        {
            var existing = AssetDatabase.LoadAssetAtPath<T>(path);
            if (existing == null) { AssetDatabase.CreateAsset(asset, path); return asset; }
            EditorUtility.CopySerialized(asset, existing);
            Object.DestroyImmediate(asset);
            return existing;
        }
    }
}
