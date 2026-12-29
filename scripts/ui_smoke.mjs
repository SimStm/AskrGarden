#!/usr/bin/env node
// UI smoke test of the editor: drives the system Edge or Chrome headless through the DevTools protocol (Node's
// built-in WebSocket, no npm package). Flow: open a sample, change a param (loading bar, rebuild), info popover,
// save as from the menu, reopen, export to a folder (= CLI bytes) and as a download (file or zip), language, theme,
// multi selection, auto layout, copy/paste, library drag and drop, dock layouts and tab dragging, command palette,
// gallery with thumbnails, texture thumbnails and upload, impostor preview, engine package install, PBrokkR dialog, feedback form.
//
//   node scripts/ui_smoke.mjs [--screenshot docs/images/editor.png] [--keep] [--patience 5]
//
// --patience multiplies every waiting time, for a machine busy with other work; waits past the normal time go to stderr.
// Needs web/dist (npm run build in web/) and .venv. Prints one JSON line; exit code 0 when every check passes.
import { spawn, spawnSync } from "node:child_process";
import { existsSync, mkdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import net from "node:net";
import http from "node:http";

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const args = process.argv.slice(2);
const shotPath = args.includes("--screenshot") ? args[args.indexOf("--screenshot") + 1] : null;
const PATIENCE = args.includes("--patience") ? Number(args[args.indexOf("--patience") + 1]) : 1;
const PY = process.platform === "win32" ? join(ROOT, ".venv", "Scripts", "python.exe") : join(ROOT, ".venv", "bin", "python");
const OUT = join(ROOT, "out", "ui-smoke");
/** a path of the repository as the file dialog takes it: absolute, with forward slashes */
const ABS = (rel) => join(ROOT, rel).replace(/\\/g, "/");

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

const checks = [];
const check = (name, ok, detail) => {
  checks.push({ name, ok: !!ok, ...(detail === undefined ? {} : { detail }) });
  if (!ok) throw new Error(`check failed: ${name} ${detail === undefined ? "" : JSON.stringify(detail)}`);
};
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
      // "leave site?" (unsaved changes) would block a navigation for ever in a headless browser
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
  /** Centre of the first element matching `selector` (scrolled into view), or an error. */
  async point(selector, dy = null) {
    const pt = await this.eval(`(() => {
      const el = document.querySelector(${JSON.stringify(selector)});
      if (!el) return null;
      // React Flow undoes any scroll of its own container, so a node is never scrolled: its rectangle would be stale.
      if (!el.closest(".react-flow")) el.scrollIntoView({block: "center", inline: "center"});
      const r = el.getBoundingClientRect();
      return [r.x + r.width / 2, r.y + ${dy === null ? "Math.min(r.height / 2, 10)" : dy}];
    })()`);
    if (!pt) throw new Error(`no element ${selector}`);
    return pt;
  }
  /** A real mouse click (pressed and released) on the first element matching `selector`. */
  async click(selector, opts = {}) {
    const pt = await this.point(selector);
    await this.send("Input.dispatchMouseEvent", { type: "mouseMoved", x: pt[0], y: pt[1] });
    for (const type of ["mousePressed", "mouseReleased"]) {
      await this.send("Input.dispatchMouseEvent", { type, x: pt[0], y: pt[1], button: opts.button ?? "left", clickCount: opts.count ?? 1 });
    }
  }
  /** A real drag with the mouse from one point to another, in small steps (dnd-kit needs to see the movement). */
  async drag(from, to, modifiers = 0) {
    const steps = 14;
    const shift = { key: "Shift", code: "ShiftLeft", windowsVirtualKeyCode: 16 };
    if (modifiers & 8) await this.send("Input.dispatchKeyEvent", { type: "rawKeyDown", ...shift, modifiers: 8 }); // React Flow watches the key
    await this.send("Input.dispatchMouseEvent", { type: "mouseMoved", x: from[0], y: from[1], modifiers });
    await this.send("Input.dispatchMouseEvent", { type: "mousePressed", x: from[0], y: from[1], button: "left", clickCount: 1, modifiers });
    for (let i = 1; i <= steps; i++) {
      const x = from[0] + ((to[0] - from[0]) * i) / steps;
      const y = from[1] + ((to[1] - from[1]) * i) / steps;
      await this.send("Input.dispatchMouseEvent", { type: "mouseMoved", x, y, button: "left", buttons: 1, modifiers });
      await sleep(25);
    }
    await sleep(120);
    await this.send("Input.dispatchMouseEvent", { type: "mouseReleased", x: to[0], y: to[1], button: "left", clickCount: 1, modifiers });
    if (modifiers & 8) await this.send("Input.dispatchKeyEvent", { type: "keyUp", ...shift });
    await sleep(200);
  }
  /** A key press; `mods`: 1 alt, 2 ctrl, 4 meta, 8 shift. */
  async key(key, mods = 0, code = undefined) {
    const vk = key.length === 1 ? key.toUpperCase().charCodeAt(0) : { Enter: 13, Escape: 27, F1: 112, Delete: 46 }[key];
    const base = { key, code: code ?? (key.length === 1 ? "Key" + key.toUpperCase() : key), windowsVirtualKeyCode: vk, modifiers: mods };
    await this.send("Input.dispatchKeyEvent", { type: "rawKeyDown", ...base });
    await this.send("Input.dispatchKeyEvent", { type: "keyUp", ...base });
    await sleep(120);
  }
  /** Set the value of an input or select the way a user edit does (React sees it). */
  async setValue(selector, value, enter = false) {
    const ok = await this.eval(`(() => {
      const el = document.querySelector(${JSON.stringify(selector)});
      if (!el) return false;
      const proto = el instanceof HTMLSelectElement ? HTMLSelectElement.prototype : el instanceof HTMLTextAreaElement ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
      Object.getOwnPropertyDescriptor(proto, "value").set.call(el, ${JSON.stringify(String(value))});
      el.dispatchEvent(new Event(el instanceof HTMLSelectElement ? "change" : "input", {bubbles: true}));
      ${enter ? 'el.dispatchEvent(new KeyboardEvent("keydown", {key: "Enter", bubbles: true}));' : ""}
      return true;
    })()`);
    if (!ok) throw new Error(`no element ${selector}`);
  }
  async shot(file, clip) {
    const shot = await this.send("Page.captureScreenshot", { format: "png", ...(clip ? { clip: { ...clip, scale: 1 } } : {}) });
    mkdirSync(dirname(file), { recursive: true });
    writeFileSync(file, Buffer.from(shot.data, "base64"));
  }
  close() {
    this.ws.close();
  }
  /** Waits until `expr` is truthy. Return plain values: a DOM node cannot be returned by value (use `!!`). */
  async until(expr, ms = 30000, what = expr) {
    const start = Date.now();
    while (Date.now() < start + ms * PATIENCE) {
      const v = await this.eval(expr).catch(() => undefined);
      if (v) {
        if (Date.now() > start + ms) console.error(`slow: ${what} took ${Date.now() - start} ms (normal limit ${ms})`);
        return v;
      }
      await sleep(100);
    }
    throw new Error(`timeout: ${what}`);
  }
}

const state = `(window.__treegen ?? {})`;
const ready = `${state}.status === "ready"`;

