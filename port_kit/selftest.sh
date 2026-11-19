#!/bin/sh
# self-test of port_kit: the oracle runner matches a toy recording, reports a difference when the toy is changed, and the mutation runner kills a real mutant and lets an equivalent one survive
set -e; cd "$(dirname "$0")/selftest"
node ../js/oracle.mjs adapter.mjs toy.jsonl toy.txt | grep -q "ALL MATCH"
sed -i 's/2 \* tics/3 * tics/' toy.js; ! node ../js/oracle.mjs adapter.mjs toy.jsonl toy.txt >/dev/null; sed -i 's/3 \* tics/2 * tics/' toy.js
OUT=$(mktemp); python3 ../py/mutants.py mutants.json > "$OUT"; grep -q "speed: KILLED" "$OUT"; grep -q "noop: SURVIVED" "$OUT"; rm -f "$OUT"
[ -z "$(find . -name '*.mutbak')" ]                                   # the backup is gone again
# a run killed in the middle leaves a mutated file + toy.js.mutbak: the next start restores the original
cp toy.js toy.js.mutbak; sed -i 's/2 \* tics/9 * tics/' toy.js; python3 ../py/mutants.py mutants.json noop-only-filter >/dev/null; grep -q "2 \* tics" toy.js; [ ! -e toy.js.mutbak ]
echo "port_kit selftest ok"
