#!/usr/bin/env python3
"""disasm.py [--game G] <hexoff> <size> : ndisasm (16-bit) of the raw program image from the offset for `size` bytes."""
import subprocess, sys
from kitcfg import *
argv = sys.argv[1:]; G, _ = load_game(game_name(argv)); I = image_cfg(G); off, size = int(argv[0], 16), int(argv[1], 0)
for l in subprocess.run(["ndisasm", "-b16", "-o", hex(off), "-e", hex(off), str(I["file"])], capture_output=True, text=True).stdout.splitlines():
    if int(l.split()[0], 16) < off + size: print(l)