async function main() {
  if (!existsSync(join(ROOT, "web", "dist", "index.html"))) throw new Error("web/dist missing: run npm run build in web/");
  const browser = BROWSERS.find((b) => existsSync(b));
  if (!browser) throw new Error("no Edge or Chrome found (set TREEGEN_BROWSER)");
  rmSync(OUT, { recursive: true, force: true });
  mkdirSync(OUT, { recursive: true });

  // A stand-in for the author's feedback API (treegen/feedback.py, ASKRGARDEN_FEEDBACK_URL): nothing leaves this computer.
  const feedbackSeen = [];
  const fakeApi = http.createServer((rq, rs) => {
    let raw = "";
    rq.on("data", (d) => (raw += d));
    rq.on("end", () => {
      feedbackSeen.push({ key: rq.headers["idempotency-key"], body: JSON.parse(raw || "{}") });
      rs.writeHead(201, { "Content-Type": "application/json" });
      rs.end(JSON.stringify({ _id: "smoke" }));
    });
  });
  await new Promise((ok) => fakeApi.listen(0, "127.0.0.1", ok));

  const port = await freePort();
  const server = spawn(PY, ["-m", "treegen", "serve", "--port", String(port), "--root", ROOT, "--library", join(OUT, "library")], {
    cwd: ROOT,
    stdio: ["ignore", "pipe", "pipe"],
    // its own settings folder: the user's settings and automatic draft are not touched
    env: { ...process.env, TREEGEN_GPU: "0", ASKRGARDEN_CONFIG_DIR: join(OUT, "config"), ASKRGARDEN_FEEDBACK_URL: `http://127.0.0.1:${fakeApi.address().port}/feedbacks` },
  });
  let serverLog = "";
  server.stdout.on("data", (d) => (serverLog += d));
  server.stderr.on("data", (d) => (serverLog += d));

  const dport = await freePort();
  const profile = join(ROOT, ".cache", `ui-smoke-profile-${dport}`); // fresh per run: a leftover browser cannot hold it
  const chrome = spawn(
    browser,
    [
      "--headless=new",
      `--remote-debugging-port=${dport}`,
      `--user-data-dir=${profile}`,
      "--no-first-run",
      "--no-default-browser-check",
      "--disable-extensions",
      "--window-size=1600,950",
      // checks draw in software, the same everywhere; pictures use the graphics card (software lowers the resolution)
      ...(shotPath ? ["--enable-gpu"] : ["--use-angle=swiftshader", "--enable-unsafe-swiftshader"]),
      "about:blank",
    ],
    { stdio: "ignore" },
  );

  const t0 = Date.now();
  let editor = null; // the page, for the report of a failure
  try {
    const base = `http://127.0.0.1:${port}`;
    await waitHttp(`${base}/api/presets`);
    const targets = await (await waitHttp(`http://127.0.0.1:${dport}/json/list`)).json();
    const page = targets.find((t) => t.type === "page");
    const cdp = await Cdp.open(page.webSocketDebuggerUrl);
    editor = cdp;
    await cdp.send("Runtime.enable");
    await cdp.send("Page.enable");
    await cdp.send("Emulation.setDeviceMetricsOverride", { width: 1600, height: 950, deviceScaleFactor: 1, mobile: false });

    const has = (sel) => cdp.eval(`!!document.querySelector(${JSON.stringify(sel)})`);
    const count = (sel) => cdp.eval(`document.querySelectorAll(${JSON.stringify(sel)}).length`);
    const run = (id) => cdp.eval(`(${state}.run(${JSON.stringify(id)}), true)`);
    const selectNode = async (id) => {
      await cdp.eval(`(() => { if (window.__ev) return; window.__ev = []; for (const t of ["pointerdown", "mousedown", "mouseup", "click"]) window.addEventListener(t, (e) => window.__ev.push(t + ":" + (e.target.className || e.target.tagName) + ":" + e.shiftKey + e.ctrlKey + ":" + Math.round(e.clientX) + "," + Math.round(e.clientY)), true); })()`);
      for (let i = 0; i < 20 && !(await has(`[data-inspector="${id}"]`)); i++) {
        await cdp.click(`[data-node-id="${id}"] .tnode-head`);
        await sleep(250);
      }
      if (await has(`[data-inspector="${id}"]`)) return;
      const why = await cdp.eval(`(() => { const el = document.querySelector('[data-node-id="${id}"] .tnode-head'); if (!el) return "no node";
        const r = el.getBoundingClientRect(); const top = document.elementFromPoint(r.x + r.width / 2, r.y + 9);
        return JSON.stringify({rect: [r.x, r.y, r.width, r.height].map(Math.round), top: top ? top.tagName + "." + top.className : null,
          selection: ${state}.selection, body: document.body.style.pointerEvents, dialogs: [...document.querySelectorAll("[data-dialog]")].map(d => d.dataset.dialog),
          ev: window.__ev.slice(-8), cls: document.querySelector('.react-flow__node[data-id="${id}"]')?.className, insp: [...document.querySelectorAll("[data-inspector]")].map(d => d.dataset.inspector),
          panels: ${state}.panels}); })()`);
      throw new Error(`inspector of ${id}: ${why}`);
    };

    // 1. open a tree in plain colours (the samples have pictures): it builds and the viewport gets a GLB
    const plain = spawnSync(PY, ["-m", "treegen", "new", "out/ui-smoke/plain.askrgarden", "--preset", "broadleaf"], { cwd: ROOT, encoding: "utf-8" });
    if (plain.status !== 0) throw new Error(`plain tree: ${plain.stderr}`);
    await cdp.send("Page.navigate", { url: `${base}/?project=out/ui-smoke/plain.askrgarden` });
    await cdp.until(ready, 30000, "first build");
    const first = await cdp.eval(`({stems: ${state}.info.stats.stems, tris: ${state}.info.stats.lods[0].triangles, glb: ${state}.info.glb})`);
    check("sample builds", first.stems > 10 && first.tris > 1000, first);
    check("graph shows every node", await cdp.eval(`document.querySelectorAll(".react-flow__node").length === ${state}.doc.graph.nodes.length`));
    const glbOk = await cdp.eval(`fetch("/api/blob/${first.glb}").then(r => r.arrayBuffer()).then(b => new TextDecoder().decode(new Uint8Array(b, 0, 4)))`);
    check("viewport GLB is served", glbOk === "glTF", glbOk);
    check("desktop shell: menu bar, dock, status bar", (await has(".menubar")) && (await has(".dock")) && (await has(".statusbar")));

    // 2. select the trunk and change a param through the inspector: the tree rebuilds, a loading bar shows meanwhile
    await selectNode("trunk");
    await cdp.eval(`(() => { window.__sawProgress = false;
      new MutationObserver(() => { if (document.querySelector(".progress[data-on]")) window.__sawProgress = true; })
        .observe(document.querySelector(".progress"), {attributes: true}); })()`);
    await cdp.setValue('[data-inspector="trunk"] [data-param="count"] .num-text', 2, true);
    await cdp.until(`${ready} && ${state}.info.stats.stems > ${first.stems}`, 30000, "rebuild after edit");
    const edited = await cdp.eval(`({stems: ${state}.info.stats.stems, dirty: ${state}.dirty, count: ${state}.doc.graph.nodes.find(n => n.id === "trunk").params.count, progress: window.__sawProgress})`);
    check("param edit rebuilds", edited.count === 2 && edited.dirty, edited);
    check("loading indicator shows while rebuilding", edited.progress === true, edited);

    // 2b. the info popover of a parameter (text from the node catalog) and "reset to default"
    await cdp.click('[data-param="count"] [data-info]');
    await cdp.until(`document.querySelector(".info-card")?.textContent.length > 20`, 3000, "info popover");
    check("info popover explains the parameter", /count/.test(await cdp.eval(`document.querySelector(".info-card").textContent`)));
    await cdp.key("Escape");
    await cdp.click('[data-reset="count"]');
    await cdp.until(`${state}.doc.graph.nodes.find(n => n.id === "trunk").params.count === 1`, 3000, "reset to default");
    await cdp.key("z", 2);
    await cdp.until(`${state}.doc.graph.nodes.find(n => n.id === "trunk").params.count === 2`, 3000, "undo");
    check("reset to default and undo", true);

    // 3. save as through the File menu, then reopen: same document
    await cdp.click('[data-menu="file"]');
    await cdp.until(`!!document.querySelector('[data-cmd="saveAs"]')`, 3000, "file menu");
    await cdp.click('[data-cmd="saveAs"]');
    await cdp.until(`!!document.querySelector('[data-save="name"]')`, 8000, "save tree dialog"); // the dialog grows when the library loads: wait, or the click misses
    await cdp.click('[data-save="other"]'); // "Other folder…": the free file dialog, where a full path can be typed
    await cdp.until(`!!document.querySelector('[data-file="name"]')`, 5000, "save as box");
    await cdp.setValue('[data-file="name"]', ABS("out/ui-smoke/smoke.askrgarden"));
    await cdp.until(`!!document.querySelector('[data-file="ok"]:not(:disabled)')`, 10000, "folder listed"); // the button waits for the folder
    await cdp.click('[data-file="ok"]');
    await cdp.until(`${state}.path === "out/ui-smoke/smoke.askrgarden" && !${state}.dirty`, 10000, "save");
    // saving stamps the running version in "generator"; the sample may have been written by an older one
    const docText = `JSON.stringify({ ...${state}.doc, generator: null })`;
    const saved = await cdp.eval(docText);
    await cdp.send("Page.navigate", { url: `${base}/?project=out/ui-smoke/smoke.askrgarden` });
    await cdp.until(`${ready} && ${state}.path === "out/ui-smoke/smoke.askrgarden"`, 30000, "reopen");
    check("reopen gives the same document", (await cdp.eval(docText)) === saved);

    // 4. export to a folder from the dialog; the GLB equals the CLI export of the same file
    await cdp.click('[data-tb="export"]');
    await cdp.until(`!!document.querySelector('[data-dialog="export"]')`, 5000, "export dialog");
    await cdp.eval(`[...document.querySelectorAll('[data-seg="delivery"] button')].find(b => b.dataset.value === "folder" || /pasta|folder/i.test(b.textContent)).click()`);
    await cdp.until(`!!document.querySelector('[data-export="folder"]')`, 3000, "folder field");
    await cdp.setValue('[data-export="folder"]', "out/ui-smoke/editor");
    await cdp.click('[data-export="run"]');
    const files = await cdp.until(`document.querySelector('[data-export-result="folder"]') && [...document.querySelectorAll(".export-result li")].map(l => l.textContent)`, 60000, "export");
    const glbRel = files.find((f) => f.endsWith(".glb"));
    check("editor export writes a GLB", !!glbRel, files);
    const cli = spawnSync(PY, ["-m", "treegen", "export", "out/ui-smoke/smoke.askrgarden", "-f", "glb", "-o", "out/ui-smoke/cli"], {
      cwd: ROOT,
      encoding: "utf-8",
    });
    check("CLI export runs", cli.status === 0, cli.stderr);
    const a = readFileSync(join(ROOT, glbRel));
    const b = readFileSync(join(OUT, "cli", glbRel.split("/").pop()));
    check("editor export bytes = CLI export bytes", a.equals(b), { editor: a.length, cli: b.length });

    // 4b. export as a download: one GLB comes as the file itself, two formats come as a zip
    await cdp.eval(`[...document.querySelectorAll('[data-seg="delivery"] button')].find(b => b.dataset.value === "download" || /baixar|download/i.test(b.textContent)).click()`);
    await cdp.eval(`(() => { window.__downloads = []; const c = HTMLAnchorElement.prototype.click;
      HTMLAnchorElement.prototype.click = function () { if (this.download || this.href.includes("/api/blob/")) window.__downloads.push(this.href); else c.call(this); }; })()`);
    await cdp.click('[data-export="run"]');
    await cdp.until(`!!document.querySelector('[data-export-result="download"]') && window.__downloads.length > 0`, 60000, "download export");
    const dl = await cdp.eval(`fetch(window.__downloads[0]).then(async r => ({disp: r.headers.get("content-disposition"), bytes: (await r.arrayBuffer()).byteLength}))`);
    check("download export gives the GLB itself", /\.glb/.test(dl.disp ?? "") && dl.bytes === a.length, dl);
    await cdp.click('[data-format="obj"]');
    await cdp.eval(`window.__downloads = []`);
    await cdp.click('[data-export="run"]');
    await cdp.until(`window.__downloads.length > 0`, 60000, "zip export");
    const zip = await cdp.eval(`fetch(window.__downloads[0]).then(async r => ({disp: r.headers.get("content-disposition"), head: new TextDecoder().decode(new Uint8Array(await r.arrayBuffer(), 0, 2))}))`);
    check("two formats download as one zip", /\.zip/.test(zip.disp ?? "") && zip.head === "PK", zip);
    await cdp.click('[data-format="obj"]');
    await cdp.key("Escape");
    await cdp.until(`!document.querySelector('[data-dialog="export"]')`, 3000, "export dialog closes");

    // 5. language and theme: both change the chrome and are remembered in localStorage
    const fileMenu = `document.querySelector('[data-menu="file"]').textContent`;
    const before = await cdp.eval(fileMenu);
    await run("lang");
    await cdp.until(`${fileMenu} !== ${JSON.stringify(before)}`, 3000, "language switch");
    check("language switch", true);
    await run("lang");
    await run("theme");
    await cdp.until(`document.documentElement.dataset.theme === "light"`, 3000, "light theme");
    check("theme is saved in the preferences", (await cdp.eval(`JSON.parse(localStorage.getItem("treegen.prefs")).theme`)) === "light");
    await run("theme");
    await cdp.until(`document.documentElement.dataset.theme === "dark"`, 3000, "dark theme");

    // 6. the graph: Ctrl+A selects all, a Shift+drag box selects several, dragging one moves all of them
    await cdp.click('[data-graph="fit"]'); // every node in view, whatever was framed before
    await sleep(500);
    await cdp.click(".react-flow__pane");
    await cdp.key("a", 2);
    await cdp.until(`${state}.selection.length === ${state}.doc.graph.nodes.length`, 3000, "select all");
    check("multi selection shows in the inspector", await has('[data-inspector="multi"]'));
    await cdp.click(".react-flow__pane");
    await cdp.until(`${state}.selection.length === 0`, 3000, "deselect");
    const box = await cdp.eval(`(() => { const r = document.querySelector(".react-flow__pane").getBoundingClientRect(); return [r.x, r.y, r.width, r.height]; })()`);
    // 50 px from the edges: closer, React Flow scrolls the graph while the box is drawn
    await cdp.drag([box[0] + 50, box[1] + 60], [box[0] + box[2] - 50, box[1] + box[3] - 60], 8);
    const boxed = await cdp.eval(`${state}.selection.length`);
    check("Shift + drag selects several nodes", boxed > 1, boxed);
    const posBefore = await cdp.eval(`JSON.stringify(${state}.doc.editor.positions)`);
    const head = await cdp.point('[data-node-id="trunk"] .tnode-head');
    await cdp.drag(head, [head[0] + 60, head[1] + 40]);
    const movedCount = await cdp.eval(`(() => { const a = ${posBefore}; const b = ${state}.doc.editor.positions;
      return Object.keys(b).filter(k => a[k] && (a[k][0] !== b[k][0] || a[k][1] !== b[k][1])).length; })()`);
    check("dragging a selected node moves the whole selection", movedCount === boxed, { movedCount, boxed });

    // 6b. auto layout (ELK) rearranges the nodes; one undo restores the positions
    const posDragged = await cdp.eval(`JSON.stringify(${state}.doc.editor.positions)`);
    await cdp.click('[data-graph="layout"]');
    await cdp.until(`JSON.stringify(${state}.doc.editor.positions) !== ${JSON.stringify(posDragged)}`, 15000, "auto layout");
    const laid = await cdp.eval(`(() => { const p = ${state}.doc.editor.positions; const e = ${state}.doc.graph.edges;
      return e.every(x => p[x.from.split(".")[0]][0] < p[x.to.split(".")[0]][0]); })()`);
    check("auto layout puts every source left of its target", laid);

    // 6c. copy, paste, undo
    await cdp.click('[data-graph="fit"]'); // every node in view, whatever was framed before
    await sleep(500);
    await cdp.click(".react-flow__pane");
    await selectNode("trunk");
    const n0 = await cdp.eval(`${state}.doc.graph.nodes.length`);
    await cdp.click(".react-flow__pane");
    await cdp.click('[data-node-id="twigs"] .tnode-head');
    await cdp.until(`${state}.selection.length === 1 && ${state}.selection[0] === "twigs"`, 3000, "select twigs");
    await cdp.key("c", 2);
    await cdp.key("v", 2);
    await cdp.until(`${state}.doc.graph.nodes.length === ${n0 + 1}`, 3000, "paste");
    check("copy and paste add a node", true);
    await cdp.key("z", 2);
    await cdp.until(`${state}.doc.graph.nodes.length === ${n0}`, 3000, "undo paste");

    // 6d. drag a node from the library onto the graph (dnd-kit)
    await cdp.click('[data-tab="library"]');
    await cdp.until(`!!document.querySelector('.lib-item[data-node-type="wobble"]') && document.querySelector('.lib-item[data-node-type="wobble"]').offsetParent !== null`, 3000, "nodes tab");
    const lib = await cdp.point('.lib-item[data-node-type="wobble"] .lib-label');
    await cdp.drag(lib, [box[0] + box[2] / 2, box[1] + box[3] - 90]);
    await cdp.until(`${state}.doc.graph.nodes.length === ${n0 + 1} && ${state}.doc.graph.nodes.some(n => n.type === "wobble")`, 4000, "library drop");
    const dropAt = [box[0] + box[2] / 2, box[1] + box[3] - 90];
    await cdp.until(`!!document.querySelector('[data-node-id="' + ${state}.doc.graph.nodes.find(n => n.type === "wobble").id + '"]')`, 3000, "dropped node drawn");
    const centre = await cdp.eval(`(() => { const r = document.querySelector('[data-node-id="' + ${state}.doc.graph.nodes.find(n => n.type === "wobble").id + '"]').getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; })()`);
    check("library drag and drop puts the node under the pointer", Math.abs(centre[0] - dropAt[0]) < 45 && Math.abs(centre[1] - dropAt[1]) < 45, { centre, dropAt });
    await cdp.click('[data-tab="inspector"]');
    await cdp.key("z", 2);
    await cdp.until(`${state}.doc.graph.nodes.length === ${n0}`, 3000, "undo drop");

    // 7. layout: four previews, each with its own camera; a tab dragged to an edge splits the panel; all remembered
    await cdp.click('[data-menu="view"]');
    await cdp.until(`!!document.querySelector('[data-cmd="addViewport"]')`, 3000, "view menu");
    await cdp.key("Escape");
    await run("layout:quad");
    await cdp.until(`document.querySelectorAll("[data-viewport]").length === 4 && Object.keys(window.__treegenViews ?? {}).length === 4`, 10000, "four previews");
    await cdp.until(ready, 30000, "build for four previews");
    check("four previews with different views", (await cdp.eval(`new Set(["viewport:1","viewport:2","viewport:3","viewport:4"].map(v => ${state}.prefs.viewports[v]?.view ?? "persp")).size`)) === 4);
    await cdp.eval(`${state}.view("viewport:2", {lod: 1})`);
    await cdp.until(`${ready} && !!${state}.builds[1] && !!${state}.builds[0]`, 30000, "second LOD build");
    const lodTris = await cdp.eval(`[${state}.builds[0].stats.lods[0].triangles, ${state}.builds[1].stats.lods[0].triangles]`);
    check("each preview can show its own LOD", lodTris[1] < lodTris[0], lodTris);
    await cdp.eval(`${state}.view("viewport:2", {lod: 0})`);
    await run("layout:default");
    await cdp.until(`document.querySelectorAll("[data-viewport]").length === 1`, 5000, "default layout");
    const groups0 = await count("[data-group]");
    const tab = await cdp.point('[data-tab="problems"]');
    const target = await cdp.eval(`(() => { const r = document.querySelector('[data-panel="graph"]').getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height * 0.85]; })()`); // the lower part of a group: split it at the bottom
    await cdp.drag(tab, target);
    await cdp.until(`document.querySelectorAll("[data-group]").length === ${groups0 + 1}`, 4000, "tab docked as a new split");
    check("dragging a tab to a panel edge splits it", true);
    const gut = await cdp.eval(`(() => { const g = document.querySelectorAll('.dock-split.row > .dock-cell > [data-gutter]')[1]; const r = g.getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; })()`);
    const w0 = await cdp.eval(`document.querySelector('[data-panel="viewport:1"]').getBoundingClientRect().width`);
    await cdp.drag(gut, [gut[0] + 90, gut[1]]);
    const w1 = await cdp.eval(`document.querySelector('[data-panel="viewport:1"]').getBoundingClientRect().width`);
    check("dragging a gutter resizes the panels", w1 > w0 + 60, { w0, w1 });
    const layoutSaved = await cdp.eval(`JSON.stringify(JSON.parse(localStorage.getItem("treegen.prefs")).layouts.model)`);
    await cdp.send("Page.navigate", { url: `${base}/?project=out/ui-smoke/smoke.askrgarden` });
    await cdp.until(ready, 30000, "reload");
    check("the layout survives a reload", (await cdp.eval(`JSON.stringify(${state}.layout)`)) === layoutSaved && (await count("[data-group]")) === groups0 + 1);
    await run("layout:default");

    // 7b. the workspaces: each has its own panels, the camera stays, and going back brings the layout back
    const cam = `JSON.stringify(window.__treegenView.camera.position.toArray().map(v => +v.toFixed(3)))`;
    await cdp.eval(`(window.__treegenView.camera.position.multiplyScalar(1.1), window.__treegenView.controls.update(), true)`);
    await sleep(1200); // the damping settles
    const camModel = await cdp.eval(cam);
    await cdp.click('[data-workspace="materials"]');
    await cdp.until(`!!document.querySelector("[data-materials-panel]") && !!document.querySelector("[data-maps]")`, 4000, "materials workspace");
    const maps = await cdp.eval(`({sel: ${state}.selection[0], maps: document.querySelectorAll("[data-map]").length, listed: document.querySelectorAll("[data-material]").length})`);
    check("materials workspace: list, maps and a chosen material", maps.maps === 10 && maps.listed === 2 && !!maps.sel, maps);
    await cdp.click('[data-tab="viewport:1"]');
    await cdp.until(`!!window.__treegenView?.tree`, 6000, "preview in the materials workspace");
    check("the camera stays when the workspace changes", (await cdp.eval(cam)) === camModel, camModel);
    await cdp.click('[data-tab="cutout"]');
    await cdp.until(`!!document.querySelector("[data-cutout] .empty-state")`, 4000, "cutout panel without a picture");
    await cdp.eval(`(async () => { // a leaf drawn here, dropped on the map of the chosen material
      const c = document.createElement("canvas"); c.width = c.height = 128;
      const g = c.getContext("2d"); g.fillStyle = "#4a7a30"; g.beginPath(); g.ellipse(64, 64, 34, 60, 0, 0, 7); g.fill();
      const blob = await new Promise(r => c.toBlob(r, "image/png"));
      const dt = new DataTransfer(); dt.items.add(new File([blob], "smoke_leaf.png", {type: "image/png"}));
      const input = document.querySelector('[data-map="base_color"] input[type=file]');
      input.files = dt.files; input.dispatchEvent(new Event("change", {bubbles: true}));
    })()`);
    // the full build with the picture: right after the drop the tree before it is still "ready", and then a draft shows fewer leaves
    const full = `${ready} && !!${state}.builds[0] && !${state}.builds[0].draft`;
    await cdp.until(`${full} && JSON.stringify(${state}.builds[0].materials ?? {}).includes("smoke_leaf")`, 30000, "build with the picture");
    await cdp.until(`!!document.querySelector("[data-cutout] svg image")`, 4000, "cutout panel");
    const cards = await cdp.eval(`({tris: ${state}.info.stats.lods[0].triangles, leaves: ${state}.info.stats.leaf_cards, id: document.querySelector("[data-cutout]").dataset.cutout})`);
    await cdp.click('[data-cut="trace"]');
    await cdp.until(`document.querySelector("[data-cutout]").dataset.cutState === "own" && ${full} && ${state}.info.stats.lods[0].triangles !== ${cards.tris}`, 8000, "outline found");
    const cut = await cdp.eval(`({n: document.querySelectorAll("[data-cut-point]").length, leaves: ${state}.info.stats.leaf_cards, row: ${state}.doc.graph.nodes.find(n => n.id === "${cards.id}").params.cutouts[0]})`);
    check("the outline of a leaf is found and the tree is made of it", cut.n > 5 && cut.leaves === cards.leaves && cut.row.outline.length <= 8 && cut.row.inner.length === 1, cut);
    const corner = await cdp.point('[data-cut-point="0"]', null);
    await cdp.drag(corner, [corner[0] + 14, corner[1] - 10]);
    await cdp.until(`JSON.stringify(${state}.doc.graph.nodes.find(n => n.id === "${cards.id}").params.cutouts[0].outline[0]) !== ${JSON.stringify(JSON.stringify(cut.row.outline[0]))}`, 4000, "corner dragged");
    check("a corner of the cutout is dragged", true);
    await cdp.click('[data-cut="card"]');
    await cdp.until(`${state}.doc.graph.nodes.find(n => n.id === "${cards.id}").params.cutouts.length === 0 && ${state}.status === "ready" && ${state}.info.stats.lods[0].triangles === ${cards.tris}`, 8000, "whole card again");
    check("the whole card comes back", true);
    await cdp.click('[data-season-sets] [data-value="autumn"]');
    await cdp.until(`${state}.doc.graph.nodes.find(n => n.type === "tree_output").params.season === "autumn" && ${state}.info.stats.leaf_cards !== ${cards.leaves} && ${ready}`, 8000, "autumn");
    const autumn = await cdp.eval(`${state}.info.stats.leaf_cards`);
    await cdp.click('[data-season-sets] [data-value="none"]');
    await cdp.until(`${state}.info.stats.leaf_cards === ${cards.leaves} && ${ready}`, 8000, "no season");
    check("a season changes the leaves and comes back", autumn < cards.leaves * 0.9 && autumn > cards.leaves * 0.5, { autumn, all: cards.leaves });
    await cdp.click('[data-workspace="wind"]');
    await cdp.until(`!!document.querySelector("[data-conditions-panel]") && !!document.querySelector("[data-gusts]")`, 4000, "wind workspace");
    await cdp.click('[data-condition="storm"]');
    await cdp.until(`${state}.prefs.viewports["viewport:1"].windStrength === 1 && window.__treegenView.wind.uWindStrength.value === 1`, 3000, "storm");
    const glb0 = await cdp.eval(`${state}.info.glb`);
    await cdp.click('[data-tree-kind="supple"]');
    await cdp.until(`window.__treegenView.wind.uWindBody.value.z > 0.3`, 3000, "wind helper");
    await sleep(600);
    check("the wind helper changes the motion, not the mesh", (await cdp.eval(`${state}.doc.graph.nodes.find(n => n.type === "tree_output").params.wind_branch`)) === 24 && (await cdp.eval(`${state}.info.glb`)) === glb0);
    await cdp.key("z", 2);
    await cdp.click('[data-condition="breeze"]');
    await cdp.click('[data-tab="bones"]');
    await cdp.until(`!!document.querySelector('[data-bones-panel="off"]')`, 3000, "bones panel");
    await cdp.click('[data-bones-panel] [data-bool="bones"]');
    await cdp.until(`+document.querySelector("[data-bones-panel]").dataset.bonesPanel > 5 && !window.__treegenView.windEnabled`, 6000, "bones");
    await cdp.click('[data-bone]');
    check("the skeleton is listed, drawn and holds the tree still", (await cdp.eval(`document.querySelectorAll("[data-bone]").length`)) > 3 && (await cdp.eval(`${state}.info.glb`)) === glb0);
    await cdp.key("z", 2);
    await cdp.click('[data-tab="gusts"]');
    await cdp.click('[data-workspace="model"]');
    await cdp.until(`!!document.querySelector('[data-panel="graph"]')`, 4000, "model workspace");
    await cdp.click('[data-tabs="inspector"] [data-tab-id="output"]');
    await cdp.until(`document.querySelectorAll("[data-lod-row]").length === 3`, 3000, "LOD table");
    await cdp.click("[data-lod-add]");
    await cdp.until(`document.querySelectorAll("[data-lod-row]").length === 4`, 3000, "one more LOD");
    await cdp.click('[data-lod-row="3"] button');
    await cdp.until(`${state}.lod === 3 && ${ready} && document.querySelector('[data-lod-row="3"] output').textContent !== "–"`, 15000, "LOD 3 shown");
    await cdp.click('[data-lod-row="0"] button');
    await cdp.click('[data-lod-remove="3"]');
    await cdp.until(`document.querySelectorAll("[data-lod-row]").length === 3 && ${state}.lod === 0 && ${ready}`, 15000, "LOD removed");
    check("the LOD table adds, shows and removes a LOD", true);
    await cdp.click('[data-tab="scene"]');
    await cdp.click('[data-scene-node="trunk"]');
    await cdp.until(`${state}.selection.join() === "trunk" && !!document.querySelector('[data-inspector="trunk"]')`, 3000, "scene panel");
    check("the scene panel selects a node", true);
    await cdp.click('[data-tab="library"]');
    await cdp.click('[data-vp-tool="show"]');
    await cdp.until(`!!document.querySelector('[data-vp="mode"] [data-value="normals"]')`, 3000, "show menu");
    await cdp.click('[data-vp="mode"] [data-value="normals"]');
    await cdp.until(`(() => { let flat = 0; window.__treegenView.tree.traverse(o => { if (o.isMesh && o.material.uniforms?.channel?.value === 5) flat++; }); return flat > 0; })()`, 3000, "normals mode");
    await cdp.key("Escape");
    await cdp.eval(`${state}.view("viewport:1", {mode: "lit"})`);
    check("render modes draw one part of the material", true);

    // 7c. branches edited by hand: choose, bend, draw, hide, and undo all of it
    await cdp.click('[data-tool="stem"]');
    await cdp.until(`${state}.stems.length > 3 && !window.__treegenView.windEnabled && !!document.querySelector('[data-stem-panel=""]')`, 6000, "branch tool");
    await sleep(500);
    const where = (path, t) => cdp.eval(`window.__treegenView.stems.screen(${JSON.stringify(path)}, ${t})`);
    const edits = `${state}.doc.graph.nodes.flatMap(n => n.params.edits ?? [])`;
    const bough = await cdp.eval(`${state}.stems.filter(s => s.level === 1).sort((a, b) => b.radii[0] - a.radii[0])[0].path`);
    const mid = await where(bough, 0.35);
    await cdp.drag(mid, mid);
    await cdp.until(`!!${state}.stem && !!document.querySelector('[data-stem-panel]:not([data-stem-panel=""])')`, 4000, "branch chosen");
    const chosen = await cdp.eval(`${state}.stem`);
    const end = await where(chosen, 1);
    await cdp.drag(end, [end[0] + 30, end[1] - 40]);
    await cdp.until(`${edits}.some(r => r.stem === ${JSON.stringify(chosen)} && r.bend?.length === 1) && ${state}.status === "ready"`, 8000, "branch bent");
    check("one branch is chosen and bent by its tip", true, chosen);
    await cdp.click('[data-tool="draw"]');
    await sleep(700);
    const root = await where("trunk:0", 0.3);
    await cdp.drag(root, [root[0] + 110, root[1] - 40]);
    await cdp.until(`${edits}.some(r => r.draw === 0 && r.on === "trunk:0") && ${state}.status === "ready" && ${state}.stems.some(s => s.drawn && s.path === ${state}.stem)`, 8000, "branch drawn");
    check("a branch is drawn out of the trunk and stays chosen", true);
    await cdp.key("Delete");
    await cdp.until(`!${edits}.some(r => r.draw === 0) && ${state}.stem === null`, 4000, "drawn branch deleted");
    await cdp.click('[data-stem-act="clear"]');
    await cdp.until(`${edits}.length === 0`, 4000, "all undone");
    await cdp.key("Escape");
    await cdp.until(`${state}.tool === "rules" && ${state}.status === "ready"`, 6000, "back to the rules");
    check("Del and Esc work on branches, not on the graph", (await cdp.eval(`${state}.doc.graph.nodes.length`)) > 5);

    // 8. command palette (Ctrl+K)
    await cdp.key("k", 2);
    await cdp.until(`!!document.querySelector('[data-dialog="palette"] input')`, 3000, "palette");
    await cdp.eval(`document.querySelector('[data-dialog="palette"] input').focus()`);
    await cdp.send("Input.insertText", { text: "layout:columns" });
    await cdp.until(`document.querySelectorAll('[data-dialog="palette"] [cmdk-item]').length === 1`, 3000, "palette filter");
    await cdp.key("Enter");
    await cdp.until(`!document.querySelector('[data-dialog="palette"]') && ${state}.layout.kind === "split" && ${state}.layout.children.length === 4`, 4000, "palette runs the command");
    check("command palette finds and runs a command", true);
    await run("layout:default");

    // 8b. About: product name, creator links and both company logos (served by the editor build)
    await run("about");
    await cdp.until(`[...document.querySelectorAll('[data-about="creator"] img')].filter(i => i.complete && i.naturalWidth > 1).length === 2`, 5000, "about logos");
    check("about shows the name, the creator and both logos", await cdp.eval(`(() => { const d = document.querySelector('[data-dialog="about"]');
      return !!d && d.textContent.includes("AskrGarden") && !!d.querySelector('a[href="https://github.com/simstm"]') && !!d.querySelector('a[href="https://sims.dev.br"]'); })()`));
    await cdp.key("Escape");
    await cdp.until(`!document.querySelector('[data-dialog="about"]')`, 3000, "about closes");

    // 8c. File > Install engine support: the Unity package is copied into a folder
    await run("engines");
    await cdp.until(`!!document.querySelector('[data-engine="unity"][data-available="true"]')`, 8000, "engine list");
    await cdp.click('[data-engine="unity"]');
    await cdp.setValue('[data-engines="dest"]', ABS("out/ui-smoke"));
    await cdp.until(`!!document.querySelector('[data-engines="run"]:not(:disabled)')`, 3000, "engine install button");
    await cdp.click('[data-engines="run"]');
    await cdp.until(`!!document.querySelector('[data-engines-result], [data-engines="error"]')`, 20000, "engine install result");
    const enginePkg = join(OUT, "br.dev.sims.askrgarden.forest");
    check("install engine support copies the Unity package", existsSync(join(enginePkg, "package.json")) && existsSync(join(enginePkg, "Shaders", "AskrVegetation.shader")),
      await cdp.eval(`document.querySelector('[data-engines="error"]')?.textContent ?? document.querySelector('[data-engines-result]')?.dataset.enginesResult`));
    await cdp.key("Escape");
    await cdp.until(`!document.querySelector('[data-engines="run"]')`, 3000, "engine dialog closed");

    // 8c'. Preferences in tabs; the Forge apps page answers
    await run("prefs");
    await cdp.until(`document.querySelectorAll('[data-tabs="prefs"] [data-tab-id]').length === 4`, 3000, "preferences tabs");
    await cdp.click('[data-tab-id="apps"]');
    await cdp.until(`!!document.querySelector('[data-pref="app-link"]:not(:disabled)')`, 15000, "Forge apps page");
    await cdp.click('[data-tab-id="files"]');
    await cdp.until(`!!document.querySelector('[data-pref="library"]')`, 3000, "files page");
    check("preferences open in tabs", !(await has('[data-pref="app-link"]')));
    await cdp.key("Escape");

    // 8c''. the welcome window opens with no project, brings an unsaved change back and starts from a template
    await cdp.send("Page.navigate", { url: `${base}/` });
    await cdp.until(`!!document.querySelector('[data-dialog="welcome"]') && ${ready}`, 20000, "welcome window");
    check("the welcome window shows six templates and the recent projects",
      await cdp.eval(`document.querySelectorAll('[data-model]').length === 6 && document.querySelectorAll('[data-recent]').length > 0`));
    await cdp.click('[data-welcome="close"]');
    await cdp.until(`!document.querySelector('[data-dialog="welcome"]')`, 3000, "welcome closes");
    await cdp.click('[data-tab-id="tree"]');
    await cdp.until(`!!document.querySelector(".seed input")`, 3000, "tree tab");
    await cdp.setValue(".seed input", "4321", true);
    await cdp.until(`fetch("/api/draft").then((r) => r.json()).then((d) => d.exists && !d.path)`, 12000, "automatic draft");
    await cdp.send("Page.navigate", { url: `${base}/?again=1` });
    await cdp.until(`!!document.querySelector('[data-welcome="recover"]:not(:disabled)') && ${ready}`, 20000, "recover offered");
    await cdp.click('[data-welcome="recover"]');
    await cdp.until(`!document.querySelector('[data-dialog="welcome"]') && ${state}.doc?.seed === 4321`, 8000, "draft recovered");
    check("a recovered draft is still unsaved", await cdp.eval(`${state}.dirty === true && !${state}.path`));
    await run("welcome");
    await cdp.until(`!!document.querySelector('[data-model="bamboo_clump"]')`, 5000, "welcome again");
    await cdp.click('[data-model="bamboo_clump"]');
    await cdp.until(`!!document.querySelector('[data-ask="ok"]')`, 5000, "unsaved warning");
    await sleep(400); // the box takes the pointer over from the window behind it
    await cdp.click('[data-ask="ok"]');
    await cdp.until(`!document.querySelector('[data-dialog="welcome"]') && /bamboo/.test(${state}.path ?? "") && ${ready}`, 30000, "template opens");
    check("a template is an example: saving asks where", await cdp.eval(`${state}.example === true || !!${state}.path`));

    // 8d. Help > Leave your feedback: the form checks itself, then the server relays only the API's keys
    await run("feedback");
    await cdp.until(`!!document.querySelector('[data-feedback="send"]')`, 3000, "feedback dialog");
    await cdp.click('[data-feedback="send"]');
    await cdp.until(`!!document.querySelector('[data-feedback="note"]')`, 3000, "feedback form check");
    const refusedLocally = feedbackSeen.length === 0;
    await cdp.setValue('[data-feedback="name"]', "Smoke Test");
    await cdp.setValue('[data-feedback="email"]', "smoke@example.com");
    await cdp.setValue('[data-feedback="type"]', "feature");
    await cdp.click('[data-star="4"]');
    await cdp.setValue('[data-feedback="comment"]', "Sent by the UI smoke test to a local fake API.");
    await cdp.click('[data-feedback="more"]');
    await cdp.until(`!!document.querySelector('[data-feedback="liked"]')`, 2000, "optional feedback fields");
    await cdp.setValue('[data-feedback="liked"]', "the impostor");
    await cdp.click('[data-feedback="send"]');
    await cdp.until(`!document.querySelector('[data-feedback="send"]')`, 10000, "feedback sent and dialog closed");
    const fb = feedbackSeen[0]?.body ?? {};
    const allowed = ["origin", "type", "rating", "liked", "disliked", "comment", "email", "name", "client"];
    check("feedback dialog checks the form, then relays only the API's keys",
      refusedLocally && feedbackSeen.length === 1 && fb.origin === "askrgarden" && fb.type === "feature" && fb.rating === 4 &&
        fb.liked === "the impostor" && Object.keys(fb).every((k) => allowed.includes(k)) && /^[0-9a-f-]{36}$/.test(feedbackSeen[0].key ?? ""),
      { count: feedbackSeen.length, body: fb });

    // 9. gallery: thumbnails, search, templates, open
    await cdp.key("o", 2);
    await cdp.until(`!!document.querySelector('[data-gallery-folder="@examples"]')`, 15000, "gallery opens");
    await cdp.click('[data-gallery-folder="@examples"]'); // the user's folder is empty here: the samples are the examples
    await cdp.until(`document.querySelectorAll("[data-project]").length >= 5`, 15000, "gallery lists projects");
    await cdp.until(`[...document.querySelectorAll("[data-project] img")].filter(i => i.complete && i.naturalWidth > 1).length >= 5`, 60000, "gallery thumbnails");
    check("gallery shows thumbnails", true);
    await cdp.setValue('[data-gallery="search"]', "textured");
    await cdp.until(`document.querySelectorAll("[data-project]").length === 1`, 3000, "gallery search");
    check("gallery search filters by name", true);
    await cdp.setValue('[data-gallery="search"]', "");
    await cdp.click('[data-gallery-tab="templates"]');
    await cdp.until(`document.querySelectorAll("[data-template]").length >= 5`, 10000, "templates");
    await cdp.click('[data-gallery-tab="projects"]');
    await cdp.until(`!!document.querySelector('[data-project="samples/broadleaf_textured.askrgarden"]')`, 5000, "textured sample card");
    await cdp.click('[data-project="samples/broadleaf_textured.askrgarden"]', { count: 2 });
    await cdp.until(`${state}.path === "samples/broadleaf_textured.askrgarden" && ${ready}`, 30000, "open from the gallery");
    check("gallery opens a project", !(await has('[data-dialog="gallery"]')));

    // 10. textures: the material node shows a thumbnail, the inspector a preview; a file from the computer is uploaded
    await cdp.until(`[...document.querySelectorAll("img[data-node-thumb]")].some(i => i.complete && i.naturalWidth > 1)`, 60000, "node thumbnail");
    check("material nodes show their texture", true);
    const mat = await cdp.eval(`${state}.doc.graph.nodes.find(n => n.type === "pbr_material" && n.params.base_color?.path).id`);
    await selectNode(mat);
    await cdp.until(`(() => { const i = document.querySelector('[data-param="base_color"] img[data-tex-preview]'); return !!i && i.complete && i.naturalWidth > 1; })()`, 10000, "texture preview");
    check("inspector previews the selected image", true);

    // 10a. Make with PBrokkR: the dialog opens from the material node and says whether PBrokkR is on this machine
    await cdp.until(`!!document.querySelector('[data-path="make-pbrokkr"]')`, 5000, "PBrokkR button");
    await cdp.click('[data-path="make-pbrokkr"]');
    await cdp.until(`!!document.querySelector('[data-pbrgen="found"], [data-pbrgen="missing"]')`, 15000, "PBrokkR dialog");
    const pbk = await cdp.eval(`({ found: !!document.querySelector('[data-pbrgen="found"]'), run: !!document.querySelector('[data-pbrgen="run"]:disabled') })`);
    check("PBrokkR dialog opens and reports whether PBrokkR was found", pbk.run, pbk); // no picture chosen yet: Run is off
    await cdp.click('[data-pbrgen="cancel"]');
    await cdp.until(`!document.querySelector('[data-pbrgen="run"]')`, 3000, "PBrokkR dialog closed");
    await run("saveAs");
    await cdp.until(`!!document.querySelector('[data-save="name"]')`, 8000, "save tree dialog"); // the dialog grows when the library loads: wait, or the click misses
    await cdp.click('[data-save="other"]'); // "Other folder…": the free file dialog, where a full path can be typed
    await cdp.until(`!!document.querySelector('[data-file="name"]')`, 5000, "save as box");
    await cdp.setValue('[data-file="name"]', ABS("out/ui-smoke/textured.askrgarden"));
    await cdp.until(`!!document.querySelector('[data-file="ok"]:not(:disabled)')`, 10000, "folder listed"); // the button waits for the folder
    await cdp.click('[data-file="ok"]');
    await cdp.until(`${state}.path === "out/ui-smoke/textured.askrgarden"`, 60000, "save textured copy");
    await selectNode(mat);
    await cdp.eval(`(async () => {
      const c = document.createElement("canvas"); c.width = c.height = 32;
      const g = c.getContext("2d"); g.fillStyle = "#7a5230"; g.fillRect(0, 0, 32, 32); g.fillStyle = "#3d2a18"; g.fillRect(0, 0, 16, 16);
      const blob = await new Promise(r => c.toBlob(r, "image/jpeg", 0.9));
      const dt = new DataTransfer(); dt.items.add(new File([blob], "My Bark.jpg", {type: "image/jpeg"}));
      const input = document.querySelector('[data-param="base_color"] input[data-tex-input]');
      input.files = dt.files; input.dispatchEvent(new Event("change", {bubbles: true}));
    })()`);
    await cdp.until(`(p => p.startsWith("textures/") && p.toLowerCase().endsWith(".png"))(${state}.doc.graph.nodes.find(n => n.id === ${JSON.stringify(mat)}).params.base_color.path)`, 15000, "upload sets the texture");
    const up = await cdp.eval(`${state}.doc.graph.nodes.find(n => n.id === ${JSON.stringify(mat)}).params.base_color.path`);
    check("a JPEG from the computer is uploaded as PNG beside the project", existsSync(join(OUT, up)), up);
    await cdp.until(`${ready} && ${state}.errors.length === 0`, 30000, "build with the uploaded texture");

    // 10b. an imported tree brings its own sun and sky; the Light menu gives ours back
    const lit = JSON.parse(readFileSync(join(OUT, "smoke.askrgarden"), "utf8"));
    lit.source = { spm: { light: { azimuth: 90, elevation: 30, color: [1, 0.5, 0.25], intensity: 2, sky: [0.4, 0.6, 0.9], horizon: [0.8, 0.9, 1], ground: [0.6, 0.6, 0.5], ambient: 0.75 } } };
    writeFileSync(join(OUT, "lit.askrgarden"), JSON.stringify(lit));
    await cdp.send("Page.navigate", { url: `${base}/?project=out/ui-smoke/lit.askrgarden` });
    await cdp.until(`${state}.path === "out/ui-smoke/lit.askrgarden" && ${ready} && !!window.__treegenView?.hasTree`, 30000, "tree with its own light");
    const sunAt = `(() => { const s = window.__treegenView.sun, d = s.position.clone().sub(s.target.position).normalize();
      return {x: +d.x.toFixed(2), y: +d.y.toFixed(2), blue: +s.color.b.toFixed(2)}; })()`;
    await cdp.until(`(s => s.x === 0.87 && s.y === 0.5 && s.blue < 0.1)(${sunAt})`, 5000, "sun of the file");
    await cdp.click('[data-vp-tool="light"]');
    await cdp.until(`!!document.querySelector('[data-vp="file-light"]') && !document.querySelector('[data-scene="sunAzimuth"]')`, 3000, "light menu of an imported tree");
    await cdp.eval(`(e => (e.matches("input,button") ? e : e.querySelector("input,button")).click())(document.querySelector('[data-vp="file-light"]'))`);
    await cdp.until(`(s => s.blue > 0.5)(${sunAt}) && !!document.querySelector('[data-scene="sunAzimuth"]')`, 3000, "our sun again");
    await cdp.key("Escape");
    await cdp.eval(`${state}.view("viewport:1", {fileLight: true})`);
    check("the light of an imported file is used and can be turned off", true);

    // 11. the impostor preview: the server bakes the atlases, the viewport swaps the mesh for the impostor quad
    await cdp.send("Page.navigate", { url: `${base}/?project=out/ui-smoke/smoke.askrgarden` });
    // the page before this one is "ready" too: wait for this project
    await cdp.until(`${state}.path === "out/ui-smoke/smoke.askrgarden" && ${ready} && !!window.__treegenView?.hasTree`, 30000, "reload for the impostor");
    await cdp.eval(`${state}.view("viewport:1", {lod: -1})`);
    await cdp.until(`!!window.__treegenView?.quad && !!document.querySelector(".impostor-stats")`, 180000, "impostor bake");
    await sleep(800);
    const imp = await cdp.eval(`(() => {
      const v = window.__treegenView;
      v.renderer.render(v.scene, v.camera);
      const src = v.renderer.domElement;
      const c = document.createElement("canvas");
      c.width = 200; c.height = 200;
      const g = c.getContext("2d");
      g.drawImage(src, 0, 0, 200, 200);
      const px = g.getImageData(0, 0, 200, 200).data;
      let green = 0;
      for (let i = 0; i < px.length; i += 4) if (px[i + 1] > px[i] + 15 && px[i + 1] > px[i + 2] + 15) green++;
      return {green, treeHidden: !v.tree.visible, grid: v.quad.userData.impostor.grid};
    })()`);
    check("impostor preview draws the baked tree in place of the mesh", imp.treeHidden && imp.grid === 8 && imp.green > 300, imp);
    await cdp.eval(`document.querySelector('input[data-imp="compare"]').click()`);
    await sleep(300);
    // what the server answers when the computer has no card to draw impostors with
    await cdp.eval(`window.dispatchEvent(new CustomEvent("askr:gpu-notice", { detail: { kind: "missing", reason: "no graphics card was found" } }))`);
    await cdp.until(`document.querySelector('[data-dialog="ask"]')?.textContent.includes("no graphics card was found")`, 5000, "graphics card notice");
    await cdp.eval(`document.querySelector('[data-ask="cancel"]').click()`);
    await cdp.until(`!document.querySelector('[data-dialog="ask"]')`, 5000, "graphics card notice closed");
    check("without a graphics card the person is told once", await cdp.eval(`!document.querySelector('[data-dialog="prefs"]')`));
    check("impostor side by side shows the mesh too", await cdp.eval(`window.__treegenView.tree.visible`));
    await cdp.eval(`document.querySelector('input[data-imp="compare"]').click()`);
    await cdp.eval(`${state}.view("viewport:1", {lod: 0})`);
    await cdp.until(`!window.__treegenView.quad && window.__treegenView.tree.visible`, 10000, "back to LOD0");

    if (shotPath) {
      await cdp.send("Page.navigate", { url: `${base}/?project=samples/library/broadleaf/english_oak.askrgarden` });
      await cdp.until(ready, 30000, "screenshot build");
      await sleep(800);
      await cdp.click('[data-node-id="boughs"] .tnode-head');
      await sleep(1500);
      await cdp.shot(resolve(ROOT, shotPath));
      checks.push({ name: "screenshot", ok: true, detail: shotPath });
    }
    const errorsInConsole = await cdp.eval(`${state}.errors.length`);
    check("no graph errors at the end", errorsInConsole === 0, errorsInConsole);
    console.log(JSON.stringify({ ok: true, seconds: (Date.now() - t0) / 1000, browser, checks }));
    cdp.close();
  } catch (e) {
    const at = await editor?.eval(`(() => { const s = window.__treegen ?? {}, v = window.__treegenView ?? {}; return { path: s.path, status: s.status, lod: s.lod,
      errors: s.errors?.length, builds: s.builds, info: s.info && Object.keys(s.info), tree: v.hasTree, quad: !!v.quad, wind: v.windEnabled,
      viewport: s.prefs?.viewports?.["viewport:1"], status_bar: document.querySelector(".statusbar")?.textContent, toasts: [...document.querySelectorAll(".toast")].map((t) => t.textContent) }; })()`).catch(() => null);
    console.log(JSON.stringify({ ok: false, error: String(e.message ?? e), at, checks, server: serverLog.slice(-2000) }));
    process.exitCode = 1;
  } finally {
    // The Edge launcher we spawned may already have handed off to the real browser and exited, so killing it
    // leaves the browser (and its GPU/renderer helpers) running and holding the profile. Ask the browser to quit.
    try {
      const version = await (await fetch(`http://127.0.0.1:${dport}/json/version`)).json();
      const b = await Cdp.open(version.webSocketDebuggerUrl);
      await Promise.race([b.send("Browser.close").catch(() => {}), sleep(2000)]);
      b.close();
    } catch {} // already gone
    fakeApi.close();
    for (const child of [chrome, server]) {
      if (process.platform === "win32" && child.pid) spawnSync("taskkill", ["/PID", String(child.pid), "/T", "/F"]);
      else child.kill();
    }
    await sleep(500);
    try {
      rmSync(profile, { recursive: true, force: true, maxRetries: 10, retryDelay: 300 });
    } catch {} // the browser may still hold a file for a moment; .cache/ is never committed
    if (!args.includes("--keep")) rmSync(OUT, { recursive: true, force: true });
  }
}

main().finally(() => setTimeout(() => process.exit(), 300));
