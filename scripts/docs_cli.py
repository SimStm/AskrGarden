"""Write the command-line reference of the documentation site from the CLI's own argument parser.

    .venv/Scripts/python scripts/docs_cli.py

Builds the real ``argparse`` parser of ``treegen.cli.main`` (it is caught before it parses anything) and writes
``docs/site/reference/cli.md`` and ``docs/site/pt-BR/reference/cli.md``: every command, its arguments, defaults and
choices. The help text of the parser is English; the Portuguese page takes its text from ``PT`` below and prints the
English text, marked, when a string has no translation yet (the script lists those on stderr). Examples per command
live in ``EXAMPLES``. Deterministic; never edit the output by hand.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from treegen import cli  # noqa: E402


class _Caught(Exception):
    def __init__(self, parser):
        self.parser = parser


def capture_parser() -> argparse.ArgumentParser:
    original = argparse.ArgumentParser.parse_args

    def grab(self, *a, **k):
        raise _Caught(self)

    argparse.ArgumentParser.parse_args = grab
    try:
        cli.main([])
    except _Caught as c:
        return c.parser
    finally:
        argparse.ArgumentParser.parse_args = original
    raise RuntimeError("treegen.cli.main did not build a parser")


# English help string -> Brazilian Portuguese. Keep in step with treegen/cli.py.
PT = {
    "write a sample project": "grava um projeto a partir de um preset",
    "check a project file": "confere um arquivo de projeto",
    "list node types (--json: full catalog with schemas)": "lista os tipos de node (--json: catálogo completo com schemas)",
    "build and print stats": "gera a árvore e mostra os números",
    "build and write files": "gera a árvore e grava os arquivos",
    "export several trees in size classes, e.g. sapling:1,young:2,mature:3,dead:1 (a number alone = that many mature ones), "
    "with their weights in <name>_variants.json":
        "exporta várias árvores em classes de tamanho, ex.: sapling:1,young:2,mature:3,dead:1 (só um número = tantas adultas), "
        "com os pesos em <name>_variants.json",
    "build the tree in this season; all = one folder per season":
        "gera a árvore nesta estação; all = uma pasta por estação",
    "inspect a mesh, a PBRGenerator manifest or a texture pack (.pbrpack, .zip)":
        "mostra o que há numa malha, num manifesto do PBRGenerator ou num pacote de texturas (.pbrpack, .zip)",
    "write a .pbrpack from a PBRGenerator manifest and the maps it lists":
        "grava um .pbrpack a partir de um manifesto do PBRGenerator e dos mapas que ele lista",
    "show where PBrokkR is found (installed program or source folder) and its version (exit 1: not found)":
        "mostra onde o PBrokkR foi encontrado (programa instalado ou pasta do código) e a sua versão (saída 1: não "
        "encontrado)",
    "make a PBR texture set from an image with PBrokkR": "cria um conjunto de texturas PBR a partir de uma imagem com o PBrokkR",
    "print this app's manifest: name, version and features (Forge app contract)":
        "mostra o manifesto deste app: nome, versão e features (contrato dos apps do Forge)",
    "run one feature (an MCP tool) with JSON arguments and print its JSON result (Forge app contract)":
        "roda uma feature (uma tool do MCP) com argumentos em JSON e mostra o resultado em JSON (contrato dos apps "
        "do Forge)",
    "feature name, as `manifest` lists them (for example pbrgen_status)":
        "nome da feature, como o `manifest` lista (por exemplo pbrgen_status)",
    "arguments as a JSON object, or @file.json": "argumentos como um objeto JSON, ou @arquivo.json",
    "folder relative paths start at (default: the current one)":
        "pasta de onde partem os caminhos relativos (padrão: a pasta atual)",
    "zip a project and its files into .treegenz": "compacta um projeto e os seus arquivos num .treegenz",
    "unzip a .treegenz into a folder": "descompacta um .treegenz numa pasta",
    "app folder (examples, bundled textures; default: the folder AskrGarden runs from)":
        "pasta do app (exemplos, texturas que vêm junto; padrão: a pasta de onde o AskrGarden roda)",
    "stop the server once the editor page is closed (what the askrgarden program does)":
        "para o servidor quando a página do editor fecha (o que o programa askrgarden faz)",
    "run the local editor": "abre o editor local",
    "run the MCP server on stdio (for AI agents; see knowledge/product/mcp-server.md)":
        "roda o servidor MCP pelo stdio (para agentes de IA)",
    "glb, gltf, fbx, obj, usda (comma separated)": "glb, gltf, fbx, obj, usda (separados por vírgula)",
    "output folder (default out/exports/<name>)": "pasta de saída (padrão out/exports/<nome>)",
    "bake the impostor this sharp, whatever tree_output says: atlas of 1024, 2048, 4096 or 8192 px": "gera o impostor com esta nitidez, qualquer que seja o tree_output: atlas de 1024, 2048, 4096 ou 8192 px",
    "bake the impostor even if tree_output has it off": "gera o impostor mesmo que o tree_output esteja com ele desligado",
    "write no texture files; materials keep their factors only (the impostor is left out)":
        "não grava texturas; os materiais ficam só com os fatores (o impostor fica de fora)",
    "merge all materials into one material with one texture set (one mesh per LOD, UVs remapped)":
        "junta todos os materiais num só material com um conjunto de texturas (uma malha por LOD, UVs refeitas)",
    "also write vegetation cards: N crossed textured planes (1 = billboard), <name>_Card.<ext> + "
    "<name>_Card_BaseColor.png / _Normal.png":
        "grava também cartões de vegetação: N planos cruzados com textura (1 = billboard), <nome>_Card.<ext> + "
        "<nome>_Card_BaseColor.png / _Normal.png",
    "long side of one card frame in pixels, 128-2048": "lado maior de um quadro do cartão, em pixels, 128-2048",
    "back of each card plane: mirror the front frame (default) or render its own frame (the plant seen from the "
    "other side; 2N frames, single-sided material)":
        "verso de cada plano: espelha o quadro da frente (padrão) ou desenha um quadro próprio (a planta vista do "
        "outro lado; 2N quadros, material de um lado só)",
    "write only the card files and the manifest": "grava só os arquivos dos cartões e o manifesto",
    "project file the manifest paths are relative to": "arquivo de projeto a que os caminhos do manifesto se referem",
    "texture pack: unpack into DIR/<pack name> and print the pbr_material params, instead of only describing it":
        "pacote de texturas: descompacta em DIR/<nome do pacote> e mostra os parâmetros do pbr_material, em vez de só "
        "descrevê-lo",
    "inspect a mesh, a PBRGenerator manifest or a texture pack (.pbrpack, .zip), or convert a SpeedTree file "
    "(.spm, .stt)":
        "inspeciona uma malha, um manifesto do PBRGenerator ou um pacote de texturas (.pbrpack, .zip), ou converte "
        "um arquivo do SpeedTree (.spm, .stt)",
    "SpeedTree .spm/.stt: write the converted .askrgarden project to this path (referenced textures and meshes "
    "are copied into <name>_textures/ and <name>_meshes/ beside it)":
        "SpeedTree .spm/.stt: grava o projeto .askrgarden convertido neste caminho (as texturas e malhas "
        "referenciadas são copiadas para <nome>_textures/ e <nome>_meshes/ ao lado)",
    "SpeedTree only: unit scale to meters (default 0.3048)":
        "só para SpeedTree: fator de unidade para metros (padrão 0.3048)",
    "glb, gltf, fbx, obj, usda, spm (comma separated)": "glb, gltf, fbx, obj, usda, spm (separados por vírgula)",
    "with -f spm: write the changes back into the original .spm file":
        "com -f spm: grava as mudanças de volta no arquivo .spm original",
    "write an imported project's edits back into its .spm file":
        "grava as edições de um projeto importado de volta no arquivo .spm",
    ".spm file the project was converted from":
        "arquivo .spm de onde o projeto foi convertido",
    "AskrGarden project (.askrgarden) converted from that file":
        "projeto do AskrGarden (.askrgarden) convertido a partir desse arquivo",
    "output .spm (default <project folder>/<project name>_edited.spm)":
        "arquivo .spm de saída (padrão <pasta do projeto>/<nome do projeto>_edited.spm)",
    "overwrite ORIGINAL.spm instead of writing a copy": "sobrescreve ORIGINAL.spm em vez de gravar uma cópia",
    "<prefix>_manifest.json (the maps sit beside it)": "<prefixo>_manifest.json (os mapas ficam ao lado)",
    "output file (default: <prefix>.pbrpack beside the manifest)": "arquivo de saída (padrão: <prefixo>.pbrpack ao lado do manifesto)",
    "pack and material name (default: the manifest's output prefix)": "nome do pacote e do material (padrão: o prefixo do manifesto)",
    "physical size of one tile in meters": "tamanho físico de uma repetição da textura, em metros",
    "PBrokkR program folder or source folder (default: $TREEGEN_PBRGEN, else the installed PBrokkR or "
    "../PBRGenerator)":
        "pasta do programa ou do código do PBrokkR (padrão: $TREEGEN_PBRGEN, senão o PBrokkR instalado ou "
        "../PBRGenerator)",
    "photo (or height / normal map)": "foto (ou mapa de altura / normal)",
    "what the set is for (material defaults)": "para que serve o conjunto (padrões do material)",
    "material and folder name (default: the image name)": "nome do material e da pasta (padrão: o nome da imagem)",
    "project file: the set goes to <its folder>/textures/<name>/ (default: ./textures)":
        "arquivo de projeto: o conjunto vai para <pasta dele>/textures/<nome>/ (padrão: ./textures)",
    "textures folder (the set goes to OUT/<name>/); overrides --project's folder":
        "pasta de texturas (o conjunto vai para OUT/<nome>/); tem prioridade sobre a pasta de --project",
    "a PBrokkR preset name": "nome de um preset do PBrokkR",
    "work at this square size in pixels": "trabalha neste tamanho quadrado, em pixels",
    "how the photo is made to tile (default: periodic for bark and ground)":
        "como a foto vira uma textura que se repete (padrão: periodic para casca e chão)",
    "seconds before the run is stopped": "segundos até a execução ser interrompida",
    "app folder (examples, bundled textures)": "pasta do aplicativo (exemplos, texturas incluídas)",
    "folder for saved trees and exports (default: the saved setting, else Documents/AskrGarden)":
        "pasta das árvores salvas e das exportações (padrão: a configuração salva, senão Documentos/AskrGarden)",
    "open the browser": "abre o navegador",
    "open the editor in an app window (Edge or Chrome --app); falls back to the browser":
        "abre o editor numa janela de aplicativo (Edge ou Chrome --app); se não houver, usa o navegador",
    "workspace folder: relative paths start here (default: the current one)":
        "pasta de trabalho: caminhos relativos partem daqui (padrão: a pasta atual)",
    "user library folder (default: the saved setting, else Documents/AskrGarden)":
        "pasta da biblioteca do usuário (padrão: a configuração salva, senão Documentos/AskrGarden)",
    "one more folder tools may read and write (repeatable)": "mais uma pasta que as ferramentas podem ler e gravar (pode repetir)",
    "show program's version number and exit": "mostra a versão do programa e sai",
    "install the Unity / Godot / Unreal support package into a project or folder, or save it as a zip":
        "instala o pacote de suporte de Unity / Godot / Unreal num projeto ou pasta, ou salva como zip",
    "engine project folder (the package goes where the engine looks for it), any other folder, or with --zip the "
    "folder for the zip":
        "pasta do projeto da engine (o pacote vai onde a engine procura), qualquer outra pasta, ou com --zip a pasta "
        "do zip",
    "write AskrGarden-<Engine>-<version>.zip instead of copying": "grava AskrGarden-<Engine>-<versão>.zip em vez de copiar",
    "list the engines and whether each is present in this build":
        "lista as engines e se cada uma está presente nesta versão",
}

EXAMPLES = {
    "new": ["askrgarden-cli new out/oak.askrgarden --preset broadleaf --seed 7",
            "askrgarden-cli new out/spruce.askrgarden --preset norway_spruce"],
    "validate": ["askrgarden-cli validate out/oak.askrgarden", "askrgarden-cli validate out/oak.askrgarden --json"],
    "nodes": ["askrgarden-cli nodes", "askrgarden-cli nodes -v --lang pt", "askrgarden-cli nodes --json > catalog.json"],
    "build": ["askrgarden-cli build out/oak.askrgarden"],
    "export": ["askrgarden-cli export out/oak.askrgarden -f glb,fbx -o out/oak",
               "askrgarden-cli export out/oak.askrgarden --all-formats --impostor",
               "askrgarden-cli export out/oak.askrgarden --atlas",
               "askrgarden-cli export out/grass.askrgarden -f glb --cards 2 --card-px 512 --cards-only",
               "askrgarden-cli export out/tree.askrgarden -f spm -o out/tree",
               "askrgarden-cli export out/tree.askrgarden -f spm --spm-write-back"],
    "spm-patch": ["askrgarden-cli spm-patch tree.spm out/tree.askrgarden -o out/tree_edited.spm",
                  "askrgarden-cli spm-patch tree.spm out/tree.askrgarden --in-place"],
    "import": ["askrgarden-cli import some_mesh.fbx", "askrgarden-cli import bark_manifest.json",
               "askrgarden-cli import bark.pbrpack --extract textures",
               "askrgarden-cli import tree.spm -o out/tree.askrgarden"],
    "pack-textures": ["askrgarden-cli pack-textures bark_manifest.json --kind bark --tile-size 0.8"],
    "pbrgen": ["askrgarden-cli pbrgen", "askrgarden-cli pbrgen --pbrgen D:/tools/PBRGenerator"],
    "make-textures": ["askrgarden-cli make-textures photos/oak_bark.jpg --kind bark --project out/oak.askrgarden"],
    "pack": ["askrgarden-cli pack out/oak.askrgarden"],
    "unpack": ["askrgarden-cli unpack oak.treegenz -o shared/oak"],
    "serve": ["askrgarden-cli serve --open", "askrgarden-cli serve --app --library D:/Trees"],
    "mcp": ["askrgarden-cli mcp --root D:/Projects/MyGame --allow D:/Shared/Textures"],
    "engine-package": ["askrgarden-cli engine-package --list", "askrgarden-cli engine-package unity D:/Projects/MyGame",
                       "askrgarden-cli engine-package godot out/packages --zip"],
}

# Positional arguments carry no help in the parser: text per command, (English, Portuguese).
POSITIONAL = {
    "new": ("project file to write (`.askrgarden`)", "arquivo de projeto a gravar (`.askrgarden`)"),
    "validate": ("project file to check", "arquivo de projeto a conferir"),
    "build": ("project file to build", "arquivo de projeto a gerar"),
    "export": ("project file to export", "arquivo de projeto a exportar"),
    "import": ("a mesh (GLB, glTF, OBJ, FBX), a `<prefix>_manifest.json`, a texture pack or a SpeedTree "
               "`.spm`/`.stt` file",
               "uma malha (GLB, glTF, OBJ, FBX), um `<prefixo>_manifest.json`, um pacote de texturas ou um arquivo "
               "do SpeedTree `.spm`/`.stt`"),
    "pack": ("project file to bundle", "arquivo de projeto a empacotar"),
    "unpack": ("the `.treegenz` bundle", "o pacote `.treegenz`"),
    "engine-package": ("which engine", "qual engine"),
}

CHROME = {
    "en": {
        "title": "Command line",
        "generated": "This page is generated from the CLI's own parser by `scripts/docs_cli.py`. "
        "`askrgarden-cli <command> --help` prints the same text.",
        "intro": "The command is `askrgarden-cli` (`askrgarden-cli.exe` on Windows), the command-line program of the "
        "[download](../desktop); the installers can put it on the PATH. From a source checkout run "
        "`.\\askrgarden-cli.cmd` (Windows) or `./askrgarden-cli.sh` (macOS, Linux). Paths may be relative to the "
        "current folder.",
        "commands": "Commands",
        "command": "Command",
        "does": "What it does",
        "usage": "Usage",
        "args": "Arguments",
        "arg": "Argument",
        "default": "Default",
        "choices": "Choices",
        "help": "What it does",
        "examples": "Examples",
        "required": "required",
        "repeatable": "repeatable",
        "missing": "",
        "global": "Global options",
    },
    "pt": {
        "title": "Linha de comando",
        "generated": "Esta página é gerada a partir do próprio parser da linha de comando por `scripts/docs_cli.py`. "
        "`askrgarden-cli <comando> --help` mostra o mesmo texto, em inglês.",
        "intro": "O comando é o `askrgarden-cli` (`askrgarden-cli.exe` no Windows), o programa de linha de comando do "
        "[download](../desktop); os instaladores podem colocá-lo no PATH. A partir do código-fonte rode "
        "`.\\askrgarden-cli.cmd` (Windows) ou `./askrgarden-cli.sh` (macOS, Linux). Os caminhos podem ser "
        "relativos à pasta atual.",
        "commands": "Comandos",
        "command": "Comando",
        "does": "O que faz",
        "usage": "Uso",
        "args": "Argumentos",
        "arg": "Argumento",
        "default": "Padrão",
        "choices": "Opções",
        "help": "O que faz",
        "examples": "Exemplos",
        "required": "obrigatório",
        "repeatable": "pode repetir",
        "missing": " *(texto em inglês: falta tradução)*",
        "global": "Opções gerais",
    },
}

_missing: set[str] = set()


def say(text: str | None, lang: str) -> str:
    text = " ".join((text or "").split())
    if not text or lang == "en":
        return text
    if text in PT:
        return PT[text]
    _missing.add(text)
    return text + CHROME["pt"]["missing"]


def escape_html(text: str) -> str:
    """Escape < and > outside `code` spans, so VitePress does not read them as HTML tags."""
    parts = text.split("`")
    for i in range(0, len(parts), 2):
        parts[i] = parts[i].replace("<", "&lt;").replace(">", "&gt;")
    return "`".join(parts)


def cell(text: str) -> str:
    return escape_html(text.replace("|", "\\|"))


def arg_rows(parser: argparse.ArgumentParser, lang: str, c: dict, command: str = "") -> list[str]:
    rows = []
    for act in parser._actions:
        if isinstance(act, (argparse._HelpAction, argparse._SubParsersAction)):
            continue
        name = ", ".join(f"`{s}`" for s in act.option_strings) or f"`{act.dest}` ({c['required']})"
        if act.option_strings and act.metavar:
            name += f" `{act.metavar}`"
        default = act.default
        if isinstance(act, (argparse._StoreTrueAction, argparse._StoreFalseAction, argparse._VersionAction)) \
                or default in (None, [], argparse.SUPPRESS) or not act.option_strings:
            default_s = "—"
        else:
            default_s = f"`{default}`"
        choices = ", ".join(f"`{x}`" for x in act.choices) if act.choices and len(act.choices) <= 12 else (
            f"{len(act.choices)} …" if act.choices else "—")
        help_s = say(act.help, lang)
        if not help_s and not act.option_strings and command in POSITIONAL:
            help_s = POSITIONAL[command][0 if lang == "en" else 1]
        if isinstance(act, argparse._AppendAction):
            help_s += f" ({c['repeatable']})"
        rows.append(f"| {name} | {default_s} | {cell(choices)} | {cell(help_s)} |")
    return rows


def first_upper(text: str) -> str:
    """Upper-case the first letter only (str.capitalize would lower-case names such as Unity)."""
    return text[:1].upper() + text[1:]


def page(parser: argparse.ArgumentParser, lang: str) -> str:
    c = CHROME[lang]
    sub = next(a for a in parser._actions if isinstance(a, argparse._SubParsersAction))
    helps = {ch.dest: ch.help for ch in sub._choices_actions}
    out = ["---", f"title: {c['title']}", "---", "", f"# {c['title']}", "", "::: info", c["generated"], ":::", "",
           c["intro"], "", f"## {c['commands']} {{#commands}}", "", f"| {c['command']} | {c['does']} |", "| --- | --- |"]
    for name in sub.choices:
        out.append(f"| [`{name}`](#{name}) | {cell(say(helps.get(name), lang))} |")
    out += ["", f"## {c['global']} {{#global}}", "", f"| {c['arg']} | {c['default']} | {c['choices']} | {c['help']} |",
            "| --- | --- | --- | --- |", *arg_rows(parser, lang, c), ""]
    for name, sp in sub.choices.items():
        usage = " ".join(sp.format_usage().split()).removeprefix("usage: ")
        out += [f"## `{name}` {{#{name}}}", "", escape_html(first_upper(say(helps.get(name), lang))) + ".", "",
                f"**{c['usage']}**", "", "```text", usage, "```", "",
                f"| {c['arg']} | {c['default']} | {c['choices']} | {c['help']} |", "| --- | --- | --- | --- |",
                *arg_rows(sp, lang, c, name), ""]
        if name in EXAMPLES:
            out += [f"**{c['examples']}**", "", "```sh", *EXAMPLES[name], "```", ""]
    return "\n".join(out).rstrip() + "\n"


def main() -> int:
    parser = capture_parser()
    targets = {"en": ROOT / "docs/site/reference/cli.md", "pt": ROOT / "docs/site/pt-BR/reference/cli.md"}
    for lang, path in targets.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(page(parser, lang), encoding="utf-8", newline="\n")
        print(f"wrote {path.relative_to(ROOT)}")
    for text in sorted(_missing):
        print(f"no Portuguese text for: {text}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
