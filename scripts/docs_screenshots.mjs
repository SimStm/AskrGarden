#!/usr/bin/env node
// Editor screenshots for the documentation site: drives the system Edge or Chrome headless through the DevTools
// protocol (Node's built-in WebSocket, no npm package), the same way scripts/ui_smoke.mjs does.
//
//   node scripts/docs_screenshots.mjs [--lang en|pt] [--only name,name]
//
// Writes docs/site/public/images/editor/<name>.png. Needs web/dist (npm run build in web/) and .venv. The library
// used is a scratch folder under .cache/, so your own Documents/AskrGarden is never touched.
import { spawn, spawnSync } from "node:child_process";
import { existsSync, mkdirSync, rmSync, writeFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import net from "node:net";

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const args = process.argv.slice(2);
const opt = (name, def) => (args.includes(name) ? args[args.indexOf(name) + 1] : def);
const LANG = opt("--lang", "en");
const ONLY = opt("--only", "") ? new Set(opt("--only", "").split(",")) : null;
const PY = process.platform === "win32" ? join(ROOT, ".venv", "Scripts", "python.exe") : join(ROOT, ".venv", "bin", "python");
const OUT = join(ROOT, "docs", "site", "public", "images", "editor");
const SCRATCH = join(ROOT, ".cache", "docs-shots");
const LIB = join(SCRATCH, "library").replace(/\\/g, "/");
const PARENT = dirname(ROOT).replace(/\\/g, "/");

const BROWSERS = [
  process.env.TREEGEN_BROWSER,
  "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
  "C:/Program Files/Microsoft/Edge/Application/msedge.exe",
  "C:/Program Files/Google/Chrome/Application/chrome.exe",
  "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
  "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
  "/usr/bin/google-chrome",
  "/usr/bin/chromium",
  "/usr/bin/microsoft-edge",
].filter(Boolean);

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

function freePort() {
  return new Promise((res) => {
    const s = net.createServer().listen(0, "127.0.0.1", () => {
      const p = s.address().port;
      s.close(() => res(p));
    });
  });
}

async function waitHttp(url, ms = 20000) {
  const end = Date.now() + ms;
  while (Date.now() < end) {
    try {
      const r = await fetch(url);
      if (r.ok) return r;
    } catch {}
    await sleep(150);
  }
  throw new Error(`timeout waiting for ${url}`);
}

class Cdp {
  constructor(ws) {
    this.ws = ws;
    this.id = 0;
    this.pending = new Map();
    ws.addEventListener("message", (ev) => {
      const msg = JSON.parse(ev.data);
      if (msg.method === "Page.javascriptDialogOpening") this.send("Page.handleJavaScriptDialog", { accept: true }).catch(() => {});
      const p = this.pending.get(msg.id);
      if (p) {
        this.pending.delete(msg.id);
        msg.error ? p.reject(new Error(msg.error.message)) : p.resolve(msg.result);
      }
    });
  }
  static async open(url) {
    const ws = new WebSocket(url);
    await new Promise((res, rej) => {
      ws.addEventListener("open", res, { once: true });
      ws.addEventListener("error", rej, { once: true });
    });
    return new Cdp(ws);
  }
  send(method, params = {}) {
    const id = ++this.id;
    this.ws.send(JSON.stringify({ id, method, params }));
    return new Promise((resolve, reject) => this.pending.set(id, { resolve, reject }));
  }
  async eval(expr) {
    const r = await this.send("Runtime.evaluate", { expression: expr, awaitPromise: true, returnByValue: true });
    if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description ?? r.exceptionDetails.text);
    return r.result.value;
  }
  async click(selector) {
    const pt = await this.eval(`(() => { const el = document.querySelector(${JSON.stringify(selector)}); if (!el) return null;
      const r = el.getBoundingClientRect(); return [r.x + r.width / 2, r.y + Math.min(r.height / 2, 10)]; })()`);
    if (!pt) throw new Error(`no element ${selector}`);
    await this.send("Input.dispatchMouseEvent", { type: "mouseMoved", x: pt[0], y: pt[1] });
    for (const type of ["mousePressed", "mouseReleased"]) {
      await this.send("Input.dispatchMouseEvent", { type, x: pt[0], y: pt[1], button: "left", clickCount: 1 });
    }
  }
  async key(key) {
    const vk = { Escape: 27 }[key];
    for (const type of ["rawKeyDown", "keyUp"]) await this.send("Input.dispatchKeyEvent", { type, key, code: key, windowsVirtualKeyCode: vk });
    await sleep(150);
  }
  async until(expr, ms = 30000, what = expr) {
    const end = Date.now() + ms;
    while (Date.now() < end) {
      const v = await this.eval(expr).catch(() => undefined);
      if (v) return v;
      await sleep(100);
    }
    throw new Error(`timeout: ${what}`);
  }
  /** Rectangle of the first element matching `selector`, grown by `pad` pixels and kept inside the page. */
  async rect(selector, pad = 8) {
    const r = await this.eval(`(() => { const el = document.querySelector(${JSON.stringify(selector)}); if (!el) return null;
      const b = el.getBoundingClientRect(); return {x: b.x, y: b.y, width: b.width, height: b.height}; })()`);
    if (!r) throw new Error(`no element ${selector}`);
    const x = Math.max(0, r.x - pad);
    const y = Math.max(0, r.y - pad);
    return { x, y, width: Math.min(1600 - x, r.width + 2 * pad), height: Math.min(950 - y, r.height + 2 * pad) };
  }
  close() {
    this.ws.close();
  }
  async shot(name, clip) {
    // show the usual library place instead of the scratch folder this script uses
    await this.eval(`(() => { const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
      for (let n = w.nextNode(); n; n = w.nextNode()) n.nodeValue = n.nodeValue.split(${JSON.stringify(LIB)}).join("Documents/AskrGarden").split(${JSON.stringify(PARENT)}).join("..");
      // and no folder of this computer in a text field (the PBrokkR folder in the preferences)
      for (const el of document.querySelectorAll("input")) el.value = el.value.split(${JSON.stringify(PARENT)}).join(".."); })()`);
    const shot = await this.send("Page.captureScreenshot", { format: "png", ...(clip ? { clip: { ...clip, scale: 1 } } : {}) });
    mkdirSync(OUT, { recursive: true });
    writeFileSync(join(OUT, `${name}.png`), Buffer.from(shot.data, "base64"));
    console.log(`wrote docs/site/public/images/editor/${name}.png`);
  }
}

