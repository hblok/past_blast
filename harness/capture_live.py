#!/usr/bin/env python3
"""Free-run function capture: capture.py's recording (registers + the whole 640 KB before and after a call, same output layout) WITHOUT a frame hook, clock lock or scenario.
  harness/capture_live.py --fn 0x2a022 --ret far -n 10 [--startup NAME] [--seconds 120] [--out captures] [--game G] [--entry-set ...]
For the time between "the game runs" and "the frame hook is found" (workflow section 2), and for code that only runs in places a scenario cannot reach yet (start-up, the intro, menus):
the breakpoint is set BEFORE the program starts, the optional start-up recipe (game.json startups.NAME: wait/key/move/click, real X events) drives the game in a thread, and every stop at the
function entry stores a capture. Not deterministic (wall-clock input, no clock lock), and each capture is still self-consistent: its before and after images belong together, which is all a replay
needs. The count of captures per call site is bounded by -n; `unreturned` in meta.json counts calls whose return never matched (a longjmp, or the run ended first).
Stack-argument routines (cdecl/pascal, far or near) replay with regs_replay.py too: the model reads its arguments from the stack image."""
import argparse, json, os, sys, threading, time
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dbx import Dbx, DbxError
import capture, capkit
from capture import Capture, ROOT, reindex

ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
ap.add_argument("--fn", required=True); ap.add_argument("--ret", default="far", choices=("near", "far")); ap.add_argument("-n", type=int, default=10); ap.add_argument("--every", type=int, default=1)
ap.add_argument("--startup", default=""); ap.add_argument("--seconds", type=float, default=120, help="stop after this long (wall clock) even if fewer than -n captures were stored")
ap.add_argument("--out", default=os.path.join(ROOT, "captures")); ap.add_argument("--game", default=os.environ.get("HARNESS_GAME", "mygame")); ap.add_argument("--exe", default="ref")
ap.add_argument("--entry-set", default=""); ap.add_argument("--deadline", type=int, default=900)
a = ap.parse_args(); G = json.load(open(os.path.join(ROOT, "harness", "games", a.game, "game.json"))); X = G["exes"][a.exe]; ls = int(G["load_segment"], 16)
img = capture.parse_fn(a.fn, ls)
cap = Capture(img, ls, a.n, a.every, a.ret, a.out, G, [], capkit.parse_entry_set(a.entry_set)); t0 = time.time()
with Dbx(os.path.join(ROOT, X["rundir"]), os.path.join(ROOT, "runs", f"capture_live_{os.getpid()}"), cycles=G["cycles"], deadline=a.deadline, autoexec=X["dos_cmd"]) as d:
    cap.install(d, int(X["frame_hook"].get("ds", "0"), 16)); d.run(); t0 = time.time()
    if a.startup: threading.Thread(target=lambda: d.run_steps(G["startups"][a.startup]["steps"], G.get("mouse")), daemon=True).start()
    while not cap.done and time.time() - t0 < a.seconds:
        try: r = d.step(known=cap.bps)
        except DbxError as e:
            if "no breakpoint hit" in str(e): continue                      # nothing called the function for 60 s: keep waiting until --seconds
            raise
        cap.handle(d, r, 0)
        if cap.stored >= cap.n and not cap.done: cap.finish(d)
    if not cap.done: cap.finish(d)
meta = {"image_offset": f"0x{img:05x}", "entry_seg_off": f"{cap.seg:04x}:{cap.off:04x}", "ret_kind": cap.ret, "scenario": "live (" + (a.startup or "no start-up recipe") + ")", "count": cap.stored,
        "calls_seen": cap.calls, "skipped_identical_before": cap.dups, "nested_captures": cap.nested, "unreturned": len(cap.pending), "wall_s_total": round(time.time() - t0, 1), "memory": "0000:0000..9FFFF (655360 bytes), gzip"}
json.dump(meta, open(os.path.join(cap.dir, "meta.json"), "w"), indent=1); reindex(a.out); print(json.dumps(meta))
