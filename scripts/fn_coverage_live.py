#!/usr/bin/env python3
"""Live function coverage from EMULATOR START (fn_coverage.py only sees code run after frame 0): one-shot breakpoints on every function entry are set before the program starts, so start-up
code, prompt handling and the REAL interrupt-driven key handlers are covered too. Not deterministic (wall-clock key timing, no clock lock): COVERAGE ONLY, never a verdict input.
  scripts/fn_coverage_live.py [--game G] --tag NAME [--seconds 90] [--prompt KEY] [--keys "8:Right,10:space,..."] [--poke "300:5AE8=823E,..."] [--machine ega] [--sbtype none]
--prompt  xdotool key sent at t=6 s (answers a start-up prompt; same as `--keys 6:KEY`)     --keys  t_seconds:xdotool-key list (real X key events -> real INT 9)
--poke    hook_count:OFF=HEX list: DS:OFF written when that many frame hooks have been seen (a level/part warp, as `set:` in a scenario)
--machine/--sbtype  extra [dosbox]/[sblaster] settings appended to the config (probe other hardware paths; may be ignored by the build)
Output: analysis/coverage/<tag>.json in the format `fn_coverage.py --union` reads (first_frame = frame of the first hit, -1 = before the first frame hook).
Lesson: audio-device paths can run detection code that never reaches the frame loop under breakpoint overhead; keep --seconds modest and read the 'frame hooks' count."""
import argparse, threading, time
from kitcfg import *
from dbx import Dbx, DbxError
name = game_name(); G, _ = load_game(name); X = G["exes"]["ref"]; H = X["frame_hook"]
ap = argparse.ArgumentParser(); ap.add_argument("--tag", required=True); ap.add_argument("--prompt", default=""); ap.add_argument("--seconds", type=float, default=90)
ap.add_argument("--keys", default=""); ap.add_argument("--poke", default=""); ap.add_argument("--machine", default=""); ap.add_argument("--sbtype", default=""); ap.add_argument("--deadline", type=int, default=0)
a = ap.parse_args(); ls = int(G["load_segment"], 16); ds = int(H["ds"], 16); hook = hook_phys(G)
by = {((ls + (r["off"] >> 4)) * 16 + (r["off"] & 15)) & 0xFFFFF: r["off"] for r in function_rows(G)}; by.pop(hook, None); total = len(by)
sched = sorted(([(6.0, a.prompt)] if a.prompt else []) + [(float(x.split(":")[0]), x.split(":", 1)[1]) for x in a.keys.split(",") if x])
pokes = sorted((int(x.split(":")[0]), x.split(":")[1].split("=")) for x in a.poke.split(",") if x)
extra = (f"\n[dosbox]\nmachine={a.machine}" if a.machine else "") + (f"\n[sblaster]\nsbtype={a.sbtype}" if a.sbtype else "")
first = {}; frame = -1
with Dbx(str(ROOT / X["rundir"]), str(ROOT / "runs" / f"cov_live_{a.tag}"), cycles=G["cycles"], deadline=a.deadline or int(a.seconds + 240), autoexec=X["dos_cmd"] + extra) as d:
    for ph, o in by.items(): d.cmd(f"BP {ls + (o >> 4):04X}:{o & 15:04X}")
    d.cmd("BP %04X:%04X" % (int(H["cs"], 16), int(H["ip"], 16))); known = set(by) | {hook}; t0 = time.time()
    def keyer():
        for t, k in sched:
            while time.time() - t0 < t: time.sleep(0.05)
            try: d.xdo("key", "--delay", "120", k)
            except Exception: pass
    threading.Thread(target=keyer, daemon=True).start(); pi = 0
    while time.time() - t0 < a.seconds:
        try: r = d.step(known=known)
        except DbxError: break
        ph = (r["CS"] * 16 + r["IP"]) & 0xFFFFF
        if ph == hook:
            frame += 1
            while pi < len(pokes) and pokes[pi][0] <= frame:
                off, hx = pokes[pi][1]; d.cmd("SM %04X:%04X %s" % (ds, int(off, 16), " ".join("0" + hx[j:j + 2] for j in range(0, len(hx), 2)))); pi += 1
        elif ph in by:
            first[by[ph]] = frame; d.bp_delete_at({ph}); known.discard(ph); del by[ph]
(ROOT / "analysis" / "coverage").mkdir(parents=True, exist_ok=True)
json.dump({"tag": a.tag, "argv": sys.argv[1:], "live": True, "entries": total, "reached": len(first), "frames": frame + 1, "wall_s": round(time.time() - t0),
           "first_frame": {str(k): v for k, v in sorted(first.items())}}, open(ROOT / "analysis" / "coverage" / (a.tag + ".json"), "w"), indent=0)
print(f"live coverage {a.tag}: {len(first)}/{total} entries reached, {frame + 1} frame hooks, {round(time.time() - t0)} s; reached before frame 0: {sum(1 for v in first.values() if v < 0)}")
