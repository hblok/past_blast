#!/usr/bin/env python3
"""Regenerate replay captures from a tracked manifest (reproducible from a clean clone: captures/ is gitignored, the manifest is not).
  scripts/recapture.py [--game G] [--manifest analysis/capture_manifest.json] [--routine 0x01433 ...] [--jobs 2] [--dry] [--list]
Manifest: {"routines": {"0x01433": {"entries": [{"id", "tool": "capture"|"capture_block", "args": "<CLI args without --out/--game>", "provenance": "natural"|"warp"|"forced"|"warp+forced", "note"}]}}}
Each entry is one capture run (harness/<tool>.py, run from the repo root); runs go to captures_stage/<routine>/<id>/ (untracked) and are merged, in manifest order, into
captures/<fn5>/<n>.* with provenance.json (capture n -> entry id + provenance). The provenance is what a verdict must quote: `warp` = injected state (a level jump), `forced` = a
capture --entry-set input, both = valid for that input only. Entries without "args" are LEGACY rows (made by hand, provenance known from the notes) and are skipped.
Parallel runs are fine (each emulator is deterministic); keep --jobs <= 4."""
import argparse, glob, shutil, subprocess
from kitcfg import *
ap = argparse.ArgumentParser(); ap.add_argument("--manifest", default="analysis/capture_manifest.json"); ap.add_argument("--routine", action="append"); ap.add_argument("--jobs", type=int, default=2)
ap.add_argument("--dry", action="store_true"); ap.add_argument("--list", action="store_true"); ap.add_argument("--reuse", action="store_true", help="do not rerun entries whose stage dir already holds captures (merge only)")
argv = sys.argv[1:]; name = game_name(argv); a = ap.parse_args(argv); man = json.load(open(ROOT / a.manifest))["routines"]
for r in (a.routine or sorted(man)):
    ents = man[r]["entries"]
    if a.list:
        for e in ents: print(r, e["id"], e["provenance"], "REGENERABLE" if e.get("args") else "legacy", "-", e.get("note", ""))
        continue
    fn5 = r.replace("0x", "").zfill(5); stage = ROOT / "captures_stage" / fn5; out = ROOT / "captures" / fn5; todo = [e for e in ents if e.get("args")]; procs = []
    staged = lambda e: bool(glob.glob(f'{stage}/{e["id"]}/{fn5}/*.regs.json'))
    def launch(e):
        cmd = f'{sys.executable} {ROOT}/harness/{e["tool"]}.py {e["args"]} --game {name} --out {stage}/{e["id"]}'
        print("RUN", cmd, flush=True)
        return None if a.dry else subprocess.Popen(cmd, shell=True, cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
    pending = [e for e in todo if not (a.reuse and staged(e))]
    while pending or procs:
        while pending and len(procs) < a.jobs: procs.append(launch(pending.pop(0)))
        procs = [p for p in procs if p is not None and p.poll() is None]
        if procs: procs[0].wait()
    if a.dry: continue
    out.mkdir(parents=True, exist_ok=True); n = 0; prov = {}
    for e in todo:
        for f in sorted(glob.glob(f'{stage}/{e["id"]}/{fn5}/*.regs.json'), key=lambda p: int(os.path.basename(p).split(".")[0])):
            k = os.path.basename(f).split(".")[0]
            for ext in ("before.bin.gz", "after.bin.gz", "regs.json", "callees.json"):
                src = f'{stage}/{e["id"]}/{fn5}/{k}.{ext}'
                if os.path.exists(src): shutil.copy(src, f"{out}/{n}.{ext}")
            prov[n] = {"entry": e["id"], "provenance": e["provenance"]}; n += 1
    json.dump(prov, open(f"{out}/provenance.json", "w"), indent=0); print(r, "merged", n, "captures")
