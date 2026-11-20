#!/usr/bin/env python3
"""Find free-running counters (tick counters) by diffing two memory dumps taken a few seconds apart (scripts/find_bytes.py --dump): words/dwords in the data segment that increased by a small amount.
  scripts/counter_scan.py A.bin B.bin --ds 3b51 [--min 3] [--max 20000] [--top 25]
Candidates per width (u16, u32), sorted by delta; a timer-driven counter shows a delta proportional to the time between the dumps (compare two pairs with different gaps to confirm). Dumps are 1 MB
physical images; DS:off = phys ds*16+off."""
import argparse, struct
ap = argparse.ArgumentParser(); ap.add_argument("a"); ap.add_argument("b"); ap.add_argument("--ds", required=True); ap.add_argument("--min", type=int, default=3); ap.add_argument("--max", type=int, default=20000); ap.add_argument("--top", type=int, default=25)
x = ap.parse_args(); A = open(x.a, "rb").read(); B = open(x.b, "rb").read(); base = int(x.ds, 16) * 16
for fmt, w in (("<H", 2), ("<I", 4)):
    out = []
    for off in range(0, 0x10000 - w, 2):
        va, = struct.unpack_from(fmt, A, base + off); vb, = struct.unpack_from(fmt, B, base + off); d = vb - va
        if x.min <= d <= x.max: out.append((d, off, va, vb))
    print(f"-- {fmt} counters (delta {x.min}..{x.max}): {len(out)}")
    for d, off, va, vb in sorted(out, reverse=True)[:x.top]: print(f"  DS:{off:04x}  {va:#x} -> {vb:#x}  (+{d})")
