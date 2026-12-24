"""Write AskrGarden trees as ``.spm`` files.

Two modes:

- ``patch(doc, out_path)``: rewrite an imported ``.spm`` project, updating only the properties that the
  importer recorded under ``doc["source"]["spm"]["generators"][guid]["bindings"]``. Everything else in the original
  XML (assets, cached nodes, links, extra properties, forces, statistics) is kept as-is.
- ``synthesize(doc, out_path)``: build a new, minimal ``.spm`` project from any AskrGarden document (a ``Tree``
  generator, one ``Branch`` generator per trunk/branches node, ``Leaf Mesh``/``Frond``/``Fin``/``Decal``/``Cap``/
  ``Knot`` generators, ``Material_v8`` assets without textures, explicit ``Links`` and deterministic GUIDs).

File layout: gzip-compressed UTF-8 XML with the
declaration ``<?xml version="1.0" encoding="UTF-8" standalone="no"?>``. Generators live in ``<Generators>`` as
``<Generator Type="...">`` with children ``Level``, ``Name``, ``GUID``, ``Hidden``, ``Extra`` and ``Properties``.
Plain values are ``<Property><Name/><Value/></Property>``; numeric values with variance/curves are
``<SplineProperty>`` with ``Name``, ``Value``, ``Variance``, ``CohesionScale``, ``CohesionOffset``, ``Distribution``,
``ForceBehaviorID``, ``Relative``, ``CompoundParentSpline`` and (optionally) ``ProfileSpline``. Generator GUIDs and
link GUIDs are base64 of 16 bytes.

What a file must have to be opened: knowledge/product/spm-export.md.
Patched files are semantically intact XML but re-serialized by
``xml.etree.ElementTree`` (empty elements become ``<Tag />`` and indentation may differ where new elements were
added). Reading is tolerant like ``treegen.spm.load``: gzip or plain XML, UTF-8 with or without BOM.
"""

from __future__ import annotations

import base64
import gzip
import hashlib
import math
import os
import re
import xml.etree.ElementTree as ET
import zlib

import numpy as np

from .imageio import linear_to_srgb
from .spm import GRAVITY_DEGREES, PARENT_RADIUS

DEFAULT_SCALE = 0.3048  # file feet -> AskrGarden meters (same default as treegen.spm)
DEFAULT_XML_DECLARATION = '<?xml version="1.0" encoding="UTF-8" standalone="no"?>'
EXPERIMENTAL_WARNING = "the program that opens the file grows the tree again with its own draws: same recipe, not the same branches"

# Generation:Mode values of the format (Mode=3 with Absolute:Number is how
# Grass, Several and Trunk templates ask for an absolute count; Mode=0 is Classic (one per parent); Mode=1 is
# Proportional (Proportional:Number per parent unit); Mode=4 is Absolute Steps).
MODE_CLASSIC = 0
MODE_PROPORTIONAL = 1
MODE_ABSOLUTE = 3

_XML_DECL_RE = re.compile(r"^\s*(<\?xml[^>]*\?>)")
_INT_TEXT_RE = re.compile(r"^[+-]?\d+$")
_FLOAT_TEXT_RE = re.compile(r"^[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?$")

# Params of AskrGarden nodes that have no .spm property in the synthesized (approximate) mapping.
_BRANCH_UNMAPPED = ("placement", "per_whorl", "position_jitter", "roll_jitter", "tip_radius_ratio",
                    "wobble", "wobble_frequency", "segments", "min_radius", "split_tip", "seed_offset")
_TRUNK_UNMAPPED = ("segments", "wobble", "wobble_frequency", "flare", "flare_height", "spread", "spread_angle",
                   "lean_direction", "seed_offset")


class SpmWriteError(ValueError):
    """Raised when a .spm file cannot be read, patched or written."""


# ---- XML helpers ---------------------------------------------------------------------------------------------------


def _read_spm_text(path) -> tuple[str, bool, str | None]:
    """Read ``path`` into ``(text, was_gzip, xml_declaration)`` with the same tolerance as ``treegen.spm.load``."""
    path_str = os.fspath(path)
    try:
        with open(path_str, "rb") as fh:
            raw = fh.read()
    except OSError as e:
        raise SpmWriteError(f"cannot read the .spm file {path_str}: {e}") from e
    if not raw:
        raise SpmWriteError(f"{path_str}: empty file")
    gz = raw[:2] == b"\x1f\x8b"
    data = raw
    if gz:
        try:
            data = gzip.decompress(raw)
        except (OSError, EOFError, zlib.error) as e:
            raise SpmWriteError(f"{path_str}: bad gzip data: {e}") from e
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError as e:
        if gz:
            raise SpmWriteError(f"{path_str}: gzip data is not UTF-8 XML: {e}") from e
        try:
            data = gzip.decompress(raw)
            text = data.decode("utf-8-sig")
            gz = True
        except (OSError, EOFError, zlib.error, UnicodeDecodeError):
            raise SpmWriteError(f"{path_str}: not a .spm file (not gzip-compressed XML)") from e
    m = _XML_DECL_RE.match(text)
    return text, gz, (m.group(1) if m else None)


def _parse_root(text: str, path_str: str) -> ET.Element:
    try:
        parser = ET.XMLParser(target=ET.TreeBuilder(insert_comments=True, insert_pis=True))
        root = ET.fromstring(text, parser=parser)
    except ET.ParseError as e:
        raise SpmWriteError(f"{path_str}: not valid XML: {e}") from e
    if root.tag != "SpeedTree":
        raise SpmWriteError(f"{path_str}: not a .spm file: root element is <{root.tag}>, expected <SpeedTree>")
    return root


def _serialize_root(root: ET.Element, declaration: str | None) -> bytes:
    body = ET.tostring(root, encoding="unicode")
    text = (declaration or DEFAULT_XML_DECLARATION) + "\n" + body
    if not text.endswith("\n"):
        text += "\n"
    return text.encode("utf-8")


def _encode_payload(data: bytes, gz: bool) -> bytes:
    # mtime=0 makes gzip output deterministic: same document + same original -> same bytes
    return gzip.compress(data, mtime=0) if gz else data


def _write_bytes(out_path, payload: bytes) -> str:
    out_str = os.fspath(out_path)
    abs_out = os.path.abspath(out_str)
    parent = os.path.dirname(abs_out)
    if parent:
        os.makedirs(parent, exist_ok=True)
    tmp = f"{abs_out}.{os.getpid()}.tmp"
    try:
        with open(tmp, "wb") as fh:
            fh.write(payload)
        os.replace(tmp, abs_out)
    except OSError as e:
        try:
            if os.path.exists(tmp):
                os.remove(tmp)
        except OSError:
            pass
        raise SpmWriteError(f"cannot write {abs_out}: {e}") from e
    return abs_out


def _same_path(a: str, b: str) -> bool:
    return os.path.normcase(os.path.abspath(a)) == os.path.normcase(os.path.abspath(b))


# ---- value formatting ----------------------------------------------------------------------------------------------


def _format_number(value) -> str:
    """Compact text for a .spm numeric/boolean value (booleans as true/false, no trailing .0)."""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        if not math.isfinite(value):
            raise SpmWriteError(f"cannot write non-finite number {value!r}")
        if value == 0:
            return "0"
        text = f"{value:.9g}"
        if "e" in text or "E" in text:
            text = f"{value:.15f}".rstrip("0").rstrip(".")
            if text in ("", "-0"):
                text = "0"
        return text
    return str(value)


def _format_for_property(value, original_text: str | None = None, is_bool: bool = False) -> str:
    orig = (original_text or "").strip()
    if orig.lower() in ("true", "false") or is_bool:
        if isinstance(value, bool):
            return "true" if value else "false"
        return "true" if abs(float(value)) > 1e-12 else "false"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value)
    if _INT_TEXT_RE.match(orig) and abs(float(value) - round(float(value))) < 1e-9:
        return str(int(round(float(value))))
    return _format_number(float(value))


def _to_number(value) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        f = float(value)
        return f if math.isfinite(f) else None
    if isinstance(value, str):
        s = value.strip()
        if s.lower() in ("true", "false"):
            return None
        if _FLOAT_TEXT_RE.match(s):
            try:
                f = float(s)
            except ValueError:
                return None
            return f if math.isfinite(f) else None
    return None


def _tidy_report_number(value: float):
    f = float(value)
    if not math.isfinite(f):
        return f
    rounded = float(f"{f:.9g}")
    if rounded.is_integer() and abs(rounded) < 1e15:
        return int(rounded)
    return rounded


def _parse_report_value(text: str | None):
    if text is None:
        return None
    s = text.strip()
    if s.lower() == "true":
        return True
    if s.lower() == "false":
        return False
    if _INT_TEXT_RE.match(s):
        try:
            return int(s)
        except ValueError:
            return s
    if _FLOAT_TEXT_RE.match(s):
        try:
            f = float(s)
        except ValueError:
            return s
        if math.isfinite(f):
            return int(f) if f.is_integer() and "." not in s and "e" not in s.lower() else f
    return s


# ---- patch ---------------------------------------------------------------------------------------------------------


def _find_property(props: ET.Element | None, name: str) -> ET.Element | None:
    if props is None:
        return None
    for child in props:
        if child.tag not in ("Property", "SplineProperty"):
            continue
        child_name = child.find("Name")
        if child_name is not None and (child_name.text or "").strip() == name:
            return child
    return None


def _ask_param(params: dict, name: str) -> tuple[str, float | None, float | None, bool]:
    """Return ``(status, value, variance, is_bool)`` for an AskrGarden node param."""
    if name not in params:
        return "param missing", None, None, False
    raw = params[name]
    if isinstance(raw, dict):
        if raw.get("curve") is not None:
            return "curve", None, None, False
        if "value" not in raw:
            return "missing value", None, None, False
        value = raw.get("value")
        variance = raw.get("variance")
        var_num: float | None = None
        if isinstance(variance, (int, float)) and not isinstance(variance, bool):
            vf = float(variance)
            if math.isfinite(vf) and vf >= 0:
                var_num = vf
        if isinstance(value, bool):
            return "ok", 1.0 if value else 0.0, var_num, True
        num = _to_number(value)
        if num is None:
            return "non-numeric", None, None, False
        return "ok", num, var_num, False
    if isinstance(raw, bool):
        return "ok", 1.0 if raw else 0.0, None, True
    num = _to_number(raw)
    if num is None:
        if raw is None:
            return "missing value", None, None, False
        return "non-numeric", None, None, False
    return "ok", num, None, False


