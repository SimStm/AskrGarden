import { defineConfig } from 'astro/config';
import starlight from '@astrojs/starlight';

const group = (label, pt, directory) => ({
  label, translations: { 'pt-BR': pt }, items: [{ autogenerate: { directory } }],
});

export default defineConfig({
  site: 'https://forge.sims.dev.br',
  base: '/askrgarden/docs/',
  trailingSlash: 'always',
  integrations: [starlight({
    title: 'AskrGarden',
    favicon: '/brand/askrgarden-icon.png',
    defaultLocale: 'root',
    locales: {
      root: { label: 'English', lang: 'en' },
      'pt-br': { label: 'Português (Brasil)', lang: 'pt-BR' },
    },
    sidebar: [
      { slug: '' }, { slug: 'desktop' },
      group('Getting started', 'Primeiros passos', 'guide'),
      group('Tutorials', 'Tutoriais', 'tutorials'),
      group('Building trees', 'Construindo árvores', 'building'),
      group('Export', 'Exportação', 'export'),
      group('Engines', 'Engines', 'engines'),
      group('MCP', 'MCP', 'mcp'),
      group('Reference', 'Referência', 'reference'),
      { slug: 'limitations' },
    ],
  })],
});
