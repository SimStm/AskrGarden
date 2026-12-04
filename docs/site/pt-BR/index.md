---
layout: home

hero:
  name: AskrGarden
  text: Plant a graph. Grow a tree.
  tagline: Um gerador de árvores por nodes para engines de jogos e render. Monte uma árvore com nodes, veja em 3D e exporte com texturas, LODs, dados de vento e impostor.
  image:
    light: /brand/askrgarden-logo.png
    dark: /brand/askrgarden-logo-dark.png
    alt: AskrGarden
  actions:
    - theme: brand
      text: Começar
      link: /pt-BR/guide/
    - theme: alt
      text: Sua primeira árvore
      link: /pt-BR/guide/first-tree
    - theme: alt
      text: Referência de nodes
      link: /pt-BR/reference/nodes

features:
  - title: Uma árvore é um grafo
    details: Tronco, níveis de galhos, folhas, malhas e materiais são nodes. Mude um valor e só o que depende dele é gerado de novo.
    link: /pt-BR/building/graph
  - title: Mesmo arquivo, mesma árvore
    details: Um projeto é um único arquivo JSON legível. O editor e a linha de comando usam o mesmo núcleo, então uma exportação de qualquer um grava os mesmos bytes.
    link: /pt-BR/reference/file-format
  - title: Pronto para engines
    details: GLB/glTF, FBX, OBJ e USD, com texturas PBR, uma cadeia de LODs gerada a partir do esqueleto, dados de vento em canais de vértice padrão e um impostor octaédrico.
    link: /pt-BR/export/
  - title: Texturas que encaixam
    details: Aponte um material para um conjunto de texturas do PBrokkR (PBRGenerator) ou para um .pbrpack e todos os slots são preenchidos, com o espaço de cor e a convenção de normais corretos.
    link: /pt-BR/building/texture-packs
---
