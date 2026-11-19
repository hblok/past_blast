#!/usr/bin/env bash
# Headless Ghidra import of a RAW 16-bit real-mode image (no MZ header, no entry point): the dump of a self-unpacking program (scripts/dump_image.py).
# Usage: scripts/ghidra/import_raw.sh <image.bin> <segment hex, e.g. 0822> [seeds.txt] [projectdir=runs/ghidra] [name=target] [ghidra=vendor/ghidra]
#   seeds.txt = one hex offset per line (scripts/call_targets.py, scripts/indirect_targets.py, manual entry points); without it Ghidra finds 0 functions (no entry point to follow).
# Steps: import with BinaryLoader at <segment>:0000, SeedFunctions.java creates a function per seed, ExportInfo.java writes <projectdir>/<name>_info.txt (the input of scripts/build_functions.py).
# Seeds that land mid-instruction or in data fail (about a third in the Another World run): the report counts them, they are hypotheses. Re-run after adding seeds: it recreates the project.
set -euo pipefail
IMG=$(readlink -f "$1"); SEG=$2; SEEDS=${3:-}; P=${4:-runs/ghidra}; N=${5:-target}
HERE=$(cd "$(dirname "$0")" && pwd); G=${6:-}
for c in "$G" "$HERE/../../vendor/ghidra" "$HERE/../../tools/ghidra"; do [ -n "$c" ] && [ -x "$c/support/analyzeHeadless" ] && G=$c && break; done
[ -x "$G/support/analyzeHeadless" ] || { echo "ghidra not found (pass it as 6th arg)"; exit 1; }
mkdir -p "$P"; rm -rf "$P/$N.rep" "$P/$N.gpr"
"$G/support/analyzeHeadless" "$P" "$N" -import "$IMG" -loader BinaryLoader -loader-baseAddr "$SEG:0000" -processor "x86:LE:16:Real Mode" -overwrite -noanalysis 2>&1 | grep -v "^INFO  (HeadlessAnalyzer)\|^$" | tail -5
POST=(-postScript ExportInfo.java "$P/${N}_info.txt")
[ -n "$SEEDS" ] && POST=(-postScript SeedFunctions.java "$(readlink -f "$SEEDS")" "$SEG" "${POST[@]}")
"$G/support/analyzeHeadless" "$P" "$N" -process "$(basename "$IMG")" -noanalysis -scriptPath "$HERE" "${POST[@]}" 2>&1 | grep -i "seeded\|ERROR" | tail -5 || true
echo "report: $P/${N}_info.txt"; grep -c '^[0-9a-f]\{4\}:[0-9a-f]\{4\}' "$P/${N}_info.txt" | sed 's/^/functions: /'
