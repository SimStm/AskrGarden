"""AskrGarden for Unreal Engine 5: builds the wind parameter collection, the vegetation and impostor materials, and
material instances for an exported tree. Run it inside the Unreal Editor (Python editor scripting enabled).

    py "C:/path/to/engine/unreal/askr_build_materials.py"
    py "C:/path/to/askr_build_materials.py" --sidecar "D:/out/oak/oak_export.json" --source fbx

Without --sidecar only the shared assets are made (MPC_AskrWind, M_AskrBark, M_AskrLeaves, M_AskrImpostor). With it,
the textures next to the sidecar are imported, material instances MI_<name>_Bark / _Leaves / _Impostor are made, and,
if the tree's static mesh is already imported (/Game/AskrGarden/Trees/<name>/<name>), its material slots and LOD screen
sizes are set. Re-running replaces the generated assets.

IMPORTANT: written from the Unreal 5.x Python and editor documentation and NEVER RUN (Unreal is not installed where
this was written). Calls taken from documentation are marked "DOC" below; the README lists what to check first. Every
risky call is wrapped so a failure prints a warning and the script goes on.

The shader math lives in AskrVegetation.ush and AskrImpostor.ush (formula set B4 and the impostor port of
web/src/impostor.ts). Materials include them as /Project/AskrVegetation.ush, which needs the files in
<ProjectDir>/Shaders/ (this script copies them) and ONE editor restart so the folder is mapped.
"""

import argparse
import json
import os
import shutil
import sys

import unreal

HERE = os.path.dirname(os.path.abspath(__file__))
ASSET_DIR = "/Game/AskrGarden"
MPC_PATH = ASSET_DIR + "/MPC_AskrWind"
USH_VEGETATION = "/Project/AskrVegetation.ush"
USH_IMPOSTOR = "/Project/AskrImpostor.ush"

# Unreal local direction of the tree's x, y, z axes (the tree is baked Y-up, metres). Depends on how the file was
# imported: UNVERIFIED guesses, see the README ("Axis and unit conversion"). Check with the debug procedure there.
AXES = {
    # FBX importer, Convert Scene on: Y-up right-handed -> Z-up; assumed (x, y, z) -> (x, z, y)
    "fbx": ((1.0, 0.0, 0.0), (0.0, 0.0, 1.0), (0.0, 1.0, 0.0)),
    # Interchange glTF importer: pure guess (a cyclic permutation); no source was read. Verify, or pick the FBX route.
    "gltf": ((0.0, 1.0, 0.0), (0.0, 0.0, 1.0), (1.0, 0.0, 0.0)),
}

# wind globals (metres, same names and defaults as the Godot Shader Globals and the Unity globals)
MPC_SCALARS = {"WindStrength": 0.5, "GustScale": 40.0, "GustSpeed": 6.0, "GustAmount": 0.5, "FadeStart": 60.0,
               "FadeEnd": 120.0}
MPC_VECTORS = {"WindDir": (1.0, 0.0, 0.0, 0.0)}  # x, y on the ground plane (unit vector)

# per-material wind parameters (B4 defaults); amplitudes in degrees, flutter in metres, frequencies in Hz
WIND_PARAMS = {"SwayAmp": 3.0, "SwayFreq": 0.25, "BranchAmp": 12.0, "BranchFreq": 0.6, "FlutterAmp": 0.03,
               "FlutterFreq": 2.5, "TreeHeight": 8.0, "BranchIndependence": 0.35, "LeafTwist": 0.0}
# material parameter -> key of wind.profile in <name>_export.json: how far and how fast this tree moves
WIND_PROFILE = {"SwayAmp": "sway_deg", "SwayFreq": "sway_hz", "BranchAmp": "branch_deg", "BranchFreq": "branch_hz",
                "BranchIndependence": "branch_independence", "FlutterAmp": "flutter_m", "FlutterFreq": "flutter_hz",
                "LeafTwist": "twist_m"}

mel = unreal.MaterialEditingLibrary
eal = unreal.EditorAssetLibrary


def warn(msg):
    unreal.log_warning("AskrGarden: " + msg)


def info(msg):
    unreal.log("AskrGarden: " + msg)


# ---- small helpers over MaterialEditingLibrary ----------------------------------------------------------------------

