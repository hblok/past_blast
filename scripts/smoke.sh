#!/usr/bin/env bash
# Syntax and self-tests for the kit (same checks the v2 export ran). No emulator or game data needed.
set -euo pipefail
cd "$(dirname "$0")/.."
python3 -m py_compile harness/*.py harness/selftest/*.py comms/tools/*.py scripts/*.py port_kit/py/*.py port_kit/examples/wolf3d/tools/*.py port_kit/examples/wolf3d/checks/*.py
for f in port_kit/js/*.mjs port_kit/js/*.js port_kit/examples/*.mjs port_kit/examples/wolf3d/*/*.mjs port_kit/examples/wolf3d/port_src/*.js; do node --check "$f"; done
for f in scripts/*.sh scripts/*/*.sh; do bash -n "$f"; done
sh -n port_kit/check_all.sh
command -v shellcheck >/dev/null && shellcheck -S error scripts/*.sh scripts/*/*.sh   # optional: apt shellcheck (setup.sh WITH_EXTRAS=1)
python3 harness/script.py >/dev/null
sh port_kit/selftest.sh >/dev/null
bash scripts/selftest_comms.sh >/dev/null
if command -v Xvfb >/dev/null && command -v xdotool >/dev/null; then bash scripts/selftest_xvfb.sh >/dev/null; fi
python3 harness/replay.py --help >/dev/null
python3 harness/regs_replay.py --help >/dev/null
python3 harness/capture_block.py --help >/dev/null
python3 -B harness/selftest/regs_selftest.py >/dev/null
python3 -B scripts/selftest_analysis.py >/dev/null
# BPLIST/BPDEL numbers are HEX: a fake debugger with 300 breakpoints must lose exactly the wanted ones (the decimal parse deleted the wrong entries)
python3 -B - <<'PY'
import sys; sys.path.insert(0, "harness"); from dbx import Dbx
bps = {n: 0x1000 + n for n in range(300)}                     # BPLIST number -> physical address (offset in segment 0)
class Fake(Dbx):
    def __init__(self): pass
    def cmd(self, c, timeout=30):
        if c == "BPLIST": return [f"{n:X}. BP 0000:{a:04X}" for n, a in sorted(bps.items())]
        n = int(c.split()[1], 16); bps.pop(n); return []        # BPDEL takes the hex token; later numbers do not shift in this fake
f = Fake(); want = {0x1000 + 10, 0x1000 + 221, 0x1000 + 299}
assert f.bp_delete_at(want) == 3 and not want & set(bps.values()) and len(bps) == 297, "bp_delete_at"
PY
python3 harness/compare.py --help >/dev/null
find . -name __pycache__ -prune -exec rm -rf {} +
echo "smoke ok"
