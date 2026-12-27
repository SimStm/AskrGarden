"""USD text (``.usda``) writer, no ``usd-core`` dependency.

References: OpenUSD ``UsdGeomMesh`` and the UsdPreviewSurface specification
(https://openusd.org/release/spec_usdpreviewsurface.html). One file per LOD, like OBJ (``<name>.usda`` = LOD0,
``<name>_LOD<n>.usda``): a ``LOD`` variant set would be the idiomatic USD way, but common readers (three.js) do not
compose variants, and a file must show one tree, not every LOD on top of each other. Engine vertex data travels as primvars
(``treegen_wind`` colour4f, ``st1``, ``st2``). Y up, meters, counter-clockwise front faces as in glTF; UV v is
flipped (USD ``st`` grows upwards).
"""

from __future__ import annotations

import re
from pathlib import Path

import numpy as np

from ..mesh import Mesh, merge_by_material
from ..mesh.parts import Part, split


def _id(name: str) -> str:
    s = re.sub(r"[^A-Za-z0-9_]", "_", name)
    return s if s and not s[0].isdigit() else "_" + s


def _f(x: float) -> str:
    s = f"{float(x):.6g}"
    return "0" if s == "-0" else s


def _tuples(arr: np.ndarray) -> str:
    return "[" + ", ".join("(" + ", ".join(_f(v) for v in row) + ")" for row in np.asarray(arr, float)) + "]"


def _ints(arr) -> str:
    return "[" + ", ".join(str(int(v)) for v in np.asarray(arr).ravel()) + "]"


def _mesh(m: Mesh, mat_path: str, wind: bool, ind: str, card: bool = False) -> list[str]:
    st = np.c_[m.uv0[:, 0], 1.0 - m.uv0[:, 1]]
    lo, hi = m.positions.min(axis=0), m.positions.max(axis=0)
    out = [
        f'{ind}def Mesh "{_id(m.name)}" (',
        f'{ind}    prepend apiSchemas = ["MaterialBindingAPI"]',
        f"{ind})",
        f"{ind}{{",
        f"{ind}    uniform bool doubleSided = {1 if m.material.double_sided else 0}",
        f"{ind}    float3[] extent = {_tuples(np.array([lo, hi]))}",
        f"{ind}    int[] faceVertexCounts = {_ints(np.full(m.triangle_count, 3))}",
        f"{ind}    int[] faceVertexIndices = {_ints(m.indices)}",
        f"{ind}    rel material:binding = <{mat_path}>",
        f'{ind}    normal3f[] normals = {_tuples(m.normals)} (',
        f'{ind}        interpolation = "vertex"',
        f"{ind}    )",
        f"{ind}    point3f[] points = {_tuples(m.positions)}",
        f'{ind}    color3f[] primvars:displayColor = [({", ".join(_f(c) for c in m.material.base_color_factor[:3])})] (',
        f'{ind}        interpolation = "constant"',
        f"{ind}    )",
        f'{ind}    texCoord2f[] primvars:st = {_tuples(st)} (',
        f'{ind}        interpolation = "vertex"',
        f"{ind}    )",
    ]
    if wind:
        for name, typ, arr in (("treegen_wind", "color4f", np.clip(m.color0, 0, 1)), ("st1", "texCoord2f", m.uv1),
                               ("st2", "texCoord2f", m.uv2)):
            out += [f"{ind}    {typ}[] primvars:{name} = {_tuples(arr)} (", f'{ind}        interpolation = "vertex"',
                    f"{ind}    )"]
    if card:  # impostor card: UV1 is card-local (0-1 over the whole card), no wind data
        out += [f"{ind}    texCoord2f[] primvars:st1 = {_tuples(m.uv1)} (", f'{ind}        interpolation = "vertex"',
                f"{ind}    )"]
    out += [f'{ind}    uniform token subdivisionScheme = "none"', f"{ind}}}"]
    return out