def new_asset(path, asset_class, factory):
    """Create (or recreate empty) the asset at path. DOC: AssetTools.create_asset."""
    folder, name = path.rsplit("/", 1)
    if eal.does_asset_exist(path):
        eal.delete_asset(path)
    return unreal.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, asset_class, factory)


def add(mat, cls, x, y):
    """DOC: MaterialEditingLibrary.create_material_expression(material, expression_class, node_pos_x, node_pos_y)."""
    return mel.create_material_expression(mat, cls, x, y)


def link(src, src_out, dst, dst_in):
    """DOC: connect_material_expressions(from_expression, from_output_name, to_expression, to_input_name)."""
    if not mel.connect_material_expressions(src, src_out, dst, dst_in):
        warn("could not connect %s.%s -> %s.%s" % (src.get_name(), src_out, dst.get_name(), dst_in))


def scalar_param(mat, name, default, group, x, y):
    n = add(mat, unreal.MaterialExpressionScalarParameter, x, y)
    n.set_editor_property("parameter_name", name)
    n.set_editor_property("default_value", float(default))
    n.set_editor_property("group", group)
    return n


def vector_param(mat, name, rgba, group, x, y):
    n = add(mat, unreal.MaterialExpressionVectorParameter, x, y)
    n.set_editor_property("parameter_name", name)
    n.set_editor_property("default_value", unreal.LinearColor(*rgba))
    n.set_editor_property("group", group)
    return n


def mpc_param(mat, mpc, name, x, y):
    n = add(mat, unreal.MaterialExpressionCollectionParameter, x, y)
    n.set_editor_property("collection", mpc)
    n.set_editor_property("parameter_name", name)
    return n


def texture_param(mat, name, default_path, sampler, group, x, y, object_only=False):
    cls = unreal.MaterialExpressionTextureObjectParameter if object_only else unreal.MaterialExpressionTextureSampleParameter2D
    n = add(mat, cls, x, y)
    n.set_editor_property("parameter_name", name)
    n.set_editor_property("group", group)
    tex = eal.load_asset(default_path)
    if tex:
        n.set_editor_property("texture", tex)
    else:
        warn("default texture %s not found: set one on %s by hand" % (default_path, name))
    if sampler is not None:
        n.set_editor_property("sampler_type", sampler)
    return n


def multiply(mat, a, a_out, b, b_out, x, y):
    n = add(mat, unreal.MaterialExpressionMultiply, x, y)
    link(a, a_out, n, "A")
    link(b, b_out, n, "B")
    return n


def custom(mat, desc, code, inputs, out_type, include, x, y, extra_outputs=()):
    """A Custom node. DOC: MaterialExpressionCustom has code, output_type, inputs (CustomInput.input_name),
    additional_outputs (CustomOutput), include_file_paths, description."""
    n = add(mat, unreal.MaterialExpressionCustom, x, y)
    n.set_editor_property("description", desc)
    n.set_editor_property("code", code)
    n.set_editor_property("output_type", out_type)
    ins = []
    for name in inputs:
        ci = unreal.CustomInput()
        ci.set_editor_property("input_name", name)
        ins.append(ci)
    n.set_editor_property("inputs", ins)
    outs = []
    for name, typ in extra_outputs:
        co = unreal.CustomOutput()
        co.set_editor_property("output_name", name)
        co.set_editor_property("output_type", typ)
        outs.append(co)
    if outs:
        n.set_editor_property("additional_outputs", outs)
    n.set_editor_property("include_file_paths", [include])
    return n


def finish(mat):
    mel.layout_material_expressions(mat)  # DOC
    mel.recompile_material(mat)  # DOC
    eal.save_loaded_asset(mat)


# ---- shared assets ----------------------------------------------------------------------------------------------------

def copy_shaders():
    """Copy the .ush files where Unreal maps /Project/ (the project's Shaders folder; restart the editor once)."""
    dest = os.path.join(unreal.Paths.project_dir(), "Shaders")
    os.makedirs(dest, exist_ok=True)
    for f in ("AskrVegetation.ush", "AskrImpostor.ush"):
        shutil.copyfile(os.path.join(HERE, f), os.path.join(dest, f))
    info("copied the .ush files to %s (restart the editor once if /Project/ was not mapped before)" % dest)


