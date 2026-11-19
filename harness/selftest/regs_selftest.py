#!/usr/bin/env python3
"""Self-test of regs_replay.py without an emulator: fabricates captures of a toy routine (regs/00010.c) from a Python model of it and checks the verdicts:
strong PASS (all 4 mutants killed; the BX == 3 capture is what kills the boundary mutant), weak PASS without a mutant file, FAIL on a corrupted after image, and that the async mask
(a toy timer word and the BIOS tick change in the after image) and the dead stack are not compared."""
import gzip, json, os, shutil, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); H = os.path.dirname(HERE); GAME = os.path.join(HERE, "regs"); MEMSZ = 0xA0000
DS = 0x100; SP = 0xFFF0; BASE = DS * 16

def model(ax, bx, mem):
    ax = (ax + 1 if bx > 3 else ax - 1) & 0xFFFF
    site_entry = dict(AX=ax, BX=bx)                                   # what the model passes to the callee: AX after the branch
    ax2 = (ax + 100) & 0xFFFF; mem[BASE + 0x30] = 0x55                # the recorded callee's effect: AX := AX + 100, DS:0030 := 0x55
    w = (mem[BASE + 0x10] | mem[BASE + 0x11] << 8) + ax2 & 0xFFFF
    mem[BASE + 0x10], mem[BASE + 0x11] = w & 255, w >> 8
    return ax2, site_entry

def make(capdir, bx_list, corrupt=None):
    os.makedirs(capdir)
    for n, bx in enumerate(bx_list):
        before = bytearray(MEMSZ); before[BASE + 0x10] = 7 * n + 1
        regs = dict(AX=1000 + n, BX=bx, CX=0, DX=0, SI=0, DI=0, BP=0, SP=SP, ES=DS, DS=DS, SS=DS, IP=0x10, CS=0, FLAGS=0x202)
        after = bytearray(before); ax2, se = model(regs["AX"], bx, after)
        after[BASE + 0x40] ^= 0xFF; after[0x46C] ^= 0x55; after[BASE + SP - 8] = 0xEE       # async toy word, BIOS tick, dead stack: must be ignored
        if corrupt == n: after[BASE + 0x11] ^= 1
        ex = dict(regs, AX=ax2, SP=SP + 2, IP=0x99)
        for tag, img in (("before", before), ("after", after)): gzip.open(f"{capdir}/{n}.{tag}.bin.gz", "wb").write(bytes(img))
        json.dump({"n": n, "ret_kind": "near", "entry": regs, "exit": ex}, open(f"{capdir}/{n}.regs.json", "w"))
        callee = dict(site="0x00020", entry=dict(regs, AX=se["AX"]), exit=dict(regs, AX=(se["AX"] + 100) & 0xFFFF), delta=[[BASE + 0x30, "55"]])
        json.dump([callee], open(f"{capdir}/{n}.callees.json", "w"))

def verdict(caps, mutfile=True):
    mut = os.path.join(GAME, "00010.mut"); keep = open(mut).read()
    if not mutfile: os.remove(mut)
    try:
        r = subprocess.run([sys.executable, "-B", os.path.join(H, "regs_replay.py"), "0x10", "--game", GAME, "--captures", caps], capture_output=True, text=True)
    finally: open(mut, "w").write(keep)
    return r.stdout + r.stderr

tmp = tempfile.mkdtemp()
try:
    make(f"{tmp}/a/00010", [1, 5, 3]); out = verdict(f"{tmp}/a")
    assert "PASS (strong) 3 captures, 4/4 mutants killed" in out, out
    out = verdict(f"{tmp}/a", mutfile=False); assert "PASS (weak: no mutant file)" in out, out
    make(f"{tmp}/b/00010", [1, 5], corrupt=1); out = verdict(f"{tmp}/b"); assert "FAIL (1/2 captures)" in out, out
    make(f"{tmp}/c/00010", [1, 5]); out = verdict(f"{tmp}/c"); assert "survivor: r->BX > 3=>r->BX > 2" in out and "3/4 mutants killed" in out and "weak: 1 mutant(s) survived" in out, out   # no BX == 3 capture: the boundary mutant survives
    print("regs_replay selftest ok")
finally: shutil.rmtree(tmp)
