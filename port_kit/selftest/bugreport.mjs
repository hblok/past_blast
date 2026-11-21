// self-test of js/bugreport.js's DOM-free part: the file name, the report's fields, a collect() result that is not JSON-safe still keeps the note
import assert from "node:assert/strict";
import { buildReport, reportName } from "../js/bugreport.js";
const d = new Date(2026, 10, 21, 9, 5, 7);
assert.equal(reportName("dune2", d), "dune2-bug-20261121-090507.json");
const r = buildReport("tank stuck", { tick: 5, map: Array.from(new Uint8Array(3)) }, { url: "http://x/play.html?mission=A", date: d, screenshot: "data:image/png;base64,AA" });
assert.deepEqual([r.note, r.game.tick, r.game.map, r.url, r.screenshot, "error" in r], ["tank stuck", 5, [0, 0, 0], "http://x/play.html?mission=A", "data:image/png;base64,AA", false]);
const loop = {}; loop.self = loop;
const bad = buildReport("cycle", loop, { date: d });
assert.equal(bad.note, "cycle"); assert.equal(bad.game, null); assert.match(bad.error, /not JSON-safe/);
console.log("bugreport selftest ok");