def make_mpc():
    mpc = new_asset(MPC_PATH, unreal.MaterialParameterCollection, unreal.MaterialParameterCollectionFactoryNew())
    scalars = []
    for name, val in MPC_SCALARS.items():
        p = unreal.CollectionScalarParameter()
        p.set_editor_property("parameter_name", name)
        p.set_editor_property("default_value", val)
        scalars.append(p)
    vectors = []
    for name, val in MPC_VECTORS.items():
        p = unreal.CollectionVectorParameter()
        p.set_editor_property("parameter_name", name)
        p.set_editor_property("default_value", unreal.LinearColor(*val))
        vectors.append(p)
    mpc.set_editor_property("scalar_parameters", scalars)
    mpc.set_editor_property("vector_parameters", vectors)
    eal.save_loaded_asset(mpc)
    return mpc


def axis_params(mat, x, y):
    """AxisX/Y/Z (Unreal local direction of the tree's axes) and UnitScale nodes; returns name -> node."""
    out = {}
    for i, name in enumerate(("AxisX", "AxisY", "AxisZ")):
        out[name] = vector_param(mat, name, tuple(AXES["fbx"][i]) + (0.0,), "Import", x, y + 100 * i)
    out["UnitScale"] = scalar_param(mat, "UnitScale", 100.0, "Import", x, y + 300)
    return out


def transform_local_to_world(mat, src, src_out, x, y):
    """DOC: MaterialExpressionTransform, input pin "Input". The enum member names are an UNVERIFIED mapping of the C++
    TRANSFORMSOURCE_Local / TRANSFORM_World."""
    n = add(mat, unreal.MaterialExpressionTransform, x, y)
    n.set_editor_property("transform_source_type", unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_LOCAL)
    n.set_editor_property("transform_type", unreal.MaterialVectorCoordTransform.TRANSFORM_WORLD)
    link(src, src_out, n, "Input")
    return n


