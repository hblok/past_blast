#!/usr/bin/env bash
# Self-test of scripts/comms.sh in a scratch repo with a bare remote and two clones: ability queue (register/add/next/claim/done/release/status), the race on a claim,
# plain-id claims of the old protocol, rejected tasks, inbox. No network. Run by smoke.sh.
set -euo pipefail
SRC=$(cd "$(dirname "$0")/.." && pwd); T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
export GIT_AUTHOR_NAME=t GIT_AUTHOR_EMAIL=t@t GIT_COMMITTER_NAME=t GIT_COMMITTER_EMAIL=t@t
git init -q --bare -b main "$T/remote.git"; git clone -q "$T/remote.git" "$T/a" 2>/dev/null; cd "$T/a"
mkdir -p scripts comms/{agents,claims,msg,tasks,done,rejected}; cp "$SRC/scripts/comms.sh" scripts/; touch comms/{agents,claims,msg,tasks,done,rejected}/.gitkeep
git add -A; git commit -qm init; git push -q origin HEAD:main; git clone -q "$T/remote.git" "$T/b" 2>/dev/null
A() { (cd "$T/a" && scripts/comms.sh "$@"); }; B() { (cd "$T/b" && scripts/comms.sh "$@"); }
# expect REGEX cmd...: output must match (no `| grep -q`: under pipefail the early pipe close fails the pipeline)
expect() { local re=$1 out; shift; out=$("$@" 2>&1) || true; [[ $out =~ $re ]] || { echo "FAIL: $* !~ $re: $out"; exit 1; }; }
A register alice coder,tester >/dev/null; B register bob coder >/dev/null
ID=$(echo "brief" | A add alice coder,tester fix_it | sed -n 1p)                      # needs BOTH abilities: only alice qualifies
ID2=$(echo "brief" | A add alice image-gen draw_it | sed -n 1p)                       # nobody can: ORPHAN
expect '^$' B next bob; expect "$ID" A next alice
expect "$ID2.*ORPHAN" A status
expect "lack the abilities" B claim bob "$ID"
expect "claimed" A claim alice "$ID"
ID3=$(echo "brief" | A add alice coder shared | sed -n 1p); expect "claimed" A claim alice "$ID3"; expect "not claimable" B claim bob "$ID3"   # a task both can do: second claimer loses
expect "claimed  alice" A status
expect released A release alice "$ID" stuck; B sync; expect "alice released" B inbox bob
A claim alice "$ID" >/dev/null; expect "done" A done alice "$ID" "fixed, out/x"; expect "$ID.*done" A status; expect '^$' A next alice
git -C "$T/b" pull -q --rebase origin main; echo x > "$T/a/comms/rejected/$ID2"; (cd "$T/a" && git add comms/rejected && git commit -qm rej && git push -q origin HEAD:main)
expect "rejected" A status
expect "claimed M1.2" A claim alice M1.2; expect "already claimed" B claim bob M1.2             # old protocol: a plain id is a mutex
echo hello | A msg alice bob greeting >/dev/null; B sync; expect hello B inbox bob
echo "comms selftest ok"