def _insert_after(parent: ET.Element, ref: ET.Element, child: ET.Element) -> None:
    children = list(parent)
    try:
        idx = children.index(ref) + 1
    except ValueError:
        idx = len(children)
    parent.insert(idx, child)


def _sibling_indent(elem: ET.Element) -> str | None:
    """Whitespace used before children of ``elem`` (or None when the file is compact)."""
    text = elem.text
    if isinstance(text, str) and text.strip() == "" and "\n" in text:
        return text
    return None


def _closing_indent(elem: ET.Element) -> str | None:
    if len(elem):
        tail = elem[-1].tail
        if isinstance(tail, str) and tail.strip() == "" and "\n" in tail:
            return tail
    return None


def _set_value_text(prop_elem: ET.Element, text: str) -> None:
    value_elem = prop_elem.find("Value")
    if value_elem is None:
        value_elem = ET.Element("Value")
        name_elem = prop_elem.find("Name")
        if name_elem is not None:
            indent = _sibling_indent(prop_elem)
            value_elem.tail = name_elem.tail
            if indent is not None and name_elem.tail is not None:
                name_elem.tail = indent
            _insert_after(prop_elem, name_elem, value_elem)
        else:
            prop_elem.insert(0, value_elem)
    value_elem.text = text


def _set_variance_text(prop_elem: ET.Element, text: str) -> None:
    var_elem = prop_elem.find("Variance")
    if var_elem is None:
        var_elem = ET.Element("Variance")
        ref = prop_elem.find("Value")
        if ref is None:
            ref = prop_elem.find("Name")
        if ref is not None:
            indent = _sibling_indent(prop_elem)
            var_elem.tail = ref.tail
            if indent is not None and ref.tail is not None:
                ref.tail = indent
            _insert_after(prop_elem, ref, var_elem)
        else:
            prop_elem.insert(0, var_elem)
    var_elem.text = text


def _new_property_elem(name: str, value_text: str, donor: ET.Element | None = None) -> ET.Element:
    prop = ET.Element("Property")
    name_el = ET.SubElement(prop, "Name")
    name_el.text = name
    val_el = ET.SubElement(prop, "Value")
    val_el.text = value_text
    if donor is not None and isinstance(donor.tag, str):
        prop.text = donor.text
        d_name = donor.find("Name")
        d_val = donor.find("Value")
        if d_name is not None:
            name_el.tail = d_name.tail
        if d_val is not None:
            val_el.tail = d_val.tail
        else:
            val_el.tail = _closing_indent(donor)
    return prop


def _append_styled(parent: ET.Element, child: ET.Element) -> None:
    """Append ``child`` to ``parent`` keeping the indentation style of the existing children when present."""
    if len(parent):
        last = parent[-1]
        indent = _sibling_indent(parent)
        child.tail = last.tail
        if indent is not None:
            last.tail = indent
        parent.append(child)
    else:
        indent = _sibling_indent(parent)
        if indent is not None:
            child.tail = "\n"
            if parent.text is None or not str(parent.text).endswith(indent):
                parent.text = indent
        parent.append(child)


def _new_properties_elem(gen_elem: ET.Element) -> ET.Element:
    """Create a ``<Properties>`` element after ``<Extra>`` (or at the end) with matching indentation."""
    props = ET.Element("Properties")
    extra = gen_elem.find("Extra")
    child_indent = _sibling_indent(gen_elem) or "\n\t\t\t"
    if extra is not None:
        old_tail = extra.tail
        props.tail = old_tail if old_tail is not None else ("\n\t\t" if len(gen_elem) else None)
        if extra.tail is not None:
            extra.tail = child_indent
        _insert_after(gen_elem, extra, props)
    else:
        last = gen_elem[-1] if len(gen_elem) else None
        if last is not None:
            props.tail = last.tail
            if last.tail is not None:
                last.tail = child_indent
        gen_elem.append(props)
    donor = extra if extra is not None else None
    if donor is not None and len(donor):
        props.text = _sibling_indent(donor)
    else:
        props.text = child_indent + "\t"
    return props


def _ensure_properties(gen_elem: ET.Element, warnings: list, label: str) -> ET.Element:
    props = gen_elem.find("Properties")
    if props is not None:
        return props
    warnings.append(f"generator {label}: <Properties> was missing; created it")
    return _new_properties_elem(gen_elem)


def _append_property(props: ET.Element, name: str, value_text: str) -> None:
    donor = next((c for c in props if isinstance(c.tag, str) and c.tag == "Property" and len(c) >= 2), None)
    child = _new_property_elem(name, value_text, donor)
    _append_styled(props, child)


def _keep_files(root: ET.Element, old_dir: str, new_dir: str) -> None:
    """Point relative file names (textures, meshes) at the same files from the folder of the copy."""
    if _same_path(old_dir, new_dir):
        return
    for elem in root.iter():
        text = (elem.text or "").strip()
        if elem.tag not in ("TexFilename", "Filename", "Value") or not text or os.path.isabs(text):
            continue
        if elem.tag == "Value" and not re.search(r"\.\w{3,4}$", text):
            continue
        found = os.path.normpath(os.path.join(old_dir, text))
        if not os.path.isfile(found):
            continue
        try:
            elem.text = os.path.relpath(found, new_dir).replace("\\", "/")
        except ValueError:  # another drive
            elem.text = found.replace("\\", "/")


