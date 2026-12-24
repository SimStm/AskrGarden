@tool
class_name AskrWind
extends Node
## Sets the global shader parameters the AskrGarden vegetation shaders read (wind, B4 of
## knowledge/research/vegetation-shaders.md). Artificial wind only: no engine object feeds it. Add one to a scene;
## being a @tool script it also drives the editor viewport. Names match askr_wind.gdshaderinc and the Shader Globals
## the plugin creates (Project Settings > Shader Globals).

## Direction the wind blows towards, in degrees on the ground plane: 0 = +X, 90 = +Z.
@export_range(0.0, 360.0, 1.0) var direction_deg: float = 20.0
## Wind strength 0..1 (1 = the sway, branch and flutter amplitudes set on the material).
@export_range(0.0, 1.0, 0.01) var strength: float = 0.5
## Size of a gust in metres (the world-space wavelength of the two travelling sines).
@export_range(1.0, 200.0, 1.0) var gust_scale: float = 40.0
## Speed of the gusts in metres per second.
@export_range(0.0, 30.0, 0.1) var gust_speed: float = 6.0
## 0 = uniform wind, 1 = strongly varying with the gusts.
@export_range(0.0, 1.0, 0.01) var gust_amount: float = 0.5
## Slow pulsing of the strength: relative size (0 = off) and frequency in Hz.
@export_range(0.0, 1.0, 0.01) var pulse_magnitude: float = 0.0
@export_range(0.0, 2.0, 0.01) var pulse_frequency: float = 0.1
## Wind bend and sway fade out between these camera distances (metres); flutter fades over half the range.
## Set fade_end to the distance where the impostor takes over, so the impostor never pops.
@export_range(0.0, 1000.0, 1.0) var fade_start: float = 60.0
@export_range(0.0, 1000.0, 1.0) var fade_end: float = 120.0

var _t: float = 0.0
var _checked: bool = false


func _process(delta: float) -> void:
	_t += delta
	if not _checked:
		_ensure_globals()
		_checked = true
	var a := deg_to_rad(direction_deg)
	var s := clampf(strength * (1.0 + pulse_magnitude * sin(TAU * pulse_frequency * _t)), 0.0, 1.0)
	RenderingServer.global_shader_parameter_set("askr_wind_dir", Vector2(cos(a), sin(a)))
	RenderingServer.global_shader_parameter_set("askr_wind_strength", s)
	RenderingServer.global_shader_parameter_set("askr_gust_scale", gust_scale)
	RenderingServer.global_shader_parameter_set("askr_gust_speed", gust_speed)
	RenderingServer.global_shader_parameter_set("askr_gust_amount", gust_amount)
	RenderingServer.global_shader_parameter_set("askr_fade_start", fade_start)
	RenderingServer.global_shader_parameter_set("askr_fade_end", fade_end)


# The plugin normally creates the globals in the project settings. If they are missing (plugin not enabled), add them
# at runtime; shaders that were compiled before that need a reload.
func _ensure_globals() -> void:
	var wanted := {
		"askr_wind_dir": [RenderingServer.GLOBAL_VAR_TYPE_VEC2, Vector2(1.0, 0.0)],
		"askr_wind_strength": [RenderingServer.GLOBAL_VAR_TYPE_FLOAT, 0.5],
		"askr_gust_scale": [RenderingServer.GLOBAL_VAR_TYPE_FLOAT, 40.0],
		"askr_gust_speed": [RenderingServer.GLOBAL_VAR_TYPE_FLOAT, 6.0],
		"askr_gust_amount": [RenderingServer.GLOBAL_VAR_TYPE_FLOAT, 0.5],
		"askr_fade_start": [RenderingServer.GLOBAL_VAR_TYPE_FLOAT, 60.0],
		"askr_fade_end": [RenderingServer.GLOBAL_VAR_TYPE_FLOAT, 120.0],
	}
	for key in wanted:
		if not ProjectSettings.has_setting("shader_globals/" + String(key)):  # the server only lists them in the editor
			RenderingServer.global_shader_parameter_add(key, wanted[key][0], wanted[key][1])
