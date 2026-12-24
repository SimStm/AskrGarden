#!/usr/bin/env node
// GPU and CPU time of one frame of the editor's own preview, with the wind running, on this computer's GPU (headless
// Edge or Chrome), and a picture of it. Needs web/dist and .venv; uses a scratch library, never your own.
//   node scripts/render_bench/editor.mjs [--tag before] [--samples library/broadleaf/english_oak,birch] [--dpr 2] [--dist web/dist] [--probe] [--software]
import { spawn, spawnSync } from "node:child_process";
import { existsSync, mkdirSync, rmSync, writeFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "..", "..");
const OUT = join(ROOT, "out", "render-bench");
const args = process.argv.slice(2);
const opt = (name, def) => (args.includes(name) ? args[args.indexOf(name) + 1] : def);
const TAG = opt("--tag", "now");
const PY = process.platform === "win32" ? join(ROOT, ".venv", "Scripts", "python.exe") : join(ROOT, ".venv", "bin", "python");
const BROWSER = [process.env.TREEGEN_BROWSER, "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
  "C:/Program Files/Google/Chrome/Application/chrome.exe", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
  "/usr/bin/google-chrome", "/usr/bin/chromium"].filter(Boolean).find(existsSync);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const port = 21000 + Math.floor(Math.random() * 9000);
const dport = port + 10000;
const scratch = join(ROOT, ".cache", `render-bench-${port}`);
mkdirSync(scratch, { recursive: true });
mkdirSync(OUT, { recursive: true });
const boot = `import sys, pathlib, runpy, treegen.server as s; s.WEB_DIST = pathlib.Path(sys.argv.pop(1)); runpy.run_module("treegen", run_name="__main__")`;
const server = spawn(PY, ["-c", boot, resolve(opt("--dist", join(ROOT, "web", "dist"))), "serve", "--port", String(port), "--root", ROOT, "--library", join(scratch, "library")], { cwd: ROOT, stdio: "ignore" });
const browser = spawn(BROWSER, ["--headless=new", `--remote-debugging-port=${dport}`, `--user-data-dir=${join(scratch, "profile")}`, "--no-first-run",
  "--disable-extensions", ...(args.includes("--software") ? ["--disable-gpu", "--enable-unsafe-swiftshader"] : ["--enable-gpu"]), "--enable-privileged-webgl-extension", "--window-size=1920,1080", "about:blank"], { stdio: "ignore" });