def patch(doc, out_path, original=None, allow_overwrite=False) -> dict:
    """Patch the original ``.spm``/``.stt`` using the bindings recorded on import and write ``out_path``.

    Only properties with a non-null inverse in ``doc["source"]["spm"]["generators"][guid]["bindings"]`` are touched;
    everything else in the original file is kept. The original file is never overwritten unless
    ``allow_overwrite=True`` (and ``out_path`` points at it). Returns a report dictionary.
    """
    warnings: list = []
    skipped: list = []
    changed: list = []
    unchanged = 0

    spm_meta: dict = {}
    if isinstance(doc, dict):
        source = doc.get("source")
        if isinstance(source, dict):
            if isinstance(source.get("spm"), dict):
                spm_meta = source["spm"]
            elif "spm" in source:
                warnings.append("document source.spm is not an object; ignoring it")
        elif source is not None:
            warnings.append("document source is not an object; ignoring it")

    orig_path = original if original is not None else spm_meta.get("original")
    if not isinstance(orig_path, (str, os.PathLike)) or not os.fspath(orig_path).strip():
        raise SpmWriteError("cannot write back: the original .spm file is missing "
                            "(doc.source.spm.original); export a new .spm instead (webp/spm synthesize)")
    orig_str = os.fspath(orig_path)
    if not os.path.isfile(orig_str):
        raise SpmWriteError(f"cannot write back: the original .spm file is missing: {orig_str}; "
                            "export a new .spm instead (synthesize a new .spm project)")

    out_str = os.fspath(out_path)
    if _same_path(out_str, orig_str) and not allow_overwrite:
        raise SpmWriteError(f"refusing to overwrite the original .spm file {orig_str}; "
                            "pass allow_overwrite=True or choose another output path")

    text, gz, decl = _read_spm_text(orig_str)
    root = _parse_root(text, orig_str)
    gens_elem = root.find("Generators")
    if gens_elem is None:
        raise SpmWriteError(f"{orig_str}: not a .spm project: missing <Generators>")

    gen_by_guid: dict = {}
    for gelem in gens_elem:
        if not isinstance(gelem.tag, str) or gelem.tag.lower() != "generator":
            continue
        guid_elem = gelem.find("GUID")
        guid = (guid_elem.text or "").strip() if guid_elem is not None else ""
        if not guid:
            continue
        if guid in gen_by_guid:
            warnings.append(f"duplicate generator GUID in original file: {guid}")
            continue
        gen_by_guid[guid] = gelem

    nodes_by_id: dict = {}
    if isinstance(doc, dict):
        graph = doc.get("graph")
        if isinstance(graph, dict) and isinstance(graph.get("nodes"), list):
            for node in graph["nodes"]:
                if isinstance(node, dict) and isinstance(node.get("id"), str):
                    nodes_by_id.setdefault(node["id"], node)

    spm_gens = spm_meta.get("generators")
    if spm_gens is None:
        if spm_meta:
            warnings.append("document has no source.spm.generators bindings; wrote an unchanged copy")
        else:
            warnings.append("document has no source.spm metadata; wrote an unchanged copy")
        spm_gens = {}
    elif not isinstance(spm_gens, dict):
        warnings.append("source.spm.generators is not an object; no bindings applied")
        spm_gens = {}

    for guid, gmeta in spm_gens.items():
        if not isinstance(gmeta, dict):
            warnings.append(f"generator {guid}: metadata is not an object; skipped")
            continue
        bindings = gmeta.get("bindings")
        if not isinstance(bindings, dict) or not bindings:
            continue
        node_id = gmeta.get("node")
        label = str(gmeta.get("name") or guid)
        if not isinstance(node_id, str) or node_id not in nodes_by_id:
            for ask_param in bindings:
                skipped.append({"node": node_id if isinstance(node_id, str) else None,
                                "param": str(ask_param), "reason": "node missing in document"})
            warnings.append(f"generator {label} (GUID {guid}): node {node_id!r} not found in the graph; "
                            f"{len(bindings)} binding(s) skipped")
            continue
        gelem = gen_by_guid.get(guid)
        if gelem is None:
            for ask_param in bindings:
                skipped.append({"node": node_id, "param": str(ask_param),
                                "reason": "generator not found in original file"})
            warnings.append(f"generator {label} (GUID {guid}): not found in the original file; "
                            f"{len(bindings)} binding(s) skipped")
            continue
        node = nodes_by_id[node_id]
        params = node.get("params") if isinstance(node, dict) else None
        if not isinstance(params, dict):
            params = {}
        props_elem = gelem.find("Properties")
        for ask_param, binding in bindings.items():
            ask_name = str(ask_param)
            if not isinstance(binding, dict):
                skipped.append({"node": node_id, "param": ask_name, "reason": "invalid binding"})
                continue
            inv = binding.get("inv")
            if inv is None:
                skipped.append({"node": node_id, "param": ask_name, "reason": "not invertible"})
                continue
            prop_name = binding.get("prop")
            if not isinstance(prop_name, str) or not prop_name.strip():
                skipped.append({"node": node_id, "param": ask_name, "reason": "binding has no property"})
                continue
            prop_name = prop_name.strip()
            if not isinstance(inv, dict):
                skipped.append({"node": node_id, "param": ask_name, "reason": "invalid inverse"})
                continue
            op = inv.get("op")
            raw_factor = inv.get("factor")
            if (op not in ("mul", "div", "ang90") or isinstance(raw_factor, bool)
                    or not isinstance(raw_factor, (int, float))):
                skipped.append({"node": node_id, "param": ask_name, "reason": "invalid inverse"})
                continue
            factor = float(raw_factor)
            if not math.isfinite(factor) or factor == 0.0:
                skipped.append({"node": node_id, "param": ask_name, "reason": "invalid inverse"})
                continue
            status, ask_val, ask_var, ask_is_bool = _ask_param(params, ask_name)
            if status == "curve" and op in ("mul", "div"):
                # the curve stays that of the file; the amount it is multiplied by follows the edit
                ask_was, st_was = _to_number(binding.get("ask")), _to_number(binding.get("was"))
                now = _to_number(params[ask_name].get("value"))
                if ask_was and st_was is not None and now is not None:
                    if math.isclose(now, ask_was, rel_tol=_ST_TOL_REL, abs_tol=_ST_TOL_ABS):
                        unchanged += 1
                        continue
                    st_now = st_was * now / ask_was
                    status, ask_val = "ok", (st_now / factor if op == "mul" else st_now * factor)
            if status != "ok" or ask_val is None:
                skipped.append({"node": node_id, "param": ask_name, "reason": status})
                continue
            if op == "ang90":
                # AskrGarden branch angle is measured from the parent tangent (complement of the start angle of the file)
                st_val = math.pi / 2.0 - math.radians(ask_val) * factor
            else:
                st_val = ask_val * factor if op == "mul" else ask_val / factor
            if not math.isfinite(st_val):
                skipped.append({"node": node_id, "param": ask_name, "reason": "non-finite value"})
                continue
            st_var: float | None = None
            if ask_var is not None:
                if op == "ang90":
                    st_var = math.radians(ask_var) * factor
                else:
                    st_var = ask_var * factor if op == "mul" else ask_var / factor
                if not math.isfinite(st_var):
                    st_var = None

            prop_elem = _find_property(props_elem, prop_name)
            value_elem = prop_elem.find("Value") if prop_elem is not None else None
            orig_text = value_elem.text if value_elem is not None else None
            new_text = _format_for_property(st_val, orig_text, ask_is_bool)
            was = binding.get("was")
            old_num = _to_number(was)
            if old_num is None:
                old_num = _to_number(orig_text)
            value_same = False
            if old_num is not None:
                if math.isclose(st_val, old_num, rel_tol=_ST_TOL_REL, abs_tol=_ST_TOL_ABS):
                    value_same = True
            elif orig_text is not None and new_text == orig_text.strip():
                value_same = True

            var_changed = False
            if st_var is not None and prop_elem is not None and prop_elem.tag == "SplineProperty":
                var_elem = prop_elem.find("Variance")
                existing_var = _to_number(var_elem.text if var_elem is not None else None)
                if existing_var is None or not math.isclose(st_var, existing_var, rel_tol=_ST_TOL_REL,
                                                            abs_tol=_ST_TOL_ABS):
                    var_changed = True
            if value_same and not var_changed:
                unchanged += 1
                continue

            if prop_elem is None:
                props_elem = _ensure_properties(gelem, warnings, label)
                _append_property(props_elem, prop_name, new_text)
                warnings.append(f"generator {label}: property {prop_name!r} was missing; added it")
                if st_var is not None and st_var > 0:
                    warnings.append(f"generator {label}: variance on {prop_name!r} cannot be represented on a "
                                    "new Property")
            else:
                _set_value_text(prop_elem, new_text)
                if st_var is not None:
                    if prop_elem.tag == "SplineProperty":
                        _set_variance_text(prop_elem, _format_number(st_var))
                    elif st_var > 0:
                        warnings.append(f"generator {label}: variance on {prop_name!r} is not representable on a "
                                        "Property")
                if value_same and var_changed:
                    warnings.append(f"generator {label}: variance updated on {prop_name!r}")

            if isinstance(was, (int, float)) and not isinstance(was, bool):
                from_val = was
            elif old_num is not None:
                from_val = _tidy_report_number(old_num)
            else:
                from_val = _parse_report_value(orig_text)
            changed.append({
                "node": node_id,
                "param": ask_name,
                "property": prop_name,
                "from": from_val,
                "to": _tidy_report_number(st_val),
            })

    _keep_files(root, os.path.dirname(os.path.abspath(orig_str)), os.path.dirname(os.path.abspath(out_str)))
    payload = _encode_payload(_serialize_root(root, decl), gz)
    abs_out = _write_bytes(out_str, payload)
    return {
        "mode": "patch",
        "original": os.path.abspath(orig_str),
        "out": abs_out,
        "changed": changed,
        "unchanged": unchanged,
        "skipped": skipped,
        "warnings": warnings,
    }


# ---- synthesize ----------------------------------------------------------------------------------------------------

_EPS = 1e-9
# Tolerance when comparing a computed value with the original "was" value: the importer rounds
# AskrGarden params to 4 decimals, which is up to 0.00005 ask units (about 0.00016 file feet at scale 0.3048).
_ST_TOL_REL = 1e-4
_ST_TOL_ABS = 2e-4


def _split_ref(ref) -> tuple[str, str] | None:
    if not isinstance(ref, str) or ref.count(".") < 1:
        return None
    node, port = ref.rsplit(".", 1)
    return (node, port) if node and port else None


def _num(value, default: float = 0.0) -> float:
    if isinstance(value, bool):
        return 1.0 if value else 0.0
    if isinstance(value, (int, float)):
        try:
            f = float(value)
        except (TypeError, ValueError):
            return default
        return f if math.isfinite(f) else default
    return default


def _variance(value) -> float:
    if isinstance(value, bool):
        return 0.0
    if isinstance(value, (int, float)):
        try:
            f = float(value)
        except (TypeError, ValueError):
            return 0.0
        return f if math.isfinite(f) and f > 0 else 0.0
    return 0.0


def _extract(param) -> tuple[float, float, list | None]:
    """Return ``(value, variance, curve_points)`` for a scalar / varying / curve AskrGarden param."""
    if isinstance(param, dict):
        curve = param.get("curve")
        var = _variance(param.get("variance", 0.0))
        if isinstance(curve, list):
            pts: list = []
            for pt in curve:
                if isinstance(pt, (list, tuple)) and len(pt) >= 2:
                    x, y = _num(pt[0], -1.0), _num(pt[1])
                    if x >= 0:
                        pts.append((min(max(x, 0.0), 1.0), y))
            if pts and "value" in param:  # the curve is a factor on the value, and on its variance unless it is even
                size = _num(param["value"])
                top = 1.0 if param.get("even") else max(abs(y) for _, y in pts)
                pts, var = [(x, y * size) for x, y in pts], var * top
            if pts:
                if all(abs(b[0] - a[0]) < _EPS for a, b in zip(pts, pts[1:])):
                    return pts[0][1], var, None
                val = sum(y for _, y in pts) / len(pts)
                return val, var, pts
        return _num(param.get("value", 0.0)), var, None
    return _num(param), 0.0, None


def _curve_peak(value: float, pts: list | None, base: float = 0.0) -> tuple[float, list | None]:
    """For a curve: use its peak as the property value and a normalized profile spline (0..1 multipliers)."""
    if not pts:
        return value, None
    ys = [y for _, y in pts]
    peak = max(ys)
    if peak <= _EPS:
        return base, None
    profile = sorted((min(max(x, 0.0), 1.0), max(0.0, y) / peak) for x, y in pts)
    return peak, profile


def _in_range(pts: list | None, first: float, last: float) -> list | None:
    """A curve by the place on the parent, moved to a part of the range the parts stand on."""
    if not pts or last - first < _EPS or (first <= 0.0 and last >= 1.0):
        return pts
    pts = sorted(pts)

    def at(x: float) -> float:
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            if x0 <= x <= x1:
                return y1 if x1 - x0 < _EPS else y0 + (y1 - y0) * (x - x0) / (x1 - x0)
        return pts[0][1] if x < pts[0][0] else pts[-1][1]

    inside = [((x - first) / (last - first), y) for x, y in pts if first < x < last]
    return [(0.0, at(first)), *inside, (1.0, at(last))]


def _leaf_size_st(size_m: float, variance_m: float) -> tuple[float, float]:
    """Inverse of the importer's leaf/fin size mapping (``_leaf_size``: feet converted to meters, clamped 0.02-3.0).

    Sizes are clamped to the importer range in meters, then written in actual feet (``size / 0.3048``) so
    ``treegen.spm`` converts them back to the same meters.
    """
    size_m = min(max(0.0, size_m), 3.0)
    size_m = max(size_m, 0.02)
    variance_m = max(0.0, variance_m)
    return size_m / DEFAULT_SCALE, variance_m / DEFAULT_SCALE


def _param_defaults(node: dict) -> dict:
    """Params of ``node`` merged over the node registry defaults (falls back to raw params)."""
    raw = node.get("params") if isinstance(node.get("params"), dict) else {}
    try:
        from .nodes.base import REGISTRY

        spec = REGISTRY.get(node.get("type"))
        if spec is not None:
            merged = spec.full_params(raw)
            if isinstance(merged, dict):
                return merged
    except Exception:  # noqa: BLE001 - registry defaults are a convenience, never fail the export on them
        pass
    return dict(raw)


def _prop(name: str, value) -> tuple:
    return ("Property", name, value)


def _list(name: str, count: int) -> tuple:
    """A property with numbered children (``<name>:0:...``): they are ignored without their number."""
    return ("List", name, count)


def _spline(name: str, value: float, variance: float = 0.0, profile: list | None = None,
            along_parent: list | None = None) -> tuple:
    """``profile`` runs along the stem itself, ``along_parent`` along the stem it grows on."""
    return ("SplineProperty", name, float(value), float(variance or 0.0), profile, along_parent)


