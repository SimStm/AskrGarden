@tool
extends EditorPlugin
## Creates the Shader Globals the AskrGarden shaders declare (`global uniform ...`) and keeps the impostor data
## textures out of VRAM compression. Shader Globals must exist in Project Settings before a shader that declares them
## compiles; otherwise compilation fails.

const Builder := preload("askr_builder.gd")

# name -> [project settings type, default value]. The "type" strings are the ones project.godot stores.
const GLOBALS := {
	"askr_wind_dir": ["vec2", Vector2(1.0, 0.0)],
	"askr_wind_strength": ["float", 0.5],
	"askr_gust_scale": ["float", 40.0],
	"askr_gust_speed": ["float", 6.0],
	"askr_gust_amount": ["float", 0.5],
	"askr_fade_start": ["float", 60.0],
	"askr_fade_end": ["float", 120.0],
}


func _enter_tree() -> void:
	_ensure_globals()
	EditorInterface.get_resource_filesystem().resources_reimported.connect(_on_reimported)


func _exit_tree() -> void:
	var fs := EditorInterface.get_resource_filesystem()
	if fs.resources_reimported.is_connected(_on_reimported):
		fs.resources_reimported.disconnect(_on_reimported)


func _ensure_globals() -> void:
	var changed := false
	var live := RenderingServer.global_shader_parameter_get_list()
	for key in GLOBALS:
		var setting: String = "shader_globals/" + String(key)
		var type_name: String = GLOBALS[key][0]
		var value = GLOBALS[key][1]
		if not ProjectSettings.has_setting(setting):
			ProjectSettings.set_setting(setting, {"type": type_name, "value": value})
			changed = true
		if not live.has(StringName(key)):
			var gtype := RenderingServer.GLOBAL_VAR_TYPE_VEC2 if type_name == "vec2" else RenderingServer.GLOBAL_VAR_TYPE_FLOAT
			RenderingServer.global_shader_parameter_add(key, gtype, value)
	if changed:
		ProjectSettings.save()
		print("AskrGarden: added the wind Shader Globals to the project settings.")


# The strips and normal/depth atlases are data, not pictures: they must stay lossless, without mip maps and without
# alpha-border fixing. Edit their .import files once and re-import.
func _on_reimported(paths: PackedStringArray) -> void:
	var fix := PackedStringArray()
	for p in paths:
		if p.get_file().contains("_Impostor_") and p.get_extension().to_lower() == "png":
			if Builder.fix_texture_import(p):
				fix.append(p)
	if not fix.is_empty():
		EditorInterface.get_resource_filesystem().reimport_files(fix)
