#!/usr/bin/env python3
"""Full-memory determinism check: N emulator runs, the whole 1 MB dumped at the same frame hooks, byte diff.
  scripts/memdiff.py [--game G] [--startup NAME] [--frames 1,200,399] [--runs 2] [--set OFF=HEX]
A passing player-state compare does not prove the world is deterministic (guard positions, timers and RNG state differed from frame 0 in the Wolfenstein run while the player compared
equal). Do this right after the first compare passes. Prints per frame the number of differing bytes and the ranges (physical addresses, merged when < 16 apart, with the DS offset).
Typical causes: an RNG seed taken from the clock or BIOS tick, BIOS tick 0040:006C itself, timer-ISR counters, dead stack, DOS/emulator bytes below the load segment; mask the harmless
ones in game.json replay.async_mask and fix the real ones (boot_patches, a `set:` injection of the seed at frame 0, hook_from_start).
Mirrors harness/run.py: hook_from_start, clock lock from the state map, startup steps (wait/key) of game.json startups.<NAME>; --set OFF=HEX writes DS:OFF at frame 0 (the seed injection a scenario does)."""
import argparse, concurrent.futures as cf, time
import numpy as np
from kitcfg import *
from dbx import Dbx
name = game_name(); ap = argparse.ArgumentParser(); ap.add_argument("--startup", default="level1")
ap.add_argument("--frames", default="1,200,399"); ap.add_argument("--runs", type=int, default=2); ap.add_argument("--set", default="", help="DS:OFF=HEX written at frame 0 (as a scenario does)"); ap.add_argument("--at-events", action="store_true", help="also dump at every start-up event (ticked recipe) and report the FIRST event tick where the runs differ")
a = ap.parse_args(); frames = sorted(int(x) for x in a.frames.split(","))
G, gdir = load_game(name); X = G["exes"]["ref"]; S = json.load(open(gdir / X["state_map"])); H = X["frame_hook"]; cs, ip, ds = (int(H[k], 16) for k in ("cs", "ip", "ds"))
lk = S.get("clock_lock"); ctr, sav = (int(S["fields"][lk["counter"]]["addr"], 16), int(S["fields"][lk["saved"]]["addr"], 16)) if lk else (None, None)
from_start = X.get("hook_from_start", False)

def one(i):
    out = {}; work = str(ROOT / "runs" / f"memdiff{i}-{os.getpid()}")
    with Dbx(str(ROOT / X["rundir"]), work, cycles=G["cycles"], deadline=600, autoexec=X["dos_cmd"]) as d:
        if from_start: d.cmd(f"BP {cs:04X}:{ip:04X}")
        d.run()
        if G.get("startup_clock"): d.run_ticked(G["startups"][a.startup]["steps"], G["startup_clock"], (int(G["startup_clock"]["hook"]["cs"], 16), int(G["startup_clock"]["hook"]["ip"], 16)), G.get("mouse"), dumps=work + "/events" if a.at_events else None)   # as run.py: ends halted at a hook stop
        else: d.run_steps(G["startups"][a.startup]["steps"], G.get("mouse")); d.req("BREAK")
        hphys = cs * 16 + ip
        if not from_start: d.cmd(f"BP {cs:04X}:{ip:04X}"); d.step(known={hphys})   # a hook that fires during start-up (an interrupt entry) is set after the recipe; frame 0 = the first hook after it
        for f in range(frames[-1] + 1):
            if f: d.step(known={hphys})
            if f == 0 and a.set:
                off, hx = a.set.split("="); d.cmd("SM %04X:%04X %s" % (ds, int(off, 16), " ".join("0" + hx[j:j + 2] for j in range(0, len(hx), 2))))
            if f in frames: out[f] = d.read(0, 0, 0x100000, f"m{f}.bin")
            if lk: pz = d.read(ds, sav, 2, "p.bin"); d.cmd("SM %04X:%04X %s" % (ds, ctr, " ".join("0%02X" % b for b in pz[:2])))   # clock lock: tick := pause
    out["work"] = work
    return out

with cf.ThreadPoolExecutor(a.runs) as ex: R = list(ex.map(one, range(a.runs)))
if a.at_events:                                                      # first start-up event at which the runs already differ (the cause is between it and the event before)
    import glob, gzip
    for p in sorted(glob.glob(R[0]["work"] + "/events/t*.bin.gz")):
        A = np.frombuffer(gzip.open(p).read(), np.uint8); diff = np.zeros(len(A), bool)
        for other in R[1:]: diff |= A != np.frombuffer(gzip.open(other["work"] + "/events/" + os.path.basename(p)).read(), np.uint8)
        print(f"event {os.path.basename(p)[1:6]}: {int(diff.sum())} bytes differ" + ("".join(f" {k:05x}" for k in np.flatnonzero(diff)[:12].tolist())))
bad = 0
for f in frames:
    A = np.frombuffer(R[0][f], np.uint8); diff = np.zeros(len(A), bool)
    for other in R[1:]: diff |= A != np.frombuffer(other[f], np.uint8)
    idx = np.flatnonzero(diff); rng = []
    for k in idx.tolist():
        if rng and k - rng[-1][1] < 16: rng[-1][1] = k
        else: rng.append([k, k])
    print(f"frame {f}: {len(idx)} bytes differ in {len(rng)} ranges"); bad += len(idx)
    for lo, hi in rng[:40]: print(f"   {lo:05x}-{hi:05x} (seg {ds:04x}: off {lo - ds * 16:05x}) " + " ".join(f"run{j}={r[f][lo:hi + 1][:16].hex()}" for j, r in enumerate(R)))
sys.exit(1 if bad else 0)