def _common_generation(mode: int, count: float | None = None, count_var: float = 0.0,
                       proportional: float | None = None, proportional_var: float = 0.0,
                       first: float = 0.0, last: float = 1.0) -> list:
    props: list = [_prop("Generation:Mode", mode), _prop("Generation:Style", 0)]
    if mode == MODE_ABSOLUTE and count is not None:
        props.append(_spline("Generation:Absolute:Number", count, count_var))
    if mode == MODE_PROPORTIONAL and proportional is not None:
        props.append(_spline("Generation:Proportional:Number", proportional, proportional_var))
    props.append(_spline("Generation:First", first, 0.0))
    props.append(_spline("Generation:Last", last, 0.0))
    props.append(_spline("Generation:Size scalar", 1.0, 0.0))
    props.append(_prop("Generation:Shared:Mesh alignment", 0))
    return props


def _generator_xml(rec: dict) -> ET.Element:
    g = ET.Element("Generator", {"Type": rec["type"]})
    ET.SubElement(g, "Level").text = str(int(rec["level"]))
    ET.SubElement(g, "Name").text = rec["name"]
    ET.SubElement(g, "GUID").text = rec["guid"]
    ET.SubElement(g, "Hidden").text = "false"
    extra = ET.SubElement(g, "Extra")
    for tag, text in (
        ("m_bHasDescendants", "true" if rec.get("children") else "false"),
        ("m_bHandDrawn", "false"),
        ("m_bHandDrawnTarget", "false"),
        ("m_bHandDrawnSource", "true"),
        ("m_bEverBeenLinked", "true" if rec.get("parent") is not None else "false"),
        ("m_bCollapsed", "false"),
        ("m_bHiddenByCollapse", "false"),
        ("m_eFadePolicy", "0"),
        ("m_nOrderValue", str(int(rec.get("order_value", 0)))),
        ("m_nMaPass", "0"),
        ("m_bSetForegroundIconColor", "false"),
        ("m_vecForegroundIconColor_r", "0"),
        ("m_vecForegroundIconColor_g", "0"),
        ("m_vecForegroundIconColor_b", "0"),
        ("m_vecForegroundIconColor_a", "0"),
        ("m_bSetBackgroundIconColor", "false"),
        ("m_vecBackgroundIconColor_r", "0"),
        ("m_vecBackgroundIconColor_g", "0"),
        ("m_vecBackgroundIconColor_b", "0"),
        ("m_vecBackgroundIconColor_a", "0"),
    ):
        ET.SubElement(extra, tag).text = text
    props_el = ET.SubElement(g, "Properties")
    for item in rec.get("props", []):
        if item[0] == "List":
            pr = ET.SubElement(props_el, "Property")
            ET.SubElement(pr, "Name").text = item[1]
            ET.SubElement(pr, "MultiPropertyChildren").text = str(item[2])
            ET.SubElement(pr, "Value").text = "0"
        elif item[0] == "Property":
            pr = ET.SubElement(props_el, "Property")
            ET.SubElement(pr, "Name").text = str(item[1])
            ET.SubElement(pr, "Value").text = _format_number(item[2])
        else:
            _, name, value, variance, profile, along_parent = item
            sp = ET.SubElement(props_el, "SplineProperty")
            ET.SubElement(sp, "Name").text = str(name)
            ET.SubElement(sp, "Value").text = _format_number(value)
            ET.SubElement(sp, "Variance").text = _format_number(variance)
            ET.SubElement(sp, "CohesionScale").text = "1"
            ET.SubElement(sp, "CohesionOffset").text = "0"
            ET.SubElement(sp, "Distribution").text = "0"
            ET.SubElement(sp, "ForceBehaviorID").text = "-1"
            ET.SubElement(sp, "Relative").text = "true"
            cps = ET.SubElement(sp, "CompoundParentSpline", {"Count": "1"})
            spline = ET.SubElement(cps, "Spline", {"DrawMode": "false"})
            if along_parent:
                _add_control_points(spline, along_parent, flat=False)
            else:
                _add_control_points(spline, [(0.0, 1.0), (1.0, 1.0)], flat=True)
            if profile:
                ps = ET.SubElement(sp, "ProfileSpline", {"DrawMode": "false"})
                _add_control_points(ps, profile, flat=False)
    return g


def _add_control_points(parent: ET.Element, points: list, flat: bool) -> None:
    for x, y in points:
        cp = ET.SubElement(parent, "ControlPoint")
        ET.SubElement(cp, "X").text = _format_number(float(x))
        ET.SubElement(cp, "Y").text = _format_number(float(y))
        ET.SubElement(cp, "TangentX").text = "1" if flat else "0"
        ET.SubElement(cp, "TangentY").text = "0"
        ET.SubElement(cp, "Length").text = "0"


def _with_manifest(params: dict, base_dir: str | None) -> dict:
    """A material that names a PBRGenerator manifest: its textures fill the slots left empty, as in a build."""
    path = params.get("pbrgen_manifest")
    if not isinstance(path, str) or not path.strip() or base_dir is None:
        return params
    from .material import read_manifest

    try:
        slots, _extras, _notes = read_manifest(os.path.join(base_dir, path), base_dir)
    except (OSError, ValueError):
        return params
    return {**params, **{k: v for k, v in slots.items() if not params.get(k)}}


def _card_obj(region) -> str:
    """The rectangle a leaf picture is drawn on: base at the origin, 1 high, facing +Z. ``region``: u0, v0 (from the top), u1, v1."""
    u0, v0, u1, v1 = (float(v) for v in region)
    corners = ((-0.5, 0, u0, 1 - v1), (0.5, 0, u1, 1 - v1), (0.5, 1, u1, 1 - v0), (-0.5, 1, u0, 1 - v0))
    lines = ["# AskrGarden leaf card", "o card"] + [f"v {x:g} {y:g} 0" for x, y, _u, _v in corners]
    lines += [f"vt {u:g} {v:g}" for _x, _y, u, v in corners] + ["vn 0 0 1", "f 1/1/1 2/2/1 3/3/1", "f 1/1/1 3/3/1 4/4/1", ""]
    return "\n".join(lines)


def _mesh_xml(mesh_id: str, name: str, file: str) -> ET.Element:
    mesh = ET.Element("Mesh", {"ID": mesh_id, "Name": name})
    for key, value in (("Filename", file), ("FixWinding", "false"), ("FlipNormals", "false"), ("Embedded", "false"),
                       ("CollisionScale", "1"), ("Weight", "1"), ("WindX", "0"), ("WindY", "1"), ("WindZ", "0"), ("Flip", "0"),
                       ("Orient", "6"), ("SpineStyle", "0"), ("PivotStyle", "0"), ("RippleDirectionIsNormal", "true"),
                       ("RippleDirX", "0"), ("RippleDirY", "0"), ("RippleDirZ", "1"), ("Unitized", "false"),
                       ("Collection", "false"), ("MoreLodsMeshID", "-1"), ("Scale", "1")):
        ET.SubElement(mesh, key).text = value
    return mesh


def _window_xml(name: str, guid: str, reach: float) -> ET.Element:
    """The view the tree opens in. A file without one is refused. ``reach``: the size of the tree, in feet."""
    window = ET.Element("Window")
    ET.SubElement(window, "Name").text = name
    ET.SubElement(window, "GUID").text = guid
    extra = ET.SubElement(window, "Extra")
    kinds = ET.SubElement(extra, "Projection_Types")
    for key, kind in (("PT_UPPER_LEFT", 1), ("PT_LOWER_LEFT", 2), ("PT_UPPER_RIGHT", 0), ("PT_LOWER_RIGHT", 3)):
        ET.SubElement(kinds, key).text = str(kind)
    ET.SubElement(extra, "Near_Clip").text = _format_number(0.002 * reach)
    ET.SubElement(extra, "Far_Clip").text = _format_number(20.0 * reach)
    for corner in ("Upper_Left", "Lower_Left", "Upper_Right", "Lower_Right"):
        ET.SubElement(extra, "Grid_" + corner)
        if corner != "Upper_Right":
            ET.SubElement(extra, "Projection_" + corner)
    view = ET.SubElement(extra, "Projection_Upper_Right")
    half = 0.5 * reach
    for key, value in (("Min_0", -half), ("Min_1", -half), ("Min_2", 0.0), ("Max_0", half), ("Max_1", half), ("Max_2", reach)):
        ET.SubElement(view, "m_boxExtents_m_vec" + key).text = _format_number(float(value))
    for key, value in (("m_uiWidth", "512"), ("m_uiHeight", "512"), ("m_fAspectRatio", "1"), ("m_bShowBackground", "true")):
        ET.SubElement(view, key).text = value
    camera = ET.SubElement(view, "Camera")
    for key, value in (("m_vecPivot_0", 0.0), ("m_vecPivot_1", 0.0), ("m_vecPivot_2", 0.45 * reach),
                       ("m_fTranslationScale", 0.01 * reach), ("m_fRotationScale", 0.5), ("m_fLongestExtent", reach),
                       ("m_vecCameraToPivot_0", 0.0), ("m_vecCameraToPivot_1", -2.0 * reach),
                       ("m_vecCameraToPivot_2", -0.15 * reach)):
        ET.SubElement(camera, key).text = _format_number(float(value))
    pose = ET.SubElement(camera, "Special_Camera_Attributes")
    for key in ("Navigation_type", "Translation_scale", "Rotation_scale"):
        ET.SubElement(pose, key).text = "0" if key == "Navigation_type" else "1"
    rows = ((1, 0, 0, 0), (0, 0, 1, 0), (0, -1, 0, 0), (0, -2.0 * reach, 0.45 * reach, 1))  # from the front, Z up
    for i, row in enumerate(rows):
        for j, value in enumerate(row):
            ET.SubElement(pose, f"transform_{i}_{j}").text = _format_number(float(value))
    ET.SubElement(extra, "Current_Projection").text = "2"
    ET.SubElement(window, "Properties")
    return window


