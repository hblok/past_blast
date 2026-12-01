#!/usr/bin/env bash
# xvfb99.sh on a spare display: fresh start, already running, restart over a killed and unreaped server. Needs Xvfb and xdotool.
set -euo pipefail
cd "$(dirname "$0")"
N=987
timeout 60 python3 -I - "$N" <<'PY'
import os, signal, subprocess as s, sys, time
n = sys.argv[1]; lock = f"/tmp/.X{n}-lock"
ensure = lambda: s.run(["bash", "xvfb99.sh", n], timeout=20).returncode
srv = lambda: int(open(lock).read())
z = s.Popen(["Xvfb", f":{n}"], stdout=s.DEVNULL, stderr=s.DEVNULL); time.sleep(1)
assert ensure() == 0 and srv() == z.pid, "running server must be reused"
z.kill(); time.sleep(1)                                    # not waited for: a zombie that still owns the lock
try:
    assert ensure() == 0 and srv() != z.pid, "no restart over a defunct server"
    p = srv(); assert ensure() == 0 and srv() == p, "second call started another server"
finally:
    if os.path.exists(lock) and srv() != z.pid: os.kill(srv(), signal.SIGTERM)
    z.wait()
PY
echo "xvfb selftest ok"
