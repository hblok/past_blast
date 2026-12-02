# SCUMM V2 engine in JavaScript (snapshot from zak_mckracken, 2026-12-02)

Plain ES modules, no dependencies. Copied from `/repos/zak_mckracken/port` so another V2 game (Maniac Mansion) or a SCUMM study can start from it. Not a self-contained kit module: `boot.mjs`, `replay.mjs` and the checks read `vendor/run/*.LFL`, `vendor/ref/ZAK_unpacked.exe` (font) and `harness/games/zak_mckracken/fixtures/`; change those paths in your copy. Zak-specific parts: `js/speaker*.js` (PC speaker), `js/lighting.js`, the boot fixtures.

- `js/` engine: `vm.js` (slots, scheduler, variables), `instructions.js` (107 handlers), `engine.js`, `walk.js`, `anim.js`, `gfx.js`, `costume.js`, `render.js`, `ui.js`, `input.js`, `saves.js`, `resources.js`.
- `check_audit.mjs` synthetic programs per ScummVM difference; `check_objects.mjs` object-name sweep; `check_verbs.mjs` differential run against the headless ScummVM; `replay.mjs` bug-report replay.
- `scummvm_probe/` build of the pinned ScummVM with the null backend plus two hooks.
- Facts and traps: `../../plans/scumm_games.md`; findings: `../../plans/scumm_v2_audit_zak.md`.
- The authoritative, maintained copy is in the Zak repo until a second V2 game exists; sync from there, do not fork silently.
