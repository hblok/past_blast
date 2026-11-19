#!/usr/bin/env python3
"""Indirect-call/jump targets of the raw program image -> `<hexoff> <evidence>` lines (stdout), the seeds Ghidra cannot find by itself.
  scripts/indirect_targets.py [--game G] [--table NAME:DSOFF:COUNT ...]
Sources: (1) every --table: COUNT words at DS:DSOFF (a handler table: interrupt handlers, VM opcode table, ...; find tables by looking for the `call/jmp [bx+TABLE]` in the code),
(2) function-pointer slots called through `call/jmp [slot]` (FF /2, FF /4 with a direct address): the value in the image (frame-0 state) plus every `mov ax,imm / mov [slot],ax` and
`mov word [slot],imm` in the code (a slot can be filled with alternative sets, e.g. two video back-ends: the dump shows only the live one). Pure byte scan: a hypothesis list.
Real-mode small model assumed (one code segment at offset 0, DS data at game.json image.data_base)."""
import struct, sys
from kitcfg import *
argv = sys.argv[1:]; G, _ = load_game(game_name(argv)); I = image_cfg(G); img = open(I["file"], "rb").read(); CODE, DB = I["code_end"], I["data_base"]; c = img[:CODE]
tables = [t.split(":") for i, t in enumerate(argv) if argv[i - 1] == "--table"] if "--table" in argv else []
w = lambda off: struct.unpack_from("<H", img, DB + off)[0]
T = {}
add = lambda v, e: T.setdefault(v, []).append(e) if 0x100 < v < CODE else None
for name, off, n in tables:
    for k in range(int(n, 0)): add(w(int(off, 16) + 2 * k), "%s[%d]" % (name, k))
slots = set()
for i in range(CODE - 3):
    if c[i] == 0xFF and c[i + 1] in (0x16, 0x26): slots.add(struct.unpack_from("<H", c, i + 2)[0])
for s in sorted(slots):
    if DB + s + 2 <= len(img): add(w(s), "slot %x (image value)" % s)
for i in range(CODE - 6):
    if c[i] == 0xB8 and c[i + 3] == 0xA3 and struct.unpack_from("<H", c, i + 4)[0] in slots: add(struct.unpack_from("<H", c, i + 1)[0], "stored to slot %x at cs:%04x" % (struct.unpack_from("<H", c, i + 4)[0], i))
    if c[i] == 0xC7 and c[i + 1] == 0x06 and struct.unpack_from("<H", c, i + 2)[0] in slots: add(struct.unpack_from("<H", c, i + 4)[0], "stored to slot %x at cs:%04x" % (struct.unpack_from("<H", c, i + 2)[0], i))
for v, e in sorted(T.items()): print("%x %s" % (v, "; ".join(e[:3])))
