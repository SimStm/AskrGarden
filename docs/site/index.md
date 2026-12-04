---
layout: home

hero:
  name: AskrGarden
  text: Plant a graph. Grow a tree.
  tagline: A node-based tree generator for game engines and render. Build a tree from nodes, see it in 3D, and export it with its textures, LODs, wind data and impostor.
  image:
    light: /brand/askrgarden-logo.png
    dark: /brand/askrgarden-logo-dark.png
    alt: AskrGarden
  actions:
    - theme: brand
      text: Get started
      link: /guide/
    - theme: alt
      text: Your first tree
      link: /guide/first-tree
    - theme: alt
      text: Node reference
      link: /reference/nodes

features:
  - title: A tree is a graph
    details: Trunk, branch levels, leaves, meshers and materials are nodes. Change one value and only what depends on it is rebuilt.
    link: /building/graph
  - title: Same file, same tree
    details: A project is one readable JSON file. The editor and the command line run the same core, so an export from either writes the same bytes.
    link: /reference/file-format
  - title: Ready for engines
    details: GLB/glTF, FBX, OBJ and USD, with PBR textures, an LOD chain built from the skeleton, wind data in standard vertex channels and an octahedral impostor.
    link: /export/
  - title: Textures that fit
    details: Point a material at a PBrokkR (PBRGenerator) texture set or a .pbrpack and every slot is filled, with the right colour space and normal convention.
    link: /building/texture-packs
---