def _root_node_xml(tree_guid: str, guid: str, parent: str) -> ET.Element:
    """The one cached node a file must have; the others are grown from the generators."""
    node = ET.Element("Node", {"Type": "Tree"})
    for key, value in (("GeneratorGUID", tree_guid), ("ParentGUID", parent), ("Name", "Tree_node"), ("GUID", guid),
                       ("Hidden", "false")):
        ET.SubElement(node, key).text = value
    extra = ET.SubElement(node, "Extra")
    for key, value in (("m_bHasSkin", "false"), ("m_bValidPosition", "true"), ("m_bDeleted", "false"),
                       ("m_bCulled", "false"), ("m_bAllowForces", "true"), ("m_nAnchorIndex", "0")):
        ET.SubElement(extra, key).text = value
    ET.SubElement(node, "Properties")
    return node


def _material_xml(mid: str, name: str, material_node: dict, base_dir: str | None, out_dir: str,
                  warnings: list, cutout: str = "-1") -> ET.Element:
    params = _with_manifest(_param_defaults(material_node), base_dir)
    mat = ET.Element("Material_v8", {"ID": mid, "Name": name})
    season = ET.SubElement(mat, "SeasonCurve", {"DrawMode": "false"})
    _add_control_points(season, [(0.0, 1.0), (1.0, 1.0)], flat=True)
    ET.SubElement(mat, "TwoSided").text = "true" if bool(params.get("double_sided", False)) else "false"
    ET.SubElement(mat, "VariationAmount").text = "0"
    ET.SubElement(mat, "UnwrapScale").text = "1"
    ET.SubElement(mat, "UserData")
    ET.SubElement(mat, "Resolution").text = "0"
    ET.SubElement(mat, "CutoutMeshID").text = cutout
    ET.SubElement(mat, "Width").text = "512"
    ET.SubElement(mat, "Height").text = "512"
    ET.SubElement(mat, "UnwrapAction").text = "0"
    ET.SubElement(mat, "Atlas").text = "0"
    ET.SubElement(mat, "AtlasName")
    ET.SubElement(mat, "BackMaterialID").text = "-1"
    ET.SubElement(mat, "BackSpacing").text = "0.00100000005"
    ET.SubElement(mat, "SupplementalCutoutMeshIDs", {"Count": "0"})
    ET.SubElement(mat, "UVAreas", {"Count": "0"})

    factor = params.get("base_color_factor")
    rgb = [1.0, 1.0, 1.0]
    if isinstance(factor, (list, tuple)) and len(factor) >= 3:
        # our factor is linear, the file's is sRGB
        rgb = [round(float(v), 6) for v in linear_to_srgb(np.array([_num(factor[i], 1.0) for i in range(3)]))]

    slots = (
        ("Color", "base_color", True, True),
        ("Opacity", "opacity", False, False),
        ("Normal", "normal", False, False),
        ("Gloss", "roughness", False, False),
        ("Specular", "metallic", False, False),
        ("AO", "occlusion", False, False),
        ("Height", "height", False, False),
        ("SubsurfaceColor", "translucency", True, False),
    )
    # leaves usually carry their opacity in the alpha of the colour: the file has to say so
    if params.get("alpha_mode") == "mask" and not params.get("opacity") and isinstance(params.get("base_color"), dict):
        params = {**params, "opacity": {**params["base_color"], "channel": "a"}}
    skipped_textures: list = []
    for map_name, param_name, to_linear, _invertable in slots:
        tex = params.get(param_name)
        tex_path = None
        tex_invert = False
        if isinstance(tex, dict):
            path = tex.get("path")
            if isinstance(path, str) and path.strip():
                abs_tex = os.path.normpath(os.path.join(base_dir or ".", path))
                if base_dir is not None and os.path.isfile(abs_tex):
                    tex_path = os.path.relpath(abs_tex, out_dir).replace("\\", "/")
                    if param_name == "roughness":
                        # our roughness is the inverse of the gloss of the file
                        tex_invert = not bool(tex.get("invert"))
                else:
                    skipped_textures.append(path)
        mp = ET.SubElement(mat, "Map", {"Name": map_name})
        if map_name == "Color":
            ET.SubElement(mp, "ColorX").text = _format_number(rgb[0])
            ET.SubElement(mp, "ColorY").text = _format_number(rgb[1])
            ET.SubElement(mp, "ColorZ").text = _format_number(rgb[2])
        else:
            ET.SubElement(mp, "ColorX").text = "1"
            ET.SubElement(mp, "ColorY").text = "1"
            ET.SubElement(mp, "ColorZ").text = "1"
        ET.SubElement(mp, "TexFilename").text = tex_path or ""
        channel = str(tex.get("channel", "")) if isinstance(tex, dict) else ""
        source = "rgba".index(channel) + 1 if len(channel) == 1 and channel in "rgba" else 1 if map_name == "Opacity" else 0
        ET.SubElement(mp, "TexSource").text = str(source)
        ET.SubElement(mp, "TexBrightness").text = "0"
        ET.SubElement(mp, "TexContrast").text = "0"
        ET.SubElement(mp, "TexSaturation").text = "0"
        ET.SubElement(mp, "TexRed").text = "0"
        ET.SubElement(mp, "TexGreen").text = "0"
        ET.SubElement(mp, "TexBlue").text = "0"
        ET.SubElement(mp, "TexMin").text = "0"
        ET.SubElement(mp, "TexMax").text = "1"
        ET.SubElement(mp, "TexEnabled").text = "true" if tex_path else "false"
        ET.SubElement(mp, "TexToLinear").text = "true" if to_linear else "false"
        ET.SubElement(mp, "TexInvert").text = "true" if tex_invert else "false"
        ET.SubElement(mp, "TexInvertRed").text = "false"
        ET.SubElement(mp, "TexInvertGreen").text = "false"
        ET.SubElement(mp, "TexInvertBlue").text = "false"
        ET.SubElement(mp, "Normalize").text = "false"
        ET.SubElement(mp, "TexSizeX").text = "0"
        ET.SubElement(mp, "TexSizeY").text = "0"
    if skipped_textures:
        warnings.append(f"material {name}: texture reference(s) not linked in the .spm: "
                        + ", ".join(dict.fromkeys(skipped_textures)))
    return mat


def _guid_factory() -> callable:
    used: set = set()

    def make(seed: str) -> str:
        k = 0
        while True:
            key = seed if k == 0 else f"{seed}#{k}"
            raw = hashlib.sha256(key.encode("utf-8")).digest()[:16]
            text = base64.b64encode(raw).decode("ascii")
            if text not in used:
                used.add(text)
                return text
            k += 1

    return make


def _stable_topo(ids: list, deps: dict) -> list:
    index = {nid: i for i, nid in enumerate(ids)}
    remaining = {nid: set(d for d in deps.get(nid, set()) if d in index and d != nid) for nid in ids}
    order: list = []
    ready = sorted([nid for nid in ids if not remaining[nid]], key=index.get)
    while ready:
        cur = ready.pop(0)
        order.append(cur)
        for nid in ids:
            if cur in remaining[nid]:
                remaining[nid].discard(cur)
                if not remaining[nid] and nid not in order and nid not in ready:
                    ready.append(nid)
                    ready.sort(key=index.get)
    if len(order) < len(ids):
        for nid in ids:
            if nid not in order:
                order.append(nid)
    return order


def _select_level(rule, levels) -> tuple[int | None, str | None]:
    """Map an AskrGarden ``select`` rule to an existing skeleton level; returns ``(level, warning|None)``."""
    if not levels:
        return None, "no skeleton levels available"
    if isinstance(rule, str) and rule.startswith("level_"):
        try:
            n = int(rule.split("_")[1])
        except (IndexError, ValueError):
            n = None
        if n is not None and n in levels:
            return n, None
        return None, f"selected level {rule!r} has no .spm parent generator"
    if rule == "newest_level":
        return max(levels), None
    if rule == "not_trunk":
        non = [l for l in levels if l > 0]
        if non:
            return max(non), None
        return max(levels), "select 'not_trunk' has no non-trunk level; attached to the highest level"
    if isinstance(rule, str) and rule.startswith("up_to_level_"):
        try:
            n = int(rule.split("_")[3])
        except (IndexError, ValueError):
            return max(levels), None
        cand = [l for l in levels if l <= n]
        return (max(cand) if cand else max(levels)), None
    if rule == "all":
        return max(levels), "select 'all' approximated as the newest level"
    return max(levels), f"select {rule!r} not recognized; using the newest level"


