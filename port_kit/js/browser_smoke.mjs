// Browser smoke test of a page: no console errors, page errors, failed requests or HTTP errors; optionally wait for a JS condition, evaluate an expression and save a screenshot.
//   node browser_smoke.mjs --root <repo root> --url "/port/index.html?script=x.txt" [--wait "window.done === true"] [--eval "window.frame()"] [--timeout 60000] [--shot out.png]
// Exit 0 = clean, 1 = problems, 2 = no Playwright (prints SKIPPED: a missing browser is not a pass, callers decide). The page is served from --root, so every file it fetches must be in the repo.
import { findPlaywright, serve, launch, watchProblems } from "./browser.mjs";
const a = Object.fromEntries(process.argv.slice(2).reduce((acc, x, i, all) => (x.startsWith("--") ? [...acc, [x.slice(2), all[i + 1]]] : acc), []));
if (!a.root || !a.url) { console.log('usage: browser_smoke.mjs --root DIR --url "/page.html?q" [--wait JS] [--eval JS] [--timeout MS] [--shot FILE]'); process.exit(2); }
const pw = findPlaywright(); if (!pw) { console.log("SKIPPED: playwright not found (scripts/setup_browser.sh, or set PW=<path to playwright>)"); process.exit(2); }
const srv = await serve(a.root), browser = await launch(pw.chromium), page = await browser.newPage(), problems = watchProblems(page);
let code = 0;
try {
  await page.goto("http://127.0.0.1:" + srv.port + a.url);
  if (a.wait) await page.waitForFunction(a.wait, null, { timeout: +(a.timeout || 60000) });
  if (a.eval) console.log("eval:", JSON.stringify(await page.evaluate(a.eval)));
  if (a.shot) await page.screenshot({ path: a.shot });
} catch (e) { problems.push("script: " + e.message); }
await browser.close(); await srv.close();
if (problems.length) { for (const p of problems) console.log("PROBLEM " + p); code = 1; } else console.log("browser_smoke: clean");
process.exit(code);
