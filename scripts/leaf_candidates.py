#!/usr/bin/env python3
"""Replay candidates from the function table: functions of known size with no call/int/in/out/ins/outs/hlt/far-return/indirect jump in their (ndisasm) text that end in a near ret.
  scripts/leaf_candidates.py [--game G] [MAXSIZE=80]      prints: offset size name (instructions), sorted by size
The easy first targets for hand-written C models (harness/regs_replay.py). Linear disassembly: a heuristic. Many seeded rows are fragments; capture them anyway, an ABORT or 0 calls says so."""
import re, subprocess, sys
from kitcfg import *
argv = sys.argv[1:]; G, _ = load_game(game_name(argv)); I = image_cfg(G); img = open(I["file"], "rb").read(); mx = int(argv[0]) if argv else 80; out = []
for r in function_rows(G):
    off, size = r["off"], r["size"]
    if size == 0 or size > mx: continue
    t = subprocess.run(["ndisasm", "-b16", "-o", hex(off), "-e", hex(off), str(I["file"])], capture_output=True, text=True).stdout.splitlines()
    ops = [(l.split(None, 2) + ["", ""])[2] for l in t if int(l.split()[0], 16) < off + size]
    if not any(re.match(r"(call|int|in |out|ins|outs|hlt|retf|jmp far|jmp word 0x|cli|sti|iret)", o) for o in ops) and img[off + size - 1] == 0xC3: out.append((size, off, r["name"], len(ops)))
for size, off, name, n in sorted(out): print(f"0x{off:05x} {size:4d} {name} ({n} insns)")
print(len(out), "candidates", file=sys.stderr)
