#!/bin/sh
# Runs every check of a port and exits non-zero if any fails: run it before each commit.
#   port_kit/check_all.sh [checks_dir=port/checks] [src_dir=port/src]      (paths relative to the current directory)
# 1. `node --check` on every .js/.mjs under the source and check folders (syntax); 2. every check_*.mjs, each under a hard timeout (CHECK_TIMEOUT seconds, default 600: a hung check must not hang the run);
# a check that prints SKIPPED (no browser, no data) is listed as NOT RUN and does not count as green.
CHECKS=${1:-port/checks}; SRC=${2:-port/src}; T=${CHECK_TIMEOUT:-600}; rc=0; skipped=""
for f in $(find "$SRC" "$CHECKS" -name '*.js' -o -name '*.mjs' | sort); do node --check "$f" || rc=1; done
for c in "$CHECKS"/check_*.mjs; do
  out=$(timeout "$T" node "$c" 2>&1); r=$?; printf '%s\n' "$out" | tail -3
  [ $r -eq 0 ] || { echo "FAILED: $c (exit $r)"; rc=1; }
  case "$out" in *SKIPPED*) skipped="$skipped $c";; esac
done
[ -z "$skipped" ] || echo "NOT RUN (skipped):$skipped"
[ $rc -eq 0 ] && echo "check_all: all run checks green" || echo "check_all: FAILURES"
exit $rc
