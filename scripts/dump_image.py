#!/usr/bin/env python3
"""Dump the running program's image from the emulator at its first frame hook: the right input for Ghidra when the exe is packed (DIET, PKLITE, LZEXE ...: the program unpacks itself).
  scripts/dump_image.py [--game G] [--startup NAME] --size 0x15ea0 [--out analysis/image_f0.bin]
Starts the game like run.py (game.json startups.<NAME> steps: wait / key), stops at the frame hook, and reads `size` bytes from CS:0000 of the hook (code segment at offset 0, the data segment
follows when it sits above: size = end of DS minus CS*16). Segment values inside are RUNTIME values (no relocation table needed); data bytes are the state at frame 0, not the static initial image.
Then fill game.json "image" (kitcfg.py): file, segment (= hook CS), code_end, data_base, and import with scripts/ghidra/import_raw.sh. Check the hook bytes printed at the end against the signature.
Cheaper than writing an unpacker; validate any unpacker by RUNNING its output (a static unpack that matches this image byte for byte in the code is the best test)."""
import argparse, time
from kitcfg import *
from dbx import Dbx
name = game_name(); ap = argparse.ArgumentParser(); ap.add_argument("--startup", default="level1"); ap.add_argument("--size", required=True); ap.add_argument("--out", default="analysis/image_f0.bin")
a = ap.parse_args(); G, _ = load_game(name); X = G["exes"]["ref"]; H = X["frame_hook"]; cs, ip, ds = (int(H[k], 16) for k in ("cs", "ip", "ds")); N = int(a.size, 0)
with Dbx(str(ROOT / X["rundir"]), str(ROOT / "runs" / "dump_image"), cycles=G["cycles"], deadline=180, autoexec=X["dos_cmd"]) as d:
    d.cmd(f"BP {cs:04X}:{ip:04X}"); d.run()
    for st in G["startups"][a.startup]["steps"]:
        if st[0] == "wait": time.sleep(st[1])
        elif st[0] == "key": d.xdo("key", "--delay", "150", st[1])
    d.step(known={cs * 16 + ip}); r = d.regs("CS", "IP", "DS"); assert r == {"CS": cs, "IP": ip, "DS": ds}, r
    img = bytearray()
    for k in range((N + 0xFFFF) // 0x10000): img += d.read(cs + 0x1000 * k, 0, 0x10000, f"i{k}.bin")
    img = bytes(img[:N])
out = ROOT / a.out; out.parent.mkdir(parents=True, exist_ok=True); out.write_bytes(img)
print(len(img), "bytes ->", out, "; first code bytes", img[:8].hex(), "; bytes at the hook", img[ip:ip + 3].hex())