const json = async (url) => {
  for (let i = 0; i < 200; i++) {
    const r = await fetch(url).then((x) => (x.ok ? x.json() : null)).catch(() => null);
    if (r) return r;
    await sleep(100);
  }
  throw new Error(`no answer: ${url}`);
};
// what each part of the picture costs on the GPU: the same frame drawn over and over with that part switched off
const PROBE = `(async () => {
  const v = window.__treegenView, r = v.renderer, gl = r.getContext(), ext = gl.getExtension("EXT_disjoint_timer_query_webgl2");
  const own = r.render.bind(r); r.render = () => {};
  const leaves = []; v.tree.traverse((o) => o.isMesh && o.material.alphaTest > 0 && leaves.push(o.material));
  const parts = { all: () => () => {}, "shadow map kept": () => () => {}, "no grid": () => { const g = v.soil?.uAskrGrid, o = g?.value; g ? (g.value = 0) : (v.sceneGrid.visible = false); return () => { g ? (g.value = o) : (v.sceneGrid.visible = true); }; },
    "no ground": () => { v.sceneGround.visible = false; return () => (v.sceneGround.visible = true); }, "no tree": () => { v.tree.visible = false; return () => (v.tree.visible = true); },
    "hard leaf edges": () => { leaves.forEach((m) => (m.alphaToCoverage = false)); return () => leaves.forEach((m) => (m.alphaToCoverage = true)); } };
  const times = {};
  for (let round = 0; round < 12; round++) for (const [name, off] of Object.entries(parts)) {
    const on = off(), q = gl.createQuery();
    for (let i = 0; i < 3; i++) { r.shadowMap.needsUpdate = name !== "shadow map kept"; own(v.scene, v.camera); }
    gl.finish(); gl.beginQuery(ext.TIME_ELAPSED_EXT, q);
    for (let i = 0; i < 10; i++) { r.shadowMap.needsUpdate = name !== "shadow map kept"; own(v.scene, v.camera); }
    gl.endQuery(ext.TIME_ELAPSED_EXT);
    while (!gl.getQueryParameter(q, gl.QUERY_RESULT_AVAILABLE)) await new Promise((f) => setTimeout(f, 4));
    (times[name] ??= []).push(gl.getQueryParameter(q, gl.QUERY_RESULT) / 1e7); on();
  }
  r.render = own;
  return Object.entries(times).map(([part, t]) => ({ part, gpu_ms: +t.sort((a, b) => a - b)[t.length >> 1].toFixed(3) }));
})()`;
const rows = [];
try {
  await json(`http://127.0.0.1:${port}/api/presets`);
  const target = (await json(`http://127.0.0.1:${dport}/json/list`)).find((t) => t.type === "page");
  const ws = new WebSocket(target.webSocketDebuggerUrl);
  await new Promise((r) => ws.addEventListener("open", r));
  let id = 0;
  const pending = new Map();
  ws.addEventListener("message", (e) => {
    const m = JSON.parse(e.data);
    if (m.method === "Runtime.exceptionThrown") console.error("page error:", m.params.exceptionDetails.exception?.description?.slice(0, 400));
    if (m.method === "Runtime.consoleAPICalled" && ["error", "warning"].includes(m.params.type)) console.error("console:", m.params.args.map((a) => a.value ?? a.description).join(" ").slice(0, 600));
    if (m.method === "Page.javascriptDialogOpening") send("Page.handleJavaScriptDialog", { accept: true });
    pending.get(m.id)?.(m.result);
  });
  const send = (method, params = {}) => new Promise((r) => (pending.set(++id, r), ws.send(JSON.stringify({ id, method, params }))));
  const evaluate = async (expression) => {
    const r = await send("Runtime.evaluate", { expression, awaitPromise: true, returnByValue: true });
    if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description);
    return r.result.value;
  };
  await send("Runtime.enable");
  await send("Page.enable");
  await send("Emulation.setDeviceMetricsOverride", { width: 1920, height: 1080, deviceScaleFactor: +opt("--dpr", 2), mobile: false });
  const prefs = opt("--prefs", "{}");
  await send("Page.addScriptToEvaluateOnNewDocument", { source: `localStorage.setItem("treegen.prefs", JSON.stringify({sceneV2:true, lang:"en", ...${prefs}}))` });
  for (const sample of opt("--samples", "library/broadleaf/english_oak,library/conifer/norway_spruce").split(",")) {
    await send("Page.navigate", { url: `http://127.0.0.1:${port}/?project=samples/${sample}.askrgarden` });
    for (let i = 0; i < 1200 && !(await evaluate(`window.__treegen?.status === "ready" && !!window.__treegenView?.tree`).catch(() => false)); i++) await sleep(100);
    await sleep(1500);
    const r = await evaluate(`(async () => {
      const v = window.__treegenView, gl = v.renderer.getContext(), ext = gl.getExtension("EXT_disjoint_timer_query_webgl2");
      const own = v.renderer.render.bind(v.renderer), wait = [], gpu = [], cpu = [], calls = [];
      v.renderer.render = (s, c) => {
        const free = ext && !gl.getQuery(ext.TIME_ELAPSED_EXT, gl.CURRENT_QUERY), q = free && wait.length < 8 && gl.createQuery();
        if (q) gl.beginQuery(ext.TIME_ELAPSED_EXT, q);
        const t = performance.now(); own(s, c); cpu.push(performance.now() - t); calls.push(v.renderer.info.render.triangles);
        if (q) { gl.endQuery(ext.TIME_ELAPSED_EXT); wait.push(q); }
        while (wait.length && gl.getQueryParameter(wait[0], gl.QUERY_RESULT_AVAILABLE)) { const w = wait.shift(); gpu.push(gl.getQueryParameter(w, gl.QUERY_RESULT) / 1e6); gl.deleteQuery(w); }
      };
      const t0 = performance.now();
      await new Promise((r) => setTimeout(r, 4000));
      const s = (performance.now() - t0) / 1000;
      v.renderer.render = own;
      const mid = (a) => +([...a].sort((x, y) => x - y)[a.length >> 1] ?? NaN).toFixed(3), p95 = (a) => +([...a].sort((x, y) => x - y)[Math.floor(a.length * .95)] ?? NaN).toFixed(3);
      const size = [v.renderer.domElement.width, v.renderer.domElement.height];
      return { frames_per_s: +(cpu.length / s).toFixed(1), gpu_ms: mid(gpu), gpu_p95: p95(gpu), cpu_ms: mid(cpu), triangles: Math.max(...calls), size: size.join("x"),
        device: gl.getParameter(gl.getExtension("WEBGL_debug_renderer_info").UNMASKED_RENDERER_WEBGL).slice(0, 60) };
    })()`);
    if (args.includes("--probe")) console.table(await evaluate(PROBE));
    const clip = await evaluate(`(() => { const b = document.querySelector("[data-viewport]").getBoundingClientRect(); return { x: b.x, y: b.y, width: b.width, height: b.height, scale: 1 }; })()`);
    const shot = await send("Page.captureScreenshot", { format: "png", clip });
    const name = sample.split("/").at(-1);
    writeFileSync(join(OUT, `${TAG}-${name}.png`), Buffer.from(shot.data, "base64"));
    rows.push({ sample: name, ...r });
  }
  console.table(rows);
  writeFileSync(join(OUT, `editor-${TAG}.json`), JSON.stringify(rows, null, 2));
} finally {
  for (const p of [browser, server]) process.platform === "win32" ? spawnSync("taskkill", ["/PID", String(p.pid), "/T", "/F"], { stdio: "ignore" }) : p.kill();
  await sleep(500);
  try { rmSync(scratch, { recursive: true, force: true, maxRetries: 20, retryDelay: 500 }); } catch { console.error(`left behind: ${scratch}`); }
}
process.exit(0);
