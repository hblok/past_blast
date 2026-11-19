#!/usr/bin/env python3
"""Classify the function-table entries no scenario reached (scripts/fn_coverage.py --union): a markdown table on stdout.
  scripts/classify_unreached.py [--game G]
Per row: offset, Ghidra size, class (heuristic: game.json replay.classes, first match of an `evidence` regex or an image-offset `range`), ret kind of the last byte, I/O flags (I in, O out, T int,
H hlt), callers (E8 scan), `inside` = lies inside another row's [start, start+size), `prev` = the byte before the start (C3/CB: a ret precedes, a plausible function start), evidence.
Use: decide which unreached code is real (an error path, a device back-end you do not run) and which rows are fragments. A hypothesis, not a proof."""
import glob, json, re, subprocess
from kitcfg import *
G, _ = load_game(game_name()); I = image_cfg(G); img = open(I["file"], "rb").read(); CODE = I["code_end"]; rows = function_rows(G)
seen = set()
for f in glob.glob(str(ROOT / "analysis" / "coverage" / "*.json")): seen |= {int(k) for k in json.load(open(f))["first_frame"]}
dis = {}
for l in subprocess.run(["ndisasm", "-b16", str(I["file"])], capture_output=True, text=True).stdout.splitlines():
    p = l.split(None, 2)
    if len(p) >= 3: dis[int(p[0], 16)] = p[2]
callers = {}
for i in range(CODE - 3):
    if img[i] == 0xE8: callers.setdefault((i + 3 + int.from_bytes(img[i + 1:i + 3], "little")) & 0xFFFF, []).append(i)
spans = sorted((r["off"], r["off"] + r["size"]) for r in rows if r["size"]); classes = G["replay"].get("classes", [])
def inside(o): return any(a < o < b for a, b in spans)
def klass(o, ev):
    for c in classes:
        if "evidence" in c and re.search(c["evidence"], ev): return c["class"]
        if "range" in c and int(c["range"][0], 0) <= o <= int(c["range"][1], 0): return c["class"]
    return "other (unclassified)"
print("| offset | size | class (heuristic) | ret | io | callers | inside | prev | evidence |"); print("|---|---|---|---|---|---|---|---|---|")
for r in rows:
    o, s, ev = r["off"], r["size"], r["evidence"]
    if o in seen: continue
    end = o + s if s else o + 1; ops = [dis.get(k, "") for k in range(o, end) if k in dis]
    io = "".join(c for c, rx in (("I", r"^in "), ("O", r"^out"), ("T", r"^int"), ("H", r"^hlt")) if any(re.match(rx, x) for x in ops))
    ret = {0xC3: "near", 0xCB: "far", 0xCF: "iret"}.get(img[end - 1] if s else None, "-" if s else "?")
    print(f"| 0x{o:05x} | {s} | {klass(o, ev)} | {ret} | {io or '-'} | {len(callers.get(o, []))} | {'yes' if inside(o) else 'no'} | {(img[o - 1] if o else 0):02x} | {ev[:60]} |")
