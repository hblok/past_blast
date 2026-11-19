#!/usr/bin/env python3
"""Capture a code BLOCK that ends in a jump (or falls into a common tail) instead of a ret: interpreter opcode handlers that end with `jmp loop_head`, routine tails, a whole near function.
  harness/capture_block.py --fn 0x01bfb --end 0x01a93 --script <scenario> -n 20 [--every K] [--startup level1] [--out captures] [--game G]
                           [--entry-set TARGET=HEX,...] [--callsite SITE:AFTER,...] [--retkind block|near|far]
Same run.py hook and output layout as capture.py (<out>/<fn 5 hex>/<n>.{before,after}.bin.gz, <n>.regs.json, meta.json), with ret_kind "block" (SP unchanged), but the 'after' point is the FIRST
arrival at --end (comma list: any of several exits) after the entry. Feed the result to regs_replay.py.
  * The end breakpoint exists only while a call is open (a loop head is hit every instruction otherwise) and is deleted again by its hex BPLIST token (Dbx.bp_delete_at).
  * Entries that never reach an end before the next entry are dropped and counted as `unreturned` (meta.json).
  * --retkind near: the block is a whole near function that ends at its caller (replay then pops 2).
  * --callsite SITE:AFTER (image offsets, hex; the call instruction and the address right after it; works for direct and `call [slot]` calls): per captured call the registers before/after each such
    call and the sparse memory delta go to <n>.callees.json; regs_replay.py replays them as `CALLEE(0xSITE)` (the callee itself is verified separately). The game's replay.async_mask is excluded from the delta.
  * --entry-set: forced inputs written at each captured entry before the dump (capkit.py documents the targets: DS:OFF, ES:DI+N, OFF@+N, reg:AX). A verdict that needs one is valid for that input only.
Image offsets are relative to game.json load_segment, as in capture.py."""
import sys, os, json, gzip, hashlib, argparse
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import run, capkit
from capture import REGS, MEMLEN, ROOT


def lin(ls, off): return ((ls + (off >> 4)) * 16 + (off & 15)) & 0xFFFFF
def seg_off(ls, off): return f"{ls + (off >> 4):04X}:{off & 15:04X}"


