#!/usr/bin/env python3
"""Self-test of the static image-analysis scripts (call_targets, indirect_targets, build_functions) on a 1 KB toy image; no emulator, no ndisasm. Run by scripts/smoke.sh."""
import json, os, struct, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); CODE = 0x400
img = bytearray(CODE + 0x200)
img[0:3] = b"\xE8" + struct.pack("<H", 0x120 - 3)                        # call 0x120                      -> direct target
img[3:7] = b"\xFF\x16" + struct.pack("<H", 0x100)                       # call [DS:0100]                  -> slot 0x100, image value 0x300
img[7:10] = b"\xB8" + struct.pack("<H", 0x240); img[10:13] = b"\xA3" + struct.pack("<H", 0x102)   # mov ax,0x240 / mov [0102],ax
img[13:17] = b"\xFF\x16" + struct.pack("<H", 0x102)                     # call [DS:0102]                  -> slot 0x102 filled by the code above
struct.pack_into("<HH", img, CODE + 0x10, 0x200, 0x210)                  # a 2-entry handler table at DS:0010
struct.pack_into("<H", img, CODE + 0x100, 0x300)
tmp = tempfile.mkdtemp(); open(f"{tmp}/img.bin", "wb").write(img)
json.dump({"game": "toy", "load_segment": "0x0822", "image": {"file": f"{tmp}/img.bin", "code_end": hex(CODE)}, "replay": {"functions_csv": f"{tmp}/functions.csv"}}, open(f"{tmp}/game.json", "w"))
run = lambda *a: subprocess.run([sys.executable, "-B", *a], capture_output=True, text=True, check=True).stdout
assert run(f"{HERE}/call_targets.py", "--game", tmp, "/dev/stdout").split() == ["120"]
ind = dict(l.split(" ", 1) for l in run(f"{HERE}/indirect_targets.py", "--game", tmp, "--table", "hand:10:2").splitlines())
assert set(ind) == {"200", "210", "300", "240"} and "hand[1]" in ind["210"] and "slot 100" in ind["300"] and "slot 102" in ind["240"], ind
open(f"{tmp}/info.txt", "w").write("-- functions\n0822:0120     16 FUN_0120\n0822:0200      4 FUN_0200\n"); open(f"{tmp}/manual.csv", "w").write("# offset,name\n3a0,my_isr\n")
run(f"{HERE}/build_functions.py", "--game", tmp, "--ghidra-info", f"{tmp}/info.txt", "--manual", f"{tmp}/manual.csv", "--table", "hand:10:2")
rows = [l.split(",", 3) for l in open(f"{tmp}/functions.csv").read().splitlines()[1:]]
assert [r[0] for r in rows] == ["0x00120", "0x00200", "0x003a0"] and rows[0][3] == "direct call target" and rows[2][2] == "my_isr" and "hand[0]" in rows[1][3], rows
print("analysis selftest ok")