def synthesize(doc, out_path, base_dir=None, scale: float = DEFAULT_SCALE) -> dict:
    """Build a new, minimal ``.spm`` project XML from an AskrGarden document and write ``out_path``.

    The project is synthesized from the graph: ``trunk`` -> ``Tree`` (level 0) with a ``Branch`` "Trunk" (level 1),
    each ``branches`` node -> a ``Branch`` generator on the generator of its ``select`` level, ``leaves`` ->
    ``Leaf Mesh``, ``fronds`` -> ``Frond``, ``fins`` -> ``Fin``, ``decals`` -> ``Decal``, ``cap`` -> ``Cap``,
    ``knots`` -> ``Knot``. Materials become ``Material_v8`` assets (colour factors; textures when ``base_dir``
    resolves them). The tree is grown when the file is opened. Values are approximate.
    Deterministic: same document -> same bytes.
    """
    warnings: list = [EXPERIMENTAL_WARNING]
    skipped: list = []
    report_gens: list = []

    if not isinstance(doc, dict):
        raise SpmWriteError("document must be a JSON object")
    if isinstance(scale, bool) or not isinstance(scale, (int, float)) or not math.isfinite(float(scale)) \
            or float(scale) <= 0:
        raise SpmWriteError("scale must be a positive finite number")
    scale = float(scale)

    try:
        from . import api as _api

        validation = _api.validate(doc)
    except Exception as e:  # noqa: BLE001 - validation is a guard; never crash on an api import problem
        validation = None
        warnings.append(f"document validation skipped: {e}")
    if isinstance(validation, dict) and not validation.get("ok", True):
        messages = "; ".join(f"{i.get('node') or i.get('path') or ''}: {i.get('message', '')}"
                             for i in (validation.get("errors") or [])[:8])
        raise SpmWriteError(f"document has validation errors: {messages}")

    graph = doc.get("graph") if isinstance(doc.get("graph"), dict) else {}
    raw_nodes = graph.get("nodes") if isinstance(graph.get("nodes"), list) else []
    nodes: list = []
    by_id: dict = {}
    for n in raw_nodes:
        if isinstance(n, dict) and isinstance(n.get("id"), str):
            if n["id"] in by_id:
                warnings.append(f"duplicate node id {n['id']!r}; keeping the first")
                continue
            nodes.append(n)
            by_id[n["id"]] = n
    node_index = {n["id"]: i for i, n in enumerate(nodes)}

    edges: list = []
    incoming_skeleton: dict = {}  # dst node -> (src, dst_port) for skeleton/parent inputs
    node_deps: dict = {nid: set() for nid in by_id}
    raw_edges = graph.get("edges") if isinstance(graph.get("edges"), list) else []
    for e in raw_edges:
        if not isinstance(e, dict):
            continue
        a, b = _split_ref(e.get("from")), _split_ref(e.get("to"))
        if not a or not b or a[0] not in by_id or b[0] not in by_id:
            warnings.append(f"edge ignored: {e.get('from')!r} -> {e.get('to')!r}")
            continue
        src, src_port, dst, dst_port = a[0], a[1], b[0], b[1]
        edges.append((src, src_port, dst, dst_port))
        node_deps[dst].add(src)
        if dst_port in ("skeleton", "parent") and dst not in incoming_skeleton:
            incoming_skeleton[dst] = (src, dst_port)
    topo = _stable_topo([n["id"] for n in nodes], node_deps)

    out_node = next((n for n in nodes if n.get("type") == "tree_output"), None)
    if out_node is None:
        raise SpmWriteError("document has no tree_output node")
    out_params = _param_defaults(out_node)
    doc_name = doc.get("name") if isinstance(doc.get("name"), str) else None
    tree_name = str(out_params.get("name") or doc_name or
                    os.path.splitext(os.path.basename(os.fspath(out_path)))[0] or "tree")
    species = str(out_params.get("species") or "").strip()

    out_dir = os.path.dirname(os.path.abspath(os.fspath(out_path))) or "."
    make_guid = _guid_factory()

    # materials: pbr_material nodes in document order -> asset ids "1", "2", ...
    material_nodes = [n for n in nodes if n.get("type") == "pbr_material"]
    mat_id_by_node: dict = {}
    for idx, n in enumerate(material_nodes, start=1):
        mat_id_by_node[n["id"]] = str(idx)

    def material_name(node: dict) -> str:
        params = _param_defaults(node)
        name = params.get("name")
        return str(name).strip() if isinstance(name, str) and name.strip() else node["id"]

    def mesher_material(mesher_id: str) -> str | None:
        for src, _sp, dst, dst_port in edges:
            if dst == mesher_id and dst_port == "material" and by_id.get(src, {}).get("type") == "pbr_material":
                return mat_id_by_node.get(src)
        return None

    def foliage_mesher(node_id: str) -> dict | None:
        seen: set = set()
        frontier = [node_id]
        while frontier:
            cur = frontier.pop(0)
            if cur in seen:
                continue
            seen.add(cur)
            for src, src_port, dst, dst_port in edges:
                if src == cur and src_port == "foliage" and dst_port == "foliage":
                    dst_type = by_id.get(dst, {}).get("type")
                    if dst_type == "leaf_mesher":
                        return by_id[dst]
                    if dst_type in ("fins", "decals", "leaves", "fronds"):
                        frontier.append(dst)
        return None

    generators: list = []  # generator records, parents always created before children
    node_states: dict = {}  # node id -> {skeleton level: generator record}
    node_generator: dict = {}  # node id -> generator record created by that node
    trunk_done = False

    def add_generator(node_id, st_type, name, level, parent_rec, props, order_value):
        rec = {
            "node_id": node_id,
            "type": st_type,
            "name": name,
            "level": int(level),
            "guid": make_guid(f"generator|{st_type}|{node_id or name}|{len(generators)}"),
            "parent": parent_rec,
            "props": props,
            "children": [],
            "order_value": order_value,
            "material_id": None,
        }
        if parent_rec is not None:
            parent_rec["children"].append(rec)
        generators.append(rec)
        report_gens.append({"node": node_id, "type": st_type, "name": name})
        return rec

    tree_rec = add_generator(None, "Tree", "Tree", 0, None,
                             [_prop("Generation:Mode", 0), _prop("Generation:Style", 0)], 0)

    def add_skipped(node: dict, reason: str) -> None:
        skipped.append({"node": node["id"], "type": str(node.get("type")), "reason": reason})

    def material_suffix_for(rec: dict, mat_id: str | None) -> list:
        if mat_id is None:
            return []
        kind = rec["type"]
        if kind != "Branch":
            rec["material_id"] = mat_id
        lists = {"Branch": "Materials:Branch", "Leaf Mesh": "Leaves:Type", "Frond": "Material:Frond", "Fin": "Fins:Type",
                 "Decal": "Mesh:Material", "Cap": "Cap:Material"}
        if kind == "Knot":
            return [prop for name in ("Material:Core", "Material:Inner") for prop in
                    (_list(name, 1), _prop(f"{name}:0:Material", int(mat_id)), _spline(f"{name}:0:Weight", 1.0))]
        if kind not in lists:
            return []
        name = lists[kind]
        out = [_list(name, 1), _prop(f"{name}:0:Material", int(mat_id))]
        if kind not in ("Branch", "Cap"):
            out.append(_prop(f"{name}:0:Mesh", -10))  # the cutout of the material
        return out + [_spline(f"{name}:0:Weight", 1.0)]

    def parent_state_for(node_id: str) -> tuple[dict | None, str | None]:
        src_info = incoming_skeleton.get(node_id)
        if src_info is None:
            return None, "no skeleton input"
        src = src_info[0]
        state = node_states.get(src)
        if state is None:
            return None, f"skeleton input {src!r} produced no .spm generator"
        return dict(state), None

    for nid in topo:
        node = by_id[nid]
        ntype = node.get("type")
        params = _param_defaults(node)
        pos = node_index.get(nid, 0)

        if ntype == "trunk":
            if trunk_done:
                reason = "additional trunk node (only the first trunk is exported)"
                add_skipped(node, reason)
                warnings.append(f"{nid}: {reason}")
                node_states[nid] = {}
                continue
            trunk_done = True
            length, length_var, length_curve = _extract(params.get("length", 8.0))
            length_m, length_profile = _curve_peak(length, length_curve, 0.0)
            radius, radius_var, _rc = _extract(params.get("base_radius", 0.25))
            lean, lean_var, lean_curve = _extract(params.get("lean_angle", 0.0))
            lean_turn = 0.5 - lean / 180.0  # fraction of a half turn from the ground: 0.5 is upright
            lean_turn_var = lean_var / 180.0
            if lean_curve:
                warnings.append(f"{nid}: lean_angle curve approximated by its mean value")
            count = int(round(_num(params.get("count", 1), 1)))
            count = min(max(count, 1), 12)
            tip_ratio = min(max(_num(params.get("tip_radius_ratio", 0.15), 0.15), 0.0), 1.0)
            profile = [(_num(x), _num(y)) for x, y in params.get("radius_profile") or []] or None
            if profile is None and abs(tip_ratio - 1.0) > 1e-6:
                profile = [(0.0, 1.0), (1.0, tip_ratio)]
            props = _common_generation(MODE_ABSOLUTE, float(count), 0.0, first=0.0, last=1.0)
            props += [
                _spline("Spine:Length:Absolute", length_m / scale, length_var / scale, length_profile),
                _spline("Spine:Length:+ % of parent", 0.0, 0.0),
                _spline("Spine:Orientation:Start angle", lean_turn, lean_turn_var),
                _spline("Skin:Radius:Absolute", radius / scale, radius_var / scale, profile),
                _spline("Skin:Radius:+ % of parent", 0.0, 0.0),
            ]
            rec = add_generator(nid, "Branch", "Trunk", tree_rec["level"] + 1, tree_rec, props, pos)
            rec["material_id"] = None
            node_generator[nid] = rec
            node_states[nid] = {0: rec}
            unmapped = [p for p in _TRUNK_UNMAPPED
                        if p in params and params[p] not in (0, 0.0, False, "", None, "spiral")]
            if unmapped:
                warnings.append(f"{nid}: trunk params without a .spm property: {', '.join(unmapped)}")
            continue

        if ntype == "branches":
            state_in, err = parent_state_for(nid)
            if state_in is None:
                add_skipped(node, err or "no skeleton input")
                warnings.append(f"{nid}: skipped ({err})")
                continue
            sel_level, sel_note = _select_level(params.get("select", "newest_level"), state_in)
            if sel_note:
                warnings.append(f"{nid}: {sel_note}")
            if sel_level is None:
                add_skipped(node, sel_note or "no matching skeleton level")
                continue
            parent_rec = state_in[sel_level]
            props: list = []
            density = _num(params.get("density", 0.0))
            if density > 0:
                props += _common_generation(MODE_PROPORTIONAL, proportional=density * scale,
                                            first=_num(params.get("range_start", 0.3), 0.3),
                                            last=_num(params.get("range_end", 0.95), 0.95))
                warnings.append(f"{nid}: density mapped to Proportional mode (approximate)")
            else:
                cnt, cnt_var, cnt_curve = _extract(params.get("count", 12.0))
                if cnt_curve:
                    warnings.append(f"{nid}: count curve approximated by its mean value")
                props += _common_generation(MODE_ABSOLUTE, cnt, cnt_var,
                                            first=_num(params.get("range_start", 0.3), 0.3),
                                            last=_num(params.get("range_end", 0.95), 0.95))
            angle, angle_var, angle_curve = _extract(params.get("angle", 50.0))
            angle, angle_along = _curve_peak(angle, angle_curve, 0.0)
            length, length_var, length_curve = _extract(params.get("length", 0.0))
            length_m, length_along = _curve_peak(length, length_curve, 0.0)
            lop, lop_var, lop_curve = _extract(params.get("length_of_parent", 0.4))
            lop_val, lop_along = _curve_peak(lop, lop_curve, 0.0)
            # one property bends both ways: positive to the ground, negative to the sky
            gravity, gravity_var, gravity_curve = _extract(params.get("gravity", 10.0))
            up_bend, _up_var, up_curve = _extract(params.get("up_bend", 15.0))
            if gravity_curve or up_curve:
                warnings.append(f"{nid}: gravity and up_bend curves approximated by their mean values")
            pull = (gravity - up_bend) / GRAVITY_DEGREES
            pull_var = gravity_var / GRAVITY_DEGREES
            ratio, ratio_var, ratio_curve = _extract(params.get("radius_ratio", 0.55))
            ratio, ratio_along = _curve_peak(ratio, ratio_curve, 0.0)
            fixed, fixed_var, fixed_curve = _extract(params.get("radius", 0.0))
            fixed, fixed_along = _curve_peak(fixed, fixed_curve, 0.0)
            shape = [(_num(x), _num(y)) for x, y in params.get("radius_profile") or []] or None
            first, last = _num(params.get("range_start", 0.3), 0.3), _num(params.get("range_end", 0.95), 0.95)
            length_along, lop_along, angle_along, fixed_along, ratio_along = (
                _in_range(c, first, last) for c in (length_along, lop_along, angle_along, fixed_along, ratio_along))
            props += [
                _spline("Spine:Length:Absolute", length_m / scale, length_var / scale, None, length_along),
                _spline("Spine:Length:+ % of parent", lop_val, lop_var, None, lop_along),
                _spline("Spine:Orientation:Start angle", angle / 180.0, angle_var / 180.0, None, angle_along),
                _spline("Spine:Shape:Gravity", pull, pull_var),
                _spline("Skin:Radius:Absolute", fixed / scale, fixed_var / scale, shape, fixed_along),
                _spline("Skin:Radius:+ % of parent", ratio / PARENT_RADIUS, ratio_var / PARENT_RADIUS, None, ratio_along),
            ]
            new_level = parent_rec["level"]  # .spm generator level of the parent; child gets +1
            rec = add_generator(nid, "Branch", nid, new_level + 1, parent_rec, props, pos)
            state_out = dict(state_in)
            skel_level = sel_level + 1
            if skel_level in state_out:
                warnings.append(f"{nid}: another generator already created skeleton level {skel_level}; "
                                "later children attach to this one")
            state_out[skel_level] = rec
            node_generator[nid] = rec
            node_states[nid] = state_out
            unmapped = [p for p in _BRANCH_UNMAPPED
                        if p in params and params[p] not in (0, 0.0, False, "", None, "spiral", "newest_level")]
            if unmapped:
                warnings.append(f"{nid}: branches params without a .spm property: {', '.join(unmapped)}")
            continue

        if ntype in ("radius_rule", "bend", "wobble", "prune", "age"):
            state_in, err = parent_state_for(nid)
            if state_in is None:
                warnings.append(f"{nid}: {ntype} has no skeleton input; pass-through skipped")
                node_states[nid] = {}
            else:
                warnings.append(f"{nid}: {ntype} approximated as pass-through (no .spm generator)")
                node_states[nid] = state_in
            continue

        if ntype == "stem_fork":
            state_in, err = parent_state_for(nid)
            reason = "stem fork has no .spm generator; the chain continues through the parent generator"
            add_skipped(node, reason)
            warnings.append(f"{nid}: {reason}")
            node_states[nid] = state_in if state_in is not None else {}
            continue

        if ntype == "space_colonization":
            state_in, err = parent_state_for(nid)
            reason = "space colonization has no .spm generator; skipped"
            add_skipped(node, reason)
            warnings.append(f"{nid}: {reason}")
            node_states[nid] = state_in if state_in is not None else {}
            continue

        if ntype == "lsystem":
            reason = "lsystem has no .spm generator"
            add_skipped(node, reason)
            warnings.append(f"{nid}: {reason}")
            node_states[nid] = {}
            continue

        if ntype == "leaves":
            state_in, err = parent_state_for(nid)
            if state_in is None:
                add_skipped(node, err or "no skeleton input")
                warnings.append(f"{nid}: skipped ({err or 'no skeleton input'})")
                continue
            sel_level, sel_note = _select_level(params.get("select", "newest_level"), state_in)
            if sel_note:
                warnings.append(f"{nid}: {sel_note}")
            if sel_level is None:
                add_skipped(node, sel_note or "no matching skeleton level")
                continue
            parent_rec = state_in[sel_level]
            mesher = foliage_mesher(nid)
            mat_id = mesher_material(mesher["id"]) if mesher else None
            if mat_id is None:
                warnings.append(f"{nid}: no leaf_mesher material found; Leaves:Type:0:Material not written")
            density = _num(params.get("density", 0.0))
            if density > 0:
                gen_props = _common_generation(MODE_PROPORTIONAL, proportional=density * scale,
                                               first=_num(params.get("range_start", 0.2), 0.2),
                                               last=_num(params.get("range_end", 1.0), 1.0))
                warnings.append(f"{nid}: density mapped to Proportional mode (approximate)")
            else:
                cnt, cnt_var, cnt_curve = _extract(params.get("count", 10.0))
                if cnt_curve:
                    warnings.append(f"{nid}: count curve approximated by its mean value")
                gen_props = _common_generation(MODE_ABSOLUTE, cnt, cnt_var,
                                               first=_num(params.get("range_start", 0.2), 0.2),
                                               last=_num(params.get("range_end", 1.0), 1.0))
            size, size_var, size_curve = _extract(params.get("size", 0.35))
            if size_curve:
                warnings.append(f"{nid}: size curve approximated by its mean value")
            size_st, size_var_st = _leaf_size_st(size, size_var)
            cross = bool(mesher and str((_param_defaults(mesher)).get("card", "quad")) == "cross")
            props = gen_props + [
                _spline("Leaves:Size", size_st, size_var_st),
                _spline("Leaves:+ % of parent", 0.0, 0.0),
                _prop("Leaves:Cross", cross),
            ]
            rec = add_generator(nid, "Leaf Mesh", nid, parent_rec["level"] + 1, parent_rec, props, pos)
            rec["props"] += material_suffix_for(rec, mat_id)
            node_generator[nid] = rec
            node_states[nid] = state_in
            continue

        if ntype == "fronds":
            state_in, err = parent_state_for(nid)
            if state_in is None:
                add_skipped(node, err or "no skeleton input")
                warnings.append(f"{nid}: skipped ({err or 'no skeleton input'})")
                continue
            sel_level, sel_note = _select_level(params.get("select", "newest_level"), state_in)
            if sel_note:
                warnings.append(f"{nid}: {sel_note}")
            if sel_level is None:
                add_skipped(node, sel_note or "no matching skeleton level")
                continue
            parent_rec = state_in[sel_level]
            mesher = foliage_mesher(nid)
            mat_id = mesher_material(mesher["id"]) if mesher else None
            pairs, pairs_var, pairs_curve = _extract(params.get("pairs", 12.0))
            if pairs_curve:
                warnings.append(f"{nid}: pairs curve approximated by its mean value")
            size, size_var, size_curve = _extract(params.get("size", 0.5))
            if size_curve:
                warnings.append(f"{nid}: size curve approximated by its mean value")
            size_st, size_var_st = _leaf_size_st(size, size_var)
            props = _common_generation(MODE_ABSOLUTE, pairs, pairs_var,
                                       first=_num(params.get("range_start", 0.08), 0.08),
                                       last=_num(params.get("range_end", 1.0), 1.0))
            props += [
                _spline("Shape:Scale:Width", size_st, size_var_st),
                _spline("Shape:Scale:Height", size_st, size_var_st),
                _prop("Material:Flip", True),
                _prop("Material:Two sided", True),
            ]
            rec = add_generator(nid, "Frond", nid, parent_rec["level"] + 1, parent_rec, props, pos)
            rec["props"] += material_suffix_for(rec, mat_id)
            node_generator[nid] = rec
            node_states[nid] = state_in
            continue

        if ntype == "fins":
            state_in, err = parent_state_for(nid)
            if state_in is None:
                add_skipped(node, err or "no skeleton input")
                warnings.append(f"{nid}: skipped ({err or 'no skeleton input'})")
                continue
            sel_level, sel_note = _select_level(params.get("select", "level_0"), state_in)
            if sel_note:
                warnings.append(f"{nid}: {sel_note}")
            if sel_level is None:
                add_skipped(node, sel_note or "no matching skeleton level")
                continue
            parent_rec = state_in[sel_level]
            mesher = foliage_mesher(nid)
            mat_id = mesher_material(mesher["id"]) if mesher else None
            count = int(round(_num(params.get("count", 12), 12)))
            size, size_var, size_curve = _extract(params.get("size", 0.25))
            if size_curve:
                warnings.append(f"{nid}: size curve approximated by its mean value")
            size_st, size_var_st = _leaf_size_st(size, size_var)
            props = _common_generation(MODE_ABSOLUTE, float(count), 0.0,
                                       first=_num(params.get("range_start", 0.05), 0.05),
                                       last=_num(params.get("range_end", 0.95), 0.95))
            props += [
                _spline("Fins:Size", size_st, size_var_st),
                _prop("Fins:Flip", True),
            ]
            rec = add_generator(nid, "Fin", nid, parent_rec["level"] + 1, parent_rec, props, pos)
            rec["props"] += material_suffix_for(rec, mat_id)
            node_generator[nid] = rec
            node_states[nid] = state_in
            continue

        if ntype == "decals":
            state_in, err = parent_state_for(nid)
            if state_in is None:
                add_skipped(node, err or "no skeleton input")
                warnings.append(f"{nid}: skipped ({err or 'no skeleton input'})")
                continue
            sel_level, sel_note = _select_level(params.get("select", "level_0"), state_in)
            if sel_note:
                warnings.append(f"{nid}: {sel_note}")
            if sel_level is None:
                add_skipped(node, sel_note or "no matching skeleton level")
                continue
            parent_rec = state_in[sel_level]
            mesher = foliage_mesher(nid)
            mat_id = mesher_material(mesher["id"]) if mesher else None
            count = int(round(_num(params.get("count", 6), 6)))
            size, size_var, size_curve = _extract(params.get("size", 0.3))
            if size_curve:
                warnings.append(f"{nid}: size curve approximated by its mean value")
            props = _common_generation(MODE_ABSOLUTE, float(count), 0.0,
                                       first=_num(params.get("range_start", 0.05), 0.05),
                                       last=_num(params.get("range_end", 0.95), 0.95))
            props += [
                _spline("Mesh:Scale:Absolute", size / scale, size_var / scale),
                _spline("Mesh:Scale:+ % of parent", 1.0, 0.0),
            ]
            rec = add_generator(nid, "Decal", nid, parent_rec["level"] + 1, parent_rec, props, pos)
            rec["props"] += material_suffix_for(rec, mat_id)
            node_generator[nid] = rec
            node_states[nid] = state_in
            continue

        if ntype == "cap":
            state_in, err = parent_state_for(nid)
            if state_in is None:
                add_skipped(node, err or "no skeleton input")
                warnings.append(f"{nid}: skipped ({err or 'no skeleton input'})")
                continue
            sel_level, sel_note = _select_level(params.get("select", "level_0"), state_in)
            if sel_note:
                warnings.append(f"{nid}: {sel_note}")
            if sel_level is None:
                add_skipped(node, sel_note or "no matching skeleton level")
                continue
            parent_rec = state_in[sel_level]
            mat_id = None
            for src, _sp, dst, dst_port in edges:
                if dst == nid and dst_port == "material" and by_id.get(src, {}).get("type") == "pbr_material":
                    mat_id = mat_id_by_node.get(src)
                    break
            props = _common_generation(MODE_CLASSIC, first=0.0, last=1.0)
            props += [
                _spline("Cap:Scale", _num(params.get("size", 1.0), 1.0)),
                _spline("Cap:Height", _num(params.get("height", 0.8), 0.8)),
                _spline("Cap:Slope", _num(params.get("slope", 0.0), 0.0)),
                _spline("Cap:Lip:Height", _num(params.get("lip_height", 0.0), 0.0)),
                _spline("Cap:Lip:Thickness", _num(params.get("lip_thickness", 0.0), 0.0)),
                _spline("Segments:Rings", float(max(1, min(8, int(round(_num(params.get("rings", 4), 4))))))),
            ]
            rec = add_generator(nid, "Cap", nid, parent_rec["level"] + 1, parent_rec, props, pos)
            rec["props"] += material_suffix_for(rec, mat_id)
            node_generator[nid] = rec
            node_states[nid] = state_in
            continue

        if ntype == "knots":
            state_in, err = parent_state_for(nid)
            if state_in is None:
                add_skipped(node, err or "no skeleton input")
                warnings.append(f"{nid}: skipped ({err or 'no skeleton input'})")
                continue
            sel_level, sel_note = _select_level(params.get("select", "level_0"), state_in)
            if sel_note:
                warnings.append(f"{nid}: {sel_note}")
            if sel_level is None:
                add_skipped(node, sel_note or "no matching skeleton level")
                continue
            parent_rec = state_in[sel_level]
            mat_id = None
            for src, _sp, dst, dst_port in edges:
                if dst == nid and dst_port == "material" and by_id.get(src, {}).get("type") == "pbr_material":
                    mat_id = mat_id_by_node.get(src)
                    break
            count = int(round(_num(params.get("count", 4), 4)))
            props = _common_generation(MODE_ABSOLUTE, float(count), 0.0,
                                       first=_num(params.get("range_start", 0.15), 0.15),
                                       last=_num(params.get("range_end", 0.85), 0.85))
            props += [
                _spline("Core:Size %", _num(params.get("size", 1.0), 1.0)),
                _spline("Outer:Size", _num(params.get("height", 0.7), 0.7)),
            ]
            rec = add_generator(nid, "Knot", nid, parent_rec["level"] + 1, parent_rec, props, pos)
            rec["props"] += material_suffix_for(rec, mat_id)
            node_generator[nid] = rec
            node_states[nid] = state_in
            continue

        if ntype in ("bark_mesher", "leaf_mesher", "pbr_material", "tree_output", "volume_shape", "mesh_input"):
            continue

        reason = f"node type {ntype!r} has no .spm generator"
        add_skipped(node, reason)
        warnings.append(f"{nid}: {reason}")
        state_in, _err = parent_state_for(nid)
        if state_in is not None:
            node_states[nid] = state_in
        continue

    # bark material assignment: every bark_mesher gives its material to the branch levels it meshes
    for src, _sp, dst, dst_port in edges:
        if dst_port != "skeleton":
            continue
        dst_node = by_id.get(dst)
        if not dst_node or dst_node.get("type") != "bark_mesher":
            continue
        mat_id = mesher_material(dst)
        if mat_id is None:
            continue
        state = node_states.get(src)
        if not state:
            continue
        levels_param = (_param_defaults(dst_node)).get("levels", "")
        allowed = {s.strip() for s in str(levels_param or "").split(",") if s.strip()}
        for lvl, gen in state.items():
            if not allowed or str(lvl) in allowed:
                if gen.get("material_id") is None:
                    gen["material_id"] = mat_id
    first_bark = None
    for n in nodes:
        if n.get("type") == "bark_mesher":
            first_bark = mesher_material(n["id"])
            if first_bark is not None:
                break
    for rec in generators:
        if rec["type"] == "Branch" and rec.get("material_id") is None and first_bark is not None:
            rec["material_id"] = first_bark
    for rec in generators:
        if rec["type"] == "Branch" and rec.get("material_id") is not None:
            rec["props"] += material_suffix_for(rec, rec["material_id"])
    missing_leaf_mat = [rec["node_id"] or rec["name"] for rec in generators
                        if rec["type"] in ("Leaf Mesh", "Frond", "Fin", "Decal") and rec.get("material_id") is None]
    if missing_leaf_mat:
        warnings.append("foliage generators without a leaf_mesher material (material 0 is used): "
                        + ", ".join(missing_leaf_mat))

    # root document
    root = ET.Element("SpeedTree", {
        "Version": "8",
        "VersionString": "10.0.0 ",
        "Title": " Modeler 10.0.0 ",
        "BuildInfo": "",
        "OS": "Windows",
    })
    ET.SubElement(root, "SceneUnitScale").text = "6"
    tree_info = ET.SubElement(root, "TreeInfo")
    ET.SubElement(tree_info, "Item", {"Key": "Modeler", "Value": " Modeler 10.0.0"})
    ET.SubElement(tree_info, "Item", {"Key": "Description", "Value": tree_name})
    if species:
        ET.SubElement(tree_info, "Item", {"Key": "Species", "Value": species})
    height = max((_extract(_param_defaults(n).get("height", 0.0))[0] for n in nodes if n.get("type") == "trunk"),
                 default=0.0) or 10.0
    root.append(_window_xml(tree_name, make_guid("window"), 1.6 * height / scale))
    assets = ET.SubElement(root, "Assets")
    cards: list = []
    for idx, mat_node in enumerate(material_nodes, start=1):
        mid = str(idx)
        card = _param_defaults(mat_node).get("alpha_mode") == "mask"
        cutout = str(100 + idx) if card else "-1"
        assets.append(_material_xml(mid, material_name(mat_node), mat_node, base_dir, out_dir, warnings, cutout))
        if card:
            atlas = _param_defaults(mat_node).get("atlas") or [[0.0, 0.0, 1.0, 1.0]]
            file = re.sub(r"[^\w-]+", "_", f"{tree_name}_{material_name(mat_node)}") + ".obj"
            cards.append(_write_bytes(os.path.join(out_dir, file), _card_obj(atlas[0]).encode("utf-8")))
            assets.append(_mesh_xml(cutout, material_name(mat_node), file))
    gens_el = ET.SubElement(root, "Generators")
    for rec in generators:
        gens_el.append(_generator_xml(rec))
    links_el = ET.SubElement(root, "Links")
    for rec in generators:
        parent = rec.get("parent")
        if parent is None:
            continue
        link = ET.SubElement(links_el, "Link")
        ET.SubElement(link, "SourceGUID").text = parent["guid"]
        ET.SubElement(link, "TargetGUID").text = rec["guid"]
        ET.SubElement(link, "Name").text = f"{parent['name']}->{rec['name']}"
        ET.SubElement(link, "GUID").text = make_guid(f"link|{parent['guid']}|{rec['guid']}")
        ET.SubElement(link, "Hidden").text = "false"
        ET.SubElement(link, "Extra")
        ET.SubElement(link, "Properties")

    if generators:
        cache = ET.SubElement(root, "Nodes")
        cache.append(_root_node_xml(generators[0]["guid"], make_guid("node|tree"), make_guid("node|none")))

    ET.indent(root, space="\t")
    payload = _encode_payload(_serialize_root(root, DEFAULT_XML_DECLARATION), gz=True)
    abs_out = _write_bytes(out_path, payload)
    warnings.append("properties not mapped from AskrGarden params keep the defaults of the format (mapping is approximate)")
    return {
        "mode": "new",
        "out": abs_out,
        "files": cards,
        "generators": report_gens,
        "skipped": skipped,
        "warnings": warnings,
    }


