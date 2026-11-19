#!/usr/bin/env python3
"""Function-level coverage map: which entries of the function table does a scenario reach?
  scripts/fn_coverage.py [--game G] --script <scenario.txt> --startup <name> --tag <name> [--frames N] [other run.py options]
  scripts/fn_coverage.py [--game G] --union          merge all analysis/coverage/*.json and list the rows no scenario has reached (with their evidence)
A one-shot breakpoint on every function entry (the frame hook is skipped); on the first hit the frame number is stored and the breakpoint is deleted, so hot functions cost nothing after
their first call (setting up ~250 breakpoints costs ~12 s). Output: analysis/coverage/<tag>.json {offset: first_frame} + hit/miss counts.
BLIND SPOT: the breakpoints go in at frame 0, so everything run BEFORE the first frame hook (start-up, init, prompt handling) counts as unreached: scripts/fn_coverage_live.py covers that.
Entries are call/jump targets and some are fragments: a hit means 'this address was reached', not 'this is a function'."""
import glob, os, time
from kitcfg import *
OUT = ROOT / "analysis" / "coverage"


def union(G):
    seen = {}
    for f in sorted(glob.glob(str(OUT / "*.json"))):
        for o in json.load(open(f))["first_frame"]: seen.setdefault(int(o), []).append(os.path.basename(f)[:-5])
    rows = function_rows(G); miss = [r for r in rows if r["off"] not in seen]
    print(f"{len(rows) - len(miss)}/{len(rows)} entries reached by {len(glob.glob(str(OUT / '*.json')))} scenario(s)")
    for r in miss: print(f"  0x{r['off']:05x} {r['name']:18s} {r['evidence']}")


class Cov:
    def __init__(self, ls, hook, rows):
        self.ls = ls; self.active = False; self.done = False; self.first = {}
        self.by_phys = {lin: r["off"] for r in rows if (lin := ((ls + (r["off"] >> 4)) * 16 + (r["off"] & 15)) & 0xFFFFF) != hook}; self.bps = set(self.by_phys)

    def install(self, d, ds):
        for ph in sorted(self.by_phys): off = self.by_phys[ph]; d.cmd(f"BP {self.ls + (off >> 4):04X}:{off & 15:04X}")
        self.active = True

    def handle(self, d, r, f):
        ph = (r["CS"] * 16 + r["IP"]) & 0xFFFFF
        if ph not in self.by_phys: return
        self.first[self.by_phys[ph]] = f; d.bp_delete_at({ph}); self.bps.discard(ph); del self.by_phys[ph]


def main():
    argv = sys.argv[1:]; name = game_name(argv); G, _ = load_game(name)
    if "--union" in argv: return union(G)
    tag = time.strftime("%H%M%S")
    if "--tag" in argv: i = argv.index("--tag"); tag = argv[i + 1]; del argv[i:i + 2]
    import run
    cov = Cov(int(G["load_segment"], 16), hook_phys(G), function_rows(G)); total = len(cov.by_phys)
    t0 = time.time(); run_dir, man = run.main(["--game", name, *argv], extra=cov)
    OUT.mkdir(parents=True, exist_ok=True)
    json.dump({"tag": tag, "argv": argv, "entries": total, "reached": len(cov.first), "frames": man["frames"], "wall_s": round(time.time() - t0),
               "first_frame": {str(k): v for k, v in sorted(cov.first.items())}}, open(OUT / (tag + ".json"), "w"), indent=0)
    print(f"coverage {tag}: {len(cov.first)}/{total} function entries reached in {man['frames']} frames")


main()
