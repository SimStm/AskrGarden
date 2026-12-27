"""Command line: ``askrgarden-cli new | validate | nodes | build | export | import | spm-patch | pack-textures | pack | unpack | serve | mcp``,
plus ``manifest`` and ``call`` (the Forge app contract other apps use, ``treegen/interop.py``)."""

from __future__ import annotations

import argparse
import json
import os
import sys

from . import __version__, api, project, texpack
from .seasons import SEASONS


def _load(path: str) -> dict:
    try:
        return project.load(path)
    except (OSError, project.ProjectError) as e:
        raise SystemExit(f"error: {path}: {e}")


def _project_stem(path: str) -> str:
    """File name without the project extension (or without its own one), for default names."""
    return project.stem(path.rstrip("/\\")) or "tree"


def _slug(text: str, fallback: str = "tree") -> str:
    """Same safe file-name style as the editor's export folder: ``[a-z0-9_-]`` only."""
    name = "".join(c if c.isalnum() or c in "-_" else "_" for c in (text or "")).lower()
    return name or fallback


def _spm_name(doc: dict, project_path: str) -> str:
    raw = doc.get("name")
    if isinstance(raw, str) and raw.strip():
        return _slug(raw)
    return _slug(_project_stem(project_path))


def cmd_new(a) -> int:
    doc = api.new_project(a.preset, a.name)
    if a.seed is not None:
        doc["seed"] = a.seed
    if os.path.exists(a.path) and not a.force:
        raise SystemExit(f"error: {a.path} exists (use --force to overwrite)")
    project.save(doc, a.path)
    print(f"wrote {a.path} (preset {a.preset})")
    return 0


def cmd_validate(a) -> int:
    try:
        text = open(a.path, encoding="utf-8").read()
        doc = json.loads(text)
    except (OSError, json.JSONDecodeError) as e:
        print(f"error: {e}")
        return 2
    res = api.validate(doc)
    if a.json:
        print(json.dumps(res, indent=2))
    elif res["ok"]:
        print(f"{a.path}: ok")
    else:
        for e in res["errors"]:
            where = f"[{e['node']}] " if e.get("node") else ""
            print(f"{a.path}: {where}{e['path']}: {e['message']}")
    return 0 if res["ok"] else 1


def cmd_nodes(a) -> int:
    cat = api.describe_nodes()
    if a.json:
        print(json.dumps(cat, indent=2, ensure_ascii=False))
        return 0
    lang = a.lang
    for n in cat["nodes"]:
        ins = ", ".join(f"{p['name']}:{p['type']}" for p in n["inputs"]) or "-"
        outs = ", ".join(f"{p['name']}:{p['type']}" for p in n["outputs"]) or "-"
        print(f"{n['type']:<20} [{n['category']}] {n['label'][lang]} — in {ins} → out {outs}")
        if a.verbose:
            print(f"    {n['help'][lang]}")
            for p in n["params"]:
                print(f"    - {p['name']} ({p['kind']}, default {json.dumps(p['default'])}): {p['help'][lang]}")
    return 0


def cmd_build(a) -> int:
    doc = _load(a.path)
    res = api.validate(doc)
    if not res["ok"]:
        for e in res["errors"]:
            print(f"error: {e['path']}: {e['message']}")
        return 1
    result = api.build(doc, base_dir=os.path.dirname(os.path.abspath(a.path)))
    print(json.dumps({"stats": result.stats, "warnings": result.warnings,
                      "height_m": result.metadata["height_m"]}, indent=2))
    return 0


def _export_spm_copy(doc: dict, out_file: str, base_dir: str) -> tuple[dict, list[dict]]:
    """Patch a copy of the recorded original ``.spm`` when it exists on disk, else synthesize a new project.

    A patch that cannot be applied (for example an unreadable original) falls back to synthesis with a warning.
    """
    from .spm_write import SpmWriteError

    warnings: list[dict] = []
    original = api.spm_original_path(doc)
    if original and os.path.isfile(original):
        try:
            return api.export_spm(doc, out_file, base_dir=base_dir, write_back=True, original=original,
                                        allow_overwrite=False), warnings
        except SpmWriteError as e:
            warnings.append({"node": None,
                             "message": f"patch failed ({e}); wrote a new .spm project instead"})
    return api.export_spm(doc, out_file, base_dir=base_dir, write_back=False), warnings


