#!/usr/bin/env node
// Frame time of three.js WebGLRenderer against WebGPURenderer with real AskrGarden trees, on this computer's GPU, in a
// headless Edge or Chrome. Nothing is installed and nothing leaves the computer.
//   askrgarden-cli export samples/library/broadleaf/english_oak.askrgarden -f glb -o out/render-bench
//   node scripts/render_bench/run.mjs [--glb english_oak] [--trees 1,16,64] [--rounds 3] [--a2c]
import { spawn, spawnSync } from "node:child_process";
import { existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import http from "node:http";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = resolve(HERE, "..", "..");
const THREE = join(ROOT, "web", "node_modules", "three");
const OUT = join(ROOT, "out", "render-bench");
const args = process.argv.slice(2);
const opt = (name, def) => (args.includes(name) ? args[args.indexOf(name) + 1] : def);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const BROWSERS = [process.env.TREEGEN_BROWSER, "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe", "C:/Program Files/Google/Chrome/Application/chrome.exe",
  "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", "/usr/bin/google-chrome", "/usr/bin/chromium"].filter(Boolean);

const server = http.createServer((req, res) => {
  const u = new URL(req.url, "http://x");
  const file = u.pathname === "/" ? join(HERE, "index.html") : u.pathname.startsWith("/three/") ? join(THREE, u.pathname.slice(7)) : u.pathname.startsWith("/glb/") ? join(OUT, `${u.pathname.slice(5).replace(/[^\w-]/g, "")}.glb`) : "";
  if (!file || u.pathname.includes("..") || !existsSync(file)) return res.writeHead(404).end();
  const type = file.endsWith("html") ? "text/html" : file.endsWith("js") ? "text/javascript" : "application/octet-stream";
  let body = readFileSync(file);
  if (type === "text/html") body = body.toString().replace("BUILD", u.searchParams.get("r") === "webgpu" ? "three.webgpu.js" : "three.module.js");
  res.writeHead(200, { "content-type": type }).end(body);
});
await new Promise((r) => server.listen(0, "127.0.0.1", r));
const base = `http://127.0.0.1:${server.address().port}`;
const port = 9700 + Math.floor(Math.random() * 200);
mkdirSync(OUT, { recursive: true });
const browser = spawn(BROWSERS.find(existsSync), ["--headless=new", `--remote-debugging-port=${port}`, `--user-data-dir=${join(OUT, `profile-${port}`)}`,
  "--no-first-run", "--enable-gpu", "--enable-unsafe-webgpu", "--enable-webgpu-developer-features", "--disable-gpu-vsync", "--disable-frame-rate-limit",
  "--enable-privileged-webgl-extension", `--window-size=1720,1000`, "about:blank"], { stdio: "ignore" });
const results = [];
try {
  let target;
  for (let i = 0; i < 150 && !target; i++) {
    target = await fetch(`http://127.0.0.1:${port}/json/list`).then((r) => r.json()).then((l) => l.find((x) => x.type === "page")).catch(() => null);
    await sleep(100);
  }
  const ws = new WebSocket(target.webSocketDebuggerUrl);
  await new Promise((r) => ws.addEventListener("open", r));
  let id = 0;
  const pending = new Map();
  ws.addEventListener("message", (e) => {
    const m = JSON.parse(e.data);
    if (m.method === "Runtime.exceptionThrown") console.error("page error:", m.params.exceptionDetails.exception?.description?.slice(0, 300));
    pending.get(m.id)?.(m.result);
  });
  const send = (method, params = {}) => new Promise((r) => (pending.set(++id, r), ws.send(JSON.stringify({ id, method, params }))));
  await send("Runtime.enable");
  const glb = opt("--glb", "english_oak");
  for (const trees of opt("--trees", "1,16,64").split(",")) {
    for (let round = 0; round < +opt("--rounds", 3); round++) {
      for (const r of round % 2 ? ["webgpu", "webgl"] : ["webgl", "webgpu"]) {
        await send("Page.navigate", { url: `${base}/?r=${r}&n=${trees}&glb=${glb}${args.includes("--a2c") ? "&a2c=1" : ""}&shadow=${opt("--shadow", "live")}` });
        let value = "";
        for (let i = 0; i < 300 && !value; i++) {
          await sleep(100);
          value = (await send("Runtime.evaluate", { expression: "window.RESULT ? JSON.stringify(window.RESULT) : ''", returnByValue: true })).result?.value;
        }
        if (!value) { console.error(`${r} ${trees}: no result`); continue; }
        results.push(JSON.parse(value));
        console.log(value);
      }
    }
  }
  const mid = (v) => [...v].sort((a, b) => a - b)[v.length >> 1];
  const rows = Object.values(Object.groupBy(results, (x) => `${x.trees}/${x.renderer}`)).map((g) => ({
    trees: g[0].trees, renderer: g[0].renderer, triangles: g[0].triangles, frame_ms: +mid(g.map((x) => x.frame)).toFixed(2),
    cpu_ms: +mid(g.map((x) => x.cpu)).toFixed(2), gpu_ms: +mid(g.map((x) => x.gpu ?? NaN)).toFixed(2) }));
  console.table(rows);
  writeFileSync(join(OUT, `result-${glb}.json`), JSON.stringify({ device: results.find((x) => x.device)?.device, rows, results }, null, 2));
} finally {
  if (process.platform === "win32") spawnSync("taskkill", ["/PID", String(browser.pid), "/T", "/F"], { stdio: "ignore" });
  else browser.kill();
  server.close();
}
process.exit(0);
