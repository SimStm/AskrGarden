# AskrGarden

**Plant a graph. Grow a tree.** AskrGarden builds 3D trees, bushes and grass for game engines and renders from a
graph of nodes (trunk, branches, leaves, materials) and exports them with LODs, wind data, PBR textures and an
optional impostor.

*Português mais abaixo.*

## What is in this folder

| File | What it is |
| --- | --- |
| `askrgarden` (`askrgarden.exe` on Windows) | The editor: double-click it. It opens in its own window and stops when you close it. |
| `askrgarden-cli` (`askrgarden-cli.exe`) | The same tool on the command line, for scripts, batches and AI agents. |
| `add-to-path.cmd` (Windows) / `add-to-path.sh` (macOS, Linux) | Puts `askrgarden-cli` on your PATH, so any terminal can run it. |
| `_internal/` | Files both programs need. Keep it next to them. |

Nothing is installed: the folder can live anywhere, and deleting it removes the program. Your trees, exports and
settings live outside it, so a new version can simply replace this folder.

## First start

- **Windows**: SmartScreen may say the app is unrecognised (it is not signed). Choose *More info* > *Run anyway*.
- **macOS**: right-click `askrgarden` > *Open* the first time, then *Open* again in the dialog.
- **Linux**: run `./askrgarden`. The window uses Edge, Chrome or Chromium when one is installed, otherwise your
  browser.

## The command line on the PATH

- **Windows**: double-click `add-to-path.cmd` (or run `add-to-path.cmd /remove` to undo). It changes only your
  user's PATH. The Windows installer has the same option, ticked by default.
- **macOS and Linux**: run `./add-to-path.sh` in a terminal (`./add-to-path.sh --remove` to undo). It adds one line
  to your shell start-up file. The macOS disk image has the same script as *Add askrgarden-cli to PATH.command*.

Then open a new terminal and run `askrgarden-cli --version`. Run the script again if you move the folder.

## Using the editor

1. **Open or start a tree** (`Ctrl+O`): your saved trees, the examples, and the **Templates** tab with presets and
   a library of 41 species.
2. **Change the graph**: select a node (Trunk, Branches, Leaves, PBR material...) and edit its fields in
   *Properties*; each field has a help button. Numbers can be constant, random (±) or follow a curve along the
   branch. The 3D preview updates as you go; check the LODs, the wind channels and the impostor there.
3. **Save** (`Ctrl+S`) into your library folder (`Documents/AskrGarden` by default; change it in *Preferences >
   Files*).
4. **Export** (`Ctrl+E`): GLB/glTF, FBX, OBJ or USD, with textures (separate or as one atlas), vegetation cards and
   the impostor. *Copy CLI* gives the same export as a command.

*Ctrl+K* finds any command; *F1* lists the shortcuts. *File > Install engine support* copies the shaders and
importers for **Unity**, **Godot** or **Unreal** into your engine project.

The editor works offline. The only thing that ever leaves your computer is *Help > Leave your feedback*, and only
when you press *Send*.

## Command line

```
askrgarden-cli new oak.treegen.json --preset broadleaf --seed 7   # a new project from a preset
askrgarden-cli validate oak.treegen.json                          # errors and warnings
askrgarden-cli export oak.treegen.json -f glb,fbx -o out/oak      # glb, gltf, fbx, obj, usda; --all-formats
askrgarden-cli export oak.treegen.json --impostor --atlas         # with the impostor and one texture atlas
askrgarden-cli pack oak.treegen.json                              # oak.treegenz: the project and every file it uses
askrgarden-cli engine-package unity D:/MyGame                     # Unity support (also godot, unreal; --zip)
askrgarden-cli --help                                             # all commands; <command> --help for each one
```

## AI agents (MCP)

`askrgarden-cli mcp --root <folder>` runs an MCP server on stdin / stdout, with tools to create and edit trees,
validate, build, preview, export and install engine packages. Point your agent's MCP configuration at the full path
of `askrgarden-cli` with the arguments `mcp --root <folder>`. It reads and writes only that folder, your library
folder and each `--allow <folder>`.

## Good to know

- Meters, +Y up; trees grow from the origin. Every export also writes `<name>_export.json` with the files, LODs,
  materials and what each vertex channel means.
- Plain viewers multiply the colour by the vertex colours, where the wind data lives: turn *wind data* off in the
  Tree output node for a render.
- Unity: export **FBX** with the impostor and install the Unity support package: the importer builds the materials,
  the LOD Group and a prefab.

---

# AskrGarden (português)

**Plante um grafo. Cultive uma árvore.** O AskrGarden cria árvores, arbustos e grama em 3D para engines de jogos e
render a partir de um grafo de nodes (tronco, galhos, folhas, materiais) e exporta com LODs, dados de vento,
texturas PBR e um impostor opcional.

