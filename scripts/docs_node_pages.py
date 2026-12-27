"""Write one documentation page per node: ``docs/site/nodes/<node>.md`` and the same page under ``pt-BR/``.

Called by ``scripts/docs_nodes.py``. Names, help, defaults and ranges come from ``treegen.api.describe_nodes()``;
only the page chrome and the short tables below are written here. Deterministic. Never edit the output by hand.
"""

from __future__ import annotations

from docs_nodes import ROOT, cell, escape_html, fmt_range, fmt_value

# Group and category names of the editor (``groups`` and ``categories`` in web/src/i18n.ts).
GROUPS = {
    "main": ("Main", "Principal"), "shape": ("Shape", "Forma"), "pose": ("Leaf pose", "Posição da folha"),
    "textures": ("Textures", "Texturas"), "lod": ("LODs", "LODs"), "engine": ("Engine", "Engine"),
    "wind": ("How the tree answers the wind", "Como a árvore responde ao vento"),
    "impostor": ("Impostor", "Impostor"), "bones": ("Bones", "Ossos"), "season": ("Seasons", "Estações"),
    "multi-stem": ("Several stems", "Vários troncos"), "advanced": ("Advanced", "Avançado"),
}
CATEGORIES = {
    "generators": ("Growth", "Crescimento"), "modifiers": ("Forces and shape", "Forças e forma"),
    "foliage": ("Foliage", "Folhagem"), "meshers": ("Mesh and detail", "Malha e detalhe"),
    "materials": ("Materials", "Materiais"), "output": ("Output", "Saída"),
}

# type: (settings to start with, node that usually feeds it, node it usually feeds, guides, picture)
PAGES = {
    "trunk": (["length", "base_radius", "count"], None, "branches",
              ["building/trunk-and-branches", "building/hand-editing"], "trunk-lean"),
    "branches": (["count", "angle", "length_of_parent"], "trunk", "radius_rule",
                 ["building/trunk-and-branches", "building/hand-editing"], "branch-angle"),
    "space_colonization": (["attractors", "step", "kill_radius"], "trunk", "radius_rule",
                           ["building/crown-shapes"], "colonization-attractors"),
    "lsystem": (["grammar", "iterations", "angle"], None, "bark_mesher",
                ["building/graph", "building/trunk-and-branches"], None),
    "volume_shape": (["shape", "size", "center"], None, "space_colonization",
                     ["building/crown-shapes"], "colonization-volume"),
    "bend": (["direction", "strength", "select"], "branches", "radius_rule", ["building/modifiers"], None),
    "prune": (["select", "min_radius", "knockout"], "branches", "radius_rule",
              ["building/modifiers", "building/crown-shapes"], None),
    "radius_rule": (["exponent", "min_tip_radius", "flare"], "branches", "leaves",
                    ["building/modifiers", "building/trunk-and-branches"], "radius-exponent"),
    "wobble": (["amount", "frequency", "select"], "branches", "radius_rule", ["building/modifiers"], None),
    "stem_fork": (["at", "count", "angle"], "trunk", "branches", ["building/modifiers"], None),
    "age": (["age", "thickness", "crown_rises"], "branches", "leaves",
            ["tutorials/4-growth-stages", "building/modifiers"], "age"),
    "force": (["kind", "strength", "select"], "branches", "radius_rule", ["building/modifiers"], None),
    "leaves": (["count", "size", "range_start"], "branches", "leaf_mesher",
               ["building/leaves", "building/seasons"], "leaves-count"),
    "fronds": (["style", "pairs", "size"], "branches", "leaf_mesher", ["building/leaves"], None),
    "fins": (["count", "size", "angle"], "trunk", "leaf_mesher", ["building/leaves"], None),
    "decals": (["count", "size", "tilt"], "trunk", "leaf_mesher", ["building/leaves"], None),
    "bark_mesher": (["radial_segments_max", "length_resolution", "uv_tiles_around"], "radius_rule", "tree_output",
                    ["building/materials", "building/lods-and-wind"], None),
    "leaf_mesher": (["card", "fold", "normals"], "leaves", "tree_output",
                    ["building/leaves", "building/lods-and-wind"], "leaf-shape"),
    "mesh_input": (["path", "scale"], None, "leaf_mesher", ["building/leaves"], None),
    "cap": (["select", "size", "height"], "trunk", "tree_output", ["building/materials"], None),
    "knots": (["select", "count", "size"], "trunk", "tree_output", ["building/materials"], None),
    "pbr_material": (["base_color", "alpha_mode", "tile_size_m"], None, "bark_mesher",
                     ["building/materials", "building/texture-packs"], "textured"),
    "tree_output": (["lods", "wind_data", "impostor"], "bark_mesher", None,
                    ["building/lods-and-wind", "building/impostors", "export/index"], "lods"),
}

