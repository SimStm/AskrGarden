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
