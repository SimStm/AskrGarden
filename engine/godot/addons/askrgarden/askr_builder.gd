@tool
extends RefCounted
## Shared logic of the AskrGarden import helper. Reads <name>_export.json (written by `askrgarden-cli export`), creates the
## shader materials, assigns them by material name, and sets the visibility ranges (LOD switches) and the impostor.
## Used by askr_import.gd (an EditorScenePostImport) and askr_fix_scene.gd (an EditorScript for an already imported
## scene). It works on ImporterMeshInstance3D (post-import) and on MeshInstance3D (finished scene) alike.

const LOD_PATTERN := "_LOD(\\d+)(_Impostor|_Shadow.*)?$"
const FOV_DEG := 75.0 # vertical field of view assumed to turn screen heights into distances (Godot's default)
const SHADOWS_ONLY := 3
const SHADOWS_OFF := 0

# slot of <name>_export.json -> shader uniform
const SLOT_UNIFORMS := {
	"base_color": "albedo_tex",
	"normal": "normal_tex",
	"roughness": "roughness_tex",
	"translucency": "translucency_tex",
	"tint_mask": "tint_mask_tex",
}

# key of wind.profile in <name>_export.json -> shader uniform: how far and how fast this tree moves
const WIND_UNIFORMS := {
	"sway_deg": "sway_amp",
	"sway_hz": "sway_freq",
	"branch_deg": "branch_amp",
	"branch_hz": "branch_freq",
	"branch_independence": "branch_independence",
	"flutter_m": "flutter_amp",
	"flutter_hz": "flutter_freq",
	"twist_m": "leaf_twist",
}


static func build(root: Node, sidecar_path: String, addon_dir: String) -> PackedStringArray:
	var msgs := PackedStringArray()
	if not FileAccess.file_exists(sidecar_path):
		msgs.append("AskrGarden: %s not found; nothing done. Export with `askrgarden-cli export` and keep the file next to the GLB." % sidecar_path)
		return msgs
	var side = JSON.parse_string(FileAccess.get_file_as_string(sidecar_path))
	if typeof(side) != TYPE_DICTIONARY:
		msgs.append("AskrGarden: %s is not valid JSON." % sidecar_path)
		return msgs
	var dir := sidecar_path.get_base_dir()
	var imp: Dictionary = side.get("impostor", {})
	var height := float(side.get("height_m", 8.0))

	var shaders := {
		"leaf": load(addon_dir.path_join("askr_vegetation.gdshader")),
		"bark": load(addon_dir.path_join("askr_bark.gdshader")),
		"impostor": load(addon_dir.path_join("askr_impostor.gdshader")),
	}

	# ---- LOD switch distances from the suggested screen sizes (height fraction below which the next LOD takes over)
	var screens: Array = []
	for l in side.get("lods", []):
		screens.append(float(l.get("screen_size", 0.0)))
	if not imp.is_empty():
		var idx := int(imp.get("lod", screens.size()))
		while screens.size() < idx:
			screens.append(0.0)
		if screens.size() == idx:
			screens.append(float(imp.get("screen_size", 0.005)))

	var nodes: Array = []
	_collect(root, nodes)
	var regex := RegEx.create_from_string(LOD_PATTERN)
	var lods_with_proxy := {}
	for n in nodes:
		var m := regex.search(String(n.name))
		if m and m.get_string(2).begins_with("_Shadow"):
			lods_with_proxy[int(m.get_string(1))] = true

	var made := {}
	for n in nodes:
		var lod := -1
		var kind := "mesh"
		var m := regex.search(String(n.name))
		if m:
			lod = int(m.get_string(1))
			if m.get_string(2) == "_Impostor":
				kind = "impostor"
			elif m.get_string(2).begins_with("_Shadow"):
				kind = "shadow"
		# FBX names the impostor card <name>_LOD<N> (no suffix): recognise it by its index
		if kind == "mesh" and not imp.is_empty() and lod == int(imp.get("lod", -1)):
			kind = "impostor"

		for i in range(n.mesh.get_surface_count()):
			var orig = _get_material(n, i)
			var mname := String(orig.resource_name) if orig else ""
			var mkind := _material_kind(mname, side, kind)
			var key := mkind + ":" + mname
			if not made.has(key):
				made[key] = _make_material(mkind, mname, orig, shaders, side, imp, dir, height)
			if made[key]:
				_set_material(n, i, made[key])

		if lod >= 0:
			_set_ranges(n, lod, screens, height, msgs)
			if kind == "shadow":
				_put(n, "cast_shadow", SHADOWS_ONLY)
			elif kind == "mesh" and lods_with_proxy.has(lod):
				_put(n, "cast_shadow", SHADOWS_OFF)
		if kind == "impostor" and not imp.is_empty():
			var r := float(imp.get("radius", 1.0))
			var c := _vec3(imp.get("centre", [0, 0, 0]))
			_put(n, "extra_cull_margin", r) # the vertex shader moves the card: keep it from being culled
			_put(n, "custom_aabb", AABB(c - Vector3.ONE * r * 1.3, Vector3.ONE * r * 2.6))
	msgs.append("AskrGarden: processed %d mesh nodes of %s." % [nodes.size(), String(side.get("name", ""))])
	return msgs