def _instancer(p: Part, mat_path: str, path: str, wind: bool, ind: str) -> list[str]:
    name = _id(p.shape.name)
    half = p.shape.positions
    reach = float(np.linalg.norm(half, axis=1).max()) * p.size
    out = [
        f'{ind}def PointInstancer "{name}"',
        f"{ind}{{",
        f"{ind}    float3[] extent = {_tuples(np.array([(p.at - reach[:, None]).min(0), (p.at + reach[:, None]).max(0)]))}",
        f"{ind}    quath[] orientations = {_tuples(p.turn[:, [3, 0, 1, 2]])}",
        f"{ind}    point3f[] positions = {_tuples(p.at)}",
    ]
    if wind:  # one value per copy: https://openusd.org/release/api/class_usd_geom_point_instancer.html
        for key, typ, arr in (("treegen_wind_copy", "float4", p.wind), ("treegen_pivot_copy", "float3", p.pivot)):
            out += [f"{ind}    {typ}[] primvars:{key} = {_tuples(arr)} (", f'{ind}        interpolation = "vertex"',
                    f"{ind}    )"]
    out += [
        f"{ind}    int[] protoIndices = {_ints(np.zeros(p.count))}",
        f"{ind}    rel prototypes = [<{path}/{name}/Shapes/{name}_shape>]",
        f"{ind}    float3[] scales = {_tuples(np.repeat(p.size[:, None], 3, 1))}",
        f'{ind}    def Scope "Shapes"', f"{ind}    {{",
        *_mesh(p.shape.with_name(p.shape.name + "_shape"), mat_path, wind, ind + "        "),
        f"{ind}    }}", f"{ind}}}"]
    return out


def _texture_shader(name: str, file: str, color_space: str, wrap: str, ind: str, extra: list[str] = ()) -> list[str]:
    return [
        f'{ind}def Shader "{name}"',
        f"{ind}{{",
        f'{ind}    uniform token info:id = "UsdUVTexture"',
        f"{ind}    asset inputs:file = @./{file}@",
        *[f"{ind}    {e}" for e in extra],
        f'{ind}    token inputs:sourceColorSpace = "{color_space}"',
        f"{ind}    float2 inputs:st.connect = <../uv.outputs:result>",
        f'{ind}    token inputs:wrapS = "{wrap}"',
        f'{ind}    token inputs:wrapT = "{wrap}"',
        f"{ind}    float outputs:a",
        f"{ind}    float outputs:r",
        f"{ind}    float3 outputs:rgb",
        f"{ind}}}",
    ]


def _material(mat, path: str, tex, ind: str) -> list[str]:
    leafy = mat.alpha_mode == "mask"
    wrap = mat.wrap or ("clamp" if leafy else "repeat")
    shaders: list[str] = []
    inputs: list[str] = []
    r, g, b, a = mat.base_color_factor
    if tex is not None:
        f = tex.base_color(mat)
        if f:
            shaders += _texture_shader("base_color", f, "sRGB", wrap, ind + "    ",
                                       [f"float4 inputs:scale = ({_f(r)}, {_f(g)}, {_f(b)}, {_f(a)})"])
            inputs.append(f"color3f inputs:diffuseColor.connect = <{path}/base_color.outputs:rgb>")
            if leafy:
                inputs.append(f"float inputs:opacity.connect = <{path}/base_color.outputs:a>")
        f = tex.normal(mat, "opengl")
        if f:
            s = _f(2 * mat.normal_scale)
            shaders += _texture_shader("normal", f, "raw", wrap, ind + "    ", [
                f"float4 inputs:bias = ({_f(-mat.normal_scale)}, {_f(-mat.normal_scale)}, -1, 0)",
                f"float4 inputs:scale = ({s}, {s}, 2, 1)"])
            inputs.append(f"normal3f inputs:normal.connect = <{path}/normal.outputs:rgb>")
        for slot, inp in (("roughness", "roughness"), ("metallic", "metallic"), ("occlusion", "occlusion"),
                          ("height", "displacement")):
            ref = mat.textures.get(slot)
            fname = (tex.occlusion_r(mat) if slot == "occlusion" else tex.gray(mat, ref)) if ref else None
            if fname:
                shaders += _texture_shader(slot, fname, "raw", wrap, ind + "    ")
                inputs.append(f"float inputs:{inp}.connect = <{path}/{slot}.outputs:r>")
    have = " ".join(inputs)
    if "diffuseColor" not in have:
        inputs.append(f"color3f inputs:diffuseColor = ({_f(r)}, {_f(g)}, {_f(b)})")
    if "roughness" not in have:
        inputs.append(f"float inputs:roughness = {_f(mat.roughness_factor)}")
    if "metallic" not in have:
        inputs.append(f"float inputs:metallic = {_f(mat.metallic_factor)}")
    if leafy:
        inputs.append(f"float inputs:opacityThreshold = {_f(mat.alpha_cutoff)}")
    inputs.append("int inputs:useSpecularWorkflow = 0")
    out = [f'{ind}def Material "{_id(mat.name)}"', f"{ind}{{",
           f"{ind}    token outputs:surface.connect = <{path}/surface.outputs:surface>",
           f'{ind}    def Shader "surface"', f"{ind}    {{", f'{ind}        uniform token info:id = "UsdPreviewSurface"']
    out += [f"{ind}        {i}" for i in sorted(inputs)]
    out += [f"{ind}        token outputs:surface", f"{ind}    }}"]
    if shaders:
        out += [f'{ind}    def Shader "uv"', f"{ind}    {{", f'{ind}        uniform token info:id = "UsdPrimvarReader_float2"',
                f'{ind}        string inputs:varname = "st"', f"{ind}        float2 outputs:result", f"{ind}    }}"]
        out += shaders
    out.append(f"{ind}}}")
    return out


