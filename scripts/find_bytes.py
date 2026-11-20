#!/usr/bin/env python3
"""Find a byte pattern in the running game's 1 MB memory (physical addresses) after --wait seconds: locate the load segment (the first bytes of the exe image), a table, an overlay.
  scripts/find_bytes.py [--game G] [--wait 8] [--keys "6:Escape"] [--startup mission1] [--dump FILE] HEXBYTES [HEXBYTES ...]      e.g.  ba2f332e89169102b430cd21
Prints every hit as phys / seg:off (offset < 16) and, for the exe's first bytes, the implied load segment. Dumps the full 1 MB into runs/find_bytes/mem.bin for further offline search."""
import argparse, json, os, sys, threading, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "harness"))
from dbx import Dbx, ROOT
ap = argparse.ArgumentParser(); ap.add_argument("pats", nargs="+"); ap.add_argument("--game", default=os.environ.get("HARNESS_GAME", "mygame")); ap.add_argument("--wait", type=float, default=8); ap.add_argument("--keys", default=""); ap.add_argument("--startup", default=""); ap.add_argument("--dump", default="")
a = ap.parse_args(); G = json.load(open(os.path.join(ROOT, "harness", "games", a.game, "game.json"))); X = G["exes"]["ref"]
keys = sorted((float(x.split(":")[0]), x.split(":", 1)[1]) for x in a.keys.split(",") if x)
with Dbx(os.path.join(ROOT, X["rundir"]), os.path.join(ROOT, "runs", f"find_bytes_{os.getpid()}"), cycles=G["cycles"], deadline=300, autoexec=X["dos_cmd"]) as d:
    d.run()
    if a.startup: d.run_steps(G["startups"][a.startup]["steps"], G.get("mouse"))
    t0 = time.time()
    def drv():
        for t, k in keys:
            while time.time() - t0 < t: time.sleep(0.05)
            d.xdo("key", "--delay", "120", k)
    threading.Thread(target=drv, daemon=True).start()
    while time.time() - t0 < a.wait: time.sleep(0.2)
    d.req("BREAK"); mem = d.read(0, 0, 0x100000, "mem.bin"); r = d.regs("CS", "IP", "DS")
os.makedirs(os.path.join(ROOT, "runs", "find_bytes"), exist_ok=True); open(a.dump or os.path.join(ROOT, "runs", "find_bytes", "mem.bin"), "wb").write(mem); print("stopped at", {k: f"{v:04x}" for k, v in (r or {}).items()})
for p in a.pats:
    b = bytes.fromhex(p); i = 0; hits = []
    while (i := mem.find(b, i)) >= 0: hits.append(i); i += 1
    print(p, "->", len(hits), "hits:", ", ".join(f"{h:05x} ({h >> 4:04x}:{h & 15:04x})" for h in hits[:12]))
