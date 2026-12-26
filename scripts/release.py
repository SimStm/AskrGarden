"""Release helper of the GitHub Actions workflow .github/workflows/release.yml (also usable by hand).

    python scripts/release.py next --bump patch|minor|major   prints the version to release
    python scripts/release.py apply 1.2.3                     writes it into treegen/__init__.py, the engine packages
                                                              (Unity package.json, Godot plugin.cfg) and CHANGELOG.md
    python scripts/release.py notes 1.2.3                     prints that version's CHANGELOG section (release notes)

Version rule: the releases are the git tags v<major>.<minor>.<patch>. With no such tag yet, the first release is the
version already in treegen/__init__.py; after that, `next` bumps the highest tag. Standard library only.
Details: knowledge/product/desktop-release.md.
"""
import argparse
import datetime
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INIT = os.path.join(ROOT, "treegen", "__init__.py")
CHANGELOG = os.path.join(ROOT, "CHANGELOG.md")
SEMVER = re.compile(r"^(\d+)\.(\d+)\.(\d+)$")
VERSION_LINE = re.compile(r'^__version__ = "[^"]*"$', re.M)
# The engine packages carry the app's version, so the Unity Package Manager (and Godot's plugin list) show the release
# they came from: (file, pattern of the version field, replacement with {v}).
ENGINE_VERSIONS = (
    (os.path.join(ROOT, "engine", "unity", "package.json"), re.compile(r'^(\s*"version":\s*)"[^"]*"', re.M), r'\g<1>"{v}"'),
    (os.path.join(ROOT, "engine", "godot", "addons", "askrgarden", "plugin.cfg"), re.compile(r'^version="[^"]*"', re.M),
     'version="{v}"'),
)
UNRELEASED = "## [Unreleased]"
NOTHING = "Nothing yet."


def parse(version):
    match = SEMVER.match(version.strip().lstrip("v"))
    if not match:
        raise SystemExit(f"not a version: {version!r} (expected MAJOR.MINOR.PATCH)")
    return tuple(int(part) for part in match.groups())


def current_version():
    with open(INIT, encoding="utf-8") as fh:
        return re.search(r'^__version__ = "([^"]*)"$', fh.read(), re.M).group(1)


def tags():
    out = subprocess.run(["git", "tag", "--list", "v*"], cwd=ROOT, capture_output=True, text=True, check=True).stdout
    return [line.strip() for line in out.splitlines() if SEMVER.match(line.strip()[1:])]


def bump(version, part):
    major, minor, patch = parse(version)
    if part == "major":
        return f"{major + 1}.0.0"
    if part == "minor":
        return f"{major}.{minor + 1}.0"
    if part == "patch":
        return f"{major}.{minor}.{patch + 1}"
    raise SystemExit(f"unknown bump: {part!r} (patch, minor or major)")


def next_version(part, existing=None, current=None):
    """The version to release: the version in the code when nothing was released yet, else the highest tag bumped."""
    existing = tags() if existing is None else existing
    if not existing:
        return current or current_version()
    highest = max(existing, key=lambda tag: parse(tag))
    return bump(highest.lstrip("v"), part)


def changelog_with(text, version, date):
    """CHANGELOG text where `version` has a section: the Unreleased notes become it (or a one-line maintenance note),
    and a fresh, empty Unreleased section stays on top. A version that already has a section is left alone."""
    if f"## [{version}]" in text:
        return text
    start = text.index(UNRELEASED)
    body_start = start + len(UNRELEASED)
    following = text.find("\n## [", body_start)
    end = len(text) if following < 0 else following + 1
    notes = text[body_start:end].strip()
    if not notes or notes == NOTHING:
        notes = "Maintenance release: no change of behaviour."
    return f"{text[:start]}{UNRELEASED}\n\n{NOTHING}\n\n## [{version}] - {date}\n\n{notes}\n\n{text[end:]}"


def apply(version, date=None):
    parse(version)
    date = date or datetime.date.today().isoformat()
    with open(INIT, encoding="utf-8") as fh:
        init = fh.read()
    with open(INIT, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(VERSION_LINE.sub(f'__version__ = "{version}"', init, count=1))
    for path, pattern, repl in ENGINE_VERSIONS:
        with open(path, encoding="utf-8", newline="") as fh:
            text = fh.read()
        new_text, n = pattern.subn(repl.replace("{v}", version), text, count=1)
        if n != 1:
            raise SystemExit(f"no version field in {path}")
        with open(path, "w", encoding="utf-8", newline="") as fh:
            fh.write(new_text)
    with open(CHANGELOG, encoding="utf-8") as fh:
        log = fh.read()
    with open(CHANGELOG, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(changelog_with(log, version, date))


LIST_OR_BLOCK = re.compile(r"\s*(?:[-*+] |\d+\. |#|\||>|```)")
BUNDLE_LINKS = re.compile(r"\s*\(\[[^\]]*\]\(knowledge/[^)]*\)(?:, \[[^\]]*\]\(knowledge/[^)]*\))*\)")


def unwrap(text):
    """One line per paragraph and per list item: the page that shows the text breaks the lines."""
    out = []
    for line in text.split("\n"):
        if line.strip() and out and out[-1].strip() and not LIST_OR_BLOCK.match(line) and not out[-1].startswith("#"):
            out[-1] = f"{out[-1].rstrip()} {line.strip()}"
        else:
            out.append(line.rstrip())
    return "\n".join(out)


def for_readers(text):
    """CHANGELOG text as release notes: no links to the change bundles (they are for this repository, and a relative
    link leads nowhere from a release page) and no line breaks inside a paragraph."""
    lines = [line for line in unwrap(text).split("\n") if not re.match(r"(?:OKF|Details): ", line)]
    text = BUNDLE_LINKS.sub("", "\n".join(lines))
    text = re.sub(r"\[([^\]]+)\]\(knowledge/[^)]*\)", r"\1", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def notes(version, text=None):
    """The body of the first `## [version]` section of the CHANGELOG, for readers."""
    if text is None:
        with open(CHANGELOG, encoding="utf-8") as fh:
            text = fh.read()
    head = f"## [{version}]"
    start = text.find(head)
    if start < 0:
        return f"AskrGarden {version}"
    body_start = text.index("\n", start) + 1
    following = text.find("\n## [", body_start)
    return for_readers(text[body_start:following if following >= 0 else len(text)])


def main(argv=None):
    parser = argparse.ArgumentParser(prog="release.py", description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("next", help="print the version to release")
    p.add_argument("--bump", choices=("patch", "minor", "major"), default="patch")
    p = sub.add_parser("apply", help="write the version into the code and the CHANGELOG")
    p.add_argument("version")
    p.add_argument("--date", help="release date, YYYY-MM-DD (default today)")
    p = sub.add_parser("notes", help="print the CHANGELOG section of a version")
    p.add_argument("version")
    args = parser.parse_args(argv)
    if args.command == "next":
        print(next_version(args.bump))
    elif args.command == "apply":
        apply(args.version, args.date)
        print(f"version {args.version} applied")
    else:
        sys.stdout.reconfigure(encoding="utf-8")
        print(notes(args.version))
    return 0


if __name__ == "__main__":
    sys.exit(main())