const state = `(window.__treegen ?? {})`;
const ready = `${state}.status === "ready"`;

async function main() {
  if (!existsSync(join(ROOT, "web", "dist", "index.html"))) throw new Error("web/dist missing: run npm run build in web/");
  const browser = BROWSERS.find((b) => existsSync(b));
  if (!browser) throw new Error("no Edge or Chrome found (set TREEGEN_BROWSER)");
  rmSync(SCRATCH, { recursive: true, force: true });
  mkdirSync(SCRATCH, { recursive: true });

  const port = await freePort();
  const server = spawn(PY, ["-m", "treegen", "serve", "--port", String(port), "--root", ROOT, "--library", join(SCRATCH, "library")], {
    cwd: ROOT,
    stdio: "ignore",
  });
  const dport = await freePort();
  const profile = join(SCRATCH, `profile-${dport}`);
  const chrome = spawn(
    browser,
    ["--headless=new", `--remote-debugging-port=${dport}`, `--user-data-dir=${profile}`, "--no-first-run", "--no-default-browser-check",
      "--disable-extensions", "--window-size=1600,950", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "about:blank"],
    { stdio: "ignore" },
  );

  try {
    const base = `http://127.0.0.1:${port}`;
    await waitHttp(`${base}/api/presets`);
    const targets = await (await waitHttp(`http://127.0.0.1:${dport}/json/list`)).json();
    const cdp = await Cdp.open(targets.find((t) => t.type === "page").webSocketDebuggerUrl);
    await cdp.send("Runtime.enable");
    await cdp.send("Page.enable");
    await cdp.send("Emulation.setDeviceMetricsOverride", { width: 1600, height: 950, deviceScaleFactor: 1, mobile: false });

    const run = (id) => cdp.eval(`(${state}.run(${JSON.stringify(id)}), true)`);
    const want = (name) => !ONLY || ONLY.has(name);
    const open = async (project) => {
      await cdp.send("Page.navigate", { url: `${base}/?project=${project}` });
      await cdp.until(ready, 60000, `build of ${project}`);
      await sleep(900);
    };

    // The language lives in the saved preferences: set it once, then every page load uses it.
    await cdp.send("Page.navigate", { url: `${base}/` });
    await cdp.until(`!!window.__treegen`, 30000, "editor loads");
    await cdp.eval(`localStorage.setItem("treegen.prefs", JSON.stringify({...JSON.parse(localStorage.getItem("treegen.prefs") || "{}"), lang: ${JSON.stringify(LANG)}}))`);
    await open("samples/broadleaf_textured.treegen.json");

    const dialog = async (name, cmd, wait = 600) => {
      await run(cmd);
      await cdp.until(`!!document.querySelector('[data-dialog="${name}"]')`, 8000, `${name} dialog`);
      await sleep(wait);
      return `[data-dialog="${name}"]`;
    };

    if (want("export-dialog")) {
      const sel = await dialog("export", "export");
      await cdp.shot("export-dialog", await cdp.rect(sel));
      await cdp.key("Escape");
    }
    if (want("save-dialog")) {
      const sel = await dialog("save-tree", "saveAs", 1500);
      await cdp.shot("save-dialog", await cdp.rect(sel));
      await cdp.key("Escape");
    }
    if (want("preferences")) {
      const sel = await dialog("prefs", "prefs", 2500); // the folder fields fill in from the server
      await cdp.shot("preferences", await cdp.rect(sel));
      await cdp.key("Escape");
    }
    if (want("palette")) {
      const sel = await dialog("palette", "palette");
      await cdp.shot("palette", await cdp.rect(sel));
      await cdp.key("Escape");
    }
    if (want("gallery")) {
      const sel = await dialog("gallery", "open", 1500);
      await cdp.click('[data-gallery-folder="@examples"]');
      await sleep(4000); // thumbnails render one by one
      await cdp.shot("gallery", await cdp.rect(sel));
      await cdp.key("Escape");
    }
    if (want("inspector")) {
      // the inspector of the branch node, with the info card of one parameter open
      for (let i = 0; i < 10 && !(await cdp.eval(`!!document.querySelector('[data-inspector="boughs"]')`)); i++) {
        await cdp.click('[data-node-id="boughs"] .tnode-head');
        await sleep(300);
      }
      await cdp.click('[data-inspector="boughs"] [data-param="angle"] [data-info]');
      await cdp.until(`document.querySelector(".info-card")?.textContent.length > 20`, 3000, "info popover");
      await sleep(300);
      const r = await cdp.rect('[data-panel="inspector"]', 0);
      const card = await cdp.rect(".info-card", 0);
      const x = Math.min(r.x, card.x) - 6;
      const right = Math.max(r.x + r.width, card.x + card.width) + 6;
      await cdp.shot("inspector", { x, y: r.y, width: Math.min(1600 - x, right - x), height: r.height });
      await cdp.key("Escape");
    }
    if (want("pbrokkr-dialog")) {
      // the "Make with PBrokkR…" dialog of the leaf material
      const mat = await cdp.eval(`${state}.doc.graph.nodes.find(n => n.type === "pbr_material").id`);
      for (let i = 0; i < 10 && !(await cdp.eval(`!!document.querySelector('[data-inspector="${mat}"]')`)); i++) {
        await cdp.click(`[data-node-id="${mat}"] .tnode-head`);
        await sleep(300);
      }
      await cdp.eval(`document.querySelector('[data-inspector="${mat}"] [data-path="make-pbrokkr"]').click()`);
      const sel = '[data-dialog="pbrgen"]';
      await cdp.until(`!!document.querySelector('${sel}')`, 8000, "PBrokkR dialog");
      await sleep(2000); // status and options come from the server
      await cdp.shot("pbrokkr-dialog", await cdp.rect(sel));
      await cdp.key("Escape");
    }
    if (want("wind-channel")) {
      // the first viewport showing the red vertex channel (wind data)
      await cdp.eval(`document.querySelector('[data-vp-channel="r"]').click()`);
      await sleep(1200);
      await cdp.shot("wind-channel", await cdp.rect("[data-viewport]", 0));
      await cdp.eval(`document.querySelector('[data-vp-channel="r"]').click()`);
    }
    if (want("impostor-debug")) {
      await cdp.eval(`document.querySelector('[data-vp-lod="-1"]').click()`);
      await cdp.until(`!!window.__treegenView?.quad && !!document.querySelector(".impostor-stats")`, 120000, "impostor bake");
      await cdp.eval(`document.querySelector('input[data-imp="debug"]').click()`);
      await cdp.until(`!!document.querySelector("[data-imp-debug]")`, 10000, "impostor debug panel");
      await sleep(1500);
      await cdp.shot("impostor-debug", await cdp.rect("[data-viewport]", 0));
    }
    cdp.close();
  } finally {
    try {
      const version = await (await fetch(`http://127.0.0.1:${dport}/json/version`)).json();
      const b = await Cdp.open(version.webSocketDebuggerUrl);
      await Promise.race([b.send("Browser.close").catch(() => {}), sleep(2000)]);
      b.close();
    } catch {}
    for (const child of [chrome, server]) {
      if (process.platform === "win32" && child.pid) spawnSync("taskkill", ["/PID", String(child.pid), "/T", "/F"]);
      else child.kill();
    }
    await sleep(500);
    try {
      rmSync(SCRATCH, { recursive: true, force: true, maxRetries: 10, retryDelay: 300 });
    } catch {}
  }
}

main()
  .catch((e) => {
    console.error(String(e.message ?? e));
    process.exitCode = 1;
  })
  .finally(() => setTimeout(() => process.exit(), 300));