def cmd_export(a) -> int:
    doc = _load(a.path)
    if a.season == "all":  # one folder per season
        out = a.out or os.path.join("out", "exports", _project_stem(a.path))
        return max(cmd_export(argparse.Namespace(**{**vars(a), "season": s, "out": os.path.join(out, s)})) for s in SEASONS)
    if a.season:
        for n in doc["graph"]["nodes"]:
            if n["type"] == "tree_output":
                n.setdefault("params", {})["season"] = a.season
    res = api.validate(doc)
    if not res["ok"]:
        for e in res["errors"]:
            print(f"error: {e['path']}: {e['message']}")
        return 1
    fmts = [f.strip() for f in a.format.split(",")] if a.format else [doc.get("export", {}).get("default_format", "glb")]
    if a.all_formats:
        fmts = list(api.EXPORT_FORMATS)
    fmts = [f for f in fmts if f]
    unknown = [f for f in fmts if f not in api.EXPORT_FORMATS and f != "spm"]
    if unknown:
        print(f"error: unknown format {unknown[0]!r}; choose from {list(api.EXPORT_FORMATS) + ['spm']}",
              file=sys.stderr)
        return 1
    spm_fmt = "spm" in fmts
    mesh_fmts = [f for f in fmts if f != "spm"]
    if a.spm_write_back and not spm_fmt:
        print("error: --spm-write-back needs -f spm", file=sys.stderr)
        return 1
    out_dir = a.out or os.path.join("out", "exports", _project_stem(a.path))
    base_dir = os.path.dirname(os.path.abspath(a.path))
    textures = not a.no_textures
    cards = None
    if a.cards:
        cards = {"planes": a.cards, "px": a.card_px, "only": a.cards_only, "back": a.card_back}
    elif a.cards_only:
        print("error: --cards-only needs --cards N", file=sys.stderr)
        return 1
    if a.variants:
        return _export_variants(a, doc, fmts, out_dir, base_dir, textures, cards)
    only_cards = bool(cards and cards["only"])
    result = None
    files: list[str] = []
    warnings: list[dict] = []
    if mesh_fmts:
        result = api.build(doc, base_dir=base_dir, lods=[0] if only_cards else None,
                           impostor=False if only_cards else (a.impostor_quality or True if a.impostor or a.impostor_quality else (None if textures else False)))
        try:
            info = api.export(doc, mesh_fmts, out_dir, base_dir=base_dir, result=result, fbx_via=a.fbx_via,
                              textures=textures, atlas=a.atlas, cards=cards)
        except ValueError as e:
            print(f"error: {e}", file=sys.stderr)
            return 1
        files += list(info["files"])
        warnings += list(info["warnings"])
    if spm_fmt:
        original = api.spm_original_path(doc)
        if a.spm_write_back:
            if not original or not os.path.isfile(original):
                detail = f": {original}" if original else " (source.spm.original is not set on this project)"
                print(f"error: cannot write back: the original .spm file is missing{detail}", file=sys.stderr)
                return 1
            try:
                spm_report = api.export_spm(doc, original, base_dir=base_dir, write_back=True,
                                                  allow_overwrite=True)
            except (ValueError, OSError) as e:
                print(f"error: {e}", file=sys.stderr)
                return 1
            spm_file = original
        else:
            stem = result.name if result is not None else _spm_name(doc, a.path)
            spm_file = os.path.join(out_dir, f"{stem}.spm")
            if original and os.path.normcase(os.path.abspath(spm_file)) == \
                    os.path.normcase(os.path.abspath(original)):
                print(f"error: refusing to overwrite the original .spm file {original}; use --spm-write-back "
                      "to update it, or choose another output folder", file=sys.stderr)
                return 1
            try:
                spm_report, spm_warnings = _export_spm_copy(doc, spm_file, base_dir)
            except (ValueError, OSError) as e:
                print(f"error: {e}", file=sys.stderr)
                return 1
            warnings += spm_warnings
        files.append(spm_file)
        warnings += [{"node": None, "message": str(w)} for w in spm_report.get("warnings", [])]
    for f in files:
        print(f)
    for w in warnings:
        print(f"warning: {('[' + w['node'] + '] ') if w.get('node') else ''}{w['message']}", file=sys.stderr)
    if mesh_fmts and result is not None:
        print(f"{len(files)} files, LOD0 {result.stats['lods'][0]['triangles']} triangles, "
              f"built in {result.stats['build_ms']} ms")
    else:
        print(f"{len(files)} files")
    return 0


