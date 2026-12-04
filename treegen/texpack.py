"""Texture packs: one ``.pbrpack`` file (a zip) from PBRGenerator that fills a ``pbr_material`` node in one step.

A pack is a PBRGenerator ``<prefix>_manifest.json`` plus the PNG maps it lists, plus an optional ``pbrpack.json``
descriptor with what the manifest does not say (kind, material flags, atlas regions). A plain ``.zip`` holding a
manifest and its maps is accepted too. Format: knowledge/product/textures-and-materials.md ("Texture pack").

``read_pack`` validates a pack in memory; ``import_pack`` extracts it into a folder and answers the manifest path and
the ``pbr_material`` params; ``write_pack`` builds a deterministic pack (tests, a future PBRGenerator exporter).
The reader is defensive: zip-slip safe, limited member count and sizes, only PNG images and JSON/notes members, PNG
signature checked.
"""

from __future__ import annotations

import io
import json
import os
import re
import zipfile
from pathlib import Path

from .material import manifest_slots

PACK_FORMAT = "pbrpack"
PACK_VERSION = 1
DESCRIPTOR = "pbrpack.json"
EXTENSIONS = (".pbrpack", ".zip")
KINDS = ("bark", "leaf", "ground", "generic")

MAX_MEMBERS = 64
MAX_MEMBER_BYTES = 64 * 1024 * 1024  # uncompressed, one file
MAX_TOTAL_BYTES = 256 * 1024 * 1024  # uncompressed, all files
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
_NOTE_EXTS = (".md", ".txt")  # PBRGenerator writes <prefix>_IMPORT_NOTES.md: kept out of the project, not an error
_JUNK_NAMES = (".ds_store", "thumbs.db", "desktop.ini")
_BAD_NAME = re.compile(r'[\x00-\x1f<>:"|?*\\]')

# what ``kind`` implies for the material when the descriptor says nothing
KIND_DEFAULTS = {
    "bark": {"alpha_mode": "opaque", "double_sided": False},
    "ground": {"alpha_mode": "opaque", "double_sided": False},
    "leaf": {"alpha_mode": "mask", "alpha_cutoff": 0.5, "double_sided": True},
    "generic": {},
}
# the keys a descriptor's "material" block may set, with their check
_MATERIAL_KEYS = ("tile_size_m", "alpha_mode", "alpha_cutoff", "double_sided", "atlas", "normal_scale",
                  "translucency_factor")


class PackError(ValueError):
    """The file is not a usable texture pack (the message says why)."""


