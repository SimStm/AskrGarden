@tool
extends EditorScript
## Fallback for an already imported scene (use it if the post-import script could not set the visibility ranges):
## open the imported scene, set SIDECAR below to its <name>_export.json, then File > Run (Ctrl+Shift+X).

const Builder := preload("askr_builder.gd")
const SIDECAR := "res://trees/oak_export.json"


func _run() -> void:
	var root := get_editor_interface().get_edited_scene_root()
	if root == null:
		push_error("AskrGarden: open the tree scene first.")
		return
	var addon_dir: String = get_script().resource_path.get_base_dir()
	for line in Builder.build(root, SIDECAR, addon_dir):
		print(line)
