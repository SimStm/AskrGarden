// Turns the Markdown pages (English at the root, Brazilian Portuguese in pt-BR/) into Starlight content under the
// git-ignored src/content/docs/. Adapts headings with {#id}, callouts, code groups and relative links, and points the
// Portuguese pages at the Portuguese screenshots (public/images/ui-pt/<name>.png) when one exists. The first paragraph
// becomes the description of the page, and the numbered list under "TL;DR" its HowTo data for search engines.
// The same file in every Forge app: what belongs to one app is in pages.mjs, which may also export two functions:
// transform(markdown, { id, lang, title, description, head }) changes a page before the rest, and finish(index) runs
// after the last page, with the id, language, title, description and address of all of them.
import fs from 'node:fs';
import path from 'node:path';
import * as own from './pages.mjs';

const { app, pages } = own;
const { site, base } = app;
const output = 'src/content/docs';
const KIND = { info: 'note', tip: 'tip', warning: 'caution', danger: 'danger' };
const plain = (text) => text.replace(/!?\[([^\]]*)\]\([^)]*\)/g, '$1').replace(/`([^`]*)`|<[^>]+>/g, (_, code) => code ?? '').replace(/[*`]/g, '').replace(/\s+/g, ' ').trim();

/** Whole sentences of the first paragraph, at most 160 characters. */
function describe(body) {
  const first = plain(body.split('\n\n').find((p) => p.trim() && !/^\s*([#![|:<-]|\d+\. )/.test(p)) ?? '');
  let out = '';
  for (const s of first.match(/.+?[.!?:](?=\s|$)|.+$/g) ?? []) {
    if ((out + s).length > 160) break;
    out += s;
  }
  return (out || first.slice(0, 157).replace(/\s\S*$/, '') + '…').trim().replace(/:$/, '.');
}
const ld = (data) => ({ tag: 'script', attrs: { type: 'application/ld+json' }, content: JSON.stringify({ '@context': 'https://schema.org', ...data }) });

fs.rmSync(output, { recursive: true, force: true });
const index = [];
for (const locale of ['', 'pt-BR']) {
  const prefix = locale ? 'pt-br/' : '';
  for (const id of pages) {
    const file = id + '.md';
    const source = fs.readFileSync(path.join(locale || '.', file), 'utf8').replaceAll('\r\n', '\n').replace(/^---\n[\s\S]*?\n---\n/, '');
    const title = source.match(/^# (.+)$/m)?.[1];
    if (!title) throw Error('Missing page title in ' + file);
    const raw = source.replace(/^# .+\n/m, '').replace(/^<!--[\s\S]*?-->\n/gm, '');
    const description = describe(raw);
    const steps = raw.split(/^## TL;DR$/m)[1]?.split(/^## /m)[0].match(/^\d+\. .+$/gm);
    const head = steps ? [ld({ '@type': 'HowTo', name: title, description, inLanguage: locale || 'en', step: steps.map((s, i) => ({ '@type': 'HowToStep', position: i + 1, text: plain(s.replace(/^\d+\. /, '')) })) })] : [];
    const lang = locale ? 'pt' : 'en';
    const body = (own.transform?.(raw, { id, lang, title, description, head }) ?? raw)
      // A code group is shown as one labelled block after another.
      .replace(/^::: code-group\s*\n([\s\S]*?)^:::\s*$/gm, (_, blocks) => blocks.replace(/^(```\w+) \[(.+)\]$/gm, '**$2**\n\n$1'))
      .replace(/^::: (info|tip|warning|danger)(?: (.+))?$/gm, (_, kind, label) => ':::' + KIND[kind] + (label ? '[' + label + ']' : ''))
      .replace(/^(##+ .+?) \{#([^}]+)\}$/gm, (_, h, anchor) => '<a id="' + anchor + '"></a>\n\n' + h)
      .replace(/\]\(([^)\s]+)\)/g, (match, link) => {
        if (/^(?:#|[a-z]+:|\/\/)/i.test(link)) return match;
        if (link.startsWith('/')) {
          const pt = link.replace('/images/ui/', '/images/ui-pt/');
          return '](' + base + (locale && pt !== link && fs.existsSync(path.join('public', pt)) ? pt : link).slice(1) + ')';
        }
        const [target, hash] = link.split('#');
        const route = path.posix.resolve('/', path.posix.dirname(file), target)
          .replace(/\.md$/, '').replace(/\/index$/, '/').replace(/^\//, '').replace(/([^/])$/, '$1/');
        return '](' + base + prefix + route + (hash ? '#' + hash : '') + ')';
      })
      .replace(/<video ([^>]*)src="\/videos\//g, '<video $1src="' + base + 'videos/');
    const dest = path.join(output, prefix, file);
    fs.mkdirSync(path.dirname(dest), { recursive: true });
    fs.writeFileSync(dest, '---\n' + JSON.stringify({ title, description, head }) + '\n---\n' + body);
    index.push({ id, lang, title, description, url: site + base + prefix + id.replace(/(^|\/)index$/, '$1').replace(/([^/])$/, '$1/') });
  }
}
own.finish?.(index);
console.log('prepare: ' + pages.length + ' pages in each language');
