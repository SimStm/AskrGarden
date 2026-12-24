// AskrGarden octahedral impostor for Godot 4 (spatial). Port of the reference display in web/src/impostor.ts
// (knowledge/product/impostors.md): hemi-octahedral or full octahedral grid of frames, three-frame blend with weights
// 1 - max(t), |t.x - t.y|, min(t), virtual projection of the view ray on each frame's plane (divisor clamped to 0.05),
// one depth parallax step (uv += off * (0.5 - depth)), coverage-weighted colour and normal blend, alpha test 0.5.
// Method background: knowledge/research/impostors-kvyverse.md (strip cut-out, blend) and the octahedral impostor
// technique of Brucks (impostor baker for UE4), cited in knowledge/research/realtime-rendering.md.
//
// Card: the exported card mesh (8 strips, 16 triangles). Its vertices are moved here, in the vertex stage:
//   - the card is a billboard around `centre` (model space), facing the camera, `radius` * card_margin in size;
//   - each strip edge is placed at the union of the strip bounds of the frames that may be shown (read from
//     <name>_Impostor_Strips.png with texelFetch), widened by 1/32 and by the roll of the frames, and cut by the
//     silhouette circle (research: impostors-kvyverse.md "Strip bounds");
//   - `strips` (8, 4, 2, 1) merges neighbouring rows: a merged strip spans its whole group, the others collapse.
// Card vertex data (treegen/impostor.py Impostor.card_mesh): UV (TEXCOORD_0) = atlas cell (0,0) with v nudged 1/64 of
// a strip row into its strip: row = floor(v * grid * 8), a strip's top edge when fract(v * grid * 8) < 0.5.
// u * grid < 0.5 is the left edge. The GLB gives the card no second UV set.
//
// Everything is computed in MODEL space (the tree's own axes, +Y up), as in the editor, so the tree object may be
// rotated, scaled (uniformly) or instanced.
shader_type spatial;
render_mode cull_disabled;

uniform sampler2D atlas_color : source_color, filter_linear, repeat_disable;
uniform sampler2D atlas_normal_depth : filter_linear, repeat_disable; // object-space normal * 0.5 + 0.5, a = depth
uniform sampler2D strips_tex : filter_nearest, repeat_disable;        // 8 texels wide, one line per frame

group_uniforms bake; // all of these come from the `impostor` block of <name>_export.json
uniform int grid = 8;
uniform bool hemi = true;
uniform float frame_px = 256.0;
uniform vec3 centre = vec3(0.0);
uniform float radius = 1.0;
uniform int card_strips = 8; // strips the exported card mesh has (impostor.card_strips)
group_uniforms;

group_uniforms look;
uniform int quality : hint_enum("3 frames + parallax", "3 frames", "Nearest frame") = 0;
uniform int strips : hint_range(1, 8, 1) = 8; // 8, 4, 2 or 1 strips (other values snap down)
uniform float card_margin : hint_range(1.0, 1.5, 0.01) = 1.15; // card size relative to the capture sphere
uniform float roughness : hint_range(0.0, 1.0, 0.01) = 0.9;
uniform float backlight : hint_range(0.0, 1.0, 0.01) = 0.25; // leaves are thin: a little transmitted light
uniform bool show_frames = false;
group_uniforms;

varying flat vec3 v_cam; // camera in model space
varying vec3 v_pos;      // card point in model space

// ---- grid maths (web/src/impostor.ts gridDir / encodeDir) -----------------------------------------------------

// grid point (i, j) -> unit direction from the centre to that frame's camera
vec3 askr_grid_dir(vec2 ij) {
	vec2 e = ij / (float(grid) - 1.0) * 2.0 - 1.0;
	vec3 d;
	if (hemi) {
		vec2 p = vec2(e.x + e.y, e.x - e.y) * 0.5;
		d = vec3(p.x, 1.0 - abs(p.x) - abs(p.y), -p.y);
	} else {
		d = vec3(e.x, 1.0 - abs(e.x) - abs(e.y), -e.y);
		if (d.y < 0.0) {
			vec2 s = vec2(d.x >= 0.0 ? 1.0 : -1.0, d.z >= 0.0 ? 1.0 : -1.0);
			d.xz = vec2((1.0 - abs(d.z)) * s.x, (1.0 - abs(d.x)) * s.y);
		}
	}
	return normalize(d);
}

// inverse: direction -> continuous grid coordinates in 0..grid-1
vec2 askr_encode_dir(vec3 d) {
	if (hemi) {
		d.y = max(d.y, 0.0);
	}
	vec3 q = d / max(abs(d.x) + abs(d.y) + abs(d.z), 1e-6);
	vec2 e;
	if (hemi) {
		vec2 p = vec2(q.x, -q.z);
		e = vec2(p.x + p.y, p.x - p.y);
	} else {
		vec2 xz = vec2(q.x, -q.z);
		if (q.y < 0.0) {
			vec2 s = vec2(xz.x >= 0.0 ? 1.0 : -1.0, xz.y >= 0.0 ? 1.0 : -1.0);
			xz = vec2((1.0 - abs(xz.y)) * s.x, (1.0 - abs(xz.x)) * s.y);
		}
		e = xz;
	}
	return (e + 1.0) * 0.5 * (float(grid) - 1.0);
}

