#!/usr/bin/env python3
"""Near-call (E8 rel16) targets inside the code of the raw program image: function-start candidates for scripts/ghidra/SeedFunctions.java.
  scripts/call_targets.py [--game G] [out.txt]      (image: game.json "image", see kitcfg.py)
Linear byte scan, so it includes false hits inside data and operands: a hypothesis list, not a function table (a real run: 247 candidates, 87 of them landed mid-instruction or in data)."""
import sys
from kitcfg import *
G, _ = load_game(game_name()); I = image_cfg(G); img = open(I["file"], "rb").read(); CODE = I["code_end"]; T = set()
for i in range(CODE - 3):
    if img[i] == 0xE8:
        t = (i + 3 + int.from_bytes(img[i + 1:i + 3], "little")) & 0xFFFF
        if t < CODE: T.add(t)
open(sys.argv[1] if len(sys.argv) > 1 else "/dev/stdout", "w").write("\n".join("%x" % t for t in sorted(T)) + "\n"); print(len(T), "targets", file=sys.stderr)
