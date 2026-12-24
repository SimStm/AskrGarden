import fs from 'node:fs';
import path from 'node:path';

// Preserve the paths used by the Python reference generators and the locale parity check.
const base = '/askrgarden/docs/';
const output = 'src/content/docs';
const sections = ['guide', 'building', 'export', 'engines', 'tutorials', 'mcp', 'reference'];
for (const locale of ['', 'pt-BR']) {
  const prefix = locale ? 'pt-br/' : '';
  const files = ['index.md', 'desktop.md', 'limitations.md'];
  for (const section of sections) {
    for (const file of fs.readdirSync(path.join(locale, section))) {
      if (file.endsWith('.md')) files.push(section + '/' + file);
    }
  }
  for (const file of files) {
    const source = fs.readFileSync(path.join(locale, file), 'utf8').replaceAll('\r\n', '\n');
    const title = source.match(/^# (.+)$/m)?.[1];
    if (!title) throw Error('Missing page title in ' + file);
    const body = source.replace(/^# .+\n/m, '')
      .replace(/^::: (info|warning)(?: (.+))?$/gm, (_, kind, label) =>
        ':::' + (kind === 'info' ? 'note' : 'caution') + (label ? '[' + label + ']' : ''))
      .replace(/^(##+ .+?) \{#([^}]+)\}$/gm, (_, h, id) => '<a id="' + id + '"></a>\n\n' + h)
      .replace(/\]\(([^)\s]+)\)/g, (match, link) => {
        if (/^(?:#|[a-z]+:|\/\/)/i.test(link)) return match;
        if (link.startsWith('/images/')) return '](' + base + link.slice(1) + ')';
        const [target, hash] = link.split('#');
        const route = path.posix.resolve('/', path.posix.dirname(file), target)
          .replace(/\.md$/, '').replace(/\/index$/, '/').replace(/^\//, '').replace(/\/?$/, '/');
        return '](' + base + prefix + route + (hash ? '#' + hash : '') + ')';
      });
    const dest = path.join(output, prefix, file);
    fs.mkdirSync(path.dirname(dest), { recursive: true });
    fs.writeFileSync(dest, '---\ntitle: ' + JSON.stringify(title) + '\n---\n' + body);
  }
}
