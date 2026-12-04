"""Command line: ``treegen new | validate | nodes | build | export | import | pack-textures | pack | unpack | serve``."""

from __future__ import annotations

import argparse
import json
import os
import sys

from . import __version__, api, project, texpack


def _load(path: str) -> dict:
    try:
        return project.load(path)
    except (OSError, project.ProjectError) as e:
        raise SystemExit(f"error: {path}: {e}")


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


def cmd_export(a) -> int:
    doc = _load(a.path)
    res = api.validate(doc)
    if not res["ok"]:
        for e in res["errors"]:
            print(f"error: {e['path']}: {e['message']}")
        return 1
    fmts = [f.strip() for f in a.format.split(",")] if a.format else [doc.get("export", {}).get("default_format", "glb")]
    if a.all_formats:
        fmts = list(api.EXPORT_FORMATS)
    out_dir = a.out or os.path.join("out", "exports", os.path.splitext(os.path.basename(a.path))[0].replace(".treegen", ""))
    base_dir = os.path.dirname(os.path.abspath(a.path))
    textures = not a.no_textures
    cards = None
    if a.cards:
        cards = {"planes": a.cards, "px": a.card_px, "only": a.cards_only, "back": a.card_back}
    elif a.cards_only:
        print("error: --cards-only needs --cards N", file=sys.stderr)
        return 1
    only_cards = bool(cards and cards["only"])
    result = api.build(doc, base_dir=base_dir, lods=[0] if only_cards else None,
                       impostor=False if only_cards else (True if a.impostor else (None if textures else False)))
    try:
        info = api.export(doc, fmts, out_dir, base_dir=base_dir, result=result, fbx_via=a.fbx_via,
                          textures=textures, atlas=a.atlas, cards=cards)
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    for f in info["files"]:
        print(f)
    for w in info["warnings"]:
        print(f"warning: {('[' + w['node'] + '] ') if w.get('node') else ''}{w['message']}", file=sys.stderr)
    print(f"{len(info['files'])} files, LOD0 {result.stats['lods'][0]['triangles']} triangles, "
          f"built in {result.stats['build_ms']} ms")
    return 0


def cmd_import(a) -> int:
    base = os.path.dirname(os.path.abspath(a.project)) if a.project else os.getcwd()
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

    serve(a.host, a.port, a.root, a.open, app=a.app, library=a.library)
    return 0


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    p = argparse.ArgumentParser(prog="treegen", description="Node-based tree generator for game engines and render.")
    p.add_argument("--version", action="version", version=f"treegen {__version__}")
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
    s.add_argument("-f", "--format", help="glb, gltf, fbx, obj, usda (comma separated)")
    s.add_argument("--all-formats", action="store_true")
    s.add_argument("-o", "--out", help="output folder (default out/exports/<name>)")
    s.add_argument("--impostor", action="store_true", help="bake the impostor even if tree_output has it off")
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

    s = sub.add_parser("import", help="inspect a mesh, a PBRGenerator manifest or a texture pack (.pbrpack, .zip)")
    s.add_argument("path")
    s.add_argument("--project", help="project file the manifest paths are relative to")
    s.add_argument("--extract", metavar="DIR", help="texture pack: unpack into DIR/<pack name> and print the "
                   "pbr_material params, instead of only describing it")
    s.set_defaults(func=cmd_import)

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
    s.add_argument("--root", default=".", help="app folder (examples, bundled textures)")
    s.add_argument("--library", default=None,
                   help="folder for saved trees and exports (default: the saved setting, else Documents/AskrGarden)")
    s.add_argument("--open", action="store_true", help="open the browser")
    s.add_argument("--app", action="store_true",
                   help="open the editor in an app window (Edge or Chrome --app); falls back to the browser")
    s.set_defaults(func=cmd_serve)

    a = p.parse_args(argv)
    return int(a.func(a) or 0)


if __name__ == "__main__":
    sys.exit(main())
