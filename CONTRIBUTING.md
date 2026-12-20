# Contributing to AskrGarden

Discuss new features in an issue before coding. Describe the user problem, a small example,
alternatives and compatibility with existing projects. Maintainers may decline changes that add
maintenance cost or conflict with the product direction, even when tests pass.

Fork the repository, branch from main and follow the source setup in [README](README.md).
Run the checks in [the PR workflow](.github/workflows/checks.yml) and follow [AGENTS.md](AGENTS.md).
Open one focused pull request. Include regression tests and the origin and license of new assets.
Do not add generated builds, credentials or personal paths.

## Required for every pull request

Attach screenshots, a video or both showing the result, including for changes without a UI.
A capture of a relevant test run or command output works for non-visual changes.
Provide reproducible steps with prerequisites, inputs, commands or actions and expected results.
Redact sensitive information before uploading evidence.

## Contribution terms

You retain copyright in your contribution. By submitting it you agree to license it under
the license of the files you change. Submit only work you have the right to share.
The maintainer reviews design, compatibility and test results before merging.

The engine integrations under `engine/` are separately licensed under MIT. Keep the copyright and license notice with copies. See [engine/LICENSE.md](engine/LICENSE.md).
