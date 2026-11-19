// Headless-browser helpers for the port's checks (Playwright + Chromium). Nothing is installed or committed by this file; scripts/setup_browser.sh installs them (vendor/node-tools).
//   const { chromium } = findPlaywright(); const srv = await serve(root); const br = await launch(chromium); const page = await br.newPage(); const problems = watchProblems(page);
// Lessons (Another World port): no GPU, so software GL: judge console errors, pixels and RELATIVE timing, not absolute frame times. A favicon request that 404s counts as a console error: put
// <link rel="icon" href="data:,"> in the page. `--autoplay-policy=no-user-gesture-required` is needed for audio checks. `--no-sandbox` is needed in containers.
import { createServer } from "node:http";
import { readFileSync, existsSync, statSync } from "node:fs";
import { join, extname, resolve, sep, dirname } from "node:path";
import { createRequire } from "node:module";
import { execSync } from "node:child_process";
import { fileURLToPath } from "node:url";
const here = dirname(fileURLToPath(import.meta.url));
/* Playwright from: $PW, <kit repo>/vendor/node-tools, a normal install, the global npm root, /opt/node-tools. Returns the module or null (callers print SKIPPED or fail, their choice). */
export function findPlaywright() {
  const require = createRequire(import.meta.url); let globalRoot = ""; try { globalRoot = execSync("npm root -g", { stdio: ["ignore", "pipe", "ignore"] }).toString().trim(); } catch (_) { /* no npm */ }
  const cands = [process.env.PW, join(here, "..", "..", "vendor", "node-tools", "node_modules", "playwright"), "playwright", globalRoot && join(globalRoot, "playwright"), "/opt/node-tools/node_modules/playwright"].filter(Boolean);
  for (const p of cands) { try { return require(p); } catch (_) { /* next */ } }
  return null;
}
const MIME = { ".html": "text/html", ".js": "text/javascript", ".mjs": "text/javascript", ".css": "text/css", ".json": "application/json", ".txt": "text/plain", ".png": "image/png", ".wasm": "application/wasm" };
/* static server for a directory on a free port (serve the REPO ROOT: the page fetches data by relative path); returns { port, close() } */
export async function serve(root) {
  const base = resolve(root);
  const server = createServer((req, res) => {
    const p = resolve(join(base, decodeURIComponent(req.url.split("?")[0])));
    if ((p !== base && !p.startsWith(base + sep)) || !existsSync(p) || !statSync(p).isFile()) { res.writeHead(404); res.end("not found"); return; }
    res.writeHead(200, { "content-type": MIME[extname(p)] || "application/octet-stream" }); res.end(readFileSync(p));
  });
  await new Promise((r) => server.listen(0, "127.0.0.1", r));
  return { port: server.address().port, close: () => new Promise((r) => server.close(r)) };
}
export async function launch(chromium, extraArgs = []) {
  const args = ["--no-sandbox", "--autoplay-policy=no-user-gesture-required", ...extraArgs];
  return chromium.launch(process.env.CHROMIUM ? { executablePath: process.env.CHROMIUM, args } : { args });
}
/* collects console errors, page errors, failed requests and HTTP >= 400 responses of a page into the returned array */
export function watchProblems(page) {
  const problems = [];
  page.on("console", (m) => { if (m.type() === "error") problems.push("console: " + m.text()); });
  page.on("pageerror", (e) => problems.push("pageerror: " + e.message));
  page.on("requestfailed", (r) => problems.push("requestfailed: " + r.url()));
  page.on("response", (r) => { if (r.status() >= 400) problems.push("http " + r.status() + ": " + r.url()); });
  return problems;
}