# ---- convenience ---------------------------------------------------------------------------------------------------


def _source_spm_meta(doc) -> dict:
    if isinstance(doc, dict) and isinstance(doc.get("source"), dict):
        spm_meta = doc["source"].get("spm")
        if isinstance(spm_meta, dict):
            return spm_meta
    return {}


def write(doc, out_path, base_dir=None, write_back=False, original=None, allow_overwrite=None,
          scale: float = DEFAULT_SCALE) -> dict:
    """Convenience dispatcher: patch the original file or synthesize a new ``.spm``.

    ``write_back=True`` (or an explicit ``original`` path) patches the original .spm file recorded on import;
    otherwise a new project is synthesized. When the output path is the original file, overwriting is allowed only
    if ``allow_overwrite`` is True (or None, meaning "allowed because write_back was asked for"); an explicit
    ``allow_overwrite=False`` refuses it.
    """
    use_patch = bool(write_back) or original is not None
    if use_patch:
        spm_meta = _source_spm_meta(doc)
        if write_back and original is None and not spm_meta.get("original"):
            raise SpmWriteError("cannot write back: the document has no source.spm.original; "
                                "the original .spm file is missing from this document")
        if allow_overwrite is None:
            orig = original if original is not None else spm_meta.get("original")
            allow = isinstance(orig, (str, os.PathLike)) and _same_path(os.fspath(out_path), os.fspath(orig))
        else:
            allow = bool(allow_overwrite)
        return patch(doc, out_path, original=original, allow_overwrite=allow)
    return synthesize(doc, out_path, base_dir=base_dir, scale=scale)
