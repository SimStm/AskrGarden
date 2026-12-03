#!/usr/bin/env node
// UI smoke test of the editor: drives the system Edge or Chrome headless through the DevTools protocol (Node's
// built-in WebSocket, no npm package). Flow (knowledge/roadmap/done/web-editor): open a sample, change a param, the
// viewport rebuilds, save as, reopen gives the same document, export from the editor equals the CLI export.
//
//   node scripts/ui_smoke.mjs [--screenshot docs/images/editor.png] [--keep]
//
// Needs web/dist (npm run build in web/) and .venv. Prints one JSON line; exit code 0 when every check passes.
import { spawn, spawnSync } from "node:child_process";
import { existsSync, mkdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import net from "node:net";

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const args = process.argv.slice(2);
const shotPath = args.includes("--screenshot") ? args[args.indexOf("--screenshot") + 1] : null;
const PY = process.platform === "win32" ? join(ROOT, ".venv", "Scripts", "python.exe") : join(ROOT, ".venv", "bin", "python");
const OUT = join(ROOT, "out", "ui-smoke");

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
  /** A real mouse click (pressed and released) at the centre of the first element matching `selector`. */
  async click(selector) {
    const pt = await this.eval(`(() => {
      const el = document.querySelector(${JSON.stringify(selector)});
      if (!el) return null;
      el.scrollIntoView({block: "center", inline: "center"});
      const r = el.getBoundingClientRect();
      return [r.x + r.width / 2, r.y + Math.min(r.height / 2, 10)];
    })()`);
    if (!pt) throw new Error(`no element ${selector}`);
    for (const type of ["mousePressed", "mouseReleased"]) {
      await this.send("Input.dispatchMouseEvent", { type, x: pt[0], y: pt[1], button: "left", clickCount: 1 });
    }
  }
  close() {
    this.ws.close();
  }
  /** Waits until `expr` is truthy. Return plain values: a DOM node cannot be returned by value (use `!!`). */
  async until(expr, ms = 30000, what = expr) {
    const end = Date.now() + ms;
    while (Date.now() < end) {
      const v = await this.eval(expr).catch(() => undefined);
      if (v) return v;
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

  const port = await freePort();
  const server = spawn(PY, ["-m", "treegen", "serve", "--port", String(port), "--root", ROOT], {
    cwd: ROOT,
    stdio: ["ignore", "pipe", "pipe"],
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
      "--use-angle=swiftshader",
      "--enable-unsafe-swiftshader",
      "about:blank",
    ],
    { stdio: "ignore" },
  );

  const t0 = Date.now();
  try {
    const base = `http://127.0.0.1:${port}`;
    await waitHttp(`${base}/api/presets`);
    const targets = await (await waitHttp(`http://127.0.0.1:${dport}/json/list`)).json();
    const page = targets.find((t) => t.type === "page");
    const cdp = await Cdp.open(page.webSocketDebuggerUrl);
    await cdp.send("Runtime.enable");
    await cdp.send("Page.enable");
    await cdp.send("Emulation.setDeviceMetricsOverride", { width: 1600, height: 950, deviceScaleFactor: 1, mobile: false });

    // 1. open a sample: the tree builds and the viewport gets a GLB
    await cdp.send("Page.navigate", { url: `${base}/?project=samples/broadleaf.treegen.json` });
    await cdp.until(ready, 30000, "first build");
    const first = await cdp.eval(`({stems: ${state}.info.stats.stems, tris: ${state}.info.stats.lods[0].triangles, glb: ${state}.info.glb})`);
    check("sample builds", first.stems > 10 && first.tris > 1000, first);
    check("graph shows every node", await cdp.eval(`document.querySelectorAll(".react-flow__node").length === ${state}.doc.graph.nodes.length`));
    const glbOk = await cdp.eval(`fetch("/api/glb/${first.glb}").then(r => r.arrayBuffer()).then(b => new TextDecoder().decode(new Uint8Array(b, 0, 4)))`);
    check("viewport GLB is served", glbOk === "glTF", glbOk);

    // 2. select the trunk and change a param through the inspector: the tree rebuilds with more stems
    for (let i = 0; i < 20 && !(await cdp.eval(`!!document.querySelector('[data-inspector="trunk"]')`)); i++) {
      await cdp.click('[data-node-id="trunk"] .tnode-head');
      await sleep(250);
    }
    await cdp.until(`!!document.querySelector('[data-inspector="trunk"] [data-param="count"] .num-text')`, 5000, "inspector");
    await cdp.eval(`(() => {
      const el = document.querySelector('[data-param="count"] .num-text');
      Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value").set.call(el, "2");
      el.dispatchEvent(new Event("input", {bubbles: true}));
      el.dispatchEvent(new KeyboardEvent("keydown", {key: "Enter", bubbles: true}));
    })()`);
    await cdp.until(`${ready} && ${state}.info.stats.stems > ${first.stems}`, 30000, "rebuild after edit");
    const edited = await cdp.eval(`({stems: ${state}.info.stats.stems, dirty: ${state}.dirty, count: ${state}.doc.graph.nodes.find(n => n.id === "trunk").params.count})`);
    check("param edit rebuilds", edited.count === 2 && edited.dirty, edited);

    // 3. save as, then reopen: same document
    await cdp.eval(`window.prompt = () => "out/ui-smoke/smoke.treegen.json"`);
    await cdp.eval(`[...document.querySelectorAll(".topbar button")].find(b => /Salvar como|Save as/.test(b.textContent)).click()`);
    await cdp.until(`${state}.path === "out/ui-smoke/smoke.treegen.json" && !${state}.dirty`, 10000, "save");
    const saved = await cdp.eval(`JSON.stringify(${state}.doc)`);
    await cdp.send("Page.navigate", { url: `${base}/?project=out/ui-smoke/smoke.treegen.json` });
    await cdp.until(`${ready} && ${state}.path === "out/ui-smoke/smoke.treegen.json"`, 30000, "reopen");
    check("reopen gives the same document", (await cdp.eval(`JSON.stringify(${state}.doc)`)) === saved);

    // 4. export from the editor dialog; the GLB equals the CLI export of the same file
    await cdp.eval(`[...document.querySelectorAll(".topbar button")].find(b => /Exportar|Export/.test(b.textContent)).click()`);
    await cdp.until(`!!document.querySelector(".modal input[placeholder]")`, 5000, "export dialog");
    await cdp.eval(`(() => {
      const el = document.querySelector(".modal input[placeholder]");
      Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value").set.call(el, "out/ui-smoke/editor");
      el.dispatchEvent(new Event("input", {bubbles: true}));
    })()`);
    await cdp.eval(`document.querySelector(".modal .primary").click()`);
    const files = await cdp.until(`document.querySelector(".export-result") && [...document.querySelectorAll(".export-result li")].map(l => l.textContent)`, 60000, "export");
    const glbRel = files.find((f) => f.endsWith(".glb"));
    check("editor export writes a GLB", !!glbRel, files);
    await cdp.eval(`document.querySelector(".modal-back").click()`);
    const cli = spawnSync(PY, ["-m", "treegen", "export", "out/ui-smoke/smoke.treegen.json", "-f", "glb", "-o", "out/ui-smoke/cli"], {
      cwd: ROOT,
      encoding: "utf-8",
    });
    check("CLI export runs", cli.status === 0, cli.stderr);
    const a = readFileSync(join(ROOT, glbRel));
    const b = readFileSync(join(OUT, "cli", glbRel.split("/").pop()));
    check("editor export bytes = CLI export bytes", a.equals(b), { editor: a.length, cli: b.length });

    // 5. the language switch changes chrome strings
    const before = await cdp.eval(`document.querySelector(".lang").textContent`);
    await cdp.eval(`document.querySelector(".lang").click()`);
    await sleep(200);
    check("language switch", (await cdp.eval(`document.querySelector(".lang").textContent`)) !== before);
    await cdp.eval(`document.querySelector(".lang").click()`);

    // 6. the impostor preview: the server bakes the atlases, the viewport swaps the mesh for the impostor quad
    await cdp.eval(`(() => {
      const sel = document.querySelector('select[title="LOD"]');
      Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, "value").set.call(sel, "-1");
      sel.dispatchEvent(new Event("change", {bubbles: true}));
    })()`);
    await cdp.until(`!!window.__treegenView?.quad && !!document.querySelector(".impostor-stats")`, 90000, "impostor bake");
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
    check("impostor side by side shows the mesh too", await cdp.eval(`window.__treegenView.tree.visible`));
    if (shotPath) {
      // docs/images/impostor.png beside the editor screenshot: the viewport with mesh (left) and impostor (right)
      await sleep(1200);
      const r = await cdp.eval(`(() => { const b = document.querySelector(".viewport-canvas").getBoundingClientRect();
        return {x: b.x, y: b.y, width: b.width, height: b.height}; })()`);
      const shot = await cdp.send("Page.captureScreenshot", { format: "png", clip: { ...r, scale: 1 } });
      const impPath = resolve(ROOT, dirname(shotPath), "impostor.png");
      writeFileSync(impPath, Buffer.from(shot.data, "base64"));
      checks.push({ name: "impostor screenshot", ok: true, detail: impPath });
    }
    await cdp.eval(`(() => {
      const sel = document.querySelector('select[title="LOD"]');
      Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, "value").set.call(sel, "0");
      sel.dispatchEvent(new Event("change", {bubbles: true}));
    })()`);
    await cdp.until(`!window.__treegenView.quad && window.__treegenView.tree.visible`, 10000, "back to LOD0");

    if (shotPath) {
      await cdp.send("Page.navigate", { url: `${base}/?project=samples/broadleaf_textured.treegen.json` });
      await cdp.until(ready, 30000, "screenshot build");
      await sleep(800);
      await cdp.click('[data-node-id="boughs"] .tnode-head');
      await sleep(1500);
      const shot = await cdp.send("Page.captureScreenshot", { format: "png" });
      mkdirSync(dirname(resolve(ROOT, shotPath)), { recursive: true });
      writeFileSync(resolve(ROOT, shotPath), Buffer.from(shot.data, "base64"));
      checks.push({ name: "screenshot", ok: true, detail: shotPath });
    }
    const errorsInConsole = await cdp.eval(`${state}.errors.length`);
    check("no graph errors at the end", errorsInConsole === 0, errorsInConsole);
    console.log(JSON.stringify({ ok: true, seconds: (Date.now() - t0) / 1000, browser, checks }));
    cdp.close();
  } catch (e) {
    console.log(JSON.stringify({ ok: false, error: String(e.message ?? e), checks, server: serverLog.slice(-2000) }));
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
