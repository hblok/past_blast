#!/usr/bin/env bash
# Build the pinned ScummVM checkout with its native null backend.
set -euo pipefail
probe=$(cd "$(dirname "$0")" && pwd)
root=$(cd "$probe/../../../.." && pwd)
source_dir="$root/vendor/ref/scummvm"
build_dir="$root/vendor/scummvm-headless"
revision=61c30363e6fdf8d829c55af40efe68b67a0c8fa4

if [[ $(git -C "$source_dir" rev-parse HEAD) != "$revision" ]]; then
    echo "Expected ScummVM $revision under vendor/ref/scummvm" >&2
    exit 1
fi
required=(audio backends base common dists graphics gui image math video)
for directory in "${required[@]}"; do
    if [[ ! -d "$source_dir/$directory" ]]; then
        git -C "$source_dir" sparse-checkout add "${required[@]}"
        break
    fi
done

mkdir -p "$build_dir"
cd "$build_dir"
if [[ ! -f config.mk ]]; then
    "$source_dir/configure" --backend=null --disable-all-engines --enable-engine=scumm \
        --disable-engine=scumm-7-8,he,rebel2-psx --disable-detection-full \
        --disable-debug --disable-mt32emu --disable-nuked-opl --disable-translation \
        --disable-eventrecorder --disable-opengl-game --disable-lua --disable-cloud \
        --disable-nasm --disable-tts --disable-readline --disable-tinygl --disable-bink
fi
if ! rg -q '^DEFINES.*-DUSE_NULL_DRIVER' config.mk; then
    echo "Expected a null-backend build in $build_dir" >&2
    exit 1
fi

# Instrument two translation units in the build directory. The pinned checkout
# stays intact, and all other source files build with ScummVM's own make rules.
python3 - "$source_dir" <<'PY'
import pathlib
import sys

source = pathlib.Path(sys.argv[1]) / 'engines/scumm'
replacements = {
    'scumm.cpp': (
        '\t// In ScummVM 2.7.0, original GUI support was added.',
        '#include "zak_probe_loop.inc"\n\n\t// In ScummVM 2.7.0, original GUI support was added.',
    ),
    'actor.cpp': (
        '\t_haveActorSpeechMsg = true;\n#ifdef USE_TTS\n\tstopTextToSpeech();\n#endif\n\tdisplayDialog();\n}',
        '\t_haveActorSpeechMsg = true;\n#include "zak_probe_speech.inc"\n#ifdef USE_TTS\n\tstopTextToSpeech();\n#endif\n\tdisplayDialog();\n}',
    ),
}
for name, (anchor, hooked) in replacements.items():
    original = (source / name).read_text()
    if original.count(anchor) != 1:
        sys.exit(f'{name}: expected a single probe hook')
    includes = '#define FORBIDDEN_SYMBOL_ALLOW_ALL\n#include <cstdio>\n#include <cstdlib>\n#include <cstring>\n'
    if name == 'scumm.cpp':
        includes += '#include "audio/mixer_intern.h"\n'
    content = includes + original.replace(anchor, hooked, 1)
    target = pathlib.Path('zak_' + name)
    if not target.exists() or target.read_text() != content:
        target.write_text(content)
PY

make -f Makefile -f "$probe/probe.mk" -j "${JOBS:-$(nproc)}" ZAK_PROBE_DIR="$probe"
