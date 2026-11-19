#!/usr/bin/env python3
"""Ghidra report + seed evidence -> the function table (replay.functions_csv; columns image_offset,size,name,evidence).
  scripts/build_functions.py [--game G] --ghidra-info runs/ghidra/<name>_info.txt [--table NAME:DSOFF:COUNT ...] [--manual analysis/manual_functions.csv]
Rows: every function Ghidra created (from ExportInfo.java's `SEG:OFF size name` lines) plus the manual entry points (--manual: lines `hexoffset,name`, found by debugging: ISRs, the frame hook,
routines reached only through registers). Evidence per row: manual / direct call target (call_targets.py) / indirect (indirect_targets.py with the same --table list) / ghidra.
Names are placeholders (fn_XXXX) except the manual ones. Everything is unverified: some seeded 'functions' are tails or fragments of larger routines (check for a preceding ret before trusting a row)."""
import re, subprocess, sys
from kitcfg import *
argv = sys.argv[1:]; name = game_name(argv); G, _ = load_game(name); I = image_cfg(G)
opt = lambda k: argv[argv.index(k) + 1] if k in argv else None
info = opt("--ghidra-info") or sys.exit("--ghidra-info FILE required"); manual = {}
if opt("--manual"):
    for l in open(opt("--manual")):
        if "," in l and not l.startswith("#"): o, n = l.strip().split(",", 1); manual[int(o, 16)] = n
tables = [a for i, a in enumerate(argv) if argv[i - 1] == "--table"]; targs = [x for t in tables for x in ("--table", t)]
here = str(ROOT / "scripts")
ind = {int(l.split(" ", 1)[0], 16): l.split(" ", 1)[1] for l in subprocess.run([sys.executable, here + "/indirect_targets.py", "--game", name, *targs], capture_output=True, text=True).stdout.splitlines()}
direct = {int(x, 16) for x in subprocess.run([sys.executable, here + "/call_targets.py", "--game", name, "/dev/stdout"], capture_output=True, text=True).stdout.split()}
seg = "%04x" % I["segment"]; rows = {int(m[1], 16): int(m[2]) for m in (re.match(seg + r":([0-9a-f]{4})\s+(\d+)", l) for l in open(info)) if m}
for o in manual: rows.setdefault(o, 0)
out = ROOT / G["replay"]["functions_csv"]; out.parent.mkdir(parents=True, exist_ok=True)
with open(out, "w") as f:
    f.write("image_offset,size,name,evidence\n")
    for o in sorted(rows):
        ev = ["manual (debugging)"] if o in manual else []
        if o in ind: ev.append("indirect: " + ind[o].replace(",", ";"))
        if o in direct: ev.append("direct call target")
        if rows[o] == 0: ev.append("not a Ghidra function (size unknown)")
        f.write("0x%05x,%d,%s,%s\n" % (o, rows[o], manual.get(o, "fn_%04x" % o), " | ".join(ev) or "ghidra"))
print(len(rows), "rows ->", out)
