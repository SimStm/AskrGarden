// Chrome strings only. Node and parameter labels/help come from /api/nodes (knowledge/product/web-editor.md).
import type { Lang, Text } from "./types";

const STRINGS = {
  open: { pt: "Abrir", en: "Open" },
  new: { pt: "Novo", en: "New" },
  save: { pt: "Salvar", en: "Save" },
  saveAs: { pt: "Salvar como", en: "Save as" },
  export: { pt: "Exportar", en: "Export" },
  copyCli: { pt: "Copiar CLI", en: "Copy CLI" },
  copied: { pt: "Copiado", en: "Copied" },
  seed: { pt: "Semente", en: "Seed" },
  library: { pt: "Nodes", en: "Nodes" },
  search: { pt: "Buscar…", en: "Search…" },
  inspector: { pt: "Propriedades", en: "Properties" },
  noSelection: { pt: "Selecione um node para editar.", en: "Select a node to edit it." },
  reroll: { pt: "Sortear de novo", en: "Re-roll" },
  delete: { pt: "Apagar", en: "Delete" },
  building: { pt: "Gerando…", en: "Building…" },
  ready: { pt: "Pronto", en: "Ready" },
  errors: { pt: "Erros", en: "Errors" },
  warnings: { pt: "Avisos", en: "Warnings" },
  wireframe: { pt: "Aramado", en: "Wireframe" },
  skeleton: { pt: "Esqueleto", en: "Skeleton" },
  vertexData: { pt: "Dados de vértice (vento)", en: "Vertex data (wind)" },
  shaded: { pt: "Sombreado", en: "Shaded" },
  baking: { pt: "Gerando impostor…", en: "Baking impostor…" },
  impostor: { pt: "Impostor", en: "Impostor" },
  impBlend: { pt: "Misturar 3 vistas", en: "Blend 3 views" },
  impParallax: { pt: "Paralaxe", en: "Parallax" },
  impFrames: { pt: "Ver vistas", en: "Show views" },
  impCompare: { pt: "Lado a lado", en: "Side by side" },
  phase: { pt: "fase", en: "phase" },
  bend: { pt: "dobra", en: "bend" },
  vertices: { pt: "vértices", en: "vertices" },
  triangles: { pt: "triângulos", en: "triangles" },
  stems: { pt: "caules", en: "stems" },
  leaves: { pt: "folhas", en: "leaves" },
  constant: { pt: "Fixo", en: "Constant" },
  withVariance: { pt: "± variação", en: "± variance" },
  curve: { pt: "Curva", en: "Curve" },
  variance: { pt: "Variação", en: "Variance" },
  domain: { pt: "Ao longo de", en: "Along" },
  none: { pt: "(nenhum)", en: "(none)" },
  colorSpace: { pt: "Espaço de cor", en: "Colour space" },
  channel: { pt: "Canal", en: "Channel" },
  convention: { pt: "Convenção", en: "Convention" },
  invert: { pt: "Inverter", en: "Invert" },
  formats: { pt: "Formatos", en: "Formats" },
  folder: { pt: "Pasta (vazio = out/exports/<nome>)", en: "Folder (empty = out/exports/<name>)" },
  exported: { pt: "Arquivos gravados", en: "Files written" },
  close: { pt: "Fechar", en: "Close" },
  projectPath: { pt: "Caminho do projeto (.treegen.json)", en: "Project path (.treegen.json)" },
  unsaved: { pt: "não salvo", en: "unsaved" },
  curveHelp: {
    pt: "Arraste os pontos; duplo clique adiciona; botão direito remove.",
    en: "Drag points; double-click adds; right-click removes.",
  },
  groups: {
    main: { pt: "Principal", en: "Main" },
    advanced: { pt: "Avançado", en: "Advanced" },
    textures: { pt: "Texturas", en: "Textures" },
    lod: { pt: "LODs", en: "LODs" },
    engine: { pt: "Engine", en: "Engine" },
    impostor: { pt: "Impostor", en: "Impostor" },
    "multi-stem": { pt: "Vários troncos", en: "Several stems" },
  } as Record<string, Text>,
  categories: {
    generators: { pt: "Geradores", en: "Generators" },
    modifiers: { pt: "Modificadores", en: "Modifiers" },
    foliage: { pt: "Folhagem", en: "Foliage" },
    meshers: { pt: "Malhas", en: "Meshers" },
    materials: { pt: "Materiais", en: "Materials" },
    output: { pt: "Saída", en: "Output" },
  } as Record<string, Text>,
  domains: {
    along_parent: { pt: "pai", en: "parent" },
    along_stem: { pt: "caule", en: "stem" },
    level: { pt: "nível", en: "level" },
  } as Record<string, Text>,
};

type Key = Exclude<keyof typeof STRINGS, "groups" | "categories" | "domains">;

export function t(lang: Lang, key: Key): string {
  return (STRINGS[key] as Text)[lang];
}

export function tr(lang: Lang, text: Text | undefined, fallback = ""): string {
  return text ? text[lang] || text.en : fallback;
}

export function group(lang: Lang, g: string): string {
  return tr(lang, STRINGS.groups[g], g);
}

export function category(lang: Lang, c: string): string {
  return tr(lang, STRINGS.categories[c], c);
}

export function domain(lang: Lang, d: string): string {
  return tr(lang, STRINGS.domains[d], d);
}

/** Port colours by value type (also used by the edge stroke). */
export const TYPE_COLORS: Record<string, string> = {
  skeleton: "#c9915a",
  foliage: "#6fbf4a",
  volume: "#8f7fd6",
  mesh: "#4fa3d9",
  material: "#d9c24f",
};