vec3 askr_frame_right(vec3 d) {
	return normalize(abs(d.y) > 0.9999 ? vec3(1.0, 0.0, 0.0) : cross(vec3(0.0, 1.0, 0.0), d));
}

// ---- vertex: billboard + per-view strip cut -------------------------------------------------------------------

void vertex() {
	float G = float(grid);
	vec3 cam = (inverse(MODEL_MATRIX) * vec4(CAMERA_POSITION_WORLD, 1.0)).xyz;
	vec3 to_cam = normalize(cam - centre);
	// camera-facing basis (web/src/impostor.ts cameraBasis)
	vec3 up = abs(to_cam.y) > 0.999 ? vec3(0.0, 0.0, 1.0) : vec3(0.0, 1.0, 0.0);
	vec3 right = normalize(cross(up, to_cam));
	vec3 up2 = cross(to_cam, right);

	// the frames shown for a view from the card centre
	vec2 g = clamp(askr_encode_dir(to_cam), 0.0, G - 1.0 - 1e-4);
	vec2 f0 = floor(g);
	vec2 t = g - f0;
	vec2 f1 = f0 + (t.x > t.y ? vec2(1.0, 0.0) : vec2(0.0, 1.0));
	vec2 f2 = f0 + vec2(1.0);
	if (quality == 2) {
		f0 = floor(g + 0.5);
		f1 = f0;
		f2 = f0;
	}

	// which strip and which of its edges this vertex is (see the header)
	float rr = UV.y * G * 8.0;
	int row = int(floor(rr));
	bool is_top = fract(rr) < 0.5;
	int cs = 8 / max(card_strips, 1);           // rows per exported card strip
	int first = is_top ? row : row - (cs - 1);  // first row of this card strip
	int s = strips >= 8 ? 8 : (strips >= 4 ? 4 : (strips >= 2 ? 2 : 1));
	int per = max(8 / s, cs);                   // rows per merged strip
	int k_strip = first / cs;
	int per_k = per / cs;
	int grp = k_strip / per_k;
	int idx = k_strip % per_k;                  // 0: this strip covers the whole group, others collapse
	int r_top = grp * per;
	int r_bot = r_top + per;                    // rows [r_top, r_bot)
	float vt = float(r_top) / 8.0;
	float vb = float(r_bot) / 8.0;

	// roll of each frame relative to the camera-facing card: a frame's image is rotated about the view axis, so its
	// content can come from neighbouring rows (impostors-kvyverse.md). Small roll: widen by 0.5 sin(roll) and read the
	// neighbour rows; large roll: full width (the silhouette circle still cuts it).
	float sin_roll = 0.0;
	for (int f = 0; f < 3; f++) {
		vec3 rf = askr_frame_right(askr_grid_dir(f == 0 ? f0 : (f == 1 ? f1 : f2)));
		vec3 rp = rf - to_cam * dot(rf, to_cam);
		sin_roll = max(sin_roll, abs(dot(rp, up2)) / max(length(rp), 1e-4));
	}
	bool small_roll = sin_roll < 0.25; // about 14 degrees
	int ra = max(r_top - (small_roll ? 1 : 0), 0);
	int rb = min(r_bot - 1 + (small_roll ? 1 : 0), 7);

	float lo = 1.0;
	float hi = 0.0;
	float sil = 0.0;
	for (int f = 0; f < 3; f++) {
		vec2 cell = f == 0 ? f0 : (f == 1 ? f1 : f2);
		int k = int(cell.y) * grid + int(cell.x); // frame k = j * grid + i, frame 0 at the top of the strips image
		sil = max(sil, texelFetch(strips_tex, ivec2(0, k), 0).b);
		for (int r = ra; r <= rb; r++) {
			vec4 sb = texelFetch(strips_tex, ivec2(r, k), 0);
			lo = min(lo, round(sb.r * 32.0) / 32.0); // edges are exact multiples of 1/32; undo the 8-bit rounding
			hi = max(hi, round(sb.g * 32.0) / 32.0);
		}
	}
	float widen = 1.0 / 32.0 + (small_roll ? 0.5 * sin_roll : 0.0);
	lo = small_roll ? lo - widen : 0.0;
	hi = small_roll ? hi + widen : 1.0;
	// chord of the silhouette circle (radius in units of the half frame) at the row nearest to the centre
	float y_a = 1.0 - 2.0 * vt;
	float y_b = 1.0 - 2.0 * vb;
	float y_near = (y_a > 0.0 && y_b < 0.0) ? 0.0 : min(abs(y_a), abs(y_b));
	float sr = min(sil + 1.0 / 32.0, 1.5);
	float half_chord = sqrt(max(sr * sr - y_near * y_near, 0.0)) * 0.5; // in u units (0..1 = frame width)
	lo = max(lo, 0.5 - half_chord);
	hi = min(hi, 0.5 + half_chord);
	if (hi <= lo) {
		lo = 0.5;
		hi = 0.5;
	}
	lo = clamp(lo, 0.0, 1.0);
	hi = clamp(hi, 0.0, 1.0);

	float u = UV.x * G < 0.5 ? lo : hi;
	float v = is_top ? vt : (idx == 0 ? vb : vt);
	vec3 p = centre + (right * (2.0 * u - 1.0) + up2 * (1.0 - 2.0 * v)) * radius * card_margin;
	VERTEX = p;
	NORMAL = to_cam;
	v_cam = cam;
	v_pos = p;
}