static func _collect(node: Node, out: Array) -> void:
	if "mesh" in node and node.get("mesh") != null:
		out.append(node)
	for c in node.get_children():
		_collect(c, out)


static func _get_material(n: Node, i: int) -> Material:
	var mesh = n.mesh
	if mesh is ImporterMesh:
		return mesh.get_surface_material(i)
	return mesh.surface_get_material(i)


static func _set_material(n: Node, i: int, mat: Material) -> void:
	if n.mesh is ImporterMesh:
		n.mesh.set_surface_material(i, mat)
	else:
		n.set_surface_override_material(i, mat)


static func _put(n: Object, prop: String, value) -> void:
	if prop in n:
		n.set(prop, value)


static func _vec3(a) -> Vector3:
	return Vector3(float(a[0]), float(a[1]), float(a[2]))


static func _material_kind(mname: String, side: Dictionary, mesh_kind: String) -> String:
	if mesh_kind == "impostor" or mname.ends_with("_impostor"):
		return "impostor"
	var mats: Dictionary = side.get("materials", {})
	for k in mats:
		if k == mname or mname.ends_with(String(k)):
			if mats[k].get("alpha_mode", "opaque") == "mask":
				return "leaf"
			return "bark"
	return "leaf" if mname.to_lower().contains("leaf") or mname.to_lower().contains("leaves") else "bark"


static func _set_ranges(n: Node, lod: int, screens: Array, height: float, msgs: PackedStringArray) -> void:
	if lod >= screens.size():
		return
	var begin := 0.0 if lod == 0 else _distance(height, screens[lod - 1])
	var end := _distance(height, screens[lod]) # 0 = never switch off
	_put(n, "visibility_range_begin", begin)
	_put(n, "visibility_range_end", end)
	# DISABLED: a hard switch; Godot has no dithered cross-fade. No margins: with them a tree that enters the scene inside
	# a margin shows neither level until the camera moves out of it.
	_put(n, "visibility_range_begin_margin", 0.0)
	_put(n, "visibility_range_end_margin", 0.0)
	_put(n, "visibility_range_fade_mode", 0)
	if not ("visibility_range_begin" in n):
		msgs.append("AskrGarden: %s has no visibility range properties here; run askr_fix_scene.gd on the finished scene." % n.name)


static func _distance(height: float, screen: float) -> float:
	if screen <= 0.0:
		return 0.0
	return height / (2.0 * screen * tan(deg_to_rad(FOV_DEG) * 0.5))


static func _load_tex(path: String) -> Texture2D:
	if ResourceLoader.exists(path):
		return load(path) as Texture2D
	return null


