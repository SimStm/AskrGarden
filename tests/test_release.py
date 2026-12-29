"""scripts/release.py: the version rule and the CHANGELOG rewrite of the release workflow."""
import os
import subprocess
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import release  # noqa: E402

from treegen import __version__  # noqa: E402

LOG = "# Changelog\n\nIntro.\n\n## [Unreleased]\n\n### Added\n\n- Feedback.\n\n## [1.0.0] - 2026-12-04\n\nFirst.\n"


@pytest.mark.parametrize("part, expected", [("patch", "1.4.3"), ("minor", "1.5.0"), ("major", "2.0.0")])
def test_bump(part, expected):
    assert release.bump("1.4.2", part) == expected


def test_first_release_is_the_version_in_the_code():
    assert release.next_version("minor", existing=[], current="1.0.0") == "1.0.0"


def test_next_bumps_the_highest_tag_numerically():
    assert release.next_version("patch", existing=["v1.9.0", "v1.10.0", "v1.2.7"]) == "1.10.1"


def test_bad_version_is_refused():
    with pytest.raises(SystemExit):
        release.parse("1.2")


def test_changelog_moves_unreleased_notes():
    text = release.changelog_with(LOG, "1.1.0", "2026-12-05")
    assert "## [Unreleased]\n\nNothing yet.\n\n## [1.1.0] - 2026-12-05\n\n### Added\n\n- Feedback.\n\n## [1.0.0]" in text
    assert release.notes("1.1.0", text) == "### Added\n\n- Feedback."


def test_changelog_keeps_an_existing_section_and_marks_empty_releases():
    assert release.changelog_with(LOG, "1.0.0", "2026-12-05") == LOG
    empty = LOG.replace("### Added\n\n- Feedback.", "Nothing yet.")
    assert "## [1.0.1] - 2026-12-05\n\nMaintenance release" in release.changelog_with(empty, "1.0.1", "2026-12-05")


def test_notes_of_the_current_version_exist():
    assert release.notes(__version__).strip()


def test_notes_have_no_bundle_links_and_no_broken_paragraphs():
    text = LOG.replace("First.", """OKF: [`a`](knowledge/changes/2026-12-25/a/README.md) — why
it was done

- First line
  goes on. ([a](knowledge/changes/2026-12-25/a/README.md), [b](knowledge/changes/2026-12-25/b/README.md))
- See [the site](https://example.com).""")
    assert release.notes("1.0.0", text) == "- First line goes on.\n- See [the site](https://example.com)."


def test_changelog_has_one_line_per_paragraph_and_bundles_after_the_items():
    with open(release.CHANGELOG, encoding="utf-8") as fh:
        text = fh.read()
    assert release.unwrap(text) == text.rstrip(" ")
    assert not [line for line in text.split("\n") if line.startswith(("OKF:", "Details:"))]


def test_cli_next_runs():
    out = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "release.py"), "next", "--bump", "patch"],
                         capture_output=True, text=True, check=True).stdout.strip()
    release.parse(out)


