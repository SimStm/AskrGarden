"""AskrGarden wind controller for Unreal Engine 5: sets the values of the Material Parameter Collection MPC_AskrWind
that the vegetation materials read (the same parameter set as the Unity globals and the Godot Shader Globals). Artificial
wind only. NEVER RUN: written from the documentation (marked DOC); see the README "Not validated".

In the editor Python console or a script:
    import askr_wind_controller as w
    w.set_wind(direction_deg=20, strength=0.6)                 # live in the editor world (and PIE if running)
    w.set_wind(direction_deg=20, strength=0.6, as_default=True) # also store as the collection defaults (saved)
    w.animate_in_editor(seconds=30)                             # slow strength pulse, only to look at the trees

At runtime in a game, use the Blueprint recipe in the README (an actor that sets these parameters on Tick).
"""

import math
import time

import unreal

MPC_PATH = "/Game/AskrGarden/MPC_AskrWind"


def _mpc():
    mpc = unreal.EditorAssetLibrary.load_asset(MPC_PATH)
    if mpc is None:
        raise RuntimeError(MPC_PATH + " not found: run askr_build_materials.py first")
    return mpc


def set_wind(direction_deg=20.0, strength=0.5, gust_scale=40.0, gust_speed=6.0, gust_amount=0.5, fade_start=60.0,
             fade_end=120.0, as_default=False):
    """direction_deg: 0 = +X, 90 = +Y on the ground plane. Distances in metres. Same meanings as the Unity and Godot
    wind (knowledge/research/vegetation-shaders.md B4)."""
    a = math.radians(direction_deg)
    scalars = {"WindStrength": strength, "GustScale": gust_scale, "GustSpeed": gust_speed, "GustAmount": gust_amount,
               "FadeStart": fade_start, "FadeEnd": fade_end}
    mpc = _mpc()
    world = unreal.EditorLevelLibrary.get_editor_world()
    for name, value in scalars.items():  # DOC: KismetMaterialLibrary set_scalar_parameter_value
        unreal.MaterialLibrary.set_scalar_parameter_value(world, mpc, name, float(value))
    unreal.MaterialLibrary.set_vector_parameter_value(world, mpc, "WindDir",
                                                      unreal.LinearColor(math.cos(a), math.sin(a), 0.0, 0.0))
    if as_default:
        new = []
        for p in mpc.get_editor_property("scalar_parameters"):
            n = str(p.get_editor_property("parameter_name"))
            if n in scalars:
                p.set_editor_property("default_value", float(scalars[n]))
            new.append(p)
        mpc.set_editor_property("scalar_parameters", new)
        vec = []
        for p in mpc.get_editor_property("vector_parameters"):
            if str(p.get_editor_property("parameter_name")) == "WindDir":
                p.set_editor_property("default_value", unreal.LinearColor(math.cos(a), math.sin(a), 0.0, 0.0))
            vec.append(p)
        mpc.set_editor_property("vector_parameters", vec)
        unreal.EditorAssetLibrary.save_loaded_asset(mpc)


def animate_in_editor(seconds=30.0, base_strength=0.5, pulse=0.4, pulse_hz=0.1):
    """Blocks the editor for `seconds` while pulsing the strength (a quick look, not a runtime feature)."""
    t0 = time.time()
    while time.time() - t0 < seconds:
        t = time.time() - t0
        s = max(0.0, min(1.0, base_strength * (1.0 + pulse * math.sin(2 * math.pi * pulse_hz * t))))
        unreal.MaterialLibrary.set_scalar_parameter_value(unreal.EditorLevelLibrary.get_editor_world(), _mpc(),
                                                          "WindStrength", s)
        time.sleep(0.03)
