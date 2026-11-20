#!/usr/bin/env python3
"""Replay driver for REGISTER-ABI routines (assembler-style / small-model code: arguments in registers, results in registers and flags).
replay.py is the stack-argument cdecl driver (Borland medium model); this one fits everything else.
  harness/regs_replay.py 0x01868 [more offsets] [--game G] [--captures captures] [--cov]
Per routine: <tweaks_dir>/<off 5 hex>.c (game.json replay.tweaks_dir; defines `void fn(R*r, uint8_t*m)` or int, see regs.h) is compiled and run on every capture of
captures/<off 5 hex>/ (made by capture.py or capture_block.py): the entry registers + the 640 KB before image go in, then ALL registers (AX BX CX DX SI DI BP SP ES DS SS; FLAGS
only if <off>.flags exists) and the whole memory are compared with the capture's exit registers and after image. Not compared: dead stack, and the game's replay.async_mask
(BIOS tick, timer counters ...). The return's SP effect is applied by the driver (near +2, far +4, block 0).
Mutants: <off>.mut holds lines `old=>new` (the first match in the CODE, comments excluded, is replaced; lines without => are comments); every mutant must make the replay FAIL, a survivor names a missing input (a boundary value, a branch no
capture takes). Forced inputs (capture --entry-set) lift survivors; a verdict that needed one is valid for that input only.
Recorded-effect callees: a capture made with capture_block.py --callsite has <n>.callees.json; `CALLEE(0xSITE)` in the C then replays the original's effect (regs.h).
Verdicts: PASS strong (memory or registers changed vs entry AND mutants exist AND all killed) / PASS weak (nothing observable changed, no mutant file, or a survivor) / FAIL / BLOCKED (no .c or no captures).
--cov: gcov line AND branch coverage of the .c over all captures (read the branches: a one-line `if (x) {...}` is 100% of the lines although the body never ran)."""
import argparse, ctypes, gzip, json, os, re, subprocess, sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent))
import capkit

HERE = Path(__file__).resolve().parent; ROOT = HERE.parent
MEMSZ = 0xA0000
REGS = "AX BX CX DX SI DI BP SP ES DS SS".split()
ORDER = REGS + ["FLAGS"]                                   # compared; R in regs.h has two more INPUT-only fields: CS, IP
INPUT_ONLY = ["CS", "IP"]
CALLEE_REGS = ("AX", "BX", "CX", "DX", "SI", "DI", "BP", "ES", "DS")
POP = {"near": 2, "far": 4, "block": 0}


class R(ctypes.Structure): _fields_ = [(n, ctypes.c_uint16) for n in ORDER + INPUT_ONLY]
CB = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.POINTER(R), ctypes.c_void_p, ctypes.c_uint32)


def load_game(game):
    """game = a name under harness/games/ or a directory holding a game.json (the self-test uses one)."""
    p = Path(game) / "game.json" if (Path(game) / "game.json").is_file() else ROOT / "harness" / "games" / game / "game.json"
    cfg = json.load(open(p))["replay"]
    return cfg, ROOT / cfg["tweaks_dir"]


def build(off, src_text, tag, cov):
    d = ROOT / "runs" / "regs_replay"; d.mkdir(parents=True, exist_ok=True)
    c = d / f"{off:05x}_{tag}.c"; c.write_text('#include "regs.h"\n' + src_text); so = d / f"{off:05x}_{tag}.so"; o = d / f"{off:05x}_{tag}.o"
    cf = ["-O0", "-g", "-fPIC", "-I", str(HERE), "-Wno-unused"] + (["--coverage"] if cov else [])
    for cmd in (["gcc", *cf, "-c", "-o", str(o), str(c)], ["gcc", "-shared", *(["--coverage"] if cov else []), "-o", str(so), str(o)]):   # two steps: the .gcno is then named after the .c
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode: raise SystemExit(f"compile failed:\n{r.stderr}")
    return ctypes.CDLL(str(so)), c


