#!/usr/bin/env python3
"""Hit rates of candidate frame hooks: breakpoints on the given CS:IP addresses, count stops over --seconds after the start-up recipe (workflow section 2: a frame hook is hit once per frame,
a tick counter moves by 1 between hits). Prints per address: hits, mean/min/max seconds between hits (wall clock, so only the SHAPE matters: regular = a heartbeat), and the first stops'
registers. Each stop costs ~0.1 s, so keep candidates that fire hundreds of times a second out of the list.
  scripts/count_hits.py [--game G] [--startup mission1] [--seconds 40] [--regs AX,BX,DS] ADDR [ADDR ...]       ADDR = seg:off (hex, RUNTIME segments)"""
import argparse, collections, json, os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "harness"))
from dbx import Dbx, DbxError, ROOT
ap = argparse.ArgumentParser(); ap.add_argument("addrs", nargs="+"); ap.add_argument("--game", default=os.environ.get("HARNESS_GAME", "mygame")); ap.add_argument("--startup", default="")
ap.add_argument("--seconds", type=float, default=40); ap.add_argument("--regs", default="AX,BX,CX,DX,DS"); ap.add_argument("--deadline", type=int, default=900)
a = ap.parse_args(); G = json.load(open(os.path.join(ROOT, "harness", "games", a.game, "game.json"))); X = G["exes"]["ref"]
addrs = {}; 
for s in a.addrs: seg, off = (int(x, 16) for x in s.split(":")); addrs[(seg * 16 + off) & 0xFFFFF] = s
hits = collections.defaultdict(list); first = {}
with Dbx(os.path.join(ROOT, X["rundir"]), os.path.join(ROOT, "runs", "count_hits"), cycles=G["cycles"], deadline=a.deadline, autoexec=X["dos_cmd"]) as d:
    for s in a.addrs: seg, off = s.split(":"); d.cmd(f"BP {int(seg, 16):04X}:{int(off, 16):04X}")
    d.run()
    if a.startup:
        # breakpoints would stop the game during the start-up: remove them, run the recipe, set them again
        d.req("BREAK"); d.cmd("BPDEL *"); d.run(); d.run_steps(G["startups"][a.startup]["steps"], G.get("mouse")); d.req("BREAK")
        for s in a.addrs: seg, off = s.split(":"); d.cmd(f"BP {int(seg, 16):04X}:{int(off, 16):04X}")
    t0 = time.time(); regs = a.regs.split(",")
    while time.time() - t0 < a.seconds:
        try: r = d.step(known=set(addrs))
        except DbxError: break
        p = (r["CS"] * 16 + r["IP"]) & 0xFFFFF; hits[p].append(time.time() - t0)
        if len(hits[p]) <= 3: first.setdefault(p, []).append(d.regs(*regs))
for p, s in addrs.items():
    t = hits.get(p, []); gaps = [b - a for a, b in zip(t, t[1:])]
    print(f"{s:>10}: {len(t):5d} hits" + (f", gap mean {sum(gaps) / len(gaps):.3f} s min {min(gaps):.3f} max {max(gaps):.3f}" if gaps else "") + f"  first regs {first.get(p, [])[:2]}")