def build_vegetation(name, leaf, mpc):
    path = "%s/%s" % (ASSET_DIR, name)
    mat = new_asset(path, unreal.Material, unreal.MaterialFactoryNew())
    # properties DOC: Material properties page; shading_model via set_editor_property is the usual Python route
    mat.set_editor_property("two_sided", leaf)
    if leaf:
        mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
        mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
        mat.set_editor_property("dithered_lod_transition", True)
        mat.set_editor_property("opacity_mask_clip_value", 0.5)

    # ---- pixel side: textures and parameters
    base = texture_param(mat, "BaseColor", "/Engine/EngineResources/WhiteSquareTexture", None, "Surface", -1400, -600)
    normal = texture_param(mat, "Normal", "/Engine/EngineMaterials/DefaultNormal",
                           unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL, "Surface", -1400, -300)
    rough_tex = texture_param(mat, "RoughnessMap", "/Engine/EngineResources/WhiteSquareTexture",
                              unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR, "Surface", -1400, 0)
    tint = vector_param(mat, "Tint", (1.0, 1.0, 1.0, 1.0), "Surface", -1400, 300)
    variation = scalar_param(mat, "InstanceVariation", 0.08, "Surface", -1400, 450)
    rough = scalar_param(mat, "Roughness", 0.8, "Surface", -1400, 550)
    spec = scalar_param(mat, "Specular", 0.3, "Surface", -1400, 650)
    ao_strength = scalar_param(mat, "AOStrength", 0.8, "Surface", -1400, 750)
    vcolor = add(mat, unreal.MaterialExpressionVertexColor, -1400, 900)
    rnd = add(mat, unreal.MaterialExpressionPerInstanceRandom, -1400, 1000)

    albedo = custom(mat, "AskrAlbedo", "return AskrAlbedo(TexColor, Tint.rgb, Variation, Rnd);",
                    ["TexColor", "Tint", "Variation", "Rnd"], unreal.CustomMaterialOutputType.CMOT_FLOAT3,
                    USH_VEGETATION, -900, -600)
    link(base, "RGB", albedo, "TexColor")
    link(tint, "", albedo, "Tint")
    link(variation, "", albedo, "Variation")
    link(rnd, "", albedo, "Rnd")
    mel.connect_material_property(albedo, "", unreal.MaterialProperty.MP_BASE_COLOR)  # DOC
    mel.connect_material_property(normal, "RGB", unreal.MaterialProperty.MP_NORMAL)
    mel.connect_material_property(multiply(mat, rough_tex, "R", rough, "", -900, 0), "", unreal.MaterialProperty.MP_ROUGHNESS)
    mel.connect_material_property(spec, "", unreal.MaterialProperty.MP_SPECULAR)
    ao = custom(mat, "AskrAO", "return AskrAO(VertexAO, Strength);", ["VertexAO", "Strength"],
                unreal.CustomMaterialOutputType.CMOT_FLOAT1, USH_VEGETATION, -900, 700)
    link(vcolor, "A", ao, "VertexAO")
    link(ao_strength, "", ao, "Strength")
    mel.connect_material_property(ao, "", unreal.MaterialProperty.MP_AMBIENT_OCCLUSION)

    if leaf:
        mel.connect_material_property(base, "A", unreal.MaterialProperty.MP_OPACITY_MASK)
        trans_tex = texture_param(mat, "TranslucencyMap", "/Engine/EngineResources/WhiteSquareTexture", None,
                                  "Leaves", -1400, 1150)
        trans = scalar_param(mat, "Translucency", 0.4, "Leaves", -1400, 1300)
        sub = custom(mat, "AskrSubsurface", "return AskrSubsurface(Albedo, TransTex, Amount);",
                     ["Albedo", "TransTex", "Amount"], unreal.CustomMaterialOutputType.CMOT_FLOAT3, USH_VEGETATION,
                     -600, 1100)
        link(albedo, "", sub, "Albedo")
        link(trans_tex, "RGB", sub, "TransTex")
        link(trans, "", sub, "Amount")
        mel.connect_material_property(sub, "", unreal.MaterialProperty.MP_SUBSURFACE_COLOR)

    # ---- vertex side: wind (World Position Offset)
    wpos = add(mat, unreal.MaterialExpressionWorldPosition, -1400, 1500)
    origin = add(mat, unreal.MaterialExpressionObjectPositionWS, -1400, 1600)
    camera = add(mat, unreal.MaterialExpressionCameraPositionWS, -1400, 1700)
    nrm = add(mat, unreal.MaterialExpressionVertexNormalWS, -1400, 1800)
    time = add(mat, unreal.MaterialExpressionTime, -1400, 1900)
    uv1 = add(mat, unreal.MaterialExpressionTextureCoordinate, -1400, 2000)
    uv1.set_editor_property("coordinate_index", 1)  # pivot x, y
    uv2 = add(mat, unreal.MaterialExpressionTextureCoordinate, -1400, 2100)
    uv2.set_editor_property("coordinate_index", 2)  # pivot z, level
    axes = axis_params(mat, -1400, 2200)

    pivot_local = custom(mat, "AskrPivotLocal",
                         "return AskrPivotLocal(UV1, UV2, AxisX.xyz, AxisY.xyz, AxisZ.xyz, UnitScale);",
                         ["UV1", "UV2", "AxisX", "AxisY", "AxisZ", "UnitScale"],
                         unreal.CustomMaterialOutputType.CMOT_FLOAT3, USH_VEGETATION, -900, 2200)
    link(uv1, "", pivot_local, "UV1")
    link(uv2, "", pivot_local, "UV2")
    for k in ("AxisX", "AxisY", "AxisZ", "UnitScale"):
        link(axes[k], "", pivot_local, k)
    pivot_rel = transform_local_to_world(mat, pivot_local, "", -600, 2200)  # vector: origin-relative, incl. scale
    zref = add(mat, unreal.MaterialExpressionConstant3Vector, -900, 2500)
    zref.set_editor_property("constant", unreal.LinearColor(0.0, 0.0, 1.0, 0.0))
    scale_ref = transform_local_to_world(mat, zref, "", -600, 2500)

    g = {n: mpc_param(mat, mpc, n, -900, 2700 + 80 * i) for i, n in enumerate(list(MPC_SCALARS) + list(MPC_VECTORS))}
    p = {n: scalar_param(mat, n, v, "Wind", -900, 3300 + 80 * i) for i, (n, v) in enumerate(WIND_PARAMS.items())}

    names = ["WorldPos", "ObjectOrigin", "PivotRel", "NormalWS", "VC", "UV2", "Time", "CameraPos", "ScaleRef"]
    names += list(g) + list(p)
    body = ("return AskrWindOffset(WorldPos, ObjectOrigin, PivotRel, NormalWS, VC.r, VC.g, VC.b, UV2.y, Time, CameraPos, "
            "ScaleRef, WindDir.xy, WindStrength, GustScale, GustSpeed, GustAmount, FadeStart, FadeEnd, SwayAmp, SwayFreq, "
            "BranchAmp, BranchFreq, FlutterAmp, FlutterFreq, TreeHeight, "
            "BranchIndependence, LeafTwist);")
    wind = custom(mat, "AskrWind", body, names, unreal.CustomMaterialOutputType.CMOT_FLOAT3, USH_VEGETATION, -300, 2400)
    link(wpos, "", wind, "WorldPos")
    link(origin, "", wind, "ObjectOrigin")
    link(pivot_rel, "", wind, "PivotRel")
    link(nrm, "", wind, "NormalWS")
    link(vcolor, "", wind, "VC")
    link(uv2, "", wind, "UV2")
    link(time, "", wind, "Time")
    link(camera, "", wind, "CameraPos")
    link(scale_ref, "", wind, "ScaleRef")
    for k in g:
        link(g[k], "", wind, k)
    for k in p:
        link(p[k], "", wind, k)
    mel.connect_material_property(wind, "", unreal.MaterialProperty.MP_WORLD_POSITION_OFFSET)  # DOC
    finish(mat)
    return mat


