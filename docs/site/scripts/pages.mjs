// The pages of the site, in reading order: the sidebar, the build and the check read this list. "groups" may have
// groups of their own. The titles come from the page itself.
export const app = { name: 'AskrGarden', site: 'https://forge.sims.dev.br', base: '/askrgarden/docs/' };

export const groups = [
  { label: 'Getting started', pt: 'Primeiros passos', pages: ['guide/index', 'desktop', 'guide/install', 'guide/first-tree', 'guide/editor-tour', 'guide/dock-and-layouts', 'guide/library', 'guide/files'] },
  { label: 'Tutorials', pt: 'Tutoriais', pages: ['tutorials/1-autumn-oak', 'tutorials/2-far-forest', 'tutorials/3-import-spm', 'tutorials/4-growth-stages', 'tutorials/5-shape-by-hand', 'tutorials/6-falling-tree'] },
  { label: 'Building trees', pt: 'Construindo árvores', pages: ['building/graph', 'building/trunk-and-branches', 'building/crown-shapes', 'building/modifiers', 'building/hand-editing', 'building/leaves', 'building/seasons', 'building/materials', 'building/texture-packs', 'building/lods-and-wind', 'building/impostors'] },
  { label: 'Nodes', pt: 'Nodes', pages: ['nodes/index', 'nodes/trunk', 'nodes/branches', 'nodes/space-colonization', 'nodes/lsystem', 'nodes/volume-shape', 'nodes/bend', 'nodes/prune', 'nodes/radius-rule', 'nodes/wobble', 'nodes/stem-fork', 'nodes/age', 'nodes/force', 'nodes/leaves', 'nodes/fronds', 'nodes/fins', 'nodes/decals', 'nodes/bark-mesher', 'nodes/leaf-mesher', 'nodes/mesh-input', 'nodes/cap', 'nodes/knots', 'nodes/pbr-material', 'nodes/tree-output'] },
  { label: 'Export', pt: 'Exportação', pages: ['export/index', 'export/dialog', 'export/variants', 'export/atlas-and-cards', 'export/bones', 'export/manifest'] },
  { label: 'Engines', pt: 'Engines', pages: ['engines/shaders', 'engines/unity', 'engines/unity-package', 'engines/unity-impostors', 'engines/godot', 'engines/unreal'] },
  { label: 'MCP', pt: 'MCP', pages: ['mcp/index', 'mcp/claude', 'mcp/codex', 'mcp/cursor', 'mcp/opencode', 'mcp/antigravity', 'mcp/generic', 'mcp/tools'] },
  { label: 'Reference', pt: 'Referência', pages: ['reference/nodes', 'reference/cli', 'reference/file-format', 'limitations'] },
];

export const pages = ['index', ...groups.flatMap((g) => g.pages)];

// What a page does not need. Everything else is an error: see docs/site/README.md.
export const exempt = {
  // Long lists written by the scripts of the repository.
  generated: ['mcp/tools', 'reference/cli', 'reference/nodes'],
  // A setting per row: "How to use" instead of "Troubleshooting".
  reference: pages.filter((id) => id.startsWith('nodes/') && id !== 'nodes/index'),
  noTroubleshooting: ['index', 'guide/index', 'limitations', 'nodes/index'],
  noRelated: ['index'],
  // Pages to bring to the style. Remove each one from here when it is done.
  pending: ['building/impostors', 'engines/shaders', 'engines/unity-impostors', 'engines/unity-package', 'export/dialog', 'export/manifest', 'export/variants', 'limitations', 'tutorials/2-far-forest'],
};