WORDS = {
    "en": dict(
        index="Nodes", index_intro="Every node of AskrGarden has its own page, with what it receives, what it gives "
        "and all of its settings. The names are the ones the editor shows.",
        index_tldr=["Find the node by its family in the tables below, or by its name in the search box.",
                    "Read **TL;DR** on its page for the usual links and the first settings to change.",
                    "In the editor, click the info button beside a field to read the same explanation.",
                    "In a terminal, run `askrgarden-cli nodes -v` for the same list."],
        node="Node", use="How to use", add="Drag **{0}** from **Nodes** to the **Graph**.",
        feed="Link the output of **{0}** to its `{1}` input.", give="Link its `{0}` output to **{1}**.",
        start="In **Properties**, start with {0}.", last="Look at the result in the **Preview** and at the messages "
        "in **Problems**.", ports="Ports", port="Port", dir="Direction", carries="Carries", what="What it does",
        out="output", multi="takes many links", optional="optional", unique="A graph has only one.",
        file="In the `.askrgarden` file and in the MCP tools this node is `{0}`. A link only joins ports that carry "
        "the same type of value: see [How the graph works](../building/graph.md).",
        setting="Setting", default="Default", range="Range", varying="Takes ± variance or a curve.",
        related="Related", all="All nodes", see="{0}: effect of its settings on the tree", none="This node has no "
        "settings.", fields="Fields of **{0}**:", **{"in": "input", "and": "and"}),
    "pt": dict(
        index="Nodes", index_intro="Cada node do AskrGarden tem a sua página, com o que recebe, o que entrega e todos "
        "os ajustes. Os nomes são os que o editor mostra.",
        index_tldr=["Encontre o node pela família nas tabelas abaixo, ou pelo nome na busca.",
                    "Leia o **TL;DR** da página dele para ver as ligações comuns e os primeiros ajustes a mudar.",
                    "No editor, clique no botão de informação ao lado de um campo para ler a mesma explicação.",
                    "Em um terminal, rode `askrgarden-cli nodes -v --lang pt` para a mesma lista."],
        node="Node", use="Como usar", add="Arraste **{0}** de **Nodes** para o **Grafo**.",
        feed="Ligue a saída de **{0}** à entrada `{1}`.", give="Ligue a saída `{0}` a **{1}**.",
        start="Em **Propriedades**, comece por {0}.", last="Veja o resultado no **Preview** e as mensagens em "
        "**Problemas**.", ports="Portas", port="Porta", dir="Sentido", carries="Leva", what="O que faz",
        out="saída", multi="aceita várias ligações", optional="opcional", unique="Um grafo tem só um.",
        file="No arquivo `.askrgarden` e nas ferramentas do MCP este node se chama `{0}`. Uma ligação só une portas "
        "que levam o mesmo tipo de valor: veja [Como o grafo funciona](../building/graph.md).",
        setting="Ajuste", default="Padrão", range="Faixa", varying="Aceita ± variação ou uma curva.",
        related="Relacionados", all="Todos os nodes", see="{0}: efeito dos ajustes na árvore", none="Este node não "
        "tem ajustes.", fields="Campos de **{0}**:", **{"in": "entrada", "and": "e"}),
}


def slug(node_type: str) -> str:
    return node_type.replace("_", "-")


def rows(params: list, defaults: dict | None, lang: str, w: dict) -> list[str]:
    out = [f"| {w['setting']} | {w['default']} | {w['range']} | {w['what']} |", "| --- | --- | --- | --- |"]
    for p in params:
        value = "—" if p.get("fields") else fmt_value(p["default"] if defaults is None else defaults.get(p["name"]))
        text = cell(p["help"][lang]) + (f" {w['varying']}" if p.get("varying") else "")
        out.append(f"| **{cell(p['label'][lang])}** `{p['name']}` | {value} | {fmt_range(p)} | {text} |")
    return out + [""]


def title(page: str, lang: str) -> str:
    text = (ROOT / "docs/site" / ("" if lang == "en" else "pt-BR") / f"{page}.md").read_text(encoding="utf-8")
    return next(line[2:].strip() for line in text.splitlines() if line.startswith("# "))