def build_impostor(mpc):
    mat = new_asset(ASSET_DIR + "/M_AskrImpostor", unreal.Material, unreal.MaterialFactoryNew())
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
    mat.set_editor_property("opacity_mask_clip_value", 0.5)
    mat.set_editor_property("tangent_space_normal", False)  # the shader outputs a world-space normal

    white = "/Engine/EngineResources/WhiteSquareTexture"
    atlas_c = texture_param(mat, "AtlasColor", white, None, "Bake", -1400, 0, object_only=True)
    atlas_n = texture_param(mat, "AtlasNormalDepth", white, None, "Bake", -1400, 150, object_only=True)
    strips_t = texture_param(mat, "StripsTex", white, None, "Bake", -1400, 300, object_only=True)
    scal = {n: scalar_param(mat, n, v, "Bake", -1400, 500 + 80 * i) for i, (n, v) in enumerate({
        "Grid": 8.0, "HemiFlag": 1.0, "FramePx": 256.0, "Radius": 1.0, "CardStrips": 8.0}.items())}
    look = {n: scalar_param(mat, n, v, "Look", -1400, 1000 + 80 * i) for i, (n, v) in enumerate({
        "Quality": 0.0, "Strips": 8.0, "CardMargin": 1.15, "Roughness": 0.9}.items())}
    centre = vector_param(mat, "Centre", (0.0, 0.0, 0.0, 0.0), "Bake", -1400, 1400)
    axes = axis_params(mat, -1400, 1500)

    wpos = add(mat, unreal.MaterialExpressionWorldPosition, -1400, 1900)
    origin = add(mat, unreal.MaterialExpressionObjectPositionWS, -1400, 2000)
    camera = add(mat, unreal.MaterialExpressionCameraPositionWS, -1400, 2100)
    uv0 = add(mat, unreal.MaterialExpressionTextureCoordinate, -1400, 2200)
    uv1 = add(mat, unreal.MaterialExpressionTextureCoordinate, -1400, 2300)
    uv1.set_editor_property("coordinate_index", 1)
    tree = [transform_local_to_world(mat, axes[k], "", -900, 1500 + 120 * i) for i, k in enumerate(("AxisX", "AxisY", "AxisZ"))]

    def wire(node, mapping):
        for pin, (src, out) in mapping.items():
            link(src, out, node, pin)

    common = {"ObjectOrigin": (origin, ""), "CameraPos": (camera, ""), "TreeX": (tree[0], ""), "TreeY": (tree[1], ""),
              "TreeZ": (tree[2], ""), "Centre": (centre, ""), "UnitScale": (axes["UnitScale"], ""),
              "Radius": (scal["Radius"], ""), "Grid": (scal["Grid"], ""), "Quality": (look["Quality"], "")}

    # vertex: the card
    vtx_in = ["UV0", "UV1", "WorldPos", "ObjectOrigin", "CameraPos", "TreeX", "TreeY", "TreeZ", "StripsTex", "Grid",
              "HemiFlag", "Centre", "Radius", "CardStrips", "Strips", "Quality", "CardMargin", "UnitScale"]
    vtx = custom(mat, "AskrImpostorCard",
                 "return AskrImpostorCardOffset(UV0, UV1, WorldPos, ObjectOrigin, CameraPos, TreeX, TreeY, TreeZ, StripsTex, "
                 "Grid, HemiFlag, Centre.xyz, Radius, CardStrips, Strips, Quality, CardMargin, UnitScale);",
                 vtx_in, unreal.CustomMaterialOutputType.CMOT_FLOAT3, USH_IMPOSTOR, -300, 2000)
    wire(vtx, {**common, "UV0": (uv0, ""), "UV1": (uv1, ""), "WorldPos": (wpos, ""), "StripsTex": (strips_t, ""),
               "HemiFlag": (scal["HemiFlag"], ""), "CardStrips": (scal["CardStrips"], ""), "Strips": (look["Strips"], ""),
               "CardMargin": (look["CardMargin"], "")})
    mel.connect_material_property(vtx, "", unreal.MaterialProperty.MP_WORLD_POSITION_OFFSET)

    # pixel: frames, parallax, blend
    pix_in = ["WorldPos", "ObjectOrigin", "CameraPos", "TreeX", "TreeY", "TreeZ", "AtlasColor", "AtlasND", "Grid",
              "HemiFlag", "FramePx", "Centre", "Radius", "Quality", "UnitScale"]
    pix = custom(mat, "AskrImpostorShade",
                 "float3 n; float4 c = AskrImpostorShade(WorldPos, ObjectOrigin, CameraPos, TreeX, TreeY, TreeZ, AtlasColor, "
                 "AtlasColorSampler, AtlasND, AtlasNDSampler, Grid, HemiFlag, FramePx, Centre.xyz, Radius, Quality, UnitScale, n); "
                 "OutNormal = n; return c;",
                 pix_in, unreal.CustomMaterialOutputType.CMOT_FLOAT4, USH_IMPOSTOR, -300, 0,
                 extra_outputs=[("OutNormal", unreal.CustomMaterialOutputType.CMOT_FLOAT3)])
    wire(pix, {**common, "WorldPos": (wpos, ""), "AtlasColor": (atlas_c, ""), "AtlasND": (atlas_n, ""),
               "HemiFlag": (scal["HemiFlag"], ""), "FramePx": (scal["FramePx"], "")})
    mel.connect_material_property(pix, "", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(pix, "OutNormal", unreal.MaterialProperty.MP_NORMAL)
    # opacity mask from the A of the Custom float4: a ComponentMask would do; the alpha is routed through a second Custom
    alpha = custom(mat, "AskrAlpha", "return C.a;", ["C"], unreal.CustomMaterialOutputType.CMOT_FLOAT1, USH_IMPOSTOR, 0, 0)
    link(pix, "", alpha, "C")
    mel.connect_material_property(alpha, "", unreal.MaterialProperty.MP_OPACITY_MASK)
    mel.connect_material_property(look["Roughness"], "", unreal.MaterialProperty.MP_ROUGHNESS)
    finish(mat)
    return mat


# ---- one tree ---------------------------------------------------------------------------------------------------------

def import_textures(sidecar_dir, files, dest):
    """DOC: AssetImportTask (filename, destination_path, automated, save) with AssetTools.import_asset_tasks."""
    tasks = []
    for f in files:
        full = os.path.join(sidecar_dir, f)
        if not os.path.exists(full):
            continue
        t = unreal.AssetImportTask()
        t.set_editor_property("filename", full)
        t.set_editor_property("destination_path", dest)
        t.set_editor_property("automated", True)
        t.set_editor_property("replace_existing", True)
        t.set_editor_property("save", True)
        tasks.append(t)
    if tasks:
        unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks(tasks)
    out = {}
    for f in files:
        asset = dest + "/" + os.path.splitext(f)[0]
        if eal.does_asset_exist(asset):
            out[f] = eal.load_asset(asset)
    return out


def data_texture(tex, nearest):
    """The impostor atlases and the strips image are data: no mips, lossless, linear (strips: point filter)."""
    try:
        tex.set_editor_property("mip_gen_settings", unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS)
        tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_VECTOR_DISPLACEMENTMAP)
        tex.set_editor_property("srgb", False)
        if nearest:
            tex.set_editor_property("filter", unreal.TextureFilter.TF_NEAREST)
        eal.save_loaded_asset(tex)
    except Exception as e:  # pylint: disable=broad-except
        warn("could not set texture settings on %s: %s" % (tex.get_name(), e))


