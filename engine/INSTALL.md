# Install a tagged AskrGarden integration

Find the desired tag on [GitHub Releases](https://github.com/SimStm/AskrGarden/releases).
Use the same version as the exporter. Only releases built with the engine archive step have
separate ZIPs. Check the ZIP against SHA256SUMS.txt before extracting.

## Unity 6

Install Git, restart Unity and open Window → Package Manager → + → Install package from git URL.
Use the URL below for the default branch.

```text
https://github.com/SimStm/AskrGarden.git?path=/engine/unity
```

For a reproducible install append #vX.Y.Z, replacing vX.Y.Z with an existing tag containing
engine/unity/package.json. To upgrade, change the tag in the br.dev.sims.askrgarden.forest dependency
in Packages/manifest.json, let Unity resolve it and review both the manifest and packages-lock.json.
Up to 1.7.0 the package was called com.askrgarden.unity: remove that one first, Unity does not accept both.
An embedded copy takes precedence. Back up local edits and move that copy out of Packages before switching.
See the [Unity guide](unity/README.md) for render pipelines and imports.

## Godot 4.3+ and Unreal Engine 5

Choose **one** ZIP below. Replace both occurrences of X.Y.Z with the same release number.

- Godot — https://github.com/SimStm/AskrGarden/releases/download/vX.Y.Z/AskrGarden-Godot-X.Y.Z.zip
- Unreal — https://github.com/SimStm/AskrGarden/releases/download/vX.Y.Z/AskrGarden-Unreal-X.Y.Z.zip

Close the editor. Back up any existing integration outside your project, then extract at the project
root. For updates replace the old integration directory so obsolete files cannot linger.

- Godot should now have addons/askrgarden/plugin.cfg. Enable AskrGarden in Project Settings → Plugins.
  Follow [shader and import setup](godot/README.md).
- Unreal should have Plugins/AskrGarden/askr_build_materials.py. Enable Python Editor Script Plugin,
  then follow [material setup](unreal/README.md). These are editor scripts and shaders, not a native plugin.

For a Git checkout instead, clone the exact tag outside your game:

```sh
git clone --depth 1 --branch vX.Y.Z https://github.com/SimStm/AskrGarden.git
```

Copy engine/godot/addons/askrgarden to addons/askrgarden or engine/unreal to Plugins/AskrGarden.
Repeat with a new checkout to upgrade. Keep the previous tag for rollback.
Test imports and wind in a disposable project before updating production scenes.

The engine integrations under `engine/` are separately licensed under MIT. Keep the copyright and license notice with copies. See [LICENSE.md](LICENSE.md).
