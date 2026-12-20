"""Write the MCP tool reference of the documentation site from the MCP server's own tool list.

    .venv/Scripts/python scripts/docs_mcp.py

Writes ``docs/site/mcp/tools.md`` (English) and ``docs/site/pt-BR/mcp/tools.md`` (Brazilian Portuguese) from
``treegen.mcp_server.TOOLS``, ``PROMPTS`` and the resource URIs: the same names, descriptions and input schemas an
agent receives from ``tools/list``. Tool descriptions are English in both pages (that is what the server sends);
only the page chrome is translated. Deterministic. Never edit the output by hand.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from treegen import mcp_server as m  # noqa: E402

GROUPS = [
    ("discover", ["workspace_info", "list_nodes", "describe_node", "list_presets", "list_library", "list_samples"]),
    ("projects", ["new_project", "read_project", "validate_project", "save_project", "set_project_settings"]),
    ("graph", ["set_params", "add_node", "connect", "disconnect", "remove_node", "apply_patch"]),
    ("build", ["build_project", "render_preview", "export_project"]),
    ("files", ["import_info", "import_speedtree", "pack_textures", "pack_project", "unpack_project"]),
    ("textures", ["pbrgen_status", "make_textures"]),
    ("engines", ["install_engine_package"]),
]

CHROME = {
    "en": {
        "title": "Tool reference",
        "generated": "This page is generated from the MCP server's tool list by `scripts/docs_mcp.py`. The "
        "descriptions are the ones an agent receives from `tools/list`.",
        "intro": "Every tool that works on a project takes `path`: a `.treegen.json` file, relative to the workspace "
        "root or absolute inside an allowed folder. Editing tools save the file and return the validation of the "
        "result (`ok`, `errors`, `warnings`). A tool error (bad argument, refused path, invalid project) comes back "
        "as a normal result marked `isError`, with a message that says how to fix the call.",
        "summary": "All tools",
        "tool": "Tool",
        "what": "What it does",
        "mode": "Kind",
        "read_only": "read-only",
        "destructive": "may overwrite or delete",
        "writes": "writes",
        "groups": {
            "discover": "Look around",
            "projects": "Projects",
            "graph": "Edit the node graph",
            "build": "Build, preview and export",
            "files": "Files and packs",
            "textures": "Textures with PBrokkR",
            "engines": "Engine packages",
            "other": "Other tools",
        },
        "args": "Arguments",
        "arg": "Argument",
        "type": "Type",
        "required": "required",
        "default": "default",
        "no_args": "No arguments.",
        "resources": "Resources",
        "resources_intro": "Read-only documents an agent can read without calling a tool:",
        "uri": "URI",
        "prompts": "Prompts",
        "prompts_intro": "Ready-made instructions a client can offer to the user (for example as slash commands):",
        "prompt": "Prompt",
        "typical": "A typical session",
    },
    "pt": {
        "title": "Referência das ferramentas",
        "generated": "Esta página é gerada a partir da lista de ferramentas do servidor MCP por "
        "`scripts/docs_mcp.py`. As descrições ficam em inglês: são as que o agente recebe de `tools/list`.",
        "intro": "Toda ferramenta que trabalha num projeto recebe `path`: um arquivo `.treegen.json`, relativo à raiz "
        "do espaço de trabalho ou absoluto dentro de uma pasta permitida. As ferramentas de edição salvam o arquivo e "
        "devolvem a validação do resultado (`ok`, `errors`, `warnings`). Um erro de ferramenta (argumento ruim, "
        "caminho recusado, projeto inválido) volta como resultado normal marcado `isError`, com uma mensagem que diz "
        "como corrigir a chamada.",
        "summary": "Todas as ferramentas",
        "tool": "Ferramenta",
        "what": "O que faz",
        "mode": "Tipo",
        "read_only": "só leitura",
        "destructive": "pode sobrescrever ou apagar",
        "writes": "grava",
        "groups": {
            "discover": "Explorar",
            "projects": "Projetos",
            "graph": "Editar o grafo de nodes",
            "build": "Gerar, ver e exportar",
            "files": "Arquivos e pacotes",
            "textures": "Texturas com o PBrokkR",
            "engines": "Pacotes de engine",
            "other": "Outras ferramentas",
        },
        "args": "Argumentos",
        "arg": "Argumento",
        "type": "Tipo",
        "required": "obrigatório",
        "default": "padrão",
        "no_args": "Sem argumentos.",
        "resources": "Recursos",
        "resources_intro": "Documentos só de leitura que o agente lê sem chamar ferramenta:",
        "uri": "URI",
        "prompts": "Prompts",
        "prompts_intro": "Instruções prontas que o cliente pode oferecer ao usuário (por exemplo como comandos com /):",
        "prompt": "Prompt",
        "typical": "Uma sessão típica",
    },
}

RESOURCES = [
    (m.URI_GUIDE, {"en": "workflow and conventions for agents", "pt": "fluxo de trabalho e convenções para agentes"}),
    (m.URI_CATALOG, {"en": "the full node catalog (JSON)", "pt": "o catálogo completo de nodes (JSON)"}),
    (m.URI_NODE, {"en": "one node type, with a template (JSON)", "pt": "um tipo de node, com um modelo (JSON)"}),
    (m.URI_SCHEMA, {"en": "the JSON Schema of the project file", "pt": "o JSON Schema do arquivo de projeto"}),
    (m.URI_SAMPLE + "<file>", {"en": "a sample project document", "pt": "um documento de projeto de exemplo"}),
]

TYPICAL = ["list_presets", "new_project", "describe_node", "set_params", "validate_project", "build_project",
           "render_preview", "export_project"]


def escape_html(text: str) -> str:
    """Escape < and > outside `code` spans, so VitePress does not read them as HTML tags."""
    parts = text.split("`")
    for i in range(0, len(parts), 2):
        parts[i] = parts[i].replace("<", "&lt;").replace(">", "&gt;")
    return "`".join(parts)


def cell(text) -> str:
    return escape_html(str(text).replace("|", "\\|").replace("\n", " ").strip())


def type_of(s: dict) -> str:
    t = s.get("type")
    if isinstance(t, list):
        t = " \\| ".join(t)
    if t == "array" and isinstance(s.get("items"), dict) and s["items"].get("type"):
        t = f"{s['items']['type']}[]"
    if s.get("enum"):
        return " \\| ".join(f"`{e}`" for e in s["enum"])
    return f"`{t or 'any'}`"


def mode(t, c: dict) -> str:
    if t.read_only:
        return c["read_only"]
    return c["destructive"] if t.destructive else c["writes"]


def tool_section(t, c: dict) -> list[str]:
    out = [f"### `{t.name}` {{#{t.name}}}", "", f"**{cell(t.title)}** · {mode(t, c)}", "", escape_html(t.description), ""]
    props = (t.input_schema or {}).get("properties") or {}
    if not props:
        return out + [c["no_args"], ""]
    req = set((t.input_schema or {}).get("required") or [])
    out += [f"| {c['arg']} | {c['type']} | {c['what']} |", "| --- | --- | --- |"]
    for name, s in props.items():
        notes = []
        if name in req:
            notes.append(c["required"])
        if "default" in s:
            notes.append(f"{c['default']} `{json.dumps(s['default'], ensure_ascii=False)}`")
        extra = f" ({', '.join(notes)})" if notes else ""
        out.append(f"| `{name}`{extra} | {type_of(s)} | {cell(s.get('description', ''))} |")
    return out + [""]


def page(lang: str) -> str:
    c = CHROME[lang]
    by_name = {t.name: t for t in m.TOOLS}
    grouped = {n for _, names in GROUPS for n in names}
    groups = [(k, [n for n in names if n in by_name]) for k, names in GROUPS]
    rest = [t.name for t in m.TOOLS if t.name not in grouped]
    if rest:
        groups.append(("other", rest))
    out = ["---", f"title: {c['title']}", "---", "", f"# {c['title']}", "", "::: info", c["generated"], ":::", "",
           c["intro"], "", f"## {c['summary']} {{#summary}}", "", f"| {c['tool']} | {c['what']} | {c['mode']} |",
           "| --- | --- | --- |"]
    for _, names in groups:
        for n in names:
            t = by_name[n]
            out.append(f"| [`{n}`](#{n}) | {cell(t.title)} | {mode(t, c)} |")
    out += ["", f"{c['typical']}: " + " → ".join(f"`{n}`" for n in TYPICAL) + ".", ""]
    for k, names in groups:
        if not names:
            continue
        out += [f"## {c['groups'][k]} {{#{k}}}", ""]
        for n in names:
            out += tool_section(by_name[n], c)
    out += [f"## {c['resources']} {{#resources}}", "", c["resources_intro"], "", f"| {c['uri']} | {c['what']} |",
            "| --- | --- |"]
    out += [f"| `{uri}` | {desc[lang]} |" for uri, desc in RESOURCES]
    out += ["", f"## {c['prompts']} {{#prompts}}", "", c["prompts_intro"], "",
            f"| {c['prompt']} | {c['what']} | {c['args']} |", "| --- | --- | --- |"]
    for p in m.PROMPTS:
        args = ", ".join(f"`{a['name']}`" + (f" ({c['required']})" if a.get("required") else "") for a in p["arguments"])
        out.append(f"| `{p['name']}` | {cell(p['description'])} | {args} |")
    return "\n".join(out).rstrip() + "\n"


def main() -> int:
    targets = {"en": ROOT / "docs/site/mcp/tools.md", "pt": ROOT / "docs/site/pt-BR/mcp/tools.md"}
    for lang, path in targets.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(page(lang), encoding="utf-8", newline="\n")
        print(f"wrote {path.relative_to(ROOT)} ({len(m.TOOLS)} tools)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