def _export_variants(a, doc, fmts, out_dir, base_dir, textures, cards) -> int:
    if "spm" in fmts:
        print("error: --variants writes mesh formats only, not spm", file=sys.stderr)
        return 1
    try:
        info = api.export_variants(doc, fmts, out_dir, a.variants, base_dir=base_dir, fbx_via=a.fbx_via, textures=textures,
                                   atlas=a.atlas, cards=cards, impostor=a.impostor_quality or (True if a.impostor else None))
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    for f in info["files"]:
        print(f)
    for w in info["warnings"]:
        print(f"warning: {w['message']}", file=sys.stderr)
    for v in info["variants"]:
        print(f"{v['name']}: {v['class']}, {v['height_m']:.1f} m, weight {v['weight']:g}, at the edge {v['edge_weight']:g}")
    return 0


def cmd_spm_patch(a) -> int:
    """Write the edits of a converted project back into its SpeedTree ``.spm`` file."""
    try:
        doc = project.load(a.project)
    except (OSError, project.ProjectError) as e:
        print(f"error: {a.project}: {e}", file=sys.stderr)
        return 1
    res = api.validate(doc)
    if not res["ok"]:
        for e in res["errors"]:
            print(f"error: {e['path']}: {e['message']}", file=sys.stderr)
        return 1
    original = os.path.abspath(a.original)
    if not os.path.isfile(original):
        print(f"error: .spm file not found: {a.original}", file=sys.stderr)
        return 1
    project_dir = os.path.dirname(os.path.abspath(a.project))
    if a.in_place:
        out = original
    elif a.out:
        out = os.path.abspath(a.out)
    else:
        out = os.path.join(project_dir, f"{_project_stem(a.project)}_edited.spm")
    try:
        report = api.export_spm(doc, out, base_dir=project_dir, write_back=True, original=original,
                                      allow_overwrite=True)
    except (ValueError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0


def cmd_engine_package(a) -> int:
    """Install the Unity / Godot / Unreal support package into a project or folder, or write it as a zip."""
    from . import engines

    if a.list or not a.engine:
        for e in api.list_engines():
            state = "available" if e["available"] else "missing (" + e["reason"] + ")"
            print(f"{e['id']:<8}{e['title']:<8}{state:<12} installs as {e['project_path']} in {e['detects']}")
        return 0 if a.list else 2
    if not a.dest:
        print("error: missing destination folder", file=sys.stderr)
        return 2
    try:
        res = api.install_engine_package(a.engine, a.dest, as_zip=a.zip)
    except engines.EngineError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    print(json.dumps(res, indent=2))
    return 0


def cmd_import(a) -> int:
    base = os.path.dirname(os.path.abspath(a.project)) if a.project else os.getcwd()
    if a.path.lower().endswith((".spm", ".stt")):
        from . import spm

        try:
            if a.out:
                out_dir = os.path.dirname(os.path.abspath(a.out))
                res = api.import_speedtree(a.path, name=_project_stem(a.out), scale=a.scale, out_dir=out_dir)
                project.save(res["doc"], a.out)
                print(json.dumps({"path": a.out, "report": res["report"]}, indent=2, ensure_ascii=False))
            else:
                info = spm.describe(a.path)
                doc, report = spm.convert(a.path, scale=0.3048 if a.scale is None else float(a.scale))
                info["converted"] = {"generators": report["generators"], "skipped": report["skipped"],
                                     "warnings": report["warnings"]}
                print(json.dumps(info, indent=2, ensure_ascii=False))
        except (spm.SpmError, OSError, project.ProjectError, ValueError) as e:
            print(f"error: {e}", file=sys.stderr)
            return 1
        return 0
    if a.path.lower().endswith(texpack.EXTENSIONS):
        try:
            if a.extract:
                with open(a.path, "rb") as fh:
                    info = texpack.import_pack(fh.read(), a.extract, base_dir=a.extract)
            else:
                info = texpack.describe_pack(a.path)
        except (texpack.PackError, OSError) as e:
            print(f"error: {e}", file=sys.stderr)
            return 1
        print(json.dumps(info, indent=2))
    elif a.path.endswith("_manifest.json"):
        print(json.dumps(api.import_manifest_info(os.path.abspath(a.path), base), indent=2))
    else:
        print(json.dumps(api.import_mesh_info(a.path), indent=2))
    return 0


def cmd_pack_textures(a) -> int:
    material = {k: v for k, v in (("tile_size_m", a.tile_size), ("alpha_mode", a.alpha_mode),
                                  ("alpha_cutoff", a.alpha_cutoff)) if v is not None}
    if a.double_sided is not None:
        material["double_sided"] = a.double_sided == "yes"
    out = a.out or os.path.splitext(a.manifest)[0].removesuffix("_manifest") + ".pbrpack"
    try:
        print(texpack.write_pack(a.manifest, out, kind=a.kind, name=a.name, material=material or None))
    except (texpack.PackError, OSError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    return 0


def cmd_pbrgen(a) -> int:
    from . import pbrgen

    info = pbrgen.status(a.pbrgen)
    print(json.dumps(info, indent=2))
    return 0 if info["found"] else 1


def cmd_make_textures(a) -> int:
    """Make a texture set from an image with PBRGenerator, unpacked into <project folder>/textures/<name>/ (or into
    ``-o DIR/<name>``); prints the answer of the editor's route (manifest + params), PBRGenerator's log goes to stderr."""
    from . import pbrgen

    base = os.path.dirname(os.path.abspath(a.project)) if a.project else os.path.abspath(a.out or ".")
    textures = os.path.abspath(a.out) if a.out else os.path.join(base, "textures")
    options = {"resize": a.size, "tile_size_m": a.tile_size, "seam_mode": a.seam_mode,
               "normal_strength": a.normal_strength}
    try:
        res = pbrgen.run(os.path.abspath(a.image), textures, base, kind=a.kind, name=a.name, input_kind=a.input_kind,
                         preset=a.preset, options={k: v for k, v in options.items() if v is not None},
                         explicit=a.pbrgen, timeout=a.timeout, on_line=lambda ln: print(ln, file=sys.stderr))
    except pbrgen.PbrgenError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    res.pop("log", None)
    print(json.dumps(res, indent=2))
    return 0


def cmd_pack(a) -> int:
    from .bundle import pack

    out = pack(a.path, a.out)
    print(out)
    return 0


def cmd_unpack(a) -> int:
    from .bundle import unpack

    print(unpack(a.path, a.out))
    return 0


def cmd_serve(a) -> int:
    from .server import serve

    root = a.root or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # the checkout or the bundle
    serve(a.host, a.port, root, a.open, app=a.app, library=a.library, exit_when_closed=a.exit_when_closed)
    return 0


def cmd_mcp(a) -> int:
    from .mcp_server import run

    return run(a.root, a.library, a.allow)


def _print_json(obj) -> None:
    sys.stdout.write(json.dumps(obj, indent=2, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def cmd_manifest(a) -> int:
    """The Forge app manifest: name, version and every feature (the MCP tools) with its input schema."""
    from . import interop, mcp_server

    _print_json(interop.manifest(mcp_server.feature_manifest()))
    return 0


def _json_args(raw: str):
    """``--args``: a JSON object, or ``@file.json``."""
    if raw.startswith("@"):
        with open(raw[1:], encoding="utf-8") as fh:
            raw = fh.read()
    return json.loads(raw)


def cmd_call(a) -> int:
    """Run one feature (an MCP tool) with JSON arguments and print its JSON result (the Forge app contract)."""
    from . import mcp_server

    try:
        args = _json_args(a.args)
    except (OSError, ValueError) as e:
        _print_json({"error": f"--args: {e}", "status": 400})
        return 1
    if not isinstance(args, dict):
        _print_json({"error": "--args must be a JSON object", "status": 400})
        return 1
    ws = mcp_server.Workspace(a.root, a.library, unrestricted=True)
    code, out = mcp_server.call_feature(ws, a.name, args)
    _print_json(out)
    if code:
        print(f"askrgarden-cli: {out.get('error')}", file=sys.stderr)
    return code


def _register() -> None:
    """Leave this app's entry in the Forge apps registry (``treegen/interop.py``); never fails a command."""
    try:
        from . import interop, server

        library = None
        try:
            saved = json.loads((server.default_config_dir() / "settings.json").read_text(encoding="utf-8"))
            library = saved.get("library") if isinstance(saved, dict) else None
        except (OSError, ValueError):
            pass
        interop.register_self(library if isinstance(library, str) and library else
                              server.documents_dir() / server.APP_NAME)
    except Exception:  # noqa: BLE001 - the registry is a convenience for other apps
        pass


def main(argv: list[str] | None = None, prog: str = "askrgarden-cli") -> int:
    """The command line, ``askrgarden-cli`` (``treegen/desktop.py``); ``prog`` is the name shown in help."""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    p = argparse.ArgumentParser(prog=prog, description="AskrGarden: node-based tree generator for game engines and "
                                "render.")
    p.add_argument("--version", action="version", version=f"AskrGarden {__version__}")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("new", help="write a sample project")
    s.add_argument("path")
    s.add_argument("--preset", default="broadleaf", choices=api.presets())
    s.add_argument("--name")
    s.add_argument("--seed", type=int)
    s.add_argument("--force", action="store_true")
    s.set_defaults(func=cmd_new)

    s = sub.add_parser("validate", help="check a project file")
    s.add_argument("path")
    s.add_argument("--json", action="store_true")
    s.set_defaults(func=cmd_validate)

    s = sub.add_parser("nodes", help="list node types (--json: full catalog with schemas)")
    s.add_argument("--json", action="store_true")
    s.add_argument("--lang", default="en", choices=("en", "pt"))
    s.add_argument("-v", "--verbose", action="store_true")
    s.set_defaults(func=cmd_nodes)

    s = sub.add_parser("build", help="build and print stats")
    s.add_argument("path")
    s.set_defaults(func=cmd_build)

    s = sub.add_parser("export", help="build and write files")
    s.add_argument("path")
    s.add_argument("-f", "--format", help="glb, gltf, fbx, obj, usda, spm (comma separated)")
    s.add_argument("--all-formats", action="store_true")
    s.add_argument("-o", "--out", help="output folder (default out/exports/<name>)")
    s.add_argument("--spm-write-back", action="store_true",
                   help="with -f spm: write the changes back into the original .spm file")
    s.add_argument("--impostor", action="store_true", help="bake the impostor even if tree_output has it off")
    s.add_argument("--impostor-quality", choices=("light", "standard", "high", "max"),
                   help="bake the impostor this sharp, whatever tree_output says: atlas of 1024, 2048, 4096 or 8192 px")
    s.add_argument("--season", choices=("none", *SEASONS, "all"),
                   help="build the tree in this season; all = one folder per season")
    s.add_argument("--variants", metavar="LIST",
                   help="export several trees in size classes, e.g. sapling:1,young:2,mature:3,dead:1 (a number alone = that "
                        "many mature ones), with their weights in <name>_variants.json")
    s.add_argument("--fbx-via", default="native", choices=("native", "blender"))
    s.add_argument("--no-textures", action="store_true",
                   help="write no texture files; materials keep their factors only (the impostor is left out)")
    s.add_argument("--atlas", action="store_true",
                   help="merge all materials into one material with one texture set (one mesh per LOD, UVs remapped)")
    s.add_argument("--cards", type=int, choices=(1, 2, 3, 4), metavar="N",
                   help="also write vegetation cards: N crossed textured planes (1 = billboard), "
                        "<name>_Card.<ext> + <name>_Card_BaseColor.png / _Normal.png")
    s.add_argument("--card-px", type=int, default=512, help="long side of one card frame in pixels, 128-2048")
    s.add_argument("--card-back", default="mirror", choices=("mirror", "render"),
                   help="back of each card plane: mirror the front frame (default) or render its own frame "
                        "(the plant seen from the other side; 2N frames, single-sided material)")
    s.add_argument("--cards-only", action="store_true", help="write only the card files and the manifest")
    s.set_defaults(func=cmd_export)

    s = sub.add_parser("engine-package", help="install the Unity / Godot / Unreal support package into a project or "
                       "folder, or save it as a zip")
    s.add_argument("engine", nargs="?", choices=("unity", "godot", "unreal"))
    s.add_argument("dest", nargs="?", help="engine project folder (the package goes where the engine looks for it), "
                   "any other folder, or with --zip the folder for the zip")
    s.add_argument("--zip", action="store_true", help="write AskrGarden-<Engine>-<version>.zip instead of copying")
    s.add_argument("--list", action="store_true", help="list the engines and whether each is present in this build")
    s.set_defaults(func=cmd_engine_package)

    s = sub.add_parser("import", help="inspect a mesh, a PBRGenerator manifest or a texture pack (.pbrpack, .zip), "
                       "or convert a SpeedTree file (.spm, .stt)")
    s.add_argument("path")
    s.add_argument("--project", help="project file the manifest paths are relative to")
    s.add_argument("--extract", metavar="DIR", help="texture pack: unpack into DIR/<pack name> and print the "
                   "pbr_material params, instead of only describing it")
    s.add_argument("-o", "--out", help="SpeedTree .spm/.stt: write the converted .askrgarden project to this path "
                   "(referenced textures and meshes are copied into <name>_textures/ and <name>_meshes/ beside it)")
    s.add_argument("--scale", type=float, help="SpeedTree only: unit scale to meters (default 0.3048)")
    s.set_defaults(func=cmd_import)

    s = sub.add_parser("spm-patch", help="write an imported project's edits back into its .spm file")
    s.add_argument("original", help=".spm file the project was converted from")
    s.add_argument("project", help="AskrGarden project (.askrgarden) converted from that file")
    s.add_argument("-o", "--out", help="output .spm (default <project folder>/<project name>_edited.spm)")
    s.add_argument("--in-place", action="store_true", help="overwrite ORIGINAL.spm instead of writing a copy")
    s.set_defaults(func=cmd_spm_patch)

    s = sub.add_parser("pack-textures", help="write a .pbrpack from a PBRGenerator manifest and the maps it lists")
    s.add_argument("manifest", help="<prefix>_manifest.json (the maps sit beside it)")
    s.add_argument("-o", "--out", help="output file (default: <prefix>.pbrpack beside the manifest)")
    s.add_argument("--kind", default="generic", choices=texpack.KINDS)
    s.add_argument("--name", help="pack and material name (default: the manifest's output prefix)")
    s.add_argument("--tile-size", type=float, help="physical size of one tile in meters")
    s.add_argument("--alpha-mode", choices=("opaque", "mask"))
    s.add_argument("--alpha-cutoff", type=float)
    s.add_argument("--double-sided", choices=("yes", "no"))
    s.set_defaults(func=cmd_pack_textures)

    s = sub.add_parser("pbrgen", help="show where PBrokkR is found (installed program or source folder) and its version "
                       "(exit 1: not found)")
    s.add_argument("--pbrgen", metavar="DIR", help="PBrokkR program folder or source folder (default: $TREEGEN_PBRGEN, "
                   "else the installed PBrokkR or ../PBRGenerator)")
    s.set_defaults(func=cmd_pbrgen)

    s = sub.add_parser("make-textures", help="make a PBR texture set from an image with PBrokkR")
    s.add_argument("image", help="photo (or height / normal map)")
    s.add_argument("--kind", default="generic", choices=texpack.KINDS, help="what the set is for (material defaults)")
    s.add_argument("--name", help="material and folder name (default: the image name)")
    s.add_argument("--project", help="project file: the set goes to <its folder>/textures/<name>/ (default: ./textures)")
    s.add_argument("-o", "--out", help="textures folder (the set goes to OUT/<name>/); overrides --project's folder")
    s.add_argument("--input-kind", default="photo", choices=("photo", "height", "normal"))
    s.add_argument("--preset", help="a PBrokkR preset name")
    s.add_argument("--size", type=int, help="work at this square size in pixels")
    s.add_argument("--tile-size", type=float, help="physical size of one tile in meters")
    s.add_argument("--seam-mode", help="how the photo is made to tile (default: periodic for bark and ground)")
    s.add_argument("--normal-strength", type=float)
    s.add_argument("--timeout", type=float, default=300.0, help="seconds before the run is stopped")
    s.add_argument("--pbrgen", metavar="DIR", help="PBrokkR program folder or source folder (default: $TREEGEN_PBRGEN, "
                   "else the installed PBrokkR or ../PBRGenerator)")
    s.set_defaults(func=cmd_make_textures)

    s = sub.add_parser("pack", help="zip a project and its files into .treegenz")
    s.add_argument("path")
    s.add_argument("-o", "--out")
    s.set_defaults(func=cmd_pack)

    s = sub.add_parser("unpack", help="unzip a .treegenz into a folder")
    s.add_argument("path")
    s.add_argument("-o", "--out")
    s.set_defaults(func=cmd_unpack)

    s = sub.add_parser("serve", help="run the local editor")
    s.add_argument("--host", default="127.0.0.1")
    s.add_argument("--port", type=int, default=8770)
    s.add_argument("--root", default=None,
                   help="app folder (examples, bundled textures; default: the folder AskrGarden runs from)")
    s.add_argument("--library", default=None,
                   help="folder for saved trees and exports (default: the saved setting, else Documents/AskrGarden)")
    s.add_argument("--open", action="store_true", help="open the browser")
    s.add_argument("--app", action="store_true",
                   help="open the editor in an app window (Edge or Chrome --app); falls back to the browser")
    s.add_argument("--exit-when-closed", action="store_true",
                   help="stop the server once the editor page is closed (what the askrgarden program does)")
    s.set_defaults(func=cmd_serve)

    s = sub.add_parser("mcp", help="run the MCP server on stdio (for AI agents; see knowledge/product/mcp-server.md)")
    s.add_argument("--root", default=".", help="workspace folder: relative paths start here (default: the current one)")
    s.add_argument("--library", default=None,
                   help="user library folder (default: the saved setting, else Documents/AskrGarden)")
    s.add_argument("--allow", action="append", default=[], metavar="DIR",
                   help="one more folder tools may read and write (repeatable)")
    s.set_defaults(func=cmd_mcp)

    s = sub.add_parser("manifest", help="print this app's manifest: name, version and features (Forge app contract)")
    s.set_defaults(func=cmd_manifest)

    s = sub.add_parser("call", help="run one feature (an MCP tool) with JSON arguments and print its JSON result "
                       "(Forge app contract)")
    s.add_argument("name", help="feature name, as `manifest` lists them (for example pbrgen_status)")
    s.add_argument("--args", default="{}", metavar="JSON", help="arguments as a JSON object, or @file.json")
    s.add_argument("--root", default=".", help="folder relative paths start at (default: the current one)")
    s.add_argument("--library", default=None,
                   help="user library folder (default: the saved setting, else Documents/AskrGarden)")
    s.set_defaults(func=cmd_call)

    a = p.parse_args(argv)
    _register()
    return int(a.func(a) or 0)


if __name__ == "__main__":
    sys.exit(main())
