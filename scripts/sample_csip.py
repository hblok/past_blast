#!/usr/bin/env python3
"""Sample CS:IP of the running game: find the frame hook blind (workflow.md section 2: one tight loop that takes most samples is the tick/retrace wait; the hook is its return).
  scripts/sample_csip.py [--game G] [--exe ref] [--n 300] [--wait 20] [--keys "6:Escape,12:Return"] [--mouse "10:move:160,100,12:click"] [--shots DIR] [--out samples.json]
Starts the game like run.py (no breakpoints), waits --wait s, then takes --n samples: BREAK, read CS:IP (physical address), RUN, sleep a random 20-120 ms. --keys t_seconds:xdotool-key (real X key
events, so real INT 9), --mouse t:move:x,y (game pixels, 320x200 scaled to the window) / t:click (real X mouse events -> INT 33h). Prints the top addresses and the segment histogram; wall-clock
sampling is not deterministic: this finds candidates, the hook is then proved by breakpoint hit counts (1 per frame)."""
import argparse, collections, json, os, random, sys, threading, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "harness"))
from dbx import Dbx, ROOT
ap = argparse.ArgumentParser(); ap.add_argument("--game", default=os.environ.get("HARNESS_GAME", "mygame")); ap.add_argument("--exe", default="ref"); ap.add_argument("--n", type=int, default=300)
ap.add_argument("--wait", type=float, default=20); ap.add_argument("--keys", default=""); ap.add_argument("--mouse", default=""); ap.add_argument("--shots", default=""); ap.add_argument("--out", default="")
ap.add_argument("--deadline", type=int, default=600); ap.add_argument("--startup", default="")
a = ap.parse_args(); G = json.load(open(os.path.join(ROOT, "harness", "games", a.game, "game.json"))); X = G["exes"][a.exe]
sched = sorted([(float(x.split(":")[0]), "key", x.split(":", 1)[1]) for x in a.keys.split(",") if x] + [(float(x.split(":")[0]), "mouse", x.split(":", 1)[1]) for x in a.mouse.split(";") if x])
samples = []
with Dbx(os.path.join(ROOT, X["rundir"]), os.path.join(ROOT, "runs", "sample"), cycles=G["cycles"], deadline=a.deadline, autoexec=X["dos_cmd"]) as d:
    d.run()
    if a.startup: d.run_steps(G["startups"][a.startup]["steps"], G.get("mouse")); os.system(f"DISPLAY={d.display} import -window root {os.path.join(ROOT, 'runs', 'sample', 'after_startup.png')}")
    t0 = time.time()
    def driver():
        for t, kind, arg in sched:
            while time.time() - t0 < t: time.sleep(0.05)
            try:
                if kind == "key": d.xdo("key", "--delay", "120", arg)
                elif arg.startswith("move:"): x, y = (int(v) for v in arg[5:].split(",")); d.xdo("mousemove", str(192 + x * 2), str(200 + y * 2))   # window origin of the 640x400 game area (see sess.sh)
                elif arg == "click": d.xdo("click", "1")
            except Exception as e: sys.stderr.write(f"input failed: {e}\n")
    threading.Thread(target=driver, daemon=True).start()
    while time.time() - t0 < a.wait: time.sleep(0.2)
    shot = 0
    for i in range(a.n):
        d.req("BREAK"); r = d.regs("CS", "IP", "DS", "SS", "SP")
        if r: samples.append(r)
        d.run(); time.sleep(random.uniform(0.02, 0.12))
        if a.shots and i % 100 == 0:
            os.makedirs(a.shots, exist_ok=True); os.system(f"DISPLAY={d.display} import -window root {a.shots}/s{shot:02d}.png"); shot += 1
phys = collections.Counter(((s["CS"] * 16 + s["IP"]) & 0xFFFFF) for s in samples); segs = collections.Counter(s["CS"] for s in samples)
print(len(samples), "samples; segments:", ", ".join(f"{k:04x}:{v}" for k, v in segs.most_common(8)))
for p, c in phys.most_common(14):
    s = next(s for s in samples if ((s["CS"] * 16 + s["IP"]) & 0xFFFFF) == p); print(f"  {c:4d}  {s['CS']:04x}:{s['IP']:04x}  phys {p:05x}  DS {s['DS']:04x}")
if a.out: json.dump(samples, open(a.out, "w"))