def _is_number(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _material_block(block) -> tuple[dict, list[str]]:
    """Validated ``pbr_material`` params from a descriptor's ``material`` block, and notes for ignored keys."""
    if block is None:
        return {}, []
    if not isinstance(block, dict):
        raise PackError("pbrpack.json: material must be an object")
    out: dict = {}
    notes: list[str] = []
    for k, v in block.items():
        if k not in _MATERIAL_KEYS:
            notes.append(f"ignored material key {k!r}")
        elif k == "tile_size_m":
            if not _is_number(v) or not 0.01 <= v <= 100:
                raise PackError("pbrpack.json: tile_size_m must be a number from 0.01 to 100")
            out[k] = float(v)
        elif k == "alpha_mode":
            if v not in ("opaque", "mask"):
                raise PackError('pbrpack.json: alpha_mode must be "opaque" or "mask"')
            out[k] = v
        elif k in ("alpha_cutoff", "translucency_factor"):
            if not _is_number(v) or not 0 <= v <= 1:
                raise PackError(f"pbrpack.json: {k} must be a number from 0 to 1")
            out[k] = float(v)
        elif k == "normal_scale":
            if not _is_number(v) or not 0 <= v <= 4:
                raise PackError("pbrpack.json: normal_scale must be a number from 0 to 4")
            out[k] = float(v)
        elif k == "double_sided":
            if not isinstance(v, bool):
                raise PackError("pbrpack.json: double_sided must be true or false")
            out[k] = v
        elif k == "atlas":
            ok = isinstance(v, list) and 0 < len(v) <= 64 and all(
                isinstance(r, list) and len(r) == 4 and all(_is_number(x) and 0 <= x <= 1 for x in r)
                and r[2] > r[0] and r[3] > r[1] for r in v)
            if not ok:
                raise PackError("pbrpack.json: atlas must be a list of [u0, v0, u1, v1] rectangles inside 0-1")
            out[k] = [[float(x) for x in r] for r in v]
    return out, notes


def _clean_member(name: str) -> str | None:
    """A safe relative member path (forward slashes) or ``None`` for a directory entry."""
    n = name.replace("\\", "/")
    if n.endswith("/"):
        return None
    if n.startswith("/") or re.match(r"^[A-Za-z]:", n) or _BAD_NAME.search(n.replace("/", "")):
        raise PackError(f"unsafe file name in the pack: {name!r}")
    parts = n.split("/")
    if any(p in ("", ".", "..") for p in parts):
        raise PackError(f"unsafe file name in the pack: {name!r}")
    return "/".join(parts)


def _is_junk(name: str) -> bool:
    """OS clutter and the notes PBRGenerator writes beside a set: left out, not an error."""
    parts = [p.lower() for p in name.split("/")]
    return "__macosx" in parts or parts[-1] in _JUNK_NAMES or parts[-1].startswith("._") or parts[-1].endswith(_NOTE_EXTS)


def _safe_stem(text: str, fallback: str = "pack") -> str:
    s = re.sub(r"[^A-Za-z0-9._-]", "_", text or "").strip("._")
    return s[:80] or fallback


def read_pack(source, fallback_name: str | None = None) -> dict:
    """Validate a pack and read everything but the image bytes.

    ``source`` is a path or the zip bytes. Returns ``{"members": {rel path: bytes}, "manifest_name", "manifest",
    "descriptor", "pack_version", "name", "kind", "material", "notes", "skipped"}``. The name is the descriptor's,
    else ``fallback_name`` (e.g. the file name), else the manifest's ``output_prefix``. ``members`` holds the
    files to extract (the manifest, the descriptor and the PNG maps), paths relative to the pack's own folder.
    Raises ``PackError``."""
    try:
        zf = zipfile.ZipFile(io.BytesIO(source) if isinstance(source, (bytes, bytearray)) else source)
    except (zipfile.BadZipFile, OSError) as e:
        raise PackError(f"not a zip file: {e}")
    with zf:
        infos = [i for i in zf.infolist() if _clean_member(i.filename) is not None]
        if len(infos) > MAX_MEMBERS:
            raise PackError(f"too many files in the pack ({len(infos)}; at most {MAX_MEMBERS})")
        if sum(i.file_size for i in infos) > MAX_TOTAL_BYTES:
            raise PackError("the pack is too large when unpacked")
        members: dict[str, bytes] = {}
        skipped: list[str] = []
        kept = []
        for info in infos:
            name = _clean_member(info.filename)
            if _is_junk(name):
                skipped.append(name)
            else:
                kept.append((info, name))
        # one top folder shared by every file (a zipped folder) is stripped
        tops = {n.split("/")[0] for _, n in kept if "/" in n}
        strip = len(tops) == 1 and all("/" in n for _, n in kept)
        for info, name in kept:
            rel = name.split("/", 1)[1] if strip else name
            low = rel.lower()
            if info.external_attr >> 16 & 0o170000 == 0o120000:
                raise PackError(f"links are not allowed in a pack: {rel}")
            if "/" in rel:
                raise PackError(f"the pack must be flat (maps beside the manifest): {rel}")
            if not low.endswith((".png", ".json")):
                raise PackError(f"only PNG images and JSON files are allowed in a pack: {rel}")
            if info.file_size > MAX_MEMBER_BYTES:
                raise PackError(f"{rel} is too large")
            with zf.open(info) as fh:
                data = fh.read(MAX_MEMBER_BYTES + 1)
            if len(data) > MAX_MEMBER_BYTES or len(data) != info.file_size:
                raise PackError(f"{rel}: the size in the zip does not match its content")
            if low.endswith(".png") and not data.startswith(PNG_SIGNATURE):
                raise PackError(f"{rel} is not a PNG file")
            if rel in members:
                raise PackError(f"{rel} appears twice")
            members[rel] = data
    manifests = sorted(n for n in members if n.lower().endswith("_manifest.json"))
    descriptor = None
    if DESCRIPTOR in members:
        try:
            descriptor = json.loads(members[DESCRIPTOR].decode("utf-8"))
        except (UnicodeDecodeError, ValueError) as e:
            raise PackError(f"{DESCRIPTOR} is not valid JSON: {e}")
        if not isinstance(descriptor, dict) or descriptor.get("format") != PACK_FORMAT:
            raise PackError(f'{DESCRIPTOR} must be an object with "format": "{PACK_FORMAT}"')
        version = descriptor.get("pack_version")
        if not isinstance(version, int) or isinstance(version, bool) or version < 1:
            raise PackError(f"{DESCRIPTOR}: pack_version must be an integer from 1")
        if version > PACK_VERSION:
            raise PackError(f"the pack is version {version}; this treegen reads versions up to {PACK_VERSION}")
        named = descriptor.get("manifest")
        if named is not None:
            if named not in members:
                raise PackError(f"{DESCRIPTOR} names a manifest that is not in the pack: {named}")
            manifests = [named]
    if len(manifests) != 1:
        raise PackError("the pack needs exactly one *_manifest.json" if not manifests else
                        f"the pack has {len(manifests)} manifests; name the one to use in {DESCRIPTOR}")
    manifest_name = manifests[0]
    try:
        manifest = json.loads(members[manifest_name].decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as e:
        raise PackError(f"{manifest_name} is not valid JSON: {e}")
    rows = manifest.get("files") if isinstance(manifest, dict) else None
    if not isinstance(rows, list) or not rows:
        raise PackError(f"{manifest_name} lists no files")
    notes: list[str] = []
    for row in rows:
        f = row.get("file") if isinstance(row, dict) else None
        if not isinstance(f, str) or "/" in f.replace("\\", "/") or f not in members:
            notes.append(f"the manifest lists {f!r}, which is not in the pack")
    descriptor = descriptor or {}
    kind = descriptor.get("kind") or "generic"
    if kind not in KINDS:
        raise PackError(f"kind must be one of {', '.join(KINDS)}")
    material, mnotes = _material_block(descriptor.get("material"))
    notes += mnotes
    name = _safe_stem(str(descriptor.get("name") or fallback_name or manifest.get("output_prefix")
                          or manifest_name[: -len("_manifest.json")]))
    return {"members": members, "manifest_name": manifest_name, "manifest": manifest, "descriptor": descriptor,
            "pack_version": descriptor.get("pack_version", 0), "name": name, "kind": kind,
            "material": material, "notes": notes, "skipped": skipped}


def material_params(pack: dict, manifest_extras: dict) -> dict:
    """The ``pbr_material`` params a pack sets, besides the manifest path: kind defaults, then the descriptor, then
    the physical tile size (the descriptor's wins over the manifest's ``physical_scale``)."""
    params: dict = {"name": pack["name"], **KIND_DEFAULTS[pack["kind"]], **pack["material"]}
    if "tile_size_m" in pack["material"]:
        params["tile_size_from_manifest"] = False
    elif "tile_size_m" in manifest_extras:
        params["tile_size_m"] = manifest_extras["tile_size_m"]
        params["tile_size_from_manifest"] = True
    return params


def _describe(pack: dict, folder: str, rel_dir: str) -> tuple[dict, list[str]]:
    slots, extras, snotes = manifest_slots(pack["manifest"], folder, rel_dir)
    return {"slots": slots, "params": material_params(pack, extras)}, snotes


def describe_pack(path: str) -> dict:
    """What importing ``path`` would do, without writing anything (``askrgarden-cli import file.pbrpack``)."""
    pack = read_pack(path)
    info, snotes = _describe(pack, ".", ".")
    return {"pack": os.path.basename(path), "name": pack["name"], "kind": pack["kind"],
            "pack_version": pack["pack_version"], "generator": pack["manifest"].get("generator"),
            "manifest": pack["manifest_name"], "slots": info["slots"], "params": info["params"],
            "files": sorted(pack["members"]), "notes": pack["notes"] + snotes, "skipped": pack["skipped"]}


def import_pack(source, textures_dir: str, base_dir: str, name: str | None = None) -> dict:
    """Extract a pack into ``<textures_dir>/<pack name>/`` and answer how to bind it. The folder is named after the
    pack's own name; ``name`` (an upload's file name) only names a pack that has no descriptor name.

    ``base_dir`` is the project folder (the paths in the answer are relative to it). Importing the same bytes again
    reuses the folder; different bytes under the same name get ``_2``, ``_3``... Returns ``{"name", "kind",
    "manifest" (relative to base_dir), "params", "files" (relative to base_dir), "folder", "reused", "notes",
    "skipped", "pack_version"}``; the manifest path is the node's ``pbrgen_manifest``, ``params`` the rest."""
    pack = read_pack(source, name)
    stem = pack["name"]
    textures = Path(textures_dir)
    n, reused = 1, False
    while True:
        folder = textures / (stem if n == 1 else f"{stem}_{n}")
        if not folder.exists():
            break
        same = all((folder / f).is_file() and (folder / f).read_bytes() == data for f, data in pack["members"].items())
        if same:
            reused = True
            break
        n += 1
    if not reused:
        folder.mkdir(parents=True, exist_ok=True)
        for rel, data in pack["members"].items():
            (folder / rel).write_bytes(data)
    base = os.path.abspath(base_dir)
    rel_of = lambda p: os.path.relpath(p, base).replace("\\", "/")  # noqa: E731
    info, snotes = _describe(pack, str(folder), base)
    return {"name": pack["name"], "kind": pack["kind"], "pack_version": pack["pack_version"],
            "manifest": rel_of(folder / pack["manifest_name"]), "params": info["params"],
            "files": [rel_of(folder / f) for f in sorted(pack["members"])], "folder": rel_of(folder),
            "reused": reused, "notes": pack["notes"] + snotes, "skipped": pack["skipped"]}


def write_pack(manifest_path: str, out_path: str, *, kind: str = "generic", name: str | None = None,
               material: dict | None = None, generator: str | None = None, descriptor: bool = True) -> str:
    """Write ``out_path`` (a ``.pbrpack``) from a PBRGenerator manifest and the maps it lists (beside it).

    Deterministic: sorted entries, fixed time stamps, no extra attributes. ``material`` is the descriptor's
    ``material`` block (``tile_size_m``, ``alpha_mode``, ``alpha_cutoff``, ``double_sided``, ``atlas``,
    ``normal_scale``, ``translucency_factor``); ``descriptor=False`` writes a plain zip of the manifest and maps."""
    if kind not in KINDS:
        raise PackError(f"kind must be one of {', '.join(KINDS)}")
    _material_block(material)  # validate before writing
    mpath = Path(manifest_path)
    manifest = json.loads(mpath.read_text(encoding="utf-8"))
    files = {mpath.name: mpath.read_bytes()}
    for row in manifest.get("files", []):
        f = row.get("file")
        if not isinstance(f, str) or "/" in f.replace("\\", "/"):
            raise PackError(f"manifest row names a file outside the manifest folder: {f!r}")
        src = mpath.parent / f
        if not src.is_file():
            raise PackError(f"file listed in the manifest is missing: {f}")
        files[f] = src.read_bytes()
    if descriptor:
        desc = {"format": PACK_FORMAT, "pack_version": PACK_VERSION,
                "generator": generator or manifest.get("generator", ""),
                "name": name or manifest.get("output_prefix") or mpath.name[: -len("_manifest.json")],
                "kind": kind, "manifest": mpath.name, **({"material": material} if material else {})}
        files[DESCRIPTOR] = (json.dumps(desc, indent=2) + "\n").encode("utf-8")
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
        for fname in sorted(files):
            zi = zipfile.ZipInfo(fname, (1980, 1, 1, 0, 0, 0))
            zi.compress_type = zipfile.ZIP_DEFLATED
            zi.external_attr = 0o644 << 16
            zf.writestr(zi, files[fname])
    return str(out)
