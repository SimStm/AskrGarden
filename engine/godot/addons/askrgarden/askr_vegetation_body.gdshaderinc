// AskrGarden vegetation: the shared body of askr_vegetation.gdshader (leaves), askr_vegetation_a2c.gdshader (leaves,
// alpha-to-coverage) and askr_bark.gdshader. The wrapper files set `shader_type`, `render_mode` and the defines
// ASKR_BARK / ASKR_A2C, then include this file. (The Godot preprocessor is textual, so a body can live in an include.)
//
// Vertex data of treegen_wind_v1 as Godot receives it from a GLB (knowledge/product/engine-data.md):
//   COLOR  = COLOR_0   r flutter weight, g phase, b branch bend weight, a baked AO
//   UV2    = TEXCOORD_1  xy = pivot x, y (model space, metres)
//   CUSTOM0.xy = TEXCOORD_2  x = pivot z, y = hierarchy level (0 trunk .. 1 deepest)
// The wind maths are in askr_wind.gdshaderinc.

#include "askr_wind.gdshaderinc"

group_uniforms surface;
uniform vec4 base_color : source_color = vec4(1.0);
#ifdef ASKR_BARK
uniform sampler2D albedo_tex : source_color, filter_linear_mipmap, repeat_enable;
#else
uniform sampler2D albedo_tex : source_color, filter_linear_mipmap, repeat_disable;
#endif
uniform sampler2D normal_tex : hint_normal, filter_linear_mipmap, repeat_enable;
uniform float normal_strength : hint_range(0.0, 4.0, 0.01) = 1.0;
uniform sampler2D roughness_tex : hint_default_white, filter_linear_mipmap, repeat_enable;
uniform vec4 roughness_channel = vec4(0.0, 1.0, 0.0, 0.0); // which channel of roughness_tex holds roughness
uniform float roughness : hint_range(0.0, 1.0, 0.01) = 0.8;
uniform float specular : hint_range(0.0, 1.0, 0.01) = 0.3;
uniform float ao_strength : hint_range(0.0, 1.0, 0.01) = 0.8; // vertex AO (COLOR.a) into ambient light only
group_uniforms;

#ifndef ASKR_BARK
group_uniforms leaves;
uniform float alpha_cutoff : hint_range(0.0, 1.0, 0.01) = 0.5; // the leaf alpha_cutoff of <name>_export.json
uniform bool face_camera_normal = true; // flip a normal that points away from the camera (leaves are thin)
uniform sampler2D translucency_tex : source_color, hint_default_white, filter_linear_mipmap, repeat_disable;
uniform float translucency : hint_range(0.0, 2.0, 0.01) = 0.4; // BACKLIGHT strength, the leaf translucency_factor
uniform sampler2D tint_mask_tex : hint_default_black, filter_linear_mipmap, repeat_disable;
uniform vec4 tint_color : source_color = vec4(1.0);
uniform float tint_amount : hint_range(0.0, 1.0, 0.01) = 0.0;
uniform float instance_variation : hint_range(0.0, 0.5, 0.01) = 0.08; // value shift per tree from its origin hash
#ifdef ASKR_A2C
uniform float alpha_edge : hint_range(0.0, 1.0, 0.01) = 0.25; // ALPHA_ANTIALIASING_EDGE
#endif
group_uniforms;
#endif

group_uniforms wind;
uniform bool wind_enabled = true;
uniform bool layer_sway = true;
uniform bool layer_branch = true;
uniform bool layer_flutter = true;
uniform bool rotate_normals = false; // B4: normal rotation for sway and branch; skip it from LOD1 on
uniform float tree_height = 8.0; // height_m of <name>_export.json
uniform float sway_amp : hint_range(0.0, 30.0, 0.01) = 3.0; // degrees at the crown top, at local wind 1
uniform float sway_freq : hint_range(0.02, 3.0, 0.01) = 0.25; // Hz
uniform float branch_amp : hint_range(0.0, 60.0, 0.1) = 12.0; // degrees
uniform float branch_freq : hint_range(0.02, 5.0, 0.01) = 0.6; // Hz
uniform float branch_independence : hint_range(0.0, 1.0, 0.01) = 0.35; // how far a branch may leave the wind direction
uniform float flutter_amp : hint_range(0.0, 0.3, 0.001) = 0.03; // metres
uniform float flutter_freq : hint_range(0.1, 12.0, 0.01) = 2.5; // Hz
uniform float leaf_twist : hint_range(0.0, 0.3, 0.001) = 0.0; // metres, sideways within the plane of the leaf
group_uniforms;

