---
type: Change
title: AskrGarden open source preparation
---
Use https://github.com/SimStm/AskrGarden for source, support and downloads. Preserve local paths and published tags.
Include GPLv3 and the corresponding source location in desktop bundles. Review incoming
changes with CODEOWNERS and a read-only pull request workflow. Configure branch rules
and private reporting separately on GitHub before accepting public contributions.
See [contribution policy](../../../../CONTRIBUTING.md).

## Before accepting external contributions

1. Confirm the final source revision and its license notices. Audit untracked files before staging.
2. Run both pull request jobs on a controlled change. Confirm that the GitHub account named
   in CODEOWNERS has write access. Enable private vulnerability reporting.
3. Require a pull request, code owner review, dismissal of stale approvals, resolved conversations
   and passing verify and documentation checks for main. Restrict write access to maintainers.
4. Check the owner and release paths first. A sole owner cannot approve their own PR. The current
   manual release workflow pushes a version commit directly to main. If direct pushes are prohibited,
   migrate the version bump to a reviewed PR before enabling that rule. Do not grant a blanket
   bypass to all Actions workflows.
5. Match public binaries to the exact source tag. Older releases predate the new license files.
   Rebuild and verify the new release before advertising it on Forge.

## Local verification

Astro Starlight builds both English and Brazilian Portuguese pages from Markdown. Windows PyInstaller
build and CLI version check passed. macOS and Linux installer validation and remote CI remain pending.

Every PR must include visual evidence and reproducible test instructions. Reviewers check both manually.
