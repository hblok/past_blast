// In-page bug report for a port: a column beside the game with a note box and a Save button. Saving downloads ONE JSON file (the browser's Downloads folder; a static page
// cannot write elsewhere) with the note, the time, the page URL, a PNG of the game canvas and whatever the game's collect() returns (its state, a save game, recent events).
// The file is meant to be handed to the agent as is: everything needed to reproduce the bug is inside it. Plain ES module, no dependencies; buildReport/reportName run in node.
//
//   import { mountBugReport } from ".../port_kit/js/bugreport.js";
//   mountBugReport({ parent: document.body, canvas, collect: () => ({ tick, mission, save: saveGame(game) }), name: "dune2" });
//
// Keys typed into the note do not reach the game (keydown/keyup stop at the column). collect() should be cheap and JSON-safe (typed arrays: Array.from).

export function reportName(name, date = new Date()) {
  const p = (n) => String(n).padStart(2, "0");
  return `${name}-bug-${date.getFullYear()}${p(date.getMonth() + 1)}${p(date.getDate())}-${p(date.getHours())}${p(date.getMinutes())}${p(date.getSeconds())}.json`;
}

export function buildReport(note, context, { url = "", userAgent = "", screenshot = null, date = new Date() } = {}) {
  let game, error = null;
  try { game = JSON.parse(JSON.stringify(context ?? null)); } catch (e) { game = null; error = "collect() not JSON-safe: " + e.message; }   // a broken collect() still saves the note
  return { note: String(note ?? ""), time: date.toISOString(), url, userAgent, game, ...(error ? { error } : {}), screenshot };
}

export function mountBugReport({ parent, canvas = null, collect = () => null, name = "game", onSaved = null }) {
  const col = document.createElement("aside");
  col.style.cssText = "display:flex;flex-direction:column;gap:6px;width:240px;font:13px system-ui,sans-serif";
  col.innerHTML = `<strong>Bug report</strong><textarea rows="10" placeholder="What went wrong? (the game state and a screenshot are added)" style="font:inherit;resize:vertical"></textarea>
    <button type="button">Save report</button><small aria-live="polite"></small>`;
  const [text, button, info] = [col.querySelector("textarea"), col.querySelector("button"), col.querySelector("small")];
  for (const ev of ["keydown", "keyup", "keypress"]) col.addEventListener(ev, (e) => e.stopPropagation());
  button.addEventListener("click", () => {
    let context, shot = null;
    try { context = collect(); } catch (e) { context = { collectError: String(e?.stack || e) }; }
    try { shot = canvas ? canvas.toDataURL("image/png") : null; } catch { /* a tainted canvas: no picture */ }
    const report = buildReport(text.value, context, { url: location.href, userAgent: navigator.userAgent, screenshot: shot }), file = reportName(name);
    const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([JSON.stringify(report, null, 1)], { type: "application/json" })); a.download = file;
    document.body.append(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 1000);
    info.textContent = "saved " + file; text.value = ""; onSaved?.(report, file);
  });
  parent.append(col);
  return { element: col, text, button };
}
