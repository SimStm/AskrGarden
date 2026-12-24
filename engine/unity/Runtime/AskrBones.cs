// A tree with bones that stands by physics: every bone is a rigid body held by a spring at its joint. Made by
// Assets > AskrGarden > Make Physics And Sway Prefabs. The spring keeps the shape the tree was exported in, so gravity
// is off while it stands and comes on when it falls.
using System.Collections.Generic;
using UnityEngine;

namespace AskrGarden
{
    [DisallowMultipleComponent]
    [AddComponentMenu("AskrGarden/Askr Bones")]
    public sealed class AskrBones : MonoBehaviour
    {
        [Tooltip("The joints of the trunk, from the ground up. The first one holds the tree to the ground.")]
        public ConfigurableJoint[] trunk = new ConfigurableJoint[0];

        [Tooltip("Lean, in degrees per second, a felled tree starts with.")]
        [Min(0f)] public float fellSpeed = 6f;

        [Tooltip("How much stiffer the trunk gets when the tree is cut: it now carries the weight of the crown.")]
        [Min(1f)] public float fellTrunkStiffness = 4f;

        [Tooltip("How much stiffer the branches get. Low values lay the crown flat.")]
        [Min(1f)] public float fellBranchStiffness = 3f;

        [Tooltip("How much slower the branches give way under a cut tree. Low values make it bounce on its crown.")]
        [Min(1f)] public float fellBranchDamping = 12f;

        readonly List<Rigidbody> bodies = new List<Rigidbody>();

        public bool Felled { get; private set; }

        void Awake() => Prepare();

        /// <summary>The bodies of one tree overlap where branches leave the trunk: they must not push each other.</summary>
        public void Prepare()
        {
            bodies.Clear();
            GetComponentsInChildren(true, bodies);
            Collider[] own = GetComponentsInChildren<Collider>(true);
            for (int i = 0; i < own.Length; i++)
                for (int j = i + 1; j < own.Length; j++) Physics.IgnoreCollision(own[i], own[j]);
        }

        /// <summary>Push the tree at a world point (N s): the nearest bone takes it and swings back.</summary>
        public void Push(Vector3 point, Vector3 impulse)
        {
            if (bodies.Count == 0) Prepare();
            Rigidbody nearest = null;
            float best = float.MaxValue;
            foreach (Rigidbody body in bodies)
            {
                if (body == null || body.isKinematic) continue;
                float d = (body.worldCenterOfMass - point).sqrMagnitude;
                if (d < best) { best = d; nearest = body; }
            }
            if (nearest != null) nearest.AddForceAtPosition(impulse, point, ForceMode.Impulse);
        }

        /// <summary>Cut the tree: it turns about its foot and falls in this direction (world).</summary>
        public void Fell(Vector3 direction)
        {
            if (Felled || trunk.Length == 0 || trunk[0] == null) return;
            if (bodies.Count == 0) Prepare();
            Felled = true;
            direction.y = 0f;
            direction = direction.sqrMagnitude > 1e-6f ? direction.normalized : transform.forward;
            foreach (ConfigurableJoint joint in GetComponentsInChildren<ConfigurableJoint>())
            {
                JointDrive drive = joint.slerpDrive;
                int place = System.Array.IndexOf(trunk, joint);
                drive.positionSpring *= place == 0 ? 0f : place > 0 ? fellTrunkStiffness : fellBranchStiffness;
                drive.positionDamper *= place == 0 ? 0f : place > 0 ? fellTrunkStiffness : fellBranchDamping;
                joint.slerpDrive = drive;
            }
            // The stump turns inside the ground: its collider would be thrown out of it.
            if (trunk[0].TryGetComponent(out Collider stump)) stump.enabled = false;
            Vector3 spin = Vector3.Cross(Vector3.up, direction) * (fellSpeed * Mathf.Deg2Rad);
            Vector3 pivot = trunk[0].transform.position;
            foreach (Rigidbody body in bodies)
            {
                if (body == null || body.isKinematic) continue;
                body.useGravity = true;
                body.angularDamping = 1f;
                body.collisionDetectionMode = CollisionDetectionMode.ContinuousSpeculative;
                body.angularVelocity = spin;
                body.linearVelocity = Vector3.Cross(spin, body.worldCenterOfMass - pivot);
            }
        }
    }
}
