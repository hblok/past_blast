#!/usr/bin/env python3
"""Walk a start-up recipe (game.json startups.<name>) one step at a time under the harness emulator (fixed cycles, debugger build) with a screenshot after every step: the way to tune waits/keys/clicks.
  scripts/startup_debug.py [--game G] [--startup mission1] [--out runs/startup_debug] [--cycles N]
Writes <out>/NN_<step>.png (1024x768 root window; the game area is the 640x400 block at the mouse origin). Slower emulation than `cycles=max` (scripts/sess.sh) changes how long screens last: tune here, not there."""
import argparse, json, os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "harness"))
from dbx import Dbx, ROOT
ap = argparse.ArgumentParser(); ap.add_argument("--game", default=os.environ.get("HARNESS_GAME", "mygame")); ap.add_argument("--startup", default="mission1"); ap.add_argument("--out", default="runs/startup_debug"); ap.add_argument("--cycles", default="")
ap.add_argument("--deadline", type=int, default=900)
a = ap.parse_args(); G = json.load(open(os.path.join(ROOT, "harness", "games", a.game, "game.json"))); X = G["exes"]["ref"]; os.makedirs(a.out, exist_ok=True)
with Dbx(os.path.join(ROOT, X["rundir"]), os.path.join(ROOT, "runs", "startup_dbg_work"), cycles=a.cycles or G["cycles"], deadline=a.deadline, autoexec=X["dos_cmd"]) as d:
    d.run(); t0 = time.time()
    for i, st in enumerate(G["startups"][a.startup]["steps"]):
        d.run_steps([st], G.get("mouse"))
        if st[0] != "wait" or st[1] >= 4: os.system(f"DISPLAY={d.display} import -window root -crop 640x400+192+200 +repage {a.out}/{i:02d}_{'_'.join(str(x) for x in st)}.png")
        print(f"{time.time() - t0:6.1f}s step {i} {st}", flush=True)
