# TODO

## Publish the v3 release (open)

State as of 2026-10-11:
- `main` at `b2a239a` holds everything for v3 (kit content, README header, `scripts/smoke.sh`, CI, `scripts/release.sh`, v3 entry in `CHANGELOG.md`).
- No GitHub release and no tag exist yet (`hblok/past_blast` has no releases or tags).

Update 2026-11-19: `main` is now at `02b2d62` (8 commits from the Another World run, pushed: register-ABI replay, block capture, image-analysis/coverage scripts, comms queue, port_kit checks, `setup.sh` fixes); v3's content is unchanged at `b2a239a` and CHANGELOG has the rest as "Unreleased" (v4 candidate). `scripts/release.sh` builds from HEAD (`git archive HEAD`), so a v3 tarball cut now would contain the v4 content: decide between releasing HEAD as v4 and skipping v3, or checking out `b2a239a` for v3 first.
- A cloud Claude session could not create it: `gh release create` returned `HTTP 403: Creating, editing, or deleting releases is not permitted for this session type`. That is a session restriction, not a repo problem; do not try to work around it from such a session.

To finish, from a checkout of `main` on a machine with `gh auth login` done:

    scripts/release.sh v3 --publish

(needs a clean tree; runs `scripts/smoke.sh`, builds `vendor/past_blast-v3-<date>-<sha>.tar.gz` with `git archive`, then `gh release create v3 ... --repo hblok/past_blast`). Or create it in the browser at https://github.com/hblok/past_blast/releases/new with tag `v3`, target `main`, and the tarball from `scripts/release.sh v3` (without `--publish`) attached. Then delete this section.

## Point-and-click interface study (started 2026-12-03, `point_click/`)

Local, untracked images only (repo is public; publication question open). Next: find the QfG3 data (user thinks they own it) and take own ScummVM screenshots; more longplay clips for cursor states (BS1, Full Throttle) and Machinarium/Putt-Putt/Pajama Sam menus; mine the QfG1/QfG4/SQ4/KQ6/LSL6 manuals in `sources_raw/`; draft the article structure. Details: `point_click/games.md`, session note `/workspace/notes/2026-12-03-point-click-ux-study.md`.

## Other open items

- **Adopt the new tools in another_world** (`reverse_eng/`): replace its copies (`regs_replay.py`, `capture_block.py`, `fn_coverage*.py`, `memdiff.py`, `recapture.py`, `dump_image.py`, ...) by the kit versions: add `image`/`replay.classes`/async-mask entries to its `game.json` (its masks: DS:5B04, DS:367C, 0x8BA7), pass `--game another_world`, port the three game-specific forced-input spellings (`pkend-N`, `pkendx-N`) as a local hook or drop them, re-run `recapture.py --list`. Verified equal on the existing captures (verdicts of 0x1868, 0x1c14, 0x1cd4, 0x1d94, 0xd62).
- **Cut v4**: the Dune II tools are backported (4b2eb12) and pushed, with the Xvfb fix (8adcd2f) and CI green again (f18351f) on 2026-12-01. `port_kit/js/bugreport.js` has no CHANGELOG line yet; then `scripts/release.sh v4` (the entry is "Unreleased").
- **Upstream from zak_mckracken** (2026-12-02): done: `scripts/exepack_unpack.py` (still no self-test; the harness clock lock writes 4 bytes, no use for 16-bit counters), `port_kit/scumm_v2/`, `plans/scumm_games.md`. Open: a self-test for exepack_unpack.py; make the V2 checks take the game id and paths as arguments.

- Decide the structure questions: root `CLAUDE.md` and `README.md` are new-game templates (`<game>` placeholders), which is wrong for working on the kit itself; consider a repo-level `CLAUDE.md` and keeping the template as `TEMPLATE_CLAUDE.md`. `MANIFEST.txt` goes stale once the repo is edited directly (the v2 one is kept for provenance). The 3 MB Wolfenstein 3D example sits in `port_kit/examples/wolf3d/`; decide whether it moves to a top-level `examples/`.
- `scripts/setup.sh` downloads the prebuilt `dosbox-x-dbg` from the `tools-dosbox-x-dbg` release of hblok/keen (private). Consider republishing it as a release asset of this repo (needs the user's go-ahead; publishing is outward-facing).
- The remote branch `claude/sleepy-wright-nu1fqj` is fully merged into `main` and can be deleted (the cloud session's proxy refused the delete).
- Choose the next game: see `plans/next_games.md`.
