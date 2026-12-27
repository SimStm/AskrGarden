// Fails when a page breaks the documentation style or the two languages differ. The English pages (site root) and the
// Brazilian Portuguese ones (pt-BR/) must be the same files with the same headings, code blocks, steps, table rows and
// images. Every page opens with an introduction and "## TL;DR" (a numbered list of 3 to 7 steps); a guide ends with
// "Troubleshooting" and "Related"; a reference page has "How to use" and "Related". Also fails on a page missing from
// pages.mjs and on a broken link, anchor or picture.
// The same file in every Forge app: the exceptions of one app are in pages.mjs.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { pages as listed, exempt } from './pages.mjs';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const SKIP = new Set(['src', '.astro', 'dist', 'node_modules', '.vitepress', 'public', 'scripts', 'pt-BR']);
const WORDS = {
    en: { use: 'How to use', wrong: 'Troubleshooting', related: 'Related', table: /^\| What you see \| Why \| Fix \|$/m },
    pt: { use: 'Como usar', wrong: 'Solução de problemas', related: 'Relacionados', table: /^\| O que você vê \| Por quê \| Solução \|$/m },
};

function pages(dir, rel = '') {
    const out = [];
    for (const e of fs.readdirSync(dir, { withFileTypes: true })) {
        if (e.isDirectory()) {
            if (!rel && SKIP.has(e.name)) continue;
            out.push(...pages(path.join(dir, e.name), path.join(rel, e.name)));
        } else if (e.name.endsWith('.md') && !(rel === '' && e.name === 'README.md')) {
            out.push(path.join(rel, e.name).replaceAll('\\', '/'));
        }
    }
    return out.sort();
}

/** The text without the code blocks, and how many there were. */
function prose(text) {
    let code = 0;
    const body = text.replaceAll('\r\n', '\n').replace(/^( *)(`{3}|~~~)[\s\S]*?^\1\2\s*$/gm, () => (code++, ''));
    return { body, code };
}

function shape({ body, code }) {
    const s = { h2: 0, h3: 0, code, steps: 0, rows: 0, images: [] };
    for (const line of body.split('\n')) {
        if (/^## /.test(line)) s.h2++;
        if (/^### /.test(line)) s.h3++;
        if (/^\d+\. /.test(line)) s.steps++;
        if (/^\|/.test(line)) s.rows++;
        for (const m of line.matchAll(/!\[[^\]]*\]\(([^)\s]+)/g)) s.images.push(m[1].replace(/-(en|pt)(\.\w+)$/, '$2'));     // a picture may have one file per language
    }
    return s;
}

/** What the page misses from the documentation style. */
function style(id, lang, body) {
    const w = WORDS[lang];
    const out = [];
    const [intro, ...parts] = body.replace(/^---\n[\s\S]*?\n---\n/, '').split(/^## /m);
    const heads = parts.map((p) => p.split('\n')[0].replace(/ \{#[^}]+\}$/, '').trim());
    if (!intro.replace(/^# .+$/m, '').trim()) out.push('no introduction before the TL;DR');
    if (heads[0] !== 'TL;DR') out.push('"## TL;DR" is not the first section');
    else {
        const steps = parts[0].match(/^\d+\. /gm)?.length ?? 0;
        if (steps < 3 || steps > 7) out.push(`the TL;DR has ${steps} numbered steps (3 to 7)`);
    }
    const reference = exempt.reference.includes(id);
    if (reference && !heads.includes(w.use)) out.push(`no "## ${w.use}"`);
    if (!exempt.noRelated.includes(id) && heads.at(-1) !== w.related) out.push(`"## ${w.related}" is not the last section`);
    if (!reference && !exempt.noTroubleshooting.includes(id)) {
        const at = heads.indexOf(w.wrong);
        if (at < 0) out.push(`no "## ${w.wrong}"`);
        else if (!w.table.test(parts[at])) out.push(`"## ${w.wrong}" has no table with the three standard columns`);
    }
    return out;
}

const slug = (h) => h.replace(/`|\*\*|\[|\]\([^)]*\)/g, '').trim().toLowerCase().replace(/[^\p{L}\p{N}\s_-]/gu, '').replace(/\s/g, '-');
const anchors = (body) => new Set([...body.matchAll(/^#{2,4} (.+?)(?: \{#([^}]+)\})?$/gm)].flatMap((m) => [m[2], slug(m[1])]).filter(Boolean));

const en = pages(root);
const ptDir = path.join(root, 'pt-BR');
const pt = fs.existsSync(ptDir) ? pages(ptDir) : [];
const problems = [];
const pending = [];
for (const f of en) if (!pt.includes(f)) problems.push(`missing pt-BR/${f}`);
for (const f of pt) if (!en.includes(f)) problems.push(`pt-BR/${f} has no English page`);
for (const f of en) if (!listed.includes(f.slice(0, -3))) problems.push(`${f} is not in scripts/pages.mjs`);
for (const f of listed) if (!en.includes(f + '.md')) problems.push(`scripts/pages.mjs lists ${f}, which does not exist`);
const read = (dir, files) => new Map(files.map((f) => [f, prose(fs.readFileSync(path.join(dir, f), 'utf8'))]));
const texts = { en: read(root, en), pt: read(ptDir, pt) };
for (const f of en.filter((x) => pt.includes(x))) {
    const a = shape(texts.en.get(f));
    const b = shape(texts.pt.get(f));
    for (const k of ['h2', 'h3', 'code', 'steps', 'rows']) if (a[k] !== b[k]) problems.push(`${f}: ${k} ${a[k]} (en) vs ${b[k]} (pt-BR)`);
    if (a.images.join('|') !== b.images.join('|')) problems.push(`${f}: images differ between en and pt-BR`);
}
for (const [lang, map] of Object.entries(texts)) {
    for (const [f, { body }] of map) {
        const id = f.slice(0, -3);
        const where = (lang === 'pt' ? 'pt-BR/' : '') + f;
        if (!exempt.generated.includes(id)) for (const p of style(id, lang, body)) (exempt.pending.includes(id) ? pending : problems).push(`${where}: ${p}`);
        for (const [, link] of body.matchAll(/\]\(([^)\s]+)\)/g)) {
            if (/^([a-z]+:|\/\/)/i.test(link)) continue;
            if (link.startsWith('/')) {
                if (!fs.existsSync(path.join(root, 'public', link))) problems.push(`${where}: missing file ${link} (a link to a page is relative)`);
                continue;
            }
            const [target, anchor] = link.split('#');
            const to = target ? path.posix.join(path.posix.dirname(f), target) : f;
            const page = [to, to + '.md', path.posix.join(to, 'index.md')].find((x) => map.has(x));
            if (!page) problems.push(`${where}: broken link ${link}`);
            else if (anchor && !anchors(map.get(page).body).has(anchor)) problems.push(`${where}: no anchor ${link}`);
        }
    }
}
if (pending.length) console.warn(`check-locales: ${pending.length} pending item(s), in pages listed as pending\n  ` + pending.join('\n  '));
if (problems.length) {
    console.error(`check-locales: ${problems.length} problem(s)\n  ` + problems.join('\n  '));
    process.exit(1);
}
console.log(`check-locales: ${en.length} pages in both languages, same structure and in the documentation style`);