def run_caps(lib, capdir, async_cfg, flags_too):
    """-> ([(n, [problems])], changed). changed = at least one capture where the original changed registers or (unmasked) memory."""
    results, changed = [], False
    for n in range(len(list(capdir.glob("*.regs.json")))):
        rg = json.load(open(capdir / f"{n}.regs.json")); en, ex = rg["entry"], rg["exit"]
        before = np.frombuffer(gzip.open(capdir / f"{n}.before.bin.gz").read(), np.uint8)
        after = np.frombuffer(gzip.open(capdir / f"{n}.after.bin.gz").read(), np.uint8)
        mem = (ctypes.c_uint8 * MEMSZ).from_buffer_copy(before.tobytes())
        cf = capdir / f"{n}.callees.json"; recs = json.load(open(cf)) if cf.exists() else []; cerr = []

        def hook(rp, memp, site, recs=recs, cerr=cerr):
            site = "0x%05x" % site; k = next((i for i, c in enumerate(recs) if c["site"] == site), None)
            if k is None: cerr.append(f"model calls site {site} that the original did not (or a 2nd time)"); return 1
            c = recs.pop(k)
            for reg in CALLEE_REGS:
                if getattr(rp.contents, reg) != c["entry"][reg]: cerr.append(f"callee {site} input {reg}: original {c['entry'][reg]:04x}, model {getattr(rp.contents, reg):04x}")
            for a, hx in c["delta"]: b = bytes.fromhex(hx); ctypes.memmove(memp + a, b, len(b))
            for reg in CALLEE_REGS: setattr(rp.contents, reg, c["exit"][reg])
            return 0
        cbf = CB(hook)                                                  # keep a reference: ctypes frees the trampoline otherwise
        for sym, typ, val in (("cb_callee", ctypes.c_void_p, ctypes.cast(cbf, ctypes.c_void_p).value), ("exit_ip", ctypes.c_uint16, 0xFFFF)):
            try: typ.in_dll(lib, sym).value = val
            except ValueError: pass                                     # the .c does not use it
        r = R(**{k: en[k] for k in ORDER + INPUT_ONLY}); lib.fn.argtypes = [ctypes.POINTER(R), ctypes.c_void_p]
        lib.fn(ctypes.byref(r), ctypes.addressof(mem)); r.SP = (r.SP + POP[rg["ret_kind"]]) & 0xFFFF   # the C code does not execute the ret
        bad = list(cerr) + ([f"original called {len(recs)} callee(s) the model did not: {[c['site'] for c in recs]}"] if recs else [])
        for k in ORDER:
            if k == "FLAGS" and not flags_too: continue
            if getattr(r, k) != ex[k]: bad.append(f"{k}: exp {ex[k]:04x} got {getattr(r, k):04x}")
        try:
            eip = ctypes.c_uint16.in_dll(lib, "exit_ip").value
            if eip != 0xFFFF and eip != ex["IP"]: bad.append(f"jump target: exp {ex['IP']:04x} got {eip:04x}")
        except ValueError: pass
        ok = np.ones(MEMSZ, bool)
        for lo, hi, _ in [capkit.dead_stack(en)] + capkit.async_ranges(async_cfg, en["DS"]): ok[max(0, lo):min(MEMSZ, hi)] = False
        got = np.frombuffer(bytes(mem), np.uint8); diffs = np.flatnonzero((got != after) & ok)
        for i in diffs[:6]: bad.append(f"mem {i:05x}: exp {after[i]:02x} got {got[i]:02x}")
        if len(diffs) > 6: bad.append(f"... {len(diffs)} bytes differ")
        if (before != after)[ok].any() or any(en[k] != ex[k] for k in REGS if k != "SP"): changed = True
        results.append((n, bad))
    return results, changed