group_uniforms debug;
uniform int debug_view : hint_enum("Off", "Flutter weight", "Phase", "Bend weight", "Level", "Vertex AO") = 0;
group_uniforms;

varying flat float v_ph0;
varying float v_ao;
varying vec3 v_dbg;

void vertex() {
	mat3 m3 = mat3(MODEL_MATRIX);
	float s2 = max(dot(m3[0], m3[0]), 1e-8); // uniform scale assumed: inverse(m3) = transpose(m3) / s2
	vec3 origin = MODEL_MATRIX[3].xyz; // also the instance origin inside a MultiMesh
	vec3 wpos0 = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	vec3 wpos = wpos0;
	vec3 wnrm = normalize(m3 * NORMAL);
	vec3 wpivot = (MODEL_MATRIX * vec4(UV2.x, UV2.y, CUSTOM0.x, 1.0)).xyz;

	v_ph0 = askr_instance_phase(origin);
	v_ao = COLOR.a;
	v_dbg = vec3(COLOR.r, COLOR.g, COLOR.b);
	if (debug_view == 4) {
		v_dbg = vec3(CUSTOM0.y);
	}

	if (wind_enabled) {
		askr_wind(wpos, wnrm, origin, wpivot, COLOR.r, COLOR.g, COLOR.b, CUSTOM0.y, TIME, sqrt(s2),
				distance(origin, CAMERA_POSITION_WORLD),
				layer_sway ? sway_amp : 0.0, sway_freq, layer_branch ? branch_amp : 0.0, branch_freq,
				layer_flutter ? flutter_amp : 0.0, flutter_freq, tree_height, rotate_normals,
				branch_independence, layer_flutter ? leaf_twist : 0.0);
		VERTEX += (transpose(m3) * (wpos - wpos0)) / s2; // world displacement back to model space
		if (rotate_normals) {
			NORMAL = normalize(transpose(m3) * wnrm);
		}
	}
}

void fragment() {
	vec4 tex = texture(albedo_tex, UV);
	vec3 albedo = tex.rgb * base_color.rgb;
#ifndef ASKR_BARK
	float mask = texture(tint_mask_tex, UV).r * tint_amount;
	albedo *= mix(vec3(1.0), tint_color.rgb, mask);
	albedo *= 1.0 + instance_variation * (v_ph0 * 2.0 - 1.0);
	float alpha = tex.a * base_color.a;
	ALPHA = alpha;
	ALPHA_SCISSOR_THRESHOLD = alpha_cutoff;
#ifdef ASKR_A2C
	ALPHA_ANTIALIASING_EDGE = alpha_edge;
	ALPHA_TEXTURE_COORDINATE = UV * vec2(textureSize(albedo_tex, 0));
#endif
	if (face_camera_normal && dot(NORMAL, VIEW) < 0.0) {
		NORMAL = -NORMAL;
	}
	// thin leaf: light that arrives from behind shows through, tinted by the albedo and the translucency map
	BACKLIGHT = albedo * texture(translucency_tex, UV).rgb * translucency;
#endif
	NORMAL_MAP = texture(normal_tex, UV).rgb;
	NORMAL_MAP_DEPTH = normal_strength;
	ALBEDO = albedo;
	ROUGHNESS = clamp(roughness * dot(texture(roughness_tex, UV), roughness_channel), 0.02, 1.0);
	SPECULAR = specular;
	AO = mix(1.0, v_ao, ao_strength);
	AO_LIGHT_AFFECT = 0.0; // baked crown AO darkens ambient light, never direct light

	if (debug_view == 1) {
		ALBEDO = vec3(v_dbg.r);
	} else if (debug_view == 2) {
		ALBEDO = vec3(v_dbg.g);
	} else if (debug_view == 3) {
		ALBEDO = vec3(v_dbg.b);
	} else if (debug_view == 4) {
		ALBEDO = vec3(v_dbg.r);
	} else if (debug_view == 5) {
		ALBEDO = vec3(v_ao);
	}
}
