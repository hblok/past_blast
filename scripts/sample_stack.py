#!/usr/bin/env python3
"""Stack sampling: find the game's main loop (the frame-loop hook candidates) when CS:IP sampling is spread over many routines (workflow section 2 assumes one hot wait loop; Dune II has none).
  scripts/sample_stack.py [--game G] [--startup mission1] [--n 60] [--wait 5] [--out runs/stack_samples.json]
After the start-up recipe (ticked when game.json has startup_clock, else wall clock) the game runs freely; each sample is a BREAK, the registers and one read of the whole 1 MB, then RUN and a random
20-200 ms. Offline, the BP chain is walked (Borland: push bp / mov bp,sp, so [bp] = the caller's bp, [bp+2] = return IP, [bp+4] = return CS for a far call; a frame counts when the bytes before the
return address are a call: 9A far, FF /2 /3 indirect, E8 near). A return address that is on the stack in (nearly) EVERY sample belongs to a caller that never returns: the main loop and its
callers. The innermost such address is the main loop's call site of the work it does; its function entry is the frame hook candidate (prove it with count_hits.py: one stop per iteration)."""
import argparse, collections, json, random, time
from kitcfg import *
from dbx import Dbx
name = game_name(); G, _ = load_game(name); X = G["exes"]["ref"]; H = X["frame_hook"]
ap = argparse.ArgumentParser(); ap.add_argument("--startup", default=""); ap.add_argument("--n", type=int, default=60); ap.add_argument("--wait", type=float, default=5)
ap.add_argument("--out", default=str(ROOT / "runs" / "stack_samples.json")); ap.add_argument("--depth", type=int, default=24)
a = ap.parse_args(); samples = []
with Dbx(str(ROOT / X["rundir"]), str(ROOT / "runs" / f"sample_stack_{os.getpid()}"), cycles=G["cycles"], deadline=int(400 + a.n * 2), autoexec=X["dos_cmd"]) as d:
    d.run()
    if a.startup and G.get("startup_clock"): d.run_ticked(G["startups"][a.startup]["steps"], G["startup_clock"], (int(G["startup_clock"]["hook"]["cs"], 16), int(G["startup_clock"]["hook"]["ip"], 16)), G.get("mouse")); d.run()
    elif a.startup: d.run_steps(G["startups"][a.startup]["steps"], G.get("mouse"))
    time.sleep(a.wait)
    for i in range(a.n):
        d.req("BREAK"); r = d.regs("CS", "IP", "SS", "SP", "BP", "DS"); mem = d.read(0, 0, 0x100000, "m.bin"); d.run()
        def u16(seg, off): p = (seg * 16 + off) & 0xFFFFF; return mem[p] | (mem[p + 1] << 8)
        def is_call(cs, ip):
            p = (cs * 16 + ip) & 0xFFFFF
            return mem[p - 5] == 0x9A or mem[p - 3] == 0xE8 or (mem[p - 2] == 0xFF and (mem[p - 1] >> 3) & 7 in (2, 3)) or (mem[p - 3] == 0xFF and (mem[p - 2] >> 3) & 7 in (2, 3)) or (mem[p - 4] == 0xFF and (mem[p - 3] >> 3) & 7 in (2, 3))
        chain, bp, cs = [], r["BP"], r["CS"]
        for _ in range(a.depth):
            if bp < r["SP"] or bp > 0xFFF0: break
            ip, rcs = u16(r["SS"], bp + 2), u16(r["SS"], bp + 4)
            if is_call(rcs, ip): chain.append("%04x:%04x" % (rcs, ip)); cs = rcs                   # far frame
            elif is_call(cs, ip): chain.append("%04x:%04x" % (cs, ip))                              # near frame in the current segment
            else: break
            nbp = u16(r["SS"], bp)
            if nbp <= bp: break
            bp = nbp
        samples.append({"at": "%04x:%04x" % (r["CS"], r["IP"]), "chain": chain}); time.sleep(random.uniform(0.02, 0.2))
json.dump(samples, open(a.out, "w"), indent=0)
seen = collections.Counter(x for s in samples for x in set(s["chain"]))
print(f"{len(samples)} samples, mean chain depth {sum(len(s['chain']) for s in samples) / len(samples):.1f}; return addresses on the stack in >= 50% of the samples:")
for x, k in seen.most_common():
    if k >= len(samples) / 2: print(f"  {k:4d}/{len(samples)}  {x}")
