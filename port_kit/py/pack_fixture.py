#!/usr/bin/env python3
"""Pack one oracle run (harness/run.py output: state.jsonl + manifest.json) into a COMMITTED fixture with provenance.
  pack_fixture.py <run dir> <scenario.txt> <name> [--out port/fixtures/oracle] [--fields f,vars,rng] [--kind natural|warp|forced] [--command "..."] [--note "..."]
Why: oracle evidence kept in untracked runs/ is gone in a clean clone, so every check the port runs from the repo needs its recordings in the repo. Writes
  <out>/<name>.state.jsonl.gz     one JSON object per line (all fields, or only --fields), gzip with mtime 0 so identical content = identical bytes
  <out>/<name>.scenario.txt       the scenario next to it
  <out>/PROVENANCE.md             one appended line: frames, kind (natural / warp = injected state / forced = entry-set perturbation), exe + md5, startup, cycles, SOUND configuration, clock lock,
                                  scenario sha, run dir (untracked), repo commit, the command that made it, a note. A reader must be able to tell what the recording is and is not.
Check the result with `git ls-files` from a fresh clone (the tarball/CI view), not from the working tree."""
import argparse, gzip, hashlib, json, os, re, shutil, subprocess, sys
ap = argparse.ArgumentParser(); ap.add_argument("run"); ap.add_argument("scenario"); ap.add_argument("name"); ap.add_argument("--out", default="port/fixtures/oracle")
ap.add_argument("--fields", default=""); ap.add_argument("--kind", default="?"); ap.add_argument("--command", default=""); ap.add_argument("--note", default="")
a = ap.parse_args(); keep = [x for x in a.fields.split(",") if x]
man = json.load(open(os.path.join(a.run, "manifest.json"))); conf = man.get("emulator", {}).get("conf", "")
sound = "disabled (nosound)" if "nosound=true" in conf and "sbtype=none" in conf else "ENABLED? (" + ", ".join(re.findall(r"sbtype=\w+|nosound=\w+", conf)) + ")"
os.makedirs(a.out, exist_ok=True); n = 0
with gzip.GzipFile(os.path.join(a.out, a.name + ".state.jsonl.gz"), "wb", mtime=0) as gz:
    for line in open(os.path.join(a.run, "state.jsonl")):
        r = json.loads(line)
        if keep: r = {k: r[k] for k in keep if k in r}
        gz.write((json.dumps(r, separators=(",", ":")) + "\n").encode()); n += 1
shutil.copy(a.scenario, os.path.join(a.out, a.name + ".scenario.txt"))
sha = hashlib.sha256(open(a.scenario, "rb").read()).hexdigest()[:12]
commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()
with open(os.path.join(a.out, "PROVENANCE.md"), "a") as f:
    f.write(f"- `{a.name}`: {n} frames ({a.kind}); exe `{man.get('exe')}` md5 {man.get('exe_md5', '')[:12]}, startup `{man.get('startup')}`, {man.get('cycles')} cycles, sound {sound}, "
            f"clock lock {man.get('clock_lock')}; scenario sha256 {sha}; run dir `{a.run}` (untracked); repo commit {commit}; command: `{a.command}`" + (f"; {a.note}" if a.note else "") + "\n")
print(a.name, n, "frames", os.path.getsize(os.path.join(a.out, a.name + ".state.jsonl.gz")), "bytes ->", a.out)