class Block:
    def __init__(self, fn, ends, ls, n, every, out, entry_set, callsites, retkind, replay_cfg):
        self.fn, self.ls, self.n, self.every, self.entry_set, self.retkind, self.rcfg = fn, ls, n, every, entry_set, retkind, replay_cfg
        self.ends = list(ends); self.ephys = {lin(ls, e) for e in self.ends}; self.phys = lin(ls, fn)
        self.sites = {lin(ls, a): (a, b) for a, b in callsites}; self.afters = {lin(ls, b): (a, b) for a, b in callsites}   # call instruction / address after it
        self.bps = {self.phys} | set(self.sites) | set(self.afters)
        self.active = False; self.done = False; self.pending = None; self.opencall = None; self.endbp = False
        self.calls = self.stored = self.unret = 0; self.seen = set()
        self.dir = os.path.join(out, f"{fn:05x}"); os.makedirs(self.dir, exist_ok=True)

    def install(self, d, ds):
        self.ds = ds; self.active = True; d.cmd(f"BP {seg_off(self.ls, self.fn)}")
        for a, b in self.sites.values():
            for x in (a, b): d.cmd(f"BP {seg_off(self.ls, x)}")

    def mem(self, d):
        d.cmd(f"MEMDUMPBIN 0000:0000 {MEMLEN:X} MEM.BIN"); return open(os.path.join(d.workdir, "MEM.BIN"), "rb").read()

    def delta(self, before, after, regs):
        """Sparse memory delta [[addr, hex], ...] of one call, without dead stack and the game's async bytes."""
        skip = [capkit.dead_stack(regs)] + capkit.async_ranges(self.rcfg, regs["DS"]); out, i = [], 0
        bad = lambda j: any(a <= j < b for a, b, *_ in skip)
        while i < len(after):
            if after[i] != before[i] and not bad(i):
                j = i
                while j < len(after) and after[j] != before[j] and not bad(j): j += 1
                out.append([i, after[i:j].hex()]); i = j
            else: i += 1
        return out

    def handle(self, d, r, f):
        ph = (r["CS"] * 16 + r["IP"]) & 0xFFFFF
        if self.pending is not None and ph in self.sites and ph != self.phys:         # a recorded call inside the open block: remember registers + memory before it
            self.opencall = dict(site=self.sites[ph][0], regs=d.regs(*REGS), mem=self.mem(d)); return
        if self.pending is not None and ph in self.afters and self.opencall and self.afters[ph][0] == self.opencall["site"]:
            oc, self.opencall = self.opencall, None; regs = d.regs(*REGS)
            self.pending["callees"].append(dict(site="0x%05x" % oc["site"], entry=oc["regs"], exit=regs, delta=self.delta(oc["mem"], self.mem(d), oc["regs"])))
            if ph not in self.ephys: return                                            # an AFTER address that is also a block end falls through to the end handling
        if ph == self.phys:
            self.calls += 1
            if self.pending: self.unret += 1; self.pending = None
            if (self.calls - 1) % self.every: return
            capkit.apply_entry_set(d, self.ds, self.entry_set)
            regs = d.regs(*REGS); mem = self.mem(d); sha = hashlib.sha256(mem).hexdigest()
            if sha in self.seen: return                                                # identical before-image: no new information
            self.seen.add(sha); self.pending = dict(call=self.calls, frame=f, regs=regs, mem=mem, callees=[]); self.opencall = None
            if ph in self.sites: self.opencall = dict(site=self.sites[ph][0], regs=regs, mem=mem)   # the call instruction IS the block entry
            if not self.endbp:
                for e in self.ends: d.cmd(f"BP {seg_off(self.ls, e)}")
                self.endbp = True; self.bps |= self.ephys
        elif ph in self.ephys and self.pending:
            p, self.pending = self.pending, None; regs = d.regs(*REGS); mem = self.mem(d); base = os.path.join(self.dir, str(self.stored))
            for tag, m in (("before", p["mem"]), ("after", mem)):
                with open(f"{base}.{tag}.bin.gz", "wb") as raw, gzip.GzipFile(filename="", mode="wb", fileobj=raw, compresslevel=6, mtime=0) as g: g.write(m)   # no name/mtime: identical content = identical file
            json.dump({"n": self.stored, "call": p["call"], "frame": p["frame"], "depth": 0, "ret_kind": self.retkind, "ret": {"cs": regs["CS"], "ip": regs["IP"]}, "entry": p["regs"], "exit": regs,
                       "mem_before_sha256": hashlib.sha256(p["mem"]).hexdigest(), "mem_after_sha256": hashlib.sha256(mem).hexdigest()}, open(base + ".regs.json", "w"), indent=1)
            if p["callees"] or self.sites: json.dump(p["callees"], open(base + ".callees.json", "w"))
            self.stored += 1; self.drop_end(d)
            if self.stored >= self.n: self.done = True; self.active = False; d.bp_delete_at({self.phys})
        elif ph in self.ephys: self.drop_end(d)                                          # an end hit with no open call (left over): remove, it would fire forever

    def drop_end(self, d):
        d.bp_delete_at(self.ephys); self.endbp = False; self.bps -= self.ephys


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--fn", required=True, help="block entry, image offset (hex)"); ap.add_argument("--end", required=True, help="end address(es), comma list: the block ends at the FIRST arrival at any of them")
    ap.add_argument("--retkind", default="block", choices=("block", "near", "far")); ap.add_argument("--script", required=True)
    ap.add_argument("-n", type=int, default=20); ap.add_argument("--every", type=int, default=1); ap.add_argument("--startup", default="level1"); ap.add_argument("--out", default=os.path.join(ROOT, "captures"))
    ap.add_argument("--deadline", type=int, default=600); ap.add_argument("--entry-set", default=""); ap.add_argument("--game", default=os.environ.get("HARNESS_GAME", "mygame")); ap.add_argument("--exe", default="ref")
    ap.add_argument("--callsite", default="", help="comma list SITE:AFTER (image offsets, hex): call instruction and the address after it; their effect is recorded to <n>.callees.json")
    a = ap.parse_args(); G = json.load(open(os.path.join(ROOT, "harness", "games", a.game, "game.json"))); ls = int(G["load_segment"], 16)
    cs = [tuple(int(y, 16) for y in x.split(":")) for x in a.callsite.split(",") if x]
    b = Block(int(a.fn, 16), [int(x, 16) for x in a.end.split(",")], ls, a.n, a.every, a.out, capkit.parse_entry_set(a.entry_set), cs, a.retkind, G["replay"])
    run.main(["--game", a.game, "--exe", a.exe, "--startup", a.startup, "--script", a.script, "--deadline", str(a.deadline), "--out", os.path.join(b.dir, "_run")], extra=b)
    meta = {"image_offset": a.fn, "end": a.end, "ret_kind": a.retkind, "count": b.stored, "calls_seen": b.calls, "unreturned": b.unret, "script": a.script, "entry_set": a.entry_set}
    json.dump(meta, open(os.path.join(b.dir, "meta.json"), "w")); print(json.dumps(meta))


if __name__ == "__main__":
    main()