def make_instance(path, parent):
    mi = new_asset(path, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    mi.set_editor_property("parent", parent)
    return mi


def set_scalar(mi, name, value):
    mel.set_material_instance_scalar_parameter_value(mi, name, float(value))  # DOC


def set_vector(mi, name, rgba):
    mel.set_material_instance_vector_parameter_value(mi, name, unreal.LinearColor(*rgba))  # DOC


def set_texture(mi, name, tex):
    if tex:
        mel.set_material_instance_texture_parameter_value(mi, name, tex)  # DOC


def common_instance_params(mi, source):
    for i, name in enumerate(("AxisX", "AxisY", "AxisZ")):
        set_vector(mi, name, tuple(AXES[source][i]) + (0.0,))
    set_scalar(mi, "UnitScale", 100.0)


def build_tree(sidecar, source, mats):
    with open(sidecar, encoding="utf-8") as fh:
        side = json.load(fh)
    name = side["name"]
    sdir = os.path.dirname(os.path.abspath(sidecar))
    dest = "%s/Trees/%s" % (ASSET_DIR, name)
    files = [t["file"] for t in side.get("textures", [])]
    imp = side.get("impostor") or {}
    imp_files = ["%s_Impostor_BaseColor.png" % name, "%s_Impostor_NormalDepth.png" % name, "%s_Impostor_Strips.png" % name]
    tex = import_textures(sdir, sorted(set(files)) + (imp_files if imp else []), dest + "/Textures")
    slot_to_param = {"base_color": "BaseColor", "normal": "Normal", "roughness": "RoughnessMap",
                     "translucency": "TranslucencyMap"}

    instances = {}
    for mname, minfo in side.get("materials", {}).items():
        leaf = minfo.get("alpha_mode") == "mask"
        mi = make_instance("%s/MI_%s_%s" % (dest, name, mname), mats["leaf" if leaf else "bark"])
        common_instance_params(mi, source)
        set_scalar(mi, "TreeHeight", side.get("height_m", 8.0))
        profile = (side.get("wind") or {}).get("profile") or {}  # exports before 2026-12-22 have none
        for param, key in WIND_PROFILE.items():
            if key in profile:
                set_scalar(mi, param, profile[key])
        set_scalar(mi, "Roughness", minfo.get("roughness_factor", 0.8))
        bc = minfo.get("base_color_factor", [1, 1, 1, 1])
        set_vector(mi, "Tint", (bc[0], bc[1], bc[2], 1.0))
        if leaf:
            set_scalar(mi, "Translucency", minfo.get("translucency_factor", 0.4))
            try:  # the opacity mask clip value is a base property override on an instance
                ov = mi.get_editor_property("base_property_overrides")
                ov.set_editor_property("override_opacity_mask_clip_value", True)
                ov.set_editor_property("opacity_mask_clip_value", float(minfo.get("alpha_cutoff", 0.5)))
                mi.set_editor_property("base_property_overrides", ov)
            except Exception as e:  # pylint: disable=broad-except
                warn("could not set the alpha cutoff on %s: %s" % (mi.get_name(), e))
        for t in side.get("textures", []):
            if t.get("material") == mname and t.get("slot") in slot_to_param and t.get("file") in tex:
                set_texture(mi, slot_to_param[t["slot"]], tex[t["file"]])
        instances[mname] = mi
        mel.update_material_instance(mi)  # DOC
        eal.save_loaded_asset(mi)

    if imp:
        mi = make_instance("%s/MI_%s_Impostor" % (dest, name), mats["impostor"])
        common_instance_params(mi, source)
        set_texture(mi, "AtlasColor", tex.get(imp_files[0]))
        set_texture(mi, "AtlasNormalDepth", tex.get(imp_files[1]))
        set_texture(mi, "StripsTex", tex.get(imp_files[2]))
        for f in imp_files[1:]:
            if f in tex:
                data_texture(tex[f], f.endswith("Strips.png"))
        set_scalar(mi, "Grid", imp.get("grid", 8))
        set_scalar(mi, "HemiFlag", 0.0 if imp.get("layout") == "full" else 1.0)
        set_scalar(mi, "FramePx", imp.get("frame_px", 256))
        set_scalar(mi, "Radius", imp.get("radius", 1.0))
        set_scalar(mi, "CardStrips", imp.get("card_strips", 8))
        set_scalar(mi, "Strips", imp.get("card_strips", 8))
        c = imp.get("centre", [0, 0, 0])
        set_vector(mi, "Centre", (c[0], c[1], c[2], 0.0))
        mel.update_material_instance(mi)
        eal.save_loaded_asset(mi)
        instances["_impostor"] = mi

    assign_to_mesh(dest, name, side, instances)
    info("done with %s: %d instances in %s" % (name, len(instances), dest))


def assign_to_mesh(dest, name, side, instances):
    """Set the material slots and the LOD screen sizes of the imported static mesh, if it exists. DOC: StaticMesh
    static_materials (StaticMaterial.material_slot_name / material_interface), StaticMeshEditorSubsystem."""
    candidates = ["%s/%s" % (dest, name), "%s/Meshes/%s" % (dest, name)]
    mesh = None
    for c in candidates:
        if eal.does_asset_exist(c):
            mesh = eal.load_asset(c)
            break
    if mesh is None:
        info("static mesh not found (looked in %s): import the FBX/GLB there, then run again" % ", ".join(candidates))
        return
    try:
        slots = list(mesh.get_editor_property("static_materials"))
        for i, slot in enumerate(slots):
            sname = str(slot.get_editor_property("material_slot_name")).lower()
            pick = None
            if "impostor" in sname:
                pick = instances.get("_impostor")
            else:
                for mname, mi in instances.items():
                    if mname != "_impostor" and mname.lower() in sname:
                        pick = mi
            if pick:
                slot.set_editor_property("material_interface", pick)
                slots[i] = slot
        mesh.set_editor_property("static_materials", slots)
    except Exception as e:  # pylint: disable=broad-except
        warn("could not assign the material slots: %s" % e)
    try:
        # Unity's screen_size is where LOD i ends; Unreal's ScreenSize[i] is where LOD i starts (LOD0 = 1.0).
        sizes = [1.0] + [float(l.get("screen_size", 0.1)) for l in side.get("lods", [])]
        imp = side.get("impostor")
        if imp:
            sizes.append(float(imp.get("screen_size", 0.01)))  # the card is the last LOD
        sub = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
        n = sub.get_lod_count(mesh)  # DOC: StaticMeshEditorSubsystem.get_lod_count / set_lod_screen_sizes
        sub.set_lod_screen_sizes(mesh, sizes[:max(1, n)])
    except Exception as e:  # pylint: disable=broad-except
        warn("could not set the LOD screen sizes: %s" % e)
    eal.save_loaded_asset(mesh)


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--sidecar", help="<name>_export.json of an exported tree")
    ap.add_argument("--source", choices=sorted(AXES), default="fbx", help="how the mesh was imported (axis mapping)")
    ap.add_argument("--no-copy", action="store_true", help="do not copy the .ush files into <Project>/Shaders")
    args = ap.parse_args(argv)
    if not args.no_copy:
        copy_shaders()
    eal.make_directory(ASSET_DIR)
    mpc = make_mpc()
    mats = {"bark": build_vegetation("M_AskrBark", False, mpc), "leaf": build_vegetation("M_AskrLeaves", True, mpc),
            "impostor": build_impostor(mpc)}
    info("materials built in %s. Set the wind with Material Parameter Collection MPC_AskrWind (see the README)." % ASSET_DIR)
    if args.sidecar:
        build_tree(args.sidecar, args.source, mats)


if __name__ == "__main__":
    main(sys.argv[1:])
