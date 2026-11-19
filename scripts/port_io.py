#!/usr/bin/env python3
"""Port I/O of the code image per function row and port: `in`/`out` with an immediate port, or with DX loaded by a nearby `mov dx,imm` (linear ndisasm, so a hypothesis list).
  scripts/port_io.py [--game G] > analysis/port_io.txt        one line per function: `fn 0xOFF name  PORT:in/out ...`
Use: find the sound-card, VGA/CRTC, timer, keyboard and joystick routines (ports 220-22F SB, 388 AdLib, 3C0-3DF VGA, 40-43 PIT, 60 keyboard, 201 joystick), and mark the replay targets that are
UNTESTABLE by capture (port I/O and interrupts have no breakpoint). Operands patched at run time (a placeholder port overwritten with the detected base) show as the placeholder."""
import bisect, collections, re, subprocess
from kitcfg import *
G, _ = load_game(game_name()); I = image_cfg(G); rows = sorted((r["off"], r["name"]) for r in function_rows(G)); starts = [o for o, _ in rows]; names = dict(rows)
code = subprocess.run(["ndisasm", "-b16", "-e", "0", str(I["file"])], capture_output=True, text=True).stdout.splitlines()
dx = None; use = collections.defaultdict(lambda: collections.defaultdict(set))
for l in code:
    p = l.split(None, 2)
    if len(p) < 3: continue
    a = int(p[0], 16)
    if a >= I["code_end"]: break
    t = p[2]; m = re.match(r"mov dx,(0x[0-9a-f]+)$", t)
    if m: dx = int(m[1], 16); continue
    m = re.match(r"(in|out) (?:al|ax),(?:byte )?(0x[0-9a-f]+)$|out (?:byte )?(0x[0-9a-f]+),(?:al|ax)$", t); port = None
    if m: port = int(m[2] or m[3], 16); d = "in" if t.startswith("in") else "out"
    elif re.match(r"(in|out) (al|ax),dx$|out dx,(al|ax)$", t) and dx is not None: port = dx; d = "in" if t.startswith("in") else "out"
    if port is not None:
        i = bisect.bisect_right(starts, a) - 1; use[starts[i] if i >= 0 else 0][port].add(d)
for o in sorted(use): print("fn 0x%04x %-18s %s" % (o, names.get(o, "?"), "  ".join("%03x:%s" % (p, "/".join(sorted(d))) for p, d in sorted(use[o].items()))))