## O que tem nesta pasta

| Arquivo | O que é |
| --- | --- |
| `askrgarden` (`askrgarden.exe` no Windows) | O editor: dê dois cliques. Ele abre numa janela própria e fecha junto com ela. |
| `askrgarden-cli` (`askrgarden-cli.exe`) | A mesma ferramenta na linha de comando, para scripts, lotes e agentes de IA. |
| `add-to-path.cmd` (Windows) / `add-to-path.sh` (macOS, Linux) | Coloca o `askrgarden-cli` no PATH, para qualquer terminal rodá-lo. |
| `_internal/` | Arquivos de que os dois programas precisam. Deixe junto deles. |

Nada é instalado: a pasta pode ficar onde você quiser, e apagá-la remove o programa. Suas árvores, exportações e
configurações ficam fora dela, então uma versão nova pode simplesmente substituir esta pasta.

## Primeira vez

- **Windows**: o SmartScreen pode dizer que o app não é reconhecido (ele não é assinado). Escolha *Mais informações*
  > *Executar assim mesmo*.
- **macOS**: clique com o botão direito em `askrgarden` > *Abrir* na primeira vez, e *Abrir* de novo no aviso.
- **Linux**: rode `./askrgarden`. A janela usa o Edge, o Chrome ou o Chromium quando há um instalado; senão, o seu
  navegador.

## A linha de comando no PATH

- **Windows**: dê dois cliques em `add-to-path.cmd` (ou rode `add-to-path.cmd /remove` para desfazer). Ele muda só o
  PATH do seu usuário. O instalador do Windows tem a mesma opção, já marcada.
- **macOS e Linux**: rode `./add-to-path.sh` num terminal (`./add-to-path.sh --remove` para desfazer). Ele acrescenta
  uma linha no arquivo de início do seu shell. A imagem de disco do macOS traz o mesmo script como *Add
  askrgarden-cli to PATH.command*.

Depois abra um terminal novo e rode `askrgarden-cli --version`. Rode o script de novo se mudar a pasta de lugar.

## Usando o editor

1. **Abra ou comece uma árvore** (`Ctrl+O`): suas árvores salvas, os exemplos e a aba **Modelos**, com presets e uma
   biblioteca de 41 espécies.
2. **Mude o grafo**: selecione um node (Tronco, Galhos, Folhas, Material PBR...) e edite os campos em
   *Propriedades*; cada campo tem um botão de ajuda. Números podem ser constantes, aleatórios (±) ou seguir uma
   curva ao longo do galho. A prévia 3D se atualiza na hora; confira ali os LODs, os canais de vento e o impostor.
3. **Salve** (`Ctrl+S`) na sua pasta da biblioteca (`Documentos/AskrGarden` por padrão; mude em *Preferências >
   Arquivos*).
4. **Exporte** (`Ctrl+E`): GLB/glTF, FBX, OBJ ou USD, com texturas (separadas ou num atlas só), cards de vegetação e
   o impostor. *Copiar CLI* dá a mesma exportação como um comando.

*Ctrl+K* acha qualquer comando; *F1* lista os atalhos. *Arquivo > Instalar suporte para engines* copia os shaders e os
importadores para **Unity**, **Godot** ou **Unreal** no projeto da sua engine.

O editor funciona sem internet. A única coisa que sai do seu computador é *Ajuda > Deixe seu Feedback*, e só quando
você clica em *Enviar*.

## Linha de comando

Os mesmos comandos da seção *Command line* acima; `askrgarden-cli --help` lista todos, e `askrgarden-cli <comando>
--help` explica cada um.

## Agentes de IA (MCP)

`askrgarden-cli mcp --root <pasta>` roda um servidor MCP pela entrada e saída padrão, com ferramentas para criar e
editar árvores, validar, construir, ver a prévia, exportar e instalar os pacotes das engines. Aponte a configuração
MCP do seu agente para o caminho completo do `askrgarden-cli` com os argumentos `mcp --root <pasta>`. Ele só lê e
escreve nessa pasta, na pasta da sua biblioteca e em cada `--allow <pasta>`.

## Bom saber

- Metros, +Y para cima; as árvores crescem a partir da origem. Toda exportação também grava `<nome>_export.json`
  com os arquivos, os LODs, os materiais e o que cada canal de vértice significa.
- Visualizadores simples multiplicam a cor pelas cores de vértice, onde ficam os dados de vento: desligue *wind
  data* no node Tree output para um render.
- Unity: exporte **FBX** com o impostor e instale o pacote de suporte do Unity: o importador monta os materiais, o
  LOD Group e um prefab.
