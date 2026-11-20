#!/usr/bin/env python3
"""Borland VROOMM overlay table of an MZ exe: the stub segments in the resident image and the overlay code appended after the MZ image (marker 'FBOV').
  scripts/overlay_table.py [--exe vendor/ref/game.exe] [--csv analysis/overlays.csv] [--extract runs/overlays]
Layout (checked on DUNE2.EXE, all 36 overlays contiguous): after the MZ image (header size x 16 + load module length) comes `FBOV` + 12 bytes, then the overlays back to back, each 16-aligned: `code_bytes` of
code followed by `fixup_bytes` of fixups. In the resident image every overlay has a STUB SEGMENT (16-aligned, consecutive, ending where the next stub starts):
    +0 CD 3F  (int 3Fh: the overlay manager)   +2 u16 load segment (0 = not loaded; the manager writes it, so a runtime dump shows which overlays are resident and where)
    +4 u32 file offset of the overlay code relative to the end of the FBOV header   +8 u16 code bytes   +10 u16 fixup bytes   +12 u16 number of entry points   (header 0x20 bytes)
    then `entries` 5-byte entries `CD 3F lo hi 00`: int 3Fh + the entry's offset inside the overlay. A far call to stub_segment:entry_offset runs the overlay manager, which loads the overlay if needed
    and jumps into it.
The fixup bytes are not decoded here: overlay code references other segments through them (applied by the manager at load time), so a static import of an overlay needs them; a runtime memory
dump (find_bytes.py / dump_image.py) of a loaded overlay is already relocated."""
import argparse, csv, os, struct
ap = argparse.ArgumentParser(); ap.add_argument("--exe", default="vendor/ref/game.exe"); ap.add_argument("--csv", default="analysis/overlays.csv"); ap.add_argument("--extract", default="")
a = ap.parse_args(); d = open(a.exe, "rb").read()
e_cblp, e_cp, e_crlc, e_cparhdr = struct.unpack_from("<HHHH", d, 2); end = (e_cp - 1) * 512 + e_cblp if e_cblp else e_cp * 512; hdr = e_cparhdr * 16
assert d[end:end + 4] == b"FBOV", "no FBOV overlay area after the MZ image"
img = d[hdr:end]; tail = d[end + 16:]
first = next(q for q in range(0, len(img) - 0x20, 16) if img[q:q + 2] == b"\xcd\x3f" and struct.unpack_from("<HIHHH", img, q + 2)[0] == 0 and struct.unpack_from("<HIHHH", img, q + 2)[1] == 0
             and struct.unpack_from("<HIHHH", img, q + 2)[2] > 0 and 0 < struct.unpack_from("<HIHHH", img, q + 2)[4] < 400)   # first real stub: not loaded, file offset 0, code > 0 (an earlier CD 3F belongs to the manager)
p = first; rows = []
while img[p:p + 2] == b"\xcd\x3f":
    seg, fo, code, fix, ent = struct.unpack_from("<HIHHH", img, p + 2)
    rows.append(dict(n=len(rows), stub_image_offset=p, stub_seg_rel=p >> 4, file_offset=fo, code_bytes=code, fixup_bytes=fix, entries=ent,
                     entry_offsets=" ".join("%04x" % struct.unpack_from("<H", img, p + 0x20 + 5 * k + 2)[0] for k in range(ent))))
    p += (0x20 + ent * 5 + 15) & ~15
os.makedirs(os.path.dirname(a.csv) or ".", exist_ok=True)
with open(a.csv, "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
if a.extract:
    os.makedirs(a.extract, exist_ok=True)
    for r in rows: open(os.path.join(a.extract, "ovr%02d.bin" % r["n"]), "wb").write(tail[r["file_offset"]:r["file_offset"] + r["code_bytes"]])
print(f"{len(rows)} overlays, {sum(r['entries'] for r in rows)} entry points, {sum(r['code_bytes'] for r in rows)} code bytes, fixups {sum(r['fixup_bytes'] for r in rows)}; overlay area {len(tail)} bytes; stubs end at image offset {p:#x}")
