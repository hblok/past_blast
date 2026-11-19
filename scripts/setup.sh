#!/usr/bin/env bash
# Idempotent environment setup (generic part of the kit). Downloads go to vendor/ (gitignored). Add your game data section where marked.
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd)
V=$ROOT/vendor; mkdir -p "$V"
SUDO=""; [ "$(id -u)" != 0 ] && SUDO=sudo

# 1. apt packages (skip if everything is already there)
SEVENZ=p7zip-full; apt-cache show 7zip >/dev/null 2>&1 && SEVENZ=7zip     # p7zip-full was renamed 7zip (Debian 13, Ubuntu 24.10+): the old name has no candidate there and made this step fail every run
# python3-numpy + python3-pil: harness/ega.py, vga.py, regs_replay.py, memdiff.py import them. build-essential brings gcc/gcov (regs_replay.py builds the C models with them), nasm brings ndisasm.
PKGS="xvfb xdotool imagemagick openjdk-21-jdk-headless nasm $SEVENZ wget unzip curl git build-essential autoconf automake libtool pkg-config python3-numpy python3-pil libsdl2-dev libsdl2-net-dev libpng-dev libfreetype-dev libpcap-dev libslirp-dev libfluidsynth-dev libncurses-dev libxkbfile-dev libxrandr-dev libavcodec-dev libavformat-dev libswscale-dev"
# WITH_EXTRAS=1 scripts/setup.sh: analysis helpers the Another World run used (spectra/plots of sound and pixel diffs, shell lint for smoke.sh, WAV/MIDI work): scipy, matplotlib, sox, ffmpeg, shellcheck
[ "${WITH_EXTRAS:-0}" = 1 ] && PKGS="$PKGS python3-scipy python3-matplotlib sox ffmpeg shellcheck"
MISSING=""; for p in $PKGS; do dpkg -s "$p" >/dev/null 2>&1 || MISSING="$MISSING $p"; done
if [ -n "$MISSING" ]; then $SUDO apt-get update -qq && $SUDO DEBIAN_FRONTEND=noninteractive apt-get install -y -qq $MISSING; fi

# 2. Ghidra (latest release zip from GitHub)
if [ ! -d "$V/ghidra" ]; then
  URL=$(curl -fsS https://api.github.com/repos/NationalSecurityAgency/ghidra/releases/latest | python3 -c "import sys,json;print([a['browser_download_url'] for a in json.load(sys.stdin)['assets'] if a['name'].endswith('.zip')][0])")
  curl -fsSL "$URL" -o "$V/ghidra.zip" && unzip -q "$V/ghidra.zip" -d "$V/ghidra.tmp" && mv "$V"/ghidra.tmp/* "$V/ghidra" && rm -rf "$V/ghidra.tmp" "$V/ghidra.zip"
fi

# 5. DOSBox-X with the HEAVY debugger (`--enable-debug=heavy`). The distribution's dosbox-x (Debian 2026.01.02) has a debugger option but NOT the `mcp_server` control channel that
# harness/dbx.py drives, so it cannot replace this build; it is fine for plain play (play.sh, sess.sh, run_dosbox.sh fall back to it). ~5 min on 16 cores, cached in vendor/dosbox-x-dbg.
# `dosbox-x -version` prints its banner and EXITS 1: test the text, not the status (the old `-version >/dev/null || rm -f` deleted every good download; that was the "silent failure")
dbx_ok() { local v; [ -x "$1" ] && grep -aq mcp_server "$1" && v=$("$1" -version 2>&1 || true) && [[ $v == *"DOSBox-X version"* ]]; }   # no `| grep -q`: under pipefail the early pipe close fails the test
if ! dbx_ok "$V/dosbox-x-dbg"; then
  rm -f "$V/dosbox-x-dbg"
  # prebuilt release asset first (needs `gh auth login`; same OS/libs only). Do not hide the reason it fails (it once failed silently and the source build then died too).
  if gh release download tools-dosbox-x-dbg --repo hblok/keen -p dosbox-x-dbg-linux-x86_64 -O "$V/dosbox-x-dbg"; then chmod +x "$V/dosbox-x-dbg"; else echo "prebuilt dosbox-x-dbg download failed (see above; try ! gh auth login); building from source"; fi
  dbx_ok "$V/dosbox-x-dbg" || rm -f "$V/dosbox-x-dbg"
fi
if [ ! -x "$V/dosbox-x-dbg" ]; then
  [ -d "$V/dosbox-x-src/.git" ] || git clone -q --depth 1 https://github.com/joncampbell123/dosbox-x.git "$V/dosbox-x-src"
  # a git checkout has no ./configure: run autogen.sh first (the first Another World run died here with `./configure: No such file or directory`)
  (cd "$V/dosbox-x-src" && { [ -x ./configure ] || ./autogen.sh >"$V/dbx-autogen.log" 2>&1; } && ./configure --enable-debug=heavy --enable-sdl2 >"$V/dbx-configure.log" 2>&1 && make -j"$(nproc)" >"$V/dbx-make.log" 2>&1 && strip -o "$V/dosbox-x-dbg" src/dosbox-x && rm -rf "$V/dosbox-x-src")   # the build tree is ~1.3 GB; keep only the binary
  dbx_ok "$V/dosbox-x-dbg" || { echo "dosbox-x-dbg build failed or lacks mcp_server: see $V/dbx-*.log"; exit 1; }
fi


# 3./4. GAME DATA: download or copy your own copy of the game into vendor/ here (LZEXE/PKLITE: run scripts/unlzexe.py). Nothing copyrighted is committed.

# 6. Report
for t in Xvfb xdotool import java nasm ndisasm gcc gcov 7z; do printf "%-10s %s\n" $t "$(command -v $t || echo MISSING)"; done
python3 -c "import numpy, PIL" 2>/dev/null && echo "numpy/PIL    ok" || echo "numpy/PIL    MISSING"
ls -d "$V"/dosbox-x-dbg "$V"/ghidra
"$V/dosbox-x-dbg" -version 2>&1 | grep -m1 "DOSBox-X version" || true