static func _make_material(kind: String, mname: String, orig: Material, shaders: Dictionary, side: Dictionary,
		imp: Dictionary, dir: String, height: float) -> ShaderMaterial:
	var mat := ShaderMaterial.new()
	mat.shader = shaders[kind]
	mat.resource_name = ("askr_" + mname) if mname != "" else "askr_" + kind
	if kind == "impostor":
		var base := String(side.get("name", ""))
		mat.set_shader_parameter("atlas_color", _load_tex(dir.path_join(base + "_Impostor_BaseColor.png")))
		mat.set_shader_parameter("atlas_normal_depth", _load_tex(dir.path_join(base + "_Impostor_NormalDepth.png")))
		mat.set_shader_parameter("strips_tex", _load_tex(dir.path_join(base + "_Impostor_Strips.png")))
		mat.set_shader_parameter("grid", int(imp.get("grid", 8)))
		mat.set_shader_parameter("hemi", String(imp.get("layout", "hemi")) != "full")
		mat.set_shader_parameter("frame_px", float(imp.get("frame_px", 256)))
		mat.set_shader_parameter("centre", _vec3(imp.get("centre", [0, 0, 0])))
		mat.set_shader_parameter("radius", float(imp.get("radius", 1.0)))
		mat.set_shader_parameter("card_strips", int(imp.get("card_strips", 8)))
		mat.set_shader_parameter("strips", int(imp.get("card_strips", 8)))
		return mat

	var info: Dictionary = {}
	var mats: Dictionary = side.get("materials", {})
	for k in mats:
		if k == mname or mname.ends_with(String(k)):
			info = mats[k]
	mat.set_shader_parameter("tree_height", height)
	var wind = side.get("wind") # null when the export has no wind data
	var profile: Dictionary = wind.get("profile", {}) if wind is Dictionary else {} # none before 2026-12-22
	for k in WIND_UNIFORMS:
		if profile.has(k):
			mat.set_shader_parameter(WIND_UNIFORMS[k], float(profile[k]))
	# textures the GLB importer already attached (a StandardMaterial3D), then the files listed in the sidecar
	var std := orig as BaseMaterial3D
	if std:
		mat.set_shader_parameter("albedo_tex", std.albedo_texture)
		if std.normal_texture:
			mat.set_shader_parameter("normal_tex", std.normal_texture)
		if std.roughness_texture:
			mat.set_shader_parameter("roughness_tex", std.roughness_texture)
			var ch := Vector4.ZERO
			var chan := int(std.roughness_texture_channel) # 0 red, 1 green, 2 blue, 3 alpha
			if chan >= 0 and chan <= 3:
				ch[chan] = 1.0
			else:
				ch = Vector4(0.33, 0.33, 0.33, 0.0)
			mat.set_shader_parameter("roughness_channel", Color(ch.x, ch.y, ch.z, ch.w))
	for t in side.get("textures", []):
		if String(t.get("material", "")) != mname and not mname.ends_with(String(t.get("material", "#"))):
			continue
		var slot := String(t.get("slot", ""))
		if SLOT_UNIFORMS.has(slot):
			var tex := _load_tex(dir.path_join(String(t.get("file", ""))))
			if tex:
				mat.set_shader_parameter(SLOT_UNIFORMS[slot], tex)
				if slot == "roughness":
					mat.set_shader_parameter("roughness_channel", Color(1, 0, 0, 0))
				if slot == "tint_mask":
					mat.set_shader_parameter("tint_amount", 1.0)
	if not info.is_empty():
		var bc: Array = info.get("base_color_factor", [1, 1, 1, 1])
		mat.set_shader_parameter("base_color", Color(bc[0], bc[1], bc[2], bc[3]))
		mat.set_shader_parameter("roughness", float(info.get("roughness_factor", 0.8)))
		mat.set_shader_parameter("normal_strength", float(info.get("normal_scale", 1.0)))
		if kind == "leaf":
			mat.set_shader_parameter("alpha_cutoff", float(info.get("alpha_cutoff", 0.5)))
			mat.set_shader_parameter("translucency", float(info.get("translucency_factor", 0.4)))
	return mat


## Make the impostor data textures lossless, mip-less and free of alpha-border fixing (edits the .import file).
## Returns true when it changed something, so the caller can re-import the file.
static func fix_texture_import(path: String) -> bool:
	var cfg := ConfigFile.new()
	if cfg.load(path + ".import") != OK:
		return false
	var want := {
		"compress/mode": 0, # lossless
		"mipmaps/generate": false,
		"process/fix_alpha_border": false,
		"process/premult_alpha": false,
		"detect_3d/compress_to": 0, # do not switch to VRAM compression when a 3D material uses it
	}
	var changed := false
	for k in want:
		if cfg.get_value("params", k, null) != want[k]:
			cfg.set_value("params", k, want[k])
			changed = true
	if changed:
		cfg.save(path + ".import")
	return changed
