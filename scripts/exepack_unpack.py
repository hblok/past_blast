#!/usr/bin/env python3
"""Unpack a Microsoft EXEPACK exe (signature "RB", error text "Packed file is corrupt"); e.g. Zak McKracken ZAK.EXE.
  scripts/exepack_unpack.py [vendor/run/ZAK.EXE] [vendor/ref/ZAK_unpacked.exe]
  scripts/exepack_unpack.py --verify runs/boot_probe/MEM.BIN 0822     compare the unpacked code with a 1 MB dump (load segment as printed by the game's boot probe)"""
import os, struct, sys
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")

def unpack(exe):
    """-> (image, relocations [(seg, off)], (cs, ip, ss, sp), minalloc paragraphs)"""
    h = struct.unpack_from("<14H", exe)
    assert h[0] == 0x5A4D, "not MZ"
    load = exe[h[4] * 16:(h[2] - 1) * 512 + (h[1] or 512)]
    stub = load[h[11] * 16:]                                    # EXEPACK header sits at CS:0, its code at CS:IP
    ip, cs, _, size, sp, ss, dest, sig = struct.unpack_from("<8H", stub)
    assert h[10] == 16 and sig == 0x4252, "no EXEPACK header (only the 16 byte variant is handled)"
    buf = bytearray(dest * 16); packed = load[:h[11] * 16]; buf[:len(packed)] = packed
    src, dst = len(packed), len(buf)
    for _ in range(16):                                         # up to 15 bytes of FF padding
        if buf[src - 1] == 0xFF: src -= 1
    while True:                                                 # commands run backwards, in place
        cmd, n = buf[src - 1], buf[src - 3] | buf[src - 2] << 8; src -= 3
        if cmd & 0xFE == 0xB0:
            src -= 1; v = buf[src]; assert dst >= n; buf[dst - n:dst] = bytes([v]) * n; dst -= n
        else:
            assert cmd & 0xFE == 0xB2 and src >= n and dst >= n, "corrupt packed data (command %02X)" % cmd
            for _ in range(n): src -= 1; dst -= 1; buf[dst] = buf[src]
        if cmd & 1: break
    assert src == dst, "the untouched head must already be in place (src %X, dst %X)" % (src, dst)
    at = stub.index(b"Packed file is corrupt") + 22; rel = []
    for k in range(16):
        n = struct.unpack_from("<H", stub, at)[0]; at += 2
        rel += [(k * 0x1000, o) for o in struct.unpack_from("<%dH" % n, stub, at)]; at += 2 * n
    assert at == size, "relocation table ends at %X, stub size %X" % (at, size)
    total = (len(load) + 15) // 16 + h[5]                       # paragraphs the packed program asked for
    return bytes(buf), rel, (cs, ip, ss, sp), max(0, total - dest)

def mz(image, rel, regs, minalloc):
    cs, ip, ss, sp = regs; hp = (28 + 4 * len(rel) + 15) // 16; n = hp * 16 + len(image)
    hdr = struct.pack("<14H", 0x5A4D, n % 512, (n + 511) // 512, len(rel), hp, minalloc, 0xFFFF, ss, sp, 0, ip, cs, 28, 0)
    hdr += b"".join(struct.pack("<HH", o, s) for s, o in rel)
    return hdr.ljust(hp * 16, b"\0") + image

if __name__ == "__main__":
    if sys.argv[1:2] == ["--verify"]:
        image, rel, _, _ = unpack(open(os.path.join(ROOT, "vendor/run/ZAK.EXE"), "rb").read())
        mem = open(sys.argv[2], "rb").read(); load = int(sys.argv[3], 16); img = bytearray(image)
        for s, o in rel:
            p = s * 16 + o; struct.pack_into("<H", img, p, (struct.unpack_from("<H", img, p)[0] + load) & 0xFFFF)
        diff = [i for i in range(len(img)) if img[i] != mem[load * 16 + i]]
        blocks = {}
        for i in diff: blocks[i >> 12] = blocks.get(i >> 12, 0) + 1
        print("%d of %d bytes differ; differing bytes per 4 KB block: %s" % (len(diff), len(img), " ".join("%05X:%d" % (k << 12, v) for k, v in sorted(blocks.items()))))
    else:
        src = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "vendor/run/ZAK.EXE")
        out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(ROOT, "vendor/ref/ZAK_unpacked.exe")
        image, rel, regs, minalloc = unpack(open(src, "rb").read())
        os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True); open(out, "wb").write(mz(image, rel, regs, minalloc))
        print("image %d bytes, %d relocations, entry %04X:%04X, stack %04X:%04X -> %s" % (len(image), len(rel), regs[0], regs[1], regs[2], regs[3], out))
