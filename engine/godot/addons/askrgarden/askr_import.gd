@tool
extends EditorScenePostImport
## Post-import script for a treegen GLB (and an FBX). Select it in the import dock: Import Script, then Reimport.
## It reads <name>_export.json beside the file, replaces the importer's materials by the AskrGarden shaders and sets
## the LOD visibility ranges and the impostor card. See engine/godot/README.md.

const Builder := preload("askr_builder.gd")


func _post_import(scene: Node) -> Object:
	var source := get_source_file() # res://path/name.glb
	var sidecar := source.get_base_dir().path_join(source.get_file().get_basename() + "_export.json")
	var addon_dir: String = get_script().resource_path.get_base_dir()
	for line in Builder.build(scene, sidecar, addon_dir):
		print(line)
	return scene
