#!/usr/bin/env python3
"""Ghidra report of an MZ import (scripts/ghidra/import.sh -> <proj>/<name>_info.txt) -> the function table replay.functions_csv (image_offset,size,name,evidence) + manual rows.
  scripts/ghidra_to_functions.py [--game G] --info runs/ghidra/dune2_info.txt [--manual analysis/manual_functions.csv] [--ghidra-base 0x1000]
Ghidra's MZ loader puts the load module at segment --ghidra-base (0x1000); the runtime segment is ghidra - (base - load_segment), and image_offset = (runtime segment - load_segment) * 16 + offset,
the same unit capture.py/regs_replay.py use (a runtime address is image_offset + load_segment * 16). Manual rows: `seg:off,name` with RUNTIME segments (found by debugging: ISRs, hooks, library
routines Ghidra did not see). Names are Ghidra's FUN_<ghidra seg>_<off> unless manual; every row is a hypothesis (some rows are tails or fragments)."""
import csv, json, os, re, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
argv = sys.argv[1:]; opt = lambda k, d=None: argv[argv.index(k) + 1] if k in argv else d
G = json.load(open(os.path.join(ROOT, "harness", "games", opt("--game", os.environ.get("HARNESS_GAME", "mygame")), "game.json"))); ls = int(G["load_segment"], 16); gb = int(opt("--ghidra-base", "0x1000"), 0)
rows = {}
for l in open(opt("--info")):
    m = re.match(r"([0-9a-f]{4}):([0-9a-f]{4})\s+(\d+)\s+(\S+)", l)
    if m: gseg, off, size = int(m[1], 16), int(m[2], 16), int(m[3]); rows[(gseg - gb) * 16 + off] = (size, m[4], "ghidra")
if opt("--manual"):
    for l in open(opt("--manual")):
        if l.strip() and not l.startswith("#"):
            a, name = l.strip().split(",", 1); seg, off = (int(x, 16) for x in a.split(":")); o = (seg - ls) * 16 + off
            rows[o] = (rows.get(o, (0,))[0], name, "manual (debugging)")
out = os.path.join(ROOT, G["replay"]["functions_csv"]); os.makedirs(os.path.dirname(out), exist_ok=True)
with open(out, "w", newline="") as f:
    w = csv.writer(f); w.writerow(["image_offset", "size", "name", "evidence"])
    for o in sorted(rows): w.writerow(["0x%05x" % o, rows[o][0], rows[o][1], rows[o][2]])
print(len(rows), "rows ->", out)