def coverage(off):
    """gcov of the unmutated build: .gcda is written when the child process exits, so each routine ran in a child (see main)."""
    cf = ROOT / "runs" / "regs_replay" / f"{off:05x}_ref.c"
    out = subprocess.run(["gcov", "-b", "-o", str(cf.parent), str(cf)], capture_output=True, text=True, cwd=cf.parent).stdout
    m = re.findall(r"(Lines executed:[\d.]+% of \d+|Branches executed:[\d.]+% of \d+|Taken at least once:[\d.]+% of \d+)", out)
    print("   coverage: " + "; ".join(m[:3]))
    if os.environ.get("RR_SHOWUNCOV"):
        print("\n".join(l for l in (cf.parent / f"{cf.name}.gcov").read_text().splitlines() if l.lstrip().startswith("#####")))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("fns", nargs="+"); ap.add_argument("--game", default=os.environ.get("HARNESS_GAME", "mygame"))
    ap.add_argument("--captures", default=str(ROOT / "captures")); ap.add_argument("--cov", action="store_true")
    a = ap.parse_args(); rc = 0; async_cfg, tweaks = load_game(a.game)
    if a.cov and not os.environ.get("RR_CHILD"):
        for f in a.fns:
            r = subprocess.run([sys.executable, __file__, f, "--game", a.game, "--captures", a.captures, "--cov"], env=dict(os.environ, RR_CHILD="1"), text=True, capture_output=True)
            sys.stdout.write(r.stdout + r.stderr); rc |= r.returncode; coverage(int(f, 0))
        sys.exit(rc)
    for f in a.fns:
        off = int(f, 0); src = tweaks / f"{off:05x}.c"; capdir = Path(a.captures) / f"{off:05x}"; flags = (tweaks / f"{off:05x}.flags").exists()
        if not src.exists(): print(f"0x{off:05x}: BLOCKED (no {src})"); rc = 1; continue
        if not capdir.exists(): print(f"0x{off:05x}: BLOCKED (no captures in {capdir})"); rc = 1; continue
        if not list(capdir.glob("*.regs.json")): print(f"0x{off:05x}: BLOCKED (no captures in {capdir})"); rc = 1; continue
        lib, _ = build(off, src.read_text(), "ref", a.cov)
        res, changed = run_caps(lib, capdir, async_cfg, flags)
        fails = [(n, b) for n, b in res if b]
        for n, b in fails[:3]: print(f"  capture {n}: " + "; ".join(b[:4]))
        if fails: print(f"0x{off:05x}: FAIL ({len(fails)}/{len(res)} captures)"); rc = 1; continue
        mutf = tweaks / f"{off:05x}.mut"; muts = [l for l in mutf.read_text().splitlines() if "=>" in l] if mutf.exists() else []; surv = []
        for i, mu in enumerate(muts):
            o, nw = mu.split("=>", 1); t = src.read_text()
            code = re.sub(r"/\*.*?\*/|//[^\n]*", lambda c: " " * len(c[0]), t, flags=re.S)       # match in CODE only: a mutant that hit the header comment 'survived' for free (found on the Dune II helpers)
            k = code.find(o)
            if k < 0: print(f"  mutant {i} target not found in the code (comments are ignored): {o!r}"); surv.append(mu); continue
            lib2, _ = build(off, t[:k] + nw + t[k + len(o):], f"mut{i}", False); r2, _ = run_caps(lib2, capdir, async_cfg, flags)
            if not any(b for _, b in r2): surv.append(mu)
        for mu in surv: print(f"  survivor: {mu}")
        strong = changed and muts and not surv
        why = ([] if changed else ["nothing observable changed"]) + ([] if muts else ["no mutant file"]) + ([f"{len(surv)} mutant(s) survived"] if surv else [])
        print(f"0x{off:05x}: PASS ({'strong' if strong else 'weak: ' + ', '.join(why)}) {len(res)} captures, {len(muts) - len(surv)}/{len(muts)} mutants killed")
    sys.exit(rc)


if __name__ == "__main__":
    main()
