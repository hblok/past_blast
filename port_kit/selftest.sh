#!/bin/sh
# self-test of port_kit: the oracle runner matches a toy recording, reports a difference when the toy is changed, and the mutation runner kills a real mutant and lets an equivalent one survive
set -e; cd "$(dirname "$0")/selftest"
node ../js/oracle.mjs adapter.mjs toy.jsonl toy.txt | grep -q "ALL MATCH"
sed -i 's/2 \* tics/3 * tics/' toy.js; ! node ../js/oracle.mjs adapter.mjs toy.jsonl toy.txt >/dev/null; sed -i 's/3 \* tics/2 * tics/' toy.js
OUT=$(mktemp); python3 ../py/mutants.py mutants.json > "$OUT"; grep -q "speed: KILLED" "$OUT"; grep -q "noop: SURVIVED" "$OUT"; rm -f "$OUT"
[ -z "$(find . -name '*.mutbak')" ]                                   # the backup is gone again
# a run killed in the middle leaves a mutated file + toy.js.mutbak: the next start restores the original
cp toy.js toy.js.mutbak; sed -i 's/2 \* tics/9 * tics/' toy.js; python3 ../py/mutants.py mutants.json noop-only-filter >/dev/null; grep -q "2 \* tics" toy.js; [ ! -e toy.js.mutbak ]
# release closure: every import/fetch the page reaches must exist; a deleted file is reported
node ../js/check_closure.mjs page /index.html >/dev/null; cp -r page "$OUT.page"; rm "$OUT.page/data.txt"; ! node ../js/check_closure.mjs "$OUT.page" /index.html >/dev/null; rm -rf "$OUT.page" "$OUT"
# browser smoke (needs Playwright; exit 2 = not installed, skipped): clean page passes, a console.error fails
node ../js/browser_smoke.mjs --root page --url /index.html --wait "window.done === true" --eval "window.value" >/dev/null && ! node ../js/browser_smoke.mjs --root page --url "/index.html?bad=1" --wait "window.done === true" >/dev/null || [ $? = 2 ]
node bugreport.mjs >/dev/null                                         # the bug report: file name, fields, a broken collect() keeps the note
echo "port_kit selftest ok"
