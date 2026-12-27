"""Write the node reference of the documentation site from the node registry.

    .venv/Scripts/python scripts/docs_nodes.py

Writes ``docs/site/reference/nodes.md`` (English) and ``docs/site/pt-BR/reference/nodes.md`` (Brazilian
Portuguese) from ``treegen.api.describe_nodes()``: the same catalog the editor reads from ``/api/nodes``. Labels and
help come from the registry; only the page chrome below is written here. Chrome words for categories and groups
mirror ``web/src/i18n.ts``. Deterministic: the same registry gives the same bytes. Never edit the output by hand.
It also writes one page per node, ``docs/site/nodes/``, through ``scripts/docs_node_pages.py``.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from treegen import api  # noqa: E402

NODE_ORDER = ["trunk", "branches", "space_colonization", "lsystem", "volume_shape", "bend", "prune", "radius_rule",
              "wobble", "stem_fork", "age", "leaves", "fronds", "bark_mesher", "leaf_mesher", "mesh_input", "pbr_material",
              "tree_output"]
CATEGORY_ORDER = ["generators", "modifiers", "foliage", "meshers", "materials", "output"]

CHROME = {
    "en": {
        "title": "Node reference",
        "generated": "This page is generated from the node registry by `scripts/docs_nodes.py`. The editor shows the "
        "same labels and help in the Properties panel (the info button beside each field) and in the tooltip of each "
        "node in the Nodes panel. From the command line: `askrgarden-cli nodes -v` or `askrgarden-cli nodes --json`.",
        "intro": "Each node below lists its ports (what it receives and what it gives) and its parameters. The "
        "parameter name in bold is what the editor shows; the key in code is what the `.askrgarden` file stores.",
        "types": "Value types on links",
        "types_intro": "A link carries one type of value. The editor colours each port by its type and refuses a link "
        "between different types.",
        "type": "Type",
        "meaning": "What it carries",
        "colour": "Port colour",
        "ports": "Ports",
        "port": "Port",
        "direction": "Direction",
        "in": "input",
        "out": "output",
        "multi": "takes many links",
        "optional": "optional",
        "params": "Parameters",
        "param": "Parameter",
        "kind": "Kind",
        "default": "Default",
        "range": "Range / options",
        "help": "What it does",
        "varying": "takes ± variance or a curve",
        "unique": "Only one per graph.",
        "fields": "Fields of",
        "none": "—",
        "no_params": "No parameters.",
        "category": "Category",
        "group": "Group",
    },
    "pt": {
        "title": "Referência dos nodes",
        "generated": "Esta página é gerada a partir do registro de nodes por `scripts/docs_nodes.py`. O editor mostra "
        "os mesmos nomes e explicações no painel Propriedades (o botão de informação ao lado de cada campo) e na dica "
        "de cada node no painel Nodes. Na linha de comando: `askrgarden-cli nodes -v --lang pt` ou `askrgarden-cli nodes --json`.",
        "intro": "Cada node abaixo lista as suas portas (o que recebe e o que entrega) e os seus parâmetros. O nome do "
        "parâmetro em negrito é o que o editor mostra; a chave em código é o que o arquivo `.askrgarden` guarda.",
        "types": "Tipos de valor nas ligações",
        "types_intro": "Uma ligação leva um tipo de valor. O editor pinta cada porta pela cor do seu tipo e recusa "
        "ligar tipos diferentes.",
        "type": "Tipo",
        "meaning": "O que leva",
        "colour": "Cor da porta",
        "ports": "Portas",
        "port": "Porta",
        "direction": "Sentido",
        "in": "entrada",
        "out": "saída",
        "multi": "aceita várias ligações",
        "optional": "opcional",
        "params": "Parâmetros",
        "param": "Parâmetro",
        "kind": "Tipo",
        "default": "Padrão",
        "range": "Faixa / opções",
        "help": "O que faz",
        "varying": "aceita ± variação ou curva",
        "unique": "Só um por grafo.",
        "fields": "Campos de",
        "none": "—",
        "no_params": "Sem parâmetros.",
        "category": "Categoria",
        "group": "Grupo",
    },
}

CATEGORIES = {
    "generators": {"pt": "Geradores", "en": "Generators"},
    "modifiers": {"pt": "Modificadores", "en": "Modifiers"},
    "foliage": {"pt": "Folhagem", "en": "Foliage"},
    "meshers": {"pt": "Malhas", "en": "Meshers"},
    "materials": {"pt": "Materiais", "en": "Materials"},
    "output": {"pt": "Saída", "en": "Output"},
}

GROUPS = {
    "main": {"pt": "Principal", "en": "Main"},
    "advanced": {"pt": "Avançado", "en": "Advanced"},
    "textures": {"pt": "Texturas", "en": "Textures"},
    "lod": {"pt": "LODs", "en": "LODs"},
    "engine": {"pt": "Engine", "en": "Engine"},
    "impostor": {"pt": "Impostor", "en": "Impostor"},
    "multi-stem": {"pt": "Vários troncos", "en": "Several stems"},
}

# Value types: meaning per language; colours from TYPE_COLORS in web/src/i18n.ts.
VALUE_TYPES = {
    "skeleton": ("#c9915a", {"en": "All stems so far: lines with a radius per point, the parent stem, the level and "
                             "where each stem starts on its parent.",
                             "pt": "Todos os caules até aqui: linhas com um raio por ponto, o caule pai, o nível e "
                             "onde cada caule começa no pai."}),
    "foliage": ("#6fbf4a", {"en": "Leaf placements: position, orientation, size, atlas variant and parent stem.",
                            "pt": "Posições das folhas: posição, orientação, tamanho, variante do atlas e caule pai."}),
    "volume": ("#8f7fd6", {"en": "A closed shape (ellipsoid, cone, cylinder, box, profile) that a crown grows into "
                           "or is pruned to.",
                           "pt": "Uma forma fechada (elipsoide, cone, cilindro, caixa, perfil) onde a copa cresce ou "
                           "contra a qual é podada."}),
    "mesh": ("#4fa3d9", {"en": "Triangles with normals, tangents, UVs, wind data and one material.",
                         "pt": "Triângulos com normais, tangentes, UVs, dados de vento e um material."}),
    "material": ("#d9c24f", {"en": "A PBR material: texture slots, factors, alpha mode and UV rules.",
                             "pt": "Um material PBR: texturas, fatores, modo de transparência e regras de UV."}),
}


def escape_html(text: str) -> str:
    """Escape < and > outside `code` spans, so VitePress does not read them as HTML tags."""
    parts = text.split("`")
    for i in range(0, len(parts), 2):
        parts[i] = parts[i].replace("<", "&lt;").replace(">", "&gt;")
    return "`".join(parts)


def cell(text) -> str:
    return escape_html(str(text).replace("|", "\\|").replace("\n", " ").strip())


def fmt_value(v) -> str:
    if v is None:
        return "—"
    if isinstance(v, float) and v.is_integer() and abs(v) < 1e6:
        v = int(v) if not isinstance(v, bool) else v
    s = json.dumps(v, ensure_ascii=False, separators=(", ", ": "))
    if len(s) > 60:
        s = s[:57] + "…"
    return f"`{cell(s)}`"


def fmt_range(p: dict) -> str:
    if p.get("options"):
        return ", ".join(f"`{o}`" for o in p["options"])
    lo, hi = p.get("min"), p.get("max")
    if lo is None and hi is None:
        return "—"
    return f"{fmt_value(lo)} … {fmt_value(hi)}".replace("` … `", " … ")


def node_section(n: dict, lang: str, c: dict) -> list[str]:
    out = [f"### {n['label'][lang]} {{#{n['type']}}}", ""]
    out += [f"`{n['type']}` · {c['category']}: {CATEGORIES.get(n['category'], {}).get(lang, n['category'])}", ""]
    out += [escape_html(n["help"][lang]), ""]
    if n.get("unique"):
        out += [f"*{c['unique']}*", ""]
    out += [f"**{c['ports']}**", "", f"| {c['port']} | {c['direction']} | {c['type']} | {c['help']} |",
            "| --- | --- | --- | --- |"]
    for d, ports in (("in", n["inputs"]), ("out", n["outputs"])):
        for p in ports:
            notes = [c[k] for k in ("multi", "optional") if p.get(k)]
            extra = f" ({', '.join(notes)})" if notes else ""
            out.append(f"| `{p['name']}` | {c[d]}{extra} | `{p['type']}` | {cell(p['help'][lang])} |")
    out.append("")
    if not n["params"]:
        return out + [c["no_params"], ""]
    out += [f"**{c['params']}**", "",
            f"| {c['param']} | {c['kind']} | {c['default']} | {c['range']} | {c['group']} | {c['help']} |",
            "| --- | --- | --- | --- | --- | --- |"]
    objects = []
    for p in n["params"]:
        kind = f"`{p['kind']}`" + (f" ({c['varying']})" if p.get("varying") else "")
        group = GROUPS.get(p.get("group") or "", {}).get(lang, p.get("group") or "—")
        out.append(f"| **{cell(p['label'][lang])}** `{p['name']}` | {kind} | {fmt_value(p['default'])} | "
                   f"{fmt_range(p)} | {group} | {cell(p['help'][lang])} |")
        if p.get("fields"):
            objects.append(p)
    out.append("")
    for p in objects:
        out += [f"**{c['fields']} {p['label'][lang]}** (`{p['name']}`)", "",
                f"| {c['param']} | {c['kind']} | {c['default']} | {c['range']} | {c['help']} |",
                "| --- | --- | --- | --- | --- |"]
        defaults = p.get("default") or {}
        for f in p["fields"]:
            out.append(f"| **{cell(f['label'][lang])}** `{f['name']}` | `{f.get('kind', '')}` | "
                       f"{fmt_value(defaults.get(f['name']))} | {fmt_range(f)} | {cell(f['help'][lang])} |")
        out.append("")
    return out


def page(cat: dict, lang: str) -> str:
    c = CHROME[lang]
    out = ["---", f"title: {c['title']}", "---", "", f"# {c['title']}", "", f"::: info", c["generated"], ":::", "",
           c["intro"], "", f"## {c['types']} {{#value-types}}", "", c["types_intro"], "",
           f"| {c['type']} | {c['colour']} | {c['meaning']} |", "| --- | --- | --- |"]
    for t in cat.get("value_types", list(VALUE_TYPES)):
        colour, meaning = VALUE_TYPES.get(t, ("", {"en": "", "pt": ""}))
        swatch = f'<span style="display:inline-block;width:.9em;height:.9em;border-radius:50%;background:{colour}"></span> `{colour}`' if colour else "—"
        out.append(f"| `{t}` | {swatch} | {meaning[lang]} |")
    out.append("")
    by_cat: dict[str, list] = {}
    for n in cat["nodes"]:
        by_cat.setdefault(n["category"], []).append(n)
    order = CATEGORY_ORDER + sorted(k for k in by_cat if k not in CATEGORY_ORDER)
    for k in order:
        if k not in by_cat:
            continue
        out += [f"## {CATEGORIES.get(k, {}).get(lang, k)} {{#{k}}}", ""]
        for n in sorted(by_cat[k], key=lambda x: (NODE_ORDER.index(x["type"]) if x["type"] in NODE_ORDER else 99, x["type"])):
            out += node_section(n, lang, c)
    return "\n".join(out).rstrip() + "\n"


def main() -> int:
    cat = api.describe_nodes()
    targets = {"en": ROOT / "docs/site/reference/nodes.md", "pt": ROOT / "docs/site/pt-BR/reference/nodes.md"}
    for lang, path in targets.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(page(cat, lang), encoding="utf-8", newline="\n")
        print(f"wrote {path.relative_to(ROOT)} ({len(cat['nodes'])} nodes)")
    import docs_node_pages  # one page per node, docs/site/nodes/

    docs_node_pages.write(cat)
    return 0


if __name__ == "__main__":
    sys.exit(main())
