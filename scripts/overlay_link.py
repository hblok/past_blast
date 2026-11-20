#!/usr/bin/env python3
"""Name the far calls of the RELOCATED overlay decompile (scripts/overlay_image.py + scripts/ghidra/import_raw.sh + DecompileAll.java) and put the overlay entry points into the function table.
  scripts/overlay_link.py [--game G] [--dir runs/overlays] [--images A:5000,B:6000] [--base 0x1000]
In the raw overlay projects a far call to code outside the image shows as func_0x000LLLLL (L = the linear Ghidra address, segment from the relocated fixup = base + segment-table entry):
- L = base*16 + image offset of a resident function -> its functions.csv name (FUN_<ghidra seg>_<off>, the resident decompile's name, or a manual name);
- L = base*16 + an overlay STUB entry (int 3Fh thunk in the resident image, entries.csv) -> the overlay function it enters, named as in its own image (FUN_5000_xxxx / FUN_6000_xxxx).
Writes analysis/decomp_overlays_<X>.c (the renamed text), analysis/overlay_calls.csv (caller, callee, kind, count) and adds one functions.csv row per overlay entry point: image offset = its stub
entry (a stable address in the resident image: a breakpoint there catches every call made through the stub, with the caller's arguments on the stack; calls inside one overlay are near and do
not pass it), name = the overlay function, evidence "overlay N entry K"."""
import argparse, collections, csv, re
from kitcfg import *
name = game_name(); G, _ = load_game(name)
ap = argparse.ArgumentParser(); ap.add_argument("--dir", default=str(ROOT / "runs" / "overlays")); ap.add_argument("--images", default="A:5000,B:6000"); ap.add_argument("--base", default="0x1000")
a = ap.parse_args(); base = int(a.base, 0); images = dict(x.split(":") for x in a.images.split(","))
fcsv = ROOT / G["replay"]["functions_csv"]
resident = [r for r in csv.DictReader(open(fcsv)) if not r["evidence"].startswith("overlay")]
names = {base * 16 + int(r["image_offset"], 16): r["name"] for r in resident}
entries = list(csv.DictReader(open(Path(a.dir) / "entries.csv")))
ov_name = lambda e: "FUN_%s_%04x" % (images[e["image"][3:]], int(e["offset_in_image"], 16))
for e in entries: names[base * 16 + int(e["stub_entry_image_offset"], 16)] = ov_name(e)
stubs = {base * 16 + int(e["stub_entry_image_offset"], 16) for e in entries}
calls = collections.Counter(); unresolved = collections.Counter()
for img in images:
    src = (Path(a.dir) / f"decomp_{img}.c").read_text(); out = []; caller = "?"
    for line in src.splitlines():
        m = re.match(r"// ([0-9a-f]{4}:[0-9a-f]{4}) (\S+)", line)
        if m: caller = m[2]
        def sub(mm):
            L = int(mm[1], 16)
            if L in names: calls[(caller, names[L], "overlay" if L in stubs else "resident")] += 1; return names[L]
            unresolved[mm[0]] += 1; return mm[0]
        out.append(re.sub(r"func_0x([0-9a-f]{8})", sub, line))
    hdr = (f"// Overlay image {img} (scripts/overlay_image.py, Ghidra raw import at {images[img]}:0000), RELOCATED with the overlay fixups (base {base:#x} = Ghidra's MZ base); far calls named by\n"
           f"// scripts/overlay_link.py: resident functions as in decomp_all.c, overlay entries through their stubs by the overlay function's name. DS-relative data (*(int *)0x9e) is DGROUP (DAT_432f_*).\n")
    (ROOT / "analysis" / f"decomp_overlays_{img}.c").write_text(hdr + "\n".join(out) + "\n")
with open(ROOT / "analysis" / "overlay_calls.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["caller", "callee", "kind", "count"]); w.writerows([*k, n] for k, n in sorted(calls.items()))
rows = resident + [{"image_offset": e["stub_entry_image_offset"], "size": "5", "name": ov_name(e), "evidence": f"overlay {e['overlay']} entry {e['entry']}: int 3Fh stub; code at ovr{e['image'][3:]} {images[e['image'][3:]]}:{int(e['offset_in_image'], 16):04x}"} for e in entries]
with open(fcsv, "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=["image_offset", "size", "name", "evidence"]); w.writeheader(); w.writerows(sorted(rows, key=lambda r: int(r["image_offset"], 16)))
kinds = collections.Counter(k[2] for k in calls.elements())
print(f"calls named: {sum(calls.values())} ({dict(kinds)}), unresolved func_0x: {sum(unresolved.values())} ({len(unresolved)} targets, top {unresolved.most_common(3)}); functions.csv: {len(resident)} resident + {len(entries)} overlay entry rows")