// ---- fragment: web/src/impostor.ts frameSample + main ---------------------------------------------------------

// one frame: virtual projection of the view ray onto the frame's plane, then a depth parallax step
vec4 askr_frame_sample(vec2 cell, vec3 ro, vec3 rd, bool use_parallax, out vec4 nd) {
	float G = float(grid);
	vec3 d = askr_grid_dir(cell);
	vec3 right = askr_frame_right(d);
	vec3 up = cross(d, right);
	float denom = min(dot(rd, d), -0.05);
	vec3 hit = ro + rd * (dot(centre - ro, d) / denom);
	vec3 rel = hit - centre;
	vec2 uv = vec2(dot(rel, right), -dot(rel, up)) / (2.0 * radius) + 0.5;
	vec2 base = cell / G;
	if (use_parallax) {
		float depth = texture(atlas_normal_depth, base + clamp(uv, 0.0, 1.0) / G).a;
		vec2 off = vec2(dot(rd, right), -dot(rd, up)) / denom;
		uv += off * (0.5 - depth);
	}
	if (uv.x < 0.0 || uv.y < 0.0 || uv.x > 1.0 || uv.y > 1.0) {
		nd = vec4(0.5, 1.0, 0.5, 1.0);
		return vec4(0.0);
	}
	vec2 a = base + clamp(uv, vec2(0.5 / frame_px), vec2(1.0 - 0.5 / frame_px)) / G;
	nd = texture(atlas_normal_depth, a);
	return texture(atlas_color, a);
}

void fragment() {
	float G = float(grid);
	vec3 ro = v_cam;
	vec3 rd = normalize(v_pos - ro);
	vec2 g = clamp(askr_encode_dir(-rd), 0.0, G - 1.0 - 1e-4);
	vec2 f0 = floor(g);
	vec2 t = g - f0;
	vec2 f1 = f0 + (t.x > t.y ? vec2(1.0, 0.0) : vec2(0.0, 1.0));
	vec2 f2 = f0 + vec2(1.0);
	vec3 w = vec3(1.0 - max(t.x, t.y), abs(t.x - t.y), min(t.x, t.y));
	if (quality == 2) {
		vec2 r = floor(g + 0.5);
		f0 = r;
		f1 = r;
		f2 = r;
		w = vec3(1.0, 0.0, 0.0);
	}
	bool par = quality == 0;
	vec4 n0 = vec4(0.5, 1.0, 0.5, 1.0);
	vec4 n1 = n0;
	vec4 n2 = n0;
	vec4 c0 = askr_frame_sample(f0, ro, rd, par, n0);
	vec4 c1 = vec4(0.0);
	vec4 c2 = vec4(0.0);
	if (w.y > 0.0) {
		c1 = askr_frame_sample(f1, ro, rd, par, n1);
	} else {
		n1 = n0;
	}
	if (w.z > 0.0) {
		c2 = askr_frame_sample(f2, ro, rd, par, n2);
	} else {
		n2 = n0;
	}
	float alpha = c0.a * w.x + c1.a * w.y + c2.a * w.z;
	if (alpha < 0.5) {
		discard;
	}
	// colour weighted by coverage, so frames that miss this texel do not darken it
	vec3 wc = w * vec3(c0.a, c1.a, c2.a);
	float ws = max(wc.x + wc.y + wc.z, 1e-4);
	vec3 albedo = (c0.rgb * wc.x + c1.rgb * wc.y + c2.rgb * wc.z) / ws;
	vec3 n = normalize((n0.rgb * 2.0 - 1.0) * wc.x + (n1.rgb * 2.0 - 1.0) * wc.y + (n2.rgb * 2.0 - 1.0) * wc.z);

	if (show_frames) {
		vec2 cell = w.x >= max(w.y, w.z) ? f0 : (w.y >= w.z ? f1 : f2);
		vec3 tint = vec3(fract(cell.x * 0.37 + 0.1), fract(cell.y * 0.53 + 0.3), fract((cell.x + cell.y) * 0.29));
		albedo = mix(albedo, tint, 0.45);
	}

	// baked object-space normal -> view space (uniform scale assumed); the scene lights it
	vec3 n_world = mat3(MODEL_MATRIX) * n;
	NORMAL = normalize((VIEW_MATRIX * vec4(n_world, 0.0)).xyz);
	ALBEDO = albedo;
	ROUGHNESS = roughness;
	SPECULAR = 0.2;
	BACKLIGHT = albedo * backlight;
}
