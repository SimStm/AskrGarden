#!/usr/bin/env node
// Editor screenshots for the documentation site: drives the system Edge or Chrome headless through the DevTools
// protocol (Node's built-in WebSocket, no npm package), the same way scripts/ui_smoke.mjs does.
//
//   node scripts/docs_screenshots.mjs [--lang en|pt] [--only name,name]
//   node scripts/docs_screenshots.mjs --heroes    # the five pictures of README, documentation and site (graphics card)
//
// Writes docs/site/public/images/editor/<name>.png. Needs web/dist (npm run build in web/) and .venv. The library
// used is a scratch folder under .cache/, so your own Documents/AskrGarden is never touched.
import { spawn, spawnSync } from "node:child_process";
import { existsSync, mkdirSync, rmSync, writeFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import net from "node:net";
import { homedir } from "node:os";

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const args = process.argv.slice(2);
const opt = (name, def) => (args.includes(name) ? args[args.indexOf(name) + 1] : def);
const HEROES = args.includes("--heroes");
const LANG = opt("--lang", "en");
const ONLY = opt("--only", "") ? new Set(opt("--only", "").split(",")) : null;
const PY = process.platform === "win32" ? join(ROOT, ".venv", "Scripts", "python.exe") : join(ROOT, ".venv", "bin", "python");
const OUT = join(ROOT, "docs", "site", "public", "images", "editor");
const SCRATCH = join(ROOT, ".cache", "docs-shots");
const LIB = join(SCRATCH, "library").replace(/\\/g, "/");
const PARENT = dirname(ROOT).replace(/\\/g, "/");
const HOME = homedir().replace(/\\/g, "/");
const ANYONE = `${dirname(HOME)}/you`; // the pictures are public: no user name of this computer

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
    await this.press(pt);
  }
  async press(pt) {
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
      for (let n = w.nextNode(); n; n = w.nextNode()) n.nodeValue = n.nodeValue.split(${JSON.stringify(LIB)}).join("Documents/AskrGarden").split(${JSON.stringify(PARENT)}).join("..").split(${JSON.stringify(HOME)}).join(${JSON.stringify(ANYONE)});
      // and no folder of this computer in a text field (the PBrokkR folder in the preferences)
      for (const el of document.querySelectorAll("input")) el.value = el.value.split(${JSON.stringify(PARENT)}).join("..").split(${JSON.stringify(HOME)}).join(${JSON.stringify(ANYONE)}); })()`);
    const shot = await this.send("Page.captureScreenshot", { format: "png", ...(clip ? { clip: { ...clip, scale: 1 } } : {}) });
    if (HEROES) {
      for (const dir of ["docs/images", "docs/site/public/images"]) writeFileSync(join(ROOT, dir, `${name}.png`), Buffer.from(shot.data, "base64"));
      return console.log(`wrote docs/images/${name}.png`);
    }
    mkdirSync(OUT, { recursive: true });
    writeFileSync(join(OUT, `${name}.png`), Buffer.from(shot.data, "base64"));
    console.log(`wrote docs/site/public/images/editor/${name}.png`);
  }
}

const state = `(window.__treegen ?? {})`;
const ready = `${state}.status === "ready"`;

/** docs/images/*.png: the whole editor, with trees of the library. */
async function heroes(cdp, { run, open, want }) {
  const calm = async (ms) => {
    await sleep(ms);
    await cdp.eval(`document.querySelectorAll(".toast button").forEach((b) => b.click())`);
    await sleep(500);
  };
  const oak = "samples/library/broadleaf/english_oak.askrgarden";
  if (want("editor")) {
    await open(oak);
    await cdp.click('[data-node-id="boughs"] .tnode-head');
    await calm(2500);
    await cdp.shot("editor");
  }
  if (want("gallery")) {
    await open(oak);
    await run("open");
    await cdp.until(`!!document.querySelector('[data-gallery-folder="@examples"]')`, 15000, "gallery");
    await cdp.click('[data-gallery-folder="@examples"]');
    await cdp.until(`[...document.querySelectorAll("[data-project] img")].filter(i => i.complete && i.naturalWidth > 1).length >= 12`, 60000, "gallery pictures");
    await calm(1500);
    await cdp.shot("gallery");
  }
  if (want("editor-light")) {
    await open("samples/library/broadleaf/cherry_blossom.askrgarden");
    await run("theme");
    await cdp.until(`document.documentElement.dataset.theme === "light"`, 3000, "light theme");
    await calm(2500);
    await cdp.shot("editor-light");
    await run("theme");
    await sleep(1200); // the preferences are saved
  }
  if (want("impostor")) {
    await open("samples/library/broadleaf/maple_autumn.askrgarden");
    await cdp.eval(`__treegen.view("viewport:1", {lod: -1, scaleFigure: false})`);
    await cdp.until(`!!window.__treegenView?.quad && !!document.querySelector(".impostor-stats")`, 120000, "impostor bake");
    await cdp.eval(`document.querySelector('input[data-imp="compare"]').click()`);
    await calm(2500);
    await cdp.eval(`(() => { const { camera, controls } = window.__treegenView, d = camera.position.distanceTo(controls.target);
      camera.position.copy(controls.target); camera.position.z += d * 1.05; camera.position.y += d * 0.12; controls.update(); })()`); // side by side
    await calm(1500);
    await cdp.eval(`document.querySelector(".impostor-stats")?.remove()`); // the time is of this computer, busy or not
    await cdp.shot("impostor", await cdp.rect(".viewport-canvas", 0));
    await cdp.eval(`(document.querySelector('input[data-imp="compare"]').click(), __treegen.view("viewport:1", {lod: 0, scaleFigure: true}))`);
    await sleep(1200);
  }
  if (want("editor-layout")) {
    await open(oak);
    await run("layout:quad");
    await cdp.until(`document.querySelectorAll("[data-viewport]").length === 4 && Object.keys(window.__treegenViews ?? {}).length === 4`, 10000, "four previews");
    await cdp.eval(`${state}.view("viewport:2", {lod: 1})`);
    await cdp.until(`${ready} && !!${state}.builds[1]`, 60000, "second LOD");
    await calm(3000);
    await cdp.shot("editor-layout");
  }
}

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
    env: { ...process.env, ASKRGARDEN_CONFIG_DIR: join(SCRATCH, "config") }, // the user's settings and draft stay out of it
  });
  const dport = await freePort();
  const profile = join(SCRATCH, `profile-${dport}`);
  const chrome = spawn(
    browser,
    ["--headless=new", `--remote-debugging-port=${dport}`, `--user-data-dir=${profile}`, "--no-first-run", "--no-default-browser-check",
      "--disable-extensions", "--window-size=1600,950", ...(HEROES ? ["--enable-gpu"] : ["--use-angle=swiftshader", "--enable-unsafe-swiftshader"]), "about:blank"],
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
    if (HEROES) {
      await heroes(cdp, { run, open, want });
      return cdp.close();
    }
    if (want("welcome")) {
      await cdp.send("Page.navigate", { url: `${base}/` });
      await cdp.until(`document.querySelectorAll('[data-dialog="welcome"] img').length > 4`, 30000, "welcome window");
      await sleep(2500);
      await cdp.shot("welcome", await cdp.rect('[data-dialog="welcome"]'));
    }
    await open("samples/broadleaf_textured.askrgarden");

    const dialog = async (name, cmd, wait = 600) => {
      await run(cmd);
      await cdp.until(`!!document.querySelector('[data-dialog="${name}"]')`, 8000, `${name} dialog`);
      await sleep(wait);
      return `[data-dialog="${name}"]`;
    };

    if (want("export-dialog")) {
      const sel = await dialog("export", "export");
      await cdp.eval(`document.querySelector('[data-export="variants"]').click()`); // several trees, with their numbers
      await cdp.eval(`{ const i = document.querySelector('[data-export="impostor"]'); if (!document.querySelector('[data-seg="impostor-quality"]')) i.click(); }`);
      await sleep(200);
      await cdp.eval(`document.querySelectorAll('[data-seg="impostor-quality"] button')[3].click()`); // High
      await sleep(200);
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
    if (want("gpu-notice")) {
      // the window of a computer without a graphics card for the impostors
      await cdp.eval(`window.dispatchEvent(new CustomEvent("askr:gpu-notice", { detail: { kind: "missing", reason: "no graphics card was found" } }))`);
      await cdp.until(`!!document.querySelector('[data-dialog="ask"]')`, 5000, "graphics card notice");
      await sleep(500);
      await cdp.shot("gpu-notice", await cdp.rect('[data-dialog="ask"]'));
      await cdp.eval(`document.querySelector('[data-ask="cancel"]').click()`);
      await sleep(300);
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
      await cdp.eval(`__treegen.view("viewport:1", {channel: "r"})`);
      await sleep(1200);
      await cdp.shot("wind-channel", await cdp.rect("[data-viewport]", 0));
      await cdp.eval(`__treegen.view("viewport:1", {channel: ""})`);
    }
    if (want("impostor-debug")) {
      await cdp.eval(`__treegen.view("viewport:1", {lod: -1})`);
      await cdp.until(`!!window.__treegenView?.quad && !!document.querySelector(".impostor-stats")`, 120000, "impostor bake");
      await cdp.eval(`document.querySelector('input[data-imp="debug"]').click()`);
      await cdp.until(`!!document.querySelector("[data-imp-debug]")`, 10000, "impostor debug panel");
      await sleep(1500);
      await cdp.eval(`(() => { const el = document.querySelector(".impostor-stats"); el.textContent = el.textContent.replace(/ · [0-9.]+ ms$/, ""); })()`); // the time is of this computer, busy or not
      await cdp.shot("impostor-debug", await cdp.rect("[data-viewport]", 0));
    }
    if (["branch-tool", "seasons", "leaf-cutout", "skeleton"].some(want)) {
      await open("samples/library/broadleaf/english_oak.askrgarden");
      const view = '[data-viewport]';
      if (want("branch-tool")) {
        await cdp.click('[data-tool="stem"]');
        await cdp.until(`${state}.stems.length > 5`, 8000, "stems");
        await sleep(900);
        const at = await cdp.eval(`(() => { const s = ${state}.stems.find(s => s.level === 1 && s.at > 0.45); return __treegenViews["viewport:1"].stems.screen(s.path, 0.4); })()`);
        await cdp.press(at);
        await cdp.until(`!!${state}.stem`, 4000, "a branch picked");
        await sleep(900);
        await cdp.shot("branch-tool", await cdp.rect(view, 0));
        await cdp.click('[data-tool="rules"]');
      }
      if (want("seasons")) {
        await cdp.click('[data-vp-tool="season"]');
        await sleep(400);
        await cdp.click('[data-vp="season"] [data-value="autumn"]');
        await sleep(1000);
        await cdp.until(ready, 60000, "autumn build");
        await sleep(2500);
        await cdp.shot("seasons", await cdp.rect(view, 0));
        await cdp.click('[data-vp="season"] [data-value="none"]');
        await cdp.key("Escape");
        await sleep(3000);
      }
      if (want("leaf-cutout")) {
        await run("workspace:materials");
        await sleep(1200);
        const leaf = await cdp.eval(`${state}.doc.graph.nodes.find(n => n.type === "pbr_material" && n.params.alpha_mode === "mask").id`);
        await cdp.click(`[data-material="${leaf}"]`);
        await sleep(500);
        await cdp.click('[data-tab="cutout"]');
        await cdp.until(`!!document.querySelector("[data-cutout] svg image")`, 8000, "leaf picture");
        await cdp.click('[data-cut="trace"]');
        await cdp.until(`document.querySelector("[data-cutout]").dataset.cutState === "own" && ${ready}`, 15000, "outline");
        await sleep(1200);
        await cdp.shot("leaf-cutout", await cdp.rect("[data-cutout]", 0));
      }
      if (want("skeleton")) {
        await run("workspace:wind");
        await sleep(1000);
        await cdp.click('[data-tab="bones"]');
        await cdp.until(`!!document.querySelector("[data-bones-panel]")`, 4000, "skeleton tab");
        await cdp.click('[data-bones-panel] [data-bool="bones"]');
        await cdp.until(`+document.querySelector("[data-bones-panel]").dataset.bonesPanel > 5`, 15000, "bones");
        await cdp.click("[data-bone]");
        await sleep(1500);
        const a = await cdp.rect(view, 0), b = await cdp.rect("[data-bones-panel]", 0);
        await cdp.shot("skeleton", { x: a.x, y: a.y, width: a.width, height: b.y + b.height - a.y });
      }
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