def _read(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as f:
        return f.read()


def test_installers_match_the_workflow():
    """The Windows installer script, the macOS bundle in the spec and the workflow agree on names and versions."""
    iss = _read("packaging", "askrgarden.iss")
    spec = _read("packaging", "askrgarden.spec")
    workflow = _read(".github", "workflows", "release.yml")
    # The AppId must never change: Windows finds the installed program by it on upgrade and uninstall.
    assert "AppId={{14E7BF3B-0D26-4F17-A09C-F9D649E257AB}" in iss
    assert "OutputBaseFilename=askrgarden-{#AppVersion}-windows-x64-setup" in iss
    assert r"release\askrgarden-$env:VERSION-windows-x64-setup.exe" in workflow
    assert r"packaging\askrgarden.iss" in workflow
    assert 'name="AskrGarden.app"' in spec and "VERSION" in spec
    assert "release/askrgarden-${VERSION}-macos-arm64.dmg" in workflow
    assert "path: release/*\n" in workflow and 'gh release create "v${VERSION}" release/*' in workflow


def test_downloads_carry_the_user_readme_and_the_path_scripts():
    """The zips get packaging/README.md (no source, build or licence notes) and the add-to-PATH script; the installer
    has the PATH task; the dmg has the script as a .command."""
    workflow = _read(".github", "workflows", "release.yml")
    iss = _read("packaging", "askrgarden.iss")
    readme = _read("packaging", "README.md")
    assert 'cp packaging/README.md "dist/${name}/README.md"' in workflow
    assert "cp README.md" not in workflow and "LICENSE" not in workflow
    for word in ("git clone", "pip install", "npm ", "License", "Licença", ".venv", "pytest"):
        assert word not in readme, word
    assert "askrgarden-cli" in readme and "add-to-path" in readme and "# AskrGarden (português)" in readme
    assert 'Name: "addtopath"' in iss and "ChangesEnvironment=yes" in iss and "usPostUninstall" in iss
    assert "Flags: unchecked" not in iss.split('Name: "addtopath"')[1].splitlines()[0]  # ticked by default
    assert 'cp packaging/add-to-path.sh "dmg/Add askrgarden-cli to PATH.command"' in workflow
    assert "cp packaging/add-to-path.cmd" in workflow and "cp packaging/add-to-path.sh" in workflow
    with open(os.path.join(ROOT, "packaging", "add-to-path.cmd"), "rb") as f:
        assert b"\r\n" in f.read()  # cmd.exe needs CRLF


def test_add_to_path_sh_adds_and_removes_one_line(tmp_path):
    import shutil

    sh = shutil.which("sh")
    if not sh:
        pytest.skip("no sh")
    app = tmp_path / "app"
    app.mkdir()
    shutil.copy(os.path.join(ROOT, "packaging", "add-to-path.sh"), app)
    (app / "askrgarden-cli").write_text("#!/bin/sh\necho ok\n", newline="\n")
    os.chmod(app / "askrgarden-cli", 0o755)
    home = tmp_path / "home"
    home.mkdir()
    (home / ".bashrc").write_text("keep me", newline="\n")
    env = {**os.environ, "HOME": str(home)}
    for _ in range(2):
        subprocess.run([sh, str(app / "add-to-path.sh")], env=env, check=True, capture_output=True)
    rc = (home / ".bashrc").read_text()
    assert rc.startswith("keep me\n") and rc.count("added by AskrGarden") == 1
    subprocess.run([sh, str(app / "add-to-path.sh"), "--remove"], env=env, check=True, capture_output=True)
    assert (home / ".bashrc").read_text() == "keep me\n"


def test_engine_packages_carry_the_app_version():
    """The Unity Package Manager showed 1.3.0 for AskrGarden 1.5.0: the packages now follow the app's version."""
    import json
    assert json.loads(_read("engine", "unity", "package.json"))["version"] == __version__
    assert f'version="{__version__}"' in _read("engine", "godot", "addons", "askrgarden", "plugin.cfg")
    workflow = _read(".github", "workflows", "release.yml")
    assert "engine/unity/package.json" in workflow and "engine/godot/addons/askrgarden/plugin.cfg" in workflow


def test_apply_writes_the_engine_versions(tmp_path, monkeypatch):
    import json
    import shutil
    for path, _, _ in release.ENGINE_VERSIONS:
        rel = os.path.relpath(path, ROOT)
        os.makedirs(tmp_path / os.path.dirname(rel), exist_ok=True)
        shutil.copyfile(path, tmp_path / rel)
    os.makedirs(tmp_path / "treegen")
    (tmp_path / "treegen" / "__init__.py").write_text('__version__ = "1.0.0"\n', encoding="utf-8")
    (tmp_path / "CHANGELOG.md").write_text(LOG, encoding="utf-8")
    monkeypatch.setattr(release, "INIT", str(tmp_path / "treegen" / "__init__.py"))
    monkeypatch.setattr(release, "CHANGELOG", str(tmp_path / "CHANGELOG.md"))
    monkeypatch.setattr(release, "ENGINE_VERSIONS", tuple(
        (str(tmp_path / os.path.relpath(p, ROOT)), pat, repl) for p, pat, repl in release.ENGINE_VERSIONS))
    release.apply("7.8.9", "2026-12-21")
    pkg = json.loads((tmp_path / "engine" / "unity" / "package.json").read_text(encoding="utf-8"))
    assert pkg["version"] == "7.8.9" and pkg["name"] == "br.dev.sims.askrgarden.forest"
    assert 'version="7.8.9"' in (tmp_path / "engine" / "godot" / "addons" / "askrgarden" / "plugin.cfg").read_text()
