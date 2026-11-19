// Release closure check: starting from an entry page/module, follow every ES-module import and `new URL("./x", import.meta.url)` and every src/href/fetch literal that is a relative path,
// and fail if one of them is not a file under <root>. The lesson behind it: "whatever the page reads must be in the repo / the release" (a gitignored data folder made the page 404 on the user's laptop).
//   node check_closure.mjs <root> <entry.html|entry.js> [more entries]          (run it on the unpacked release, and on `git ls-files` output via a fresh clone)
import { existsSync, readFileSync, statSync } from "node:fs";
import { join, dirname, normalize, resolve } from "node:path";
const [root, ...entries] = process.argv.slice(2); if (!root || !entries.length) { console.log("usage: check_closure.mjs <root> <entry> ..."); process.exit(2); }
const seen = new Set(), missing = [];
const refs = (f, text) => {
  const out = [];
  for (const m of text.matchAll(/(?:from|import\()\s*["'](\.[^"']+)["']|new URL\(\s*["'](\.[^"']+)["']/g)) out.push(m[1] || m[2]);
  if (f.endsWith(".html")) for (const m of text.matchAll(/(?:src|href)=["']([^"':#?]+)["']/g)) out.push(m[1]);   // relative src/href (no scheme, no data:)
  for (const m of text.matchAll(/fetch\(\s*["']([^"':]+)["']/g)) out.push(m[1]);
  return out.map((r) => (r.startsWith("/") ? join(root, r) : join(dirname(f), r)));
};
const walk = (f) => {
  f = normalize(f); if (seen.has(f)) return; seen.add(f);
  if (!existsSync(f)) { missing.push(f); return; }
  if (statSync(f).isDirectory() || !/\.(m?js|html)$/.test(f)) return;
  for (const r of refs(f, readFileSync(f, "utf8"))) walk(r);
};
for (const e of entries) walk(resolve(root, e.replace(/^\//, "")));   // entries are root-relative, with or without a leading slash
for (const m of missing) console.log("MISSING " + m);
console.log("check_closure: " + seen.size + " files reached, " + missing.length + " missing"); process.exit(missing.length ? 1 : 0);