def node_page(n: dict, nodes: dict, lang: str) -> str:
    w, i = WORDS[lang], 0 if lang == "en" else 1
    keys, before, after, guides, picture = PAGES[n["type"]]
    label = {t: x["label"][lang] for t, x in nodes.items()}
    names = {p["name"]: f"**{p['label'][lang]}**" for p in n["params"]}
    first = [names[k] for k in keys]
    intro = escape_html(n["help"][lang]).rstrip(".") + "." + (f" {w['unique']}" if n.get("unique") else "")
    out = [f"# {label[n['type']]}", "", intro, ""]
    if picture:
        out += [f"![{w['see'].format(label[n['type']])}](/images/renders/{picture}.png)", ""]
    steps = [w["add"].format(label[n["type"]])]
    if before:
        given = nodes[before]["outputs"][0]["type"]
        port = next(p["name"] for p in n["inputs"] if p["type"] == given)
        steps.append(w["feed"].format(label[before], port))
    if after:
        steps.append(w["give"].format(n["outputs"][0]["name"], label[after]))
    steps += [w["start"].format(", ".join(first[:-1]) + f" {w['and']} {first[-1]}"), w["last"]]
    out += ["## TL;DR", "", *(f"{k}. {s}" for k, s in enumerate(steps, 1)), "", f"## {w['use']}", "",
            w["file"].format(n["type"]), "",
            f"| {w['port']} | {w['dir']} | {w['carries']} | {w['what']} |", "| --- | --- | --- | --- |"]
    for d in ("in", "out"):
        for p in n[d + "puts"]:
            notes = [w[k] for k in ("multi", "optional") if p.get(k)]
            extra = f" ({', '.join(notes)})" if notes else ""
            out.append(f"| `{p['name']}` | {w[d]}{extra} | `{p['type']}` | {cell(p['help'][lang])} |")
    out.append("")
    groups: dict[str, list] = {}
    for p in n["params"]:
        groups.setdefault(p.get("group") or "main", []).append(p)
    unknown = set(groups) - set(GROUPS)
    if unknown:
        raise SystemExit(f"{n['type']}: add the group(s) {sorted(unknown)} to GROUPS")
    for g in (g for g in GROUPS if g in groups):
        out += [f"## {GROUPS[g][i]} {{#{g}}}", "", *rows(groups[g], None, lang, w)]
        for p in groups[g]:
            if p.get("fields"):
                out += [w["fields"].format(p["label"][lang]), "", *rows(p["fields"], p.get("default") or {}, lang, w)]
    near = [t for t in (before, after) if t]
    out += [f"## {w['related']}", "", *(f"- [{title(g, lang)}](../{g}.md)" for g in guides),
            *(f"- [{label[t]}](./{slug(t)}.md)" for t in near), f"- [{w['all']}](./index.md)"]
    return "\n".join(out) + "\n"


def index_page(nodes: dict, lang: str) -> str:
    w, i = WORDS[lang], 0 if lang == "en" else 1
    out = [f"# {w['index']}", "", w["index_intro"], "", "## TL;DR", "",
           *(f"{k}. {s}" for k, s in enumerate(w["index_tldr"], 1)), ""]
    for c, names in CATEGORIES.items():
        out += [f"## {names[i]} {{#{c}}}", "", f"| {w['node']} | {w['what']} |", "| --- | --- |"]
        out += [f"| [{nodes[t]['label'][lang]}](./{slug(t)}.md) | {cell(nodes[t]['help'][lang])} |"
                for t in PAGES if nodes[t]["category"] == c] + [""]
    out += [f"## {w['related']}", "", *(f"- [{title(g, lang)}](../{g}.md)" for g in
                                        ("building/graph", "reference/file-format", "reference/cli"))]
    return "\n".join(out) + "\n"


def write(catalog: dict) -> None:
    nodes = {n["type"]: n for n in catalog["nodes"]}
    missing = set(nodes) ^ set(PAGES)
    if missing:
        raise SystemExit(f"scripts/docs_node_pages.py: PAGES and the registry differ: {sorted(missing)}")
    for lang, folder in (("en", "docs/site/nodes"), ("pt", "docs/site/pt-BR/nodes")):
        target = ROOT / folder
        target.mkdir(parents=True, exist_ok=True)
        for t, n in nodes.items():
            (target / f"{slug(t)}.md").write_text(node_page(n, nodes, lang), encoding="utf-8", newline="\n")
        (target / "index.md").write_text(index_page(nodes, lang), encoding="utf-8", newline="\n")
        print(f"wrote {folder} ({len(nodes)} pages)")
