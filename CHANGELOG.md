# Changelog

## Unreleased (candidate v4; commits after v3, from the Another World run)

Fixes
- `capture.py` / `Dbx.bp_delete_at`: BPLIST/BPDEL numbers are hex (decimal parsing deleted the wrong breakpoint from index 10 up).
- `scripts/setup.sh`: `dosbox-x -version` exits 1 so the old check deleted every good prebuilt download; source fallback now runs `autogen.sh`; `p7zip-full` -> `7zip` rename; requires `mcp_server` in the binary (Debian's apt dosbox-x lacks it); numpy/PIL added; `WITH_EXTRAS=1`; `play.sh`/`sess.sh`/`run_dosbox.sh` fall back to the apt dosbox-x.
- `run_dosbox.sh`, `play.sh`, `sess.sh`, `determinism.py`, `dbx_debug.py`: a defunct Xvfb (or one on another display) satisfied `pgrep -x Xvfb`, so no server started ("Can't init SDL x11 not available"). New `scripts/xvfb99.sh` asks the display and drops a defunct server's lock; `selftest_xvfb.sh` (found seeding Zak McKracken).
- `port_kit/py/mutants.py`: backup beside the file (was a shared /tmp path), restore of leftovers, per-run timeout, comment-match warning.

Fixes from the Dune II run (2026-11-19/20, backported from /repos/dune/reverse_eng)
- **Determinism under DOSBox-X**: `Dbx` starts with `-fastlaunch` (the BIOS logo pause and the welcome banner wait in HOST time, so every run started the game at a different timer phase: the root cause of run-to-run drift), sends no BREAK at start (a BREAK halts at a wall-clock-chosen instruction: a perturbation; breakpoints set while running are armed by the next RUN), turns DOSBox-X's disk rate limits off (`[dos] hard drive data rate limit=0`: its INT 21h callback loops a variable number of times per read) and parks the X pointer outside the window. Options: `start_nobreak`, `fast_launch`, `park_pointer`, `extra_conf`, `break_start` (-break-start), `no_window`.
- `Dbx.stop` removes the lock file and socket of its Xvfb (SIGKILLed servers had left 780 of them and exhausted the display numbers: "no Xvfb").
- `regs_replay.py` matches mutants in code only (comments blanked); `run.py` `frame_hook.ds_any` (interrupt-entry hooks) and hooks that are not `hook_from_start`; `memdiff.py` for such hooks.

Added from the Dune II run
- `Dbx.run_ticked` + game.json `startup_clock`: start-up recipes on the game's own tick counter (events sent while halted at the hook stop of their tick; pointer motion is dropped while halted, so mouse moves write the game's position words, game.json `mouse.state`); `run.py --startup-shots`, `--dump F,...` (1 MB per frame); state map `via` fields (far pointers to heap tables), types `hex[n]` / `sha[n]`, `frame0_write`; `memdiff.py --at-events`.
- `capture.py --fn A,B@K,...` (several functions in one run), `harness/capture_live.py` (free-run capture without a frame hook), `capkit.py` stack targets `sp+N`, `*sp+N+M`; `regs.h` input-only `CS`/`IP`; `recapture.py --reuse`.
- `scripts/`: `sample_stack.py` (stack sampling: finds the main loop when CS:IP samples are spread), `sample_csip.py`, `count_hits.py`, `tick_search.py`, `counter_scan.py`, `find_bytes.py`, `startup_debug.py`, `ghidra_to_functions.py`, `module_map.py` (+ a purpose labels CSV), `overlay_table.py` + `overlay_image.py` + `overlay_link.py` (Borland VROOMM overlays: the fixup values are segment-table indices; relocated Ghidra import with named far calls).

Added
- `harness/regs_replay.py` + `regs.h` (register-ABI replay, hand-written C models, mutants, gcov branches, recorded-effect callees), `harness/capture_block.py` (blocks ending in a jump, `--callsite`, `--retkind`), `harness/capkit.py` (forced-input targets `OFF`, `es:di+N`, `OFF@+N`, `reg:AX`; async mask). Breaking for repos that used the Another World `capture_block.py` forced-input spellings `pk+N`, `pkend-N`, `pkendx-N`: they were game-specific and are not in the kit (`OFF@+N` covers `pk+N`).
- `scripts/`: `dump_image`, `call_targets`, `indirect_targets`, `build_functions`, `leaf_candidates`, `disasm`, `port_io`, `fn_coverage` (+ `--union`), `fn_coverage_live`, `classify_unreached`, `memdiff`, `recapture`, `kitcfg`, `ghidra/import_raw.sh` + `SeedFunctions.java`, `setup_browser.sh`, `README.md`. game.json template gains `image` and `replay.classes`.
- `scripts/comms.sh`: ability-based task queue (register/add/next/done/release/status), `comms/tools/tui.py`, `comms/TASK_TEMPLATE.md`.
- `port_kit/`: `check_all.sh`, `js/checklib.mjs`, `js/browser.mjs`, `js/browser_smoke.mjs`, `js/check_closure.mjs`, `py/pack_fixture.py`.
- `plans/bytecode_vm_games.md`, `plans/sound_oracle.md`, `plans/transferable_lessons.md` section 10, mixed-ability section in `plans/multi_agent_comms.md`.
- Self-tests run by `scripts/smoke.sh` and CI: `harness/selftest/regs_selftest.py`, `scripts/selftest_analysis.py`, `scripts/selftest_comms.sh`, `port_kit/selftest.sh` (more cases).

## v3 (2026-10-11)

First release from this repo. Same kit content as past_blast-v2, plus:
- README header describing the repo layout and the external `dosbox-x-dbg` dependency
- `scripts/smoke.sh` (syntax and self-tests) and a CI workflow running it
- `scripts/release.sh` to build the release tarball from the tracked files

## past_blast-v2 (2026-10-11)

Imported verbatim from the release asset `past_blast-v2-20261011-12d0816.tar.gz`
(sha256 `52f008f94757f355e0e201f86ec685553e8e5de172a6a18d4686b91f1bb22d4a`) of
https://github.com/hblok/keen/releases/tag/past_blast-v2, which was built by
`scripts/export_generic.sh` (in the keen repo) from keen commit
`12d0816b5c425f2eda6289491252ce17ba184942`. See `MANIFEST.txt` for the file list.

Contents: game-independent harness, scripts, comms protocol, workflow docs,
lessons from two games (`plans/transferable_lessons.md`), reimplementation
method (`plans/port_method.md`) and `port_kit/` (with the Wolfenstein 3D port as
a worked example).

- 2026-12-02 (Unreleased): SCUMM material from the Zak McKracken run: `plans/scumm_games.md`, `plans/scumm_v2_audit_zak.md`, `port_kit/scumm_v2/` (V2 engine snapshot, checks, headless ScummVM probe), `scripts/exepack_unpack.py`, `third_party/scummvm-engines-scumm-61c30363.tar.xz`.
