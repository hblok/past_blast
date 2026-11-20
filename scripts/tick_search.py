#!/usr/bin/env python3
"""Find the game's tick counter by hook stepping: run the start-up recipe, then stop at the frame/tick hook N times, read the whole data segment at every stop and list the words (u16) and dwords (u32)
that moved by the SAME small positive step between (nearly) all consecutive stops. A timer-driven counter shows a constant delta (1 per tick, or the tick rate ratio).
  scripts/tick_search.py [--game G] [--startup mission1] [--hooks 24] [--seg 3b51] [--top 15]        (the hook comes from game.json exes.ref.frame_hook)"""
import argparse, collections, json, os, struct, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "harness"))
from dbx import Dbx, ROOT
ap = argparse.ArgumentParser(); ap.add_argument("--game", default=os.environ.get("HARNESS_GAME", "mygame")); ap.add_argument("--startup", default=""); ap.add_argument("--hooks", type=int, default=24); ap.add_argument("--seg", default="")
ap.add_argument("--top", type=int, default=15); a = ap.parse_args()
G = json.load(open(os.path.join(ROOT, "harness", "games", a.game, "game.json"))); X = G["exes"]["ref"]; H = X["frame_hook"]; cs, ip = int(H["cs"], 16), int(H["ip"], 16); seg = int(a.seg or H["ds"], 16)
dumps = []
with Dbx(os.path.join(ROOT, X["rundir"]), os.path.join(ROOT, "runs", f"tick_search_{os.getpid()}"), cycles=G["cycles"], deadline=900, autoexec=X["dos_cmd"]) as d:
    d.run()
    if a.startup: d.run_steps(G["startups"][a.startup]["steps"], G.get("mouse"))
    d.req("BREAK"); d.cmd(f"BP {cs:04X}:{ip:04X}")
    for i in range(a.hooks):
        d.step(known={(cs * 16 + ip) & 0xFFFFF}); dumps.append(d.read(seg, 0, 0x10000, "seg.bin"))
for fmt, w in (("<H", 2), ("<I", 4)):
    steps = collections.defaultdict(collections.Counter)
    for off in range(0, 0x10000 - w, 2):
        for k in range(len(dumps) - 1):
            x, = struct.unpack_from(fmt, dumps[k], off); y, = struct.unpack_from(fmt, dumps[k + 1], off)
            dlt = (y - x) % (1 << (8 * w))
            if 0 < dlt <= 64: steps[off][dlt] += 1
    best = sorted(((c.most_common(1)[0][1], c.most_common(1)[0][0], off) for off, c in steps.items()), reverse=True)[:a.top]
    print(f"-- {fmt}: offsets whose most common step occurred in most of the {len(dumps) - 1} intervals")
    for n, dlt, off in best: print(f"  DS:{off:04x}  step +{dlt}  in {n}/{len(dumps) - 1} intervals")