def usda_text(result, tex, lod) -> str:
    wind = bool(result.settings.get("wind_data", True))
    meshes = [m for m in merge_by_material(lod.meshes) if m.vertex_count]
    parts = []
    if result.settings.get("leaf_instances"):
        done = [split(m) for m in meshes]
        meshes, parts = [m for m, _ in done if m is not None], [p for _, ps in done for p in ps]
    return _stage(result, tex, f"LOD{lod.index}", meshes, wind, False, parts)


def usda_card_text(result, tex, imp) -> str:
    return _stage(result, tex, f"LOD{imp.lod_index}_Impostor", [imp.card_mesh()], False, True)


def _stage(result, tex, label: str, meshes: list, wind: bool, card: bool, parts: list = ()) -> str:
    root = _id(result.name)
    materials: dict = {}
    for m in [*meshes, *(p.shape for p in parts)]:
        materials.setdefault(m.material.name, m.material)
    out = ["#usda 1.0", "(", f'    defaultPrim = "{root}"', "    metersPerUnit = 1", '    upAxis = "Y"',
           f'    doc = "treegen export, {label}"', ")", "",
           f'def Xform "{root}" (', '    kind = "component"', ")", "{",
           f'    def Xform "{label}"', "    {"]
    for m in meshes:
        out += _mesh(m, f"/{root}/Materials/{_id(m.material.name)}", wind, " " * 8, card)
    for p in parts:
        out += _instancer(p, f"/{root}/Materials/{_id(p.shape.material.name)}", f"/{root}/{label}", wind, " " * 8)
    out += ["    }", '    def Scope "Materials"', "    {"]
    for name, mat in materials.items():
        out += _material(mat, f"/{root}/Materials/{_id(name)}", tex, " " * 8)
    out += ["    }", "}", ""]
    return "\n".join(out)


def write_usda(result, base: str, tex) -> list[str]:
    """Write ``<base>.usda`` (LOD0), ``<base>_LOD<n>.usda`` and the impostor card ``<base>_LOD<n>_Impostor.usda``."""
    Path(base).parent.mkdir(parents=True, exist_ok=True)
    files = []
    for lod in result.lods:
        path = base + (".usda" if lod.index == 0 else f"_LOD{lod.index}.usda")
        Path(path).write_text(usda_text(result, tex, lod), encoding="utf-8", newline="\n")
        files.append(path)
    imp = getattr(result, "impostor", None)
    if imp is not None:
        path = base + f"_LOD{imp.lod_index}_Impostor.usda"
        Path(path).write_text(usda_card_text(result, tex, imp), encoding="utf-8", newline="\n")
        files.append(path)
    return files
