// Fails when the English pages (site root) and the Brazilian Portuguese pages (pt-BR/) differ:
// the same files must exist in both, with the same number of headings per level, code blocks and images.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const SKIP = new Set(['src', '.astro', 'dist', 'node_modules', '.vitepress', 'public', 'scripts', 'pt-BR']);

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

function shape(file) {
    const text = fs.readFileSync(file, 'utf8');
    let fence = false;
    const s = { h2: 0, h3: 0, code: 0, images: [] };
    for (const line of text.split('\n')) {
        if (/^\s*```/.test(line)) {
            if (!fence) s.code++;
            fence = !fence;
            continue;
        }
        if (fence) continue;
        if (/^## /.test(line)) s.h2++;
        if (/^### /.test(line)) s.h3++;
        for (const m of line.matchAll(/!\[[^\]]*\]\(([^)\s]+)/g)) s.images.push(m[1]);
    }
    return s;
}

const en = pages(root);
const ptDir = path.join(root, 'pt-BR');
const pt = fs.existsSync(ptDir) ? pages(ptDir) : [];
const problems = [];
for (const f of en) if (!pt.includes(f)) problems.push(`missing pt-BR/${f}`);
for (const f of pt) if (!en.includes(f)) problems.push(`pt-BR/${f} has no English page`);
for (const f of en.filter((x) => pt.includes(x))) {
    const a = shape(path.join(root, f));
    const b = shape(path.join(ptDir, f));
    for (const k of ['h2', 'h3', 'code']) if (a[k] !== b[k]) problems.push(`${f}: ${k} ${a[k]} (en) vs ${b[k]} (pt-BR)`);
    if (a.images.join('|') !== b.images.join('|')) problems.push(`${f}: images differ between en and pt-BR`);
}
if (problems.length) {
    console.error(`check-locales: ${problems.length} problem(s)\n  ` + problems.join('\n  '));
    process.exit(1);
}
console.log(`check-locales: ${en.length} pages in both locales, same structure`);
