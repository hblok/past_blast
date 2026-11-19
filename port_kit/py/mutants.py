#!/usr/bin/env python3
"""Mutation check of a port against its oracle recordings. A mutant is one deliberate bug (a string replacement in the port's source); it is KILLED when at least one recording no longer
matches, SURVIVED when all still match (= the recordings do not exercise that code or only touch it at a boundary value). Restores the file afterwards (backup `<file>.mutbak` beside it, so two agents on different ports do not collide; a leftover from a killed run is restored at the next start; SIGTERM restores too). Optional "timeout" (seconds per oracle run, default 600): a mutant that hangs counts as KILLED. Config: JSON file
{"src": "port/src", "cmd": ["node", "port/oracle.mjs", "port/adapter.mjs", "{ref}", "{scenario}"], "oracles": [{"ref": "...", "scenario": "..."}],
 "mutants": [{"name": "...", "file": "game.js", "old": "...", "new": "..."}]}.    usage: mutants.py config.json [name-filter]
Write mutants for every rule that has a number in it (damage shifts, hit chances, thresholds, speeds), plus each `<` -> `<=`; a survivor names a scenario you still need to record."""
import glob, json, os, signal, subprocess, sys
cfg = json.load(open(sys.argv[1])); flt = sys.argv[2] if len(sys.argv) > 2 else ""
TIMEOUT = cfg.get("timeout", 600)
for bak in glob.glob(os.path.join(cfg["src"], "**", "*.mutbak"), recursive=True):   # a killed run leaves a MUTATED source file behind: put the original back first
    os.replace(bak, bak[:-len(".mutbak")]); print("restored", bak[:-len(".mutbak")], "from a leftover backup")
signal.signal(signal.SIGTERM, lambda *a: sys.exit(143))                               # finally: below then restores the file
def run():
    for o in cfg["oracles"]:
        cmd = [c.replace("{ref}", o["ref"]).replace("{scenario}", o["scenario"]) for c in cfg["cmd"]]
        try:
            if subprocess.run(cmd, capture_output=True, text=True, timeout=TIMEOUT).returncode: return o["ref"]
        except subprocess.TimeoutExpired: return o["ref"] + " (timeout)"
    return None
assert run() is None, "baseline does not match: fix the port first"
killed = 0; total = 0
for m in cfg["mutants"]:
    if flt not in m["name"]: continue
    path = os.path.join(cfg["src"], m["file"]); src = open(path).read()
    if m["old"] not in src: print(f"{m['name']}: PATTERN NOT FOUND"); continue
    i = src.index(m["old"]); line = src[src.rfind("\n", 0, i) + 1:src.find("\n", i)].lstrip()
    if line.startswith(("//", "#", "*", "/*")): print(f"{m['name']}: WARNING first match is inside a comment; match the whole statement")   # a mutant in a header comment 'survives' for free
    bak = path + ".mutbak"; os.replace(path, bak); open(path, "w").write(src.replace(m["old"], m["new"], 1)); total += 1
    try: k = run()
    finally: os.replace(bak, path)
    killed += bool(k); print(f"{m['name']}: " + (f"KILLED by {k}" if k else "SURVIVED"), flush=True)
print(f"{killed} of {total} mutants killed")
