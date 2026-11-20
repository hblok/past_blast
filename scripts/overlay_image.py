#!/usr/bin/env python3
"""Raw images of the Borland overlays for Ghidra (scripts/ghidra/import_raw.sh): the overlay code of DUNE2.EXE is not part of the MZ load module, so the MZ import never sees it.
  scripts/overlay_image.py [--exe vendor/ref/game.exe] [--out runs/overlays] [--limit 0xF000]
Packs the overlays (analysis/overlays.csv from overlay_table.py) back to back, each 16-aligned, into as many raw images of at most --limit bytes as needed (one real-mode segment each: Ghidra's
SeedFunctions takes SEG:OFFSET with a 4-digit offset), and writes the seeds: every entry point of every overlay (the stub entry offsets) at its position in the image.
RELOCATED (--base, default 0x1000 = Ghidra's MZ base, so far calls name the resident functions as the resident decompile does: FUN_<seg>_<off>): every overlay's fixups (u16 offsets
right after its code) point at a segment word whose value is an INDEX*8 into Borland's segment table (FBOV header: u32 file offset, u32 count; 226 entries of 8 bytes: u16 segment relative to
the image, u16 size, u16 type 1 code / 3 overlay stub / 0 DGROUP / 4 BSS, u16 ?), and the overlay manager writes load segment + table[value >> 3].segment there. Here: base + that segment.
Outputs: <out>/ovrA.bin, ovrB.bin ..., <out>/ovrA.seeds (hex offsets), <out>/map.csv (image, overlay, offset in image, code bytes, entries) and <out>/entries.csv (overlay, entry, stub entry
image offset, image, offset in image: what scripts/overlay_link.py needs to name calls through the stubs)."""
import argparse, csv, os, struct
ap = argparse.ArgumentParser(); ap.add_argument("--exe", default="vendor/ref/game.exe"); ap.add_argument("--table", default="analysis/overlays.csv"); ap.add_argument("--out", default="runs/overlays"); ap.add_argument("--limit", default="0xF000"); ap.add_argument("--base", default="0x1000")
a = ap.parse_args(); lim = int(a.limit, 0); base = int(a.base, 0); d = open(a.exe, "rb").read()
e_cblp, e_cp = struct.unpack_from("<HH", d, 2); end = (e_cp - 1) * 512 + e_cblp if e_cblp else e_cp * 512; tail = d[end + 16:]
_, _, tab_off, tab_n = struct.unpack_from("<4sIII", d, end); segtab = [struct.unpack_from("<4H", d, tab_off + 8 * k) for k in range(tab_n)]
def relocated(fo, code, fix):
    c = bytearray(tail[fo:fo + code])
    for f in struct.unpack_from(f"<{fix // 2}H", tail, fo + code):
        v = struct.unpack_from("<H", c, f)[0]
        if v % 8 or v // 8 >= tab_n: raise SystemExit(f"fixup at {f:#x}: {v:#x} is not a segment-table index")
        struct.pack_into("<H", c, f, base + segtab[v // 8][0])
    return bytes(c)
ent_rows = []
rows = list(csv.DictReader(open(a.table))); os.makedirs(a.out, exist_ok=True); imgs = []; cur = bytearray(); seeds = []; mp = []
def flush():
    global cur, seeds
    if not cur: return
    name = "ovr" + chr(ord("A") + len(imgs)); open(os.path.join(a.out, name + ".bin"), "wb").write(bytes(cur)); open(os.path.join(a.out, name + ".seeds"), "w").write("\n".join("%x" % s for s in sorted(set(seeds))) + "\n"); imgs.append(name); cur = bytearray(); seeds = []
for r in rows:
    n, fo, code, ents = int(r["n"]), int(r["file_offset"]), int(r["code_bytes"]), r["entry_offsets"].split()
    if len(cur) + code > lim: flush()
    at = len(cur); cur += relocated(fo, code, int(r["fixup_bytes"])); cur += bytes((-len(cur)) % 16)
    seeds += [at + int(x, 16) for x in ents if int(x, 16) < code]; mp.append((len(imgs), n, at, code, len(ents)))
    ent_rows += [(n, k, "0x%05x" % (int(r["stub_image_offset"]) + 0x20 + 5 * k), "ovr" + chr(ord("A") + len(imgs)), "0x%04x" % (at + int(x, 16))) for k, x in enumerate(ents)]
flush()
with open(os.path.join(a.out, "map.csv"), "w", newline="") as f:
    w = csv.writer(f); w.writerow(["image", "overlay", "offset_in_image", "code_bytes", "entries"])
    for im, n, at, code, ne in mp: w.writerow(["ovr" + chr(ord("A") + im), n, "0x%04x" % at, code, ne])
with open(os.path.join(a.out, "entries.csv"), "w", newline="") as f:
    w = csv.writer(f); w.writerow(["overlay", "entry", "stub_entry_image_offset", "image", "offset_in_image"]); w.writerows(ent_rows)
print(len(imgs), "images:", ", ".join(f"{n} {os.path.getsize(os.path.join(a.out, n + '.bin'))} B" for n in imgs))
