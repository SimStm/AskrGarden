// The wind every AskrGarden vegetation material reads. Unity does not pass a WindZone to custom shaders, so this
// component publishes the wind as global shader values (outside UnityPerMaterial: the SRP Batcher and the GPU
// Resident Drawer keep working). One per scene. Without it, each material uses its own default strength.
using UnityEngine;

namespace AskrGarden
{
    [ExecuteAlways]
    [DisallowMultipleComponent]
    [AddComponentMenu("AskrGarden/Askr Wind")]
    public sealed class AskrWind : MonoBehaviour
    {
        public enum Source
        {
            /// <summary>The values on this component.</summary>
            Artificial,
            /// <summary>Direction, strength and turbulence of a WindZone, scaled by the values here.</summary>
            WindZone,
        }

        [Tooltip("Artificial: the values below. Wind Zone: direction, main and turbulence come from the zone.")]
        public Source source = Source.Artificial;

        [Tooltip("Used when Source is Wind Zone. Empty: the first WindZone found in the scene.")]
        public WindZone windZone;

        [Tooltip("Artificial source: the wind blows along this object's forward (blue) axis.")]
        [Range(0f, 1f)] public float strength = 0.3f;

        [Tooltip("Wind Zone source: strength = the zone's Main times this.")]
        [Min(0f)] public float zoneStrengthScale = 0.5f;

        [Header("Gusts")]
        [Tooltip("Size of a gust on the ground, in metres.")]
        [Min(1f)] public float gustSize = 40f;

        [Tooltip("How fast gusts travel, in metres per second.")]
        [Min(0f)] public float gustSpeed = 6f;

        [Tooltip("0 = steady wind, 1 = the wind drops to nothing between gusts.")]
        [Range(0f, 1f)] public float gustAmount = 0.5f;

        [Header("Distance fade")]
        [Tooltip("Distance where the motion starts to fade. Leaf flutter fades at half of it.")]
        [Min(0f)] public float fadeStart = 60f;

        [Tooltip("Distance where the motion is gone. Keep it before the impostor takes over.")]
        [Min(0.01f)] public float fadeEnd = 120f;

        static readonly int DirectionId = Shader.PropertyToID("_AskrWindDirection");
        static readonly int GustId = Shader.PropertyToID("_AskrWindGust");
        static readonly int FadeId = Shader.PropertyToID("_AskrWindFade");

        void OnEnable() => Publish();

        void Update() => Publish();

        void OnDisable() => Shader.SetGlobalVector(GustId, Vector4.zero); // w = 0: materials use their default

        void OnValidate()
        {
            fadeEnd = Mathf.Max(fadeEnd, fadeStart + 0.01f);
            if (isActiveAndEnabled) Publish();
        }

        /// <summary>Send the current values to the shaders. Called every frame; call it after changing values by script.</summary>
        public void Publish()
        {
            Vector3 direction = transform.forward;
            float s = strength;
            float gusts = gustAmount;
            if (source == Source.WindZone)
            {
                if (windZone == null) windZone = FindFirstObjectByType<WindZone>();
                if (windZone != null)
                {
                    direction = windZone.transform.forward;
                    s = Mathf.Clamp01(windZone.windMain * zoneStrengthScale);
                    gusts = Mathf.Clamp01(gustAmount * (0.5f + windZone.windTurbulence));
                }
            }
            direction.y = 0f;
            direction = direction.sqrMagnitude > 1e-6f ? direction.normalized : Vector3.right;
            Shader.SetGlobalVector(DirectionId, new Vector4(direction.x, direction.y, direction.z, s));
            Shader.SetGlobalVector(GustId, new Vector4(gustSize, gustSpeed, gusts, 1f));
            Shader.SetGlobalVector(FadeId, new Vector4(fadeStart, fadeEnd, 0f, 0f));
        }
    }
}
