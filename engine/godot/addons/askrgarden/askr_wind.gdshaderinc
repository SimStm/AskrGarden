// AskrGarden wind for Godot 4: the formula set shared by the three engines.
// Our own design, assembled from published concepts (GPU Gems 3 ch. 16 waves and bending, Horizon Zero Dawn
// vegetation talk: hierarchy and distance fade, Book of the Dead: per-vertex pivots). Same layers, defaults and
// global names (snake_case here) as the Unity and Unreal ports.
//
// Globals (Project Settings > Shader Globals; the plugin adds them, askr_wind.gd sets them):
//   askr_wind_dir (vec2, unit, x/z)  askr_wind_strength 0..1  askr_gust_scale (m)  askr_gust_speed (m/s)
//   askr_gust_amount 0..1            askr_fade_start (m)      askr_fade_end (m = impostor switch distance)
//
// Everything is evaluated in WORLD space (so instance rotation and scale are respected) and the caller converts the
// displacement back to model space. Uniform instance scale is assumed.

global uniform vec2 askr_wind_dir;
global uniform float askr_wind_strength;
global uniform float askr_gust_scale;
global uniform float askr_gust_speed;
global uniform float askr_gust_amount;
global uniform float askr_fade_start;
global uniform float askr_fade_end;

const float ASKR_TAU = 6.28318530718;

// GPU Gems 3, listing 16-1: smooth triangle wave in 0..1
float askr_smooth_curve(float x) {
	return x * x * (3.0 - 2.0 * x);
}

float askr_smooth_triangle(float x) {
	return askr_smooth_curve(abs(fract(x + 0.5) * 2.0 - 1.0));
}

// per-instance phase and colour-variation hash from the world position of the object origin
float askr_instance_phase(vec3 origin) {
	return fract(dot(origin.xz, vec2(0.371, 0.613)));
}

// Rodrigues rotation of v about the unit axis k by angle a (radians)
vec3 askr_rotate(vec3 v, vec3 k, float a) {
	float c = cos(a);
	float s = sin(a);
	return v * c + cross(k, v) * s + k * dot(k, v) * (1.0 - c);
}

// Displaces wpos (world metres) and optionally rotates wnrm. Vertex data: flutter_w = COLOR.r, phase = COLOR.g,
// bend_w = COLOR.b, level = CUSTOM0.y, wpivot = world position of the pivot (UV2.xy, CUSTOM0.x in model space).
// Amplitudes are in degrees (sway, branch) and metres (flutter and leaf twist, model units: scaled by `scale`).
// independence 0..1: how far each branch may leave the wind direction.
void askr_wind(inout vec3 wpos, inout vec3 wnrm, vec3 origin, vec3 wpivot, float flutter_w, float phase,
		float bend_w, float level, float t, float scale, float cam_dist,
		float sway_amp, float sway_freq, float branch_amp, float branch_freq, float flutter_amp, float flutter_freq,
		float tree_height, bool rot_normals, float independence, float leaf_twist) {
	const vec3 Y = vec3(0.0, 1.0, 0.0);
	vec2 wd = askr_wind_dir;
	wd = dot(wd, wd) > 1e-6 ? normalize(wd) : vec2(1.0, 0.0);
	vec2 pd = vec2(-wd.y, wd.x); // perpendicular in xz
	vec3 W3 = vec3(wd.x, 0.0, wd.y);
	vec3 P3 = vec3(pd.x, 0.0, pd.y);

	float ph0 = askr_instance_phase(origin);
	// travelling gust: two summed world-space sines of the object origin (B4 "per instance")
	float k = ASKR_TAU / max(askr_gust_scale, 0.01);
	float g = 0.5 + 0.5 * (0.6 * sin(dot(origin.xz, wd) * k - t * askr_gust_speed * k)
			+ 0.4 * sin(dot(origin.xz, pd) * k * 1.7 - t * askr_gust_speed * k * 0.7 + 1.3));
	float wl = askr_wind_strength * mix(1.0, 2.0 * g, askr_gust_amount); // local wind, 0..about 2

	// distance fade: bend and sway fade over [start, end], flutter over half that range
	float fd = 1.0;
	float ff = 1.0;
	if (askr_fade_end > askr_fade_start + 0.001) {
		fd = 1.0 - smoothstep(askr_fade_start, askr_fade_end, cam_dist);
		ff = 1.0 - smoothstep(0.5 * askr_fade_start, 0.5 * askr_fade_end, cam_dist);
	}

	// Layer 1, flutter (GPU Gems 3 "detail bending", frequencies 1.975 and 0.793): along the normal plus a small
	// vertical term. The weight is 0.5 where a leaf leaves its twig and 1 at the tip: the leaf turns about its base.
	float a = askr_smooth_triangle(t * flutter_freq * 1.975 + phase + ph0);
	float c = askr_smooth_triangle(t * flutter_freq * 0.793 + phase * 1.7 + ph0);
	vec3 across = cross(wnrm, Y); // the twist swings the leaf sideways within its own plane
	float across_len = length(across);
	across = across_len > 1e-3 ? across / across_len : P3;
	wpos += clamp(2.0 * flutter_w - 1.0, 0.0, 1.0) * scale * wl * ff
			* (flutter_amp * (a * wnrm + 0.5 * c * Y) + leaf_twist * (c * 2.0 - 1.0) * across);

	// Layer 2, branch bend: rigid rotation about the stem pivot, with a per-stem direction jitter.
	vec3 wb = normalize(mix(W3, P3, independence * sin(ASKR_TAU * phase)));
	float w2 = 0.6 + 0.4 * askr_smooth_triangle(t * branch_freq * (1.0 + 0.8 * level) + phase + ph0);
	float thb = radians(branch_amp) * wl * fd * bend_w * bend_w * w2;
	vec3 kb = normalize(cross(Y, wb)); // rotating about Y x W takes +Y towards W
	wpos = wpivot + askr_rotate(wpos - wpivot, kb, thb);
	if (rot_normals) {
		wnrm = askr_rotate(wnrm, kb, thb);
	}

	// Layer 3, main sway: rigid rotation about the tree base, last so it carries the whole chain. The angle grows
	// with height, so the trunk curves; a rotation keeps lengths (the Crysis rescale by construction).
	float h = clamp((wpos.y - origin.y) / max(tree_height * scale, 0.01), 0.0, 1.0);
	float thm = radians(sway_amp) * wl * fd * h * (0.75 + 0.25 * sin(ASKR_TAU * (sway_freq * t + ph0)));
	vec3 km = normalize(cross(Y, W3));
	wpos = origin + askr_rotate(wpos - origin, km, thm);
	if (rot_normals) {
		wnrm = askr_rotate(wnrm, km, thm);
	}
}
