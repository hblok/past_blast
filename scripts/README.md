# scripts

Game-independent. Per-game values come from `harness/games/<game>/game.json` (`--game G`, default `$HARNESS_GAME` or `mygame`); `kitcfg.py` documents the keys the analysis scripts read (`image`, `replay.functions_csv`, `replay.classes`, `replay.async_mask`). Never name a script after a stdlib module (`dis.py` shadowed it once).

## Environment and emulator
| Script | What |
|---|---|
| `setup.sh` | idempotent container setup: apt packages, Ghidra, DOSBox-X with the **heavy debugger** (see below). Add your game-data step. |
| `run_dosbox.sh`, `play.sh`, `sess.sh` | run/drive the game under Xvfb: one-shot with key steps and screenshots, or a persistent interactive session |
| `xvfb99.sh` | used by the scripts above, `determinism.py` and `dbx_debug.py`: start Xvfb on :99 unless that display answers (`selftest_xvfb.sh`) |
| `unlzexe.py` | unpack LZEXE 0.90/0.91 exes (DIET/PKLITE packed programs unpack themselves: dump them with `dump_image.py` instead) |
| `determinism.py`, `memdiff.py` | the determinism study: timer-IRQ-counted dumps; full 1 MB diff of N runs at chosen frames (do it right after the first compare passes) |
| `dbx_debug.py` | interactive debugger console over the harness protocol |

**The emulator must be a DOSBox-X built with `--enable-debug=heavy` (the harness drives it through the `mcp_server` option).** The distribution package is not enough: Debian's `dosbox-x` 2026.01.02 has a `-break-start` debugger option but no `mcp_server`, so `harness/dbx.py` cannot talk to it. `setup.sh` checks the binary for it. The apt build is still fine for plain play (`play.sh`, `sess.sh`) and for listening/looking at a game.

## Static analysis of a (self-unpacking) program, in this order
1. `dump_image.py --size N` : the running program's code+data image at its first frame hook (`analysis/image_f0.bin`); fill game.json `image`.
2. `call_targets.py`, `indirect_targets.py --table NAME:DSOFF:COUNT` : function-start seeds (direct calls; handler tables and function-pointer slots, where Ghidra finds nothing).
3. `ghidra/import_raw.sh image.bin SEG seeds.txt` : BinaryLoader import + `SeedFunctions.java` + `ExportInfo.java` (a run: 243 seeded, 87 failed because a seed landed mid-instruction or in data).
4. `build_functions.py --ghidra-info ... --manual manual.csv` : the function table (`replay.functions_csv`) with evidence per row. Rows are hypotheses; some are tails/fragments.
5. `ghidra/DecompileAll.java` (typed C), `disasm.py OFF SIZE`, `port_io.py` (port I/O per function: sound, VGA, timer, keyboard routines), `leaf_candidates.py` (first replay targets: small, no calls).
`ghidra/SeedLinear.java` creates functions at LINEAR addresses in a segmented MZ project (each in the block that holds it: call targets found elsewhere, e.g. far calls from overlay code); `ghidra/AddBlock.java` adds a data block from a file region at SEG:0000 and `ghidra/SetDS.java` sets the DS context, so a raw import names DS-relative data (`_UNK_<seg>_<off>`; the block must not overlap the image). `ghidra/import.sh` is the MZ-exe variant (normal programs); `merge_functions.py` merges Ghidra and Reko tables.

## Added for Dune II (Borland large model + VROOMM overlays)
| Script | What |
|---|---|
| `overlay_table.py`, `overlay_image.py`, `overlay_link.py` | the overlay table (stubs, FBOV), RELOCATED raw images of the overlays for Ghidra (fixup values are segment-table indices), and the far-call naming of the overlay decompile + overlay entry rows in functions.csv |
| `sample_stack.py` | stack sampling (BP chains): the callers that are on the stack in every sample are the main loop; when CS:IP sampling finds no single hot wait loop |
| `module_map.py` + `analysis/module_labels.csv` | module map with a purpose column (V/R/H labels with evidence) |

## Coverage and captures
| Script | What |
|---|---|
| `fn_coverage.py --script S --tag T`, `--union` | which function entries a scenario reaches (one-shot breakpoints from frame 0); `--union` lists what no scenario reached |
| `fn_coverage_live.py` | the same from emulator START with real key events (start-up code, interrupt handlers); not deterministic: coverage only. Found a 62-of-103 share that runs before frame 0. |
| `classify_unreached.py` | heuristic table of the unreached rows: class (game.json `replay.classes`), ret kind, I/O, callers, fragment hints |
| `recapture.py` | regenerate `captures/` from a tracked manifest (`analysis/capture_manifest.json`: tool, args, provenance natural/warp/forced) so verdicts survive a clean clone |
The capture and replay tools themselves are in `harness/` (`capture.py`, `capture_block.py`, `replay.py`, `regs_replay.py`); see `harness/README.md`.

## Process
`comms.sh` (git message board), `release.sh vN [--publish]`, `smoke.sh` (syntax, self-tests; CI runs it), `selftest_analysis.py` (the static scripts on a toy image).
