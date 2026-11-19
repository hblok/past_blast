// Tiny helpers for node check scripts (built-ins only): a failure collector with a tally and a non-zero exit, sha256, file reading.
//   import { checker, sha256, readBytes } from "port_kit/js/checklib.mjs";
//   const c = checker("check_tables"); c.eq("freq[0]", t[0], 0x0cff); c.ok("sorted", isSorted(t)); c.finish();
import { readFileSync } from "node:fs";
import { createHash } from "node:crypto";
export const sha256 = (u8) => createHash("sha256").update(u8).digest("hex");
export const readBytes = (p) => new Uint8Array(readFileSync(p));
/* collects failures; finish() prints the tally (first 20 failures) and exits non-zero on any failure */
export function checker(name) {
  let ok = 0; const bad = [];
  return {
    eq(label, got, want) { if (got === want) ok++; else bad.push(label + ": got " + String(got) + ", want " + String(want)); },
    ok(label, cond) { if (cond) ok++; else bad.push(label); },
    finish() {
      for (const b of bad.slice(0, 20)) console.log("FAIL " + b);
      if (bad.length > 20) console.log("... " + (bad.length - 20) + " more failures");
      console.log(name + ": " + ok + " ok, " + bad.length + " failed"); process.exit(bad.length ? 1 : 0);
    },
  };
}
