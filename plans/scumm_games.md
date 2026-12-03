# SCUMM games (LucasArts) and ScummVM as the reference

Written 2026-12-02 from the Zak McKracken run (`/repos/zak_mckracken`, DOS English, SCUMM V2). Sister repos with the same engine family: `monkey_island_1` (V5) and `day_of_the_tentacle` (V6). Read `bytecode_vm_games.md` first (method); this file is the SCUMM-specific part. Addresses and resource formats do NOT transfer between versions; the traps and the method do.

Evidence tags: **[verified]** = replay or pixel check in our data; **[source]** = read in ScummVM's `engines/scumm` (pinned commit below); **[memory]** = from general knowledge, check before relying on it.

## 1. Setup that worked

- **Reference source**: ScummVM `engines/scumm` + `COPYING`, commit `61c30363e6fdf8d829c55af40efe68b67a0c8fa4` (2026-12-01), kept as `third_party/scummvm-engines-scumm-61c30363.tar.xz` (1.3 MB; `tar -xJf`). GPL-3 like this repo: reuse is fine, mark every reused fact with its source (file and function).
- **Identify the data**: md5 of the main data file against ScummVM's `scumm-md5.h` (detection table; gives game id, version and variant). Only files in that table are externally checked.
- **Executable**: DOS SCUMM exes may be Microsoft EXEPACK (signature "RB", text "Packed file is corrupt"). Readable strings and 0 relocations do NOT mean unpacked (we believed that for an hour). `scripts/exepack_unpack.py` unpacks and verifies against a memory dump. The unpacked exe holds the font (8x8, 128 chars in Zak).
- **Headless ScummVM as second oracle**: `port_kit/scumm_v2/scummvm_probe/build.sh` builds the pinned engine with the native `null` backend (`--backend=null --disable-all-engines --enable-engine=scumm`) and two instrumented translation units (a loop hook that dumps variables, objects, actors per cycle; a speech hook). Drive it with queued sentences or short synthetic programs. Edit the `GID_ZAK`/version test in `zak_probe_loop.inc` for another game. Needs a sparse git checkout of ScummVM in `vendor/ref/scummvm` (the tarball is only `engines/scumm`; the build also needs `audio backends base common dists graphics gui image math video`).
- **Our own engine in JavaScript** (`port_kit/scumm_v2/js/`, 2.4k lines, V2 only, reads `vendor/run/*.LFL`). Reusable as is for another V2 game (Maniac Mansion is the candidate); for V3-V6 the VM core (`vm.js`, scheduling, variables) and the walking/actor code carry over in idea, the resource and opcode layers do not.

## 2. Verification pattern that found bugs (in order of yield)

1. **Whole-table audit against the reference**: compare every dispatch byte (256) and every handler (107 distinct in V2) with ScummVM, then write one small synthetic program per suspected difference and run it in our engine. 16 synthetic checks reproduced a difference (2 more confirmed expected behaviour); fixing them cost less than one bug hunt per object. See `scumm_v2_audit_zak.md` for the findings and the form of the checks (`port_kit/scumm_v2/check_audit.mjs`).
2. **Sweep, not play**: `check_objects.mjs` points at every named object of every room with "What is" selected and compares the displayed name with the data record. This is what found the object-numbering bug (section 3) that a random player never noticed because nothing throws.
3. **Recorded oracle frames**: VM variables + script slots for 450 boot cycles and 7 screenshots from the original in DOSBox-X (`check_vm.mjs`, `check_frames.mjs`). Keep them as gzipped fixtures with a `PROVENANCE.md`.
4. **Bug reports replay exactly**: the browser page records every input; `replay.mjs <report.json>` re-runs it headless and prints the variables that differ. A user-reported bug (walking into the TV) became a regression test of 3322 cycles.
5. **Mutants**: reintroduce each fixed bug and require the check to fail (8 of 8 in the audit run; mutant "25 actors" gave 11 failures).
6. **Headless ScummVM comparison** (`check_verbs.mjs`): 793/793 cases in the opening three rooms, 755/756 across nine forced-entry rooms. The remaining one is an assert in ScummVM itself (a synthetic Use sentence with only the drop slot); a difference between the engines is a finding, not a failure.

Forced room entry (jump to a room without its precursors) is a labelled warp: it can give nonsense (room 31 loops waiting for an actor still in room 0). The real precursor was a script started by an earlier object (parachute, object 77 starts global script 50). Find the precursor before calling it a bug.

## 3. SCUMM facts that bit us (V2 unless noted)

**Numbering and variables**
- Ids below `_numActors` are actors, objects start above. V2 has 13 actors, so the lowest object id in Zak is 14 (we first used Maniac Mansion's 25: the first 11 items of the bedroom and living room had no name) [source: ScummVM `_numActors`; verified by sweep]. Take the actor count from the game version in ScummVM, never from a sister game.
- `00.LFL` (V2): u16 magic, u16 object count (780, one byte of owner/state each), then room/costume/script/sound directories (count u8, room-number u8[count], offset u16[count]) [verified, ends exactly at the file end]. Per-room files `NN.LFL`; the whole file XOR 0xFF in V2 [verified]; other versions use other keys (0x69 in V5/V6) [memory].
- Variables are u16[256] in V2, with ScummVM's numbering [verified]. **Variables 14, 15, 16 are pointers when READ**: the value is `vars[vars[n]]`; a write does not follow [original code, verified: without it the living room's set-up script loops for ever]. V2 closest-actor range sits in raw variables 19 and 20 (not 15 and 16). Variable 39 holds the key press. Variable 12 is the light state (bit 1 room background, bit 2 flashlight).
- V2 ordered comparisons are unsigned; the port must keep 16-bit wraparound, and `getActorX` on a missing id returns -1 (0xFFFF in a DOS word), not an exception.

**Object state and ownership**
- The object-state tests are named backwards: `ifStateIntrinsicOn`-style opcodes run their body when the bit is CLEAR [original, verified].
- Owner decides where an object's record lives: owner 15 = the room, anything else = inventory. The room still lists a picked-up object. After `pickupObject` then `setOwnerOf(id, 15)` the object must be pickable again [source `whereIsObject`, `clearOwnerOf`]. A check must walk away after pickup, or the "can't reach it" bug (distance measured to where it lay) passes.
- Custom object names and prepositions: ScummVM discards custom names of room-owned or unowned objects at a scene change; our first engine kept them for ever.

**Walk boxes and actors**
- Box flags: 0x80 invisible and 0x40 locked bar everyone; with 0x20 they bar only the players (actors in the range var 42..var 43) [source `Actor_v2::adjustXYToBeInBox`]. We let everyone into 0x20 boxes: Zak walked into the TV.
- A fixed-facing box needs the facing remapped and stored before the "turn complete" test, or `waitForActor` can wait forever. The box is assigned when the next leg is set up.
- `faceActor` uses the object's walk point, not its box corner. `getDist` between two actors in the same nonzero room offscreen is 0. `setActorElevation` is a signed byte. Invalid actor ids are ignored (`getActorRoom` returns 0).
- `actorFromPos` needs the actor to have actually drawn in the queried strip (draw-usage bits), not just a rectangle test.

**Scripts and scheduling**
- 20 script slots; slot types matter: global, room, **object (room) and inventory object scripts are different**. Room change stops room-bound scripts and keeps inventory ones; `stopScript`/`isScriptRunning` match global/local scripts only, never an object script with the same number.
- Nested script starts remember the caller's slot AND identity; when the nested script stops the caller and starts another script in the same slot, resuming the new one is wrong [source].
- Delays (DOS): counter bytes count UP and release on wrap; `delayVariable` subtracts the raw unsigned word from 0xFFFF and sets the high counter byte to 0xFF; variables 14-16 are read directly for that opcode [original]. ScummVM counts down and wakes an immediate 0x8000 delay early (signed promotion): keep the DOS behaviour where the two differ.
- Cycle order of the original [verified]: delays and speech time minus the timer jiffies; next message part; copy camera, message-present flag and mouse into variables; scripts; walking; camera. Animation steps BEFORE the picture of a cycle (ScummVM draws before it advances: keep the measured order).
- Sentences: V2 click flow is verb+object into the sentence line, second click executes. `doSentence` has print modes (variables 26-28) and background flags (verb 250 = freeze-resistant); the queue has a fixed length. Room transitions in V2 reset the sentence line but leave the queue to script logic; a plain `loadRoom` of the current room must not rerun entry/exit scripts.
- The `doSentence` verb 254 stops a looping object script (the intro stops the room-46 script that walks Zak back and forth).

**Rooms, mazes, graphics**
- Room entry scripts move objects (`drawObject`) and remap colours (room 53): a picture drawn from the initial `.LFL` states is wrong in 8 rooms. Decode pictures after running the entry script.
- Pseudo rooms: startup script 108 registers logical rooms with `pseudoRoom`; several logical rooms share one resource (resource 23 = Egyptian corridor rooms 187, 206-220, 36 = Mars rooms, 37 = jungle, 53 = Mayan maze). `startScene` loads the shared data and keeps the logical id for the entry script; `getRandomNr` in the jungle paths makes the same exit reach different logical rooms.
- Room bitmaps and object bitmaps use the same V2 column-major RLE with a "repeat previous column" bit. A wide room is several pictures laid side by side (seams: 90 % of rows differ across the cut); the room header has width/height at +4/+6 and the picture offset at +0Ah.
- Object record (V2): id u16 at +4, x/8 at +7, y/8 at +8 (bit 7 = parent state 8), width/8 +9, parent +10, height +13 & F8. Drawn only if global state & 8.
- Screen: 320x200; text rows from 0, room from row 16, sentence line 144, inventory rows 176 and 184; verbs at (x*8, y*8) from `verbOps`. Mode 0Dh EGA planar although `PREFS` said MCGA.
- Lighting: darkness and a flashlight beam from mouse position snapped to 8 px horizontally and 2 px vertically; the beam starts at size zero; odd widths are halved in whole 8 px strips; opaque actor colours are drawn as EGA 8 when a bit is clear [original disassembly + ScummVM `gfx.cpp`, 4 frames pixel-equal].
- Animation: costume 30 for Zak with a boot-script palette remap; setting a costume resets the actor palette; limbs drawn 0..15, each cel's move values shift the later ones; a footstep sound fires when the walk animation reaches a command with bit 7.
- Speech time of a part: 60 + 6 per character jiffies [verified].

**Sound and RNG**
- PC speaker (V2): 112 sound resources; bytes 4-5 of the old bundle header are priority and restartability, followed by four channel offsets. Our JS sequencer matched ScummVM's `Player_V2Base` divisor stream for 5900 ticks per track.
- The DOS RNG is an 8-shift of a two-byte seed, scaled by (max+1)/256; ScummVM's differs by design. Align both at the seed for differential tests; new games use the DOS one, old saves keep the old stream.

**Saves**: 32 slots in `localStorage`, snapshots hold resource ids (stable ids for scripts and room records), not pointers. A restored snapshot matches the uninterrupted machine over 160 cycles with input, RNG and audio. A report made after a load must include the starting snapshot or it cannot replay.

## 3b. SCUMM V5 (from `/repos/monkey_island_1`, Secret of Monkey Island, 2026-12-03)

Tags as above; `[source]` = ScummVM `engines/scumm` file named. Method, checks and the JS modules are in the game repo (`port/js/`, `LESSONS.md`); they are not yet a kit, because M7 (full Part I) is unfinished.

**Container and scripts**
- `MONKEY.001` is XOR 0x69; LECF > LOFF, then one LFLF per room (ROOM with RMHD, BOXD, BOXM, SCAL, RMIM, OBIM*, OBCD*, EXCD, ENCD, LSCR*; plus SCRP/COST/SOUN). 1,750 script blocks decompile with `descumm -5` (one decrypted block with its header; for OBCD give the VERB child) [verified].
- A JS disassembler matched normalized descumm on all 40,786 instructions; every instruction has a handler (`check_opcode_coverage.mjs`) [verified].
- Slot rules [source `script.cpp`]: starting a script runs it synchronously until yield/stop/freeze/delay and it stays ineligible for the rest of that scheduler pass; slot 0 reserved; object and global script IDs are separate namespaces; first matching VERB record wins, including a fallback before an explicit action; global PCs are SCRP-relative, room/local/object PCs ROOM-relative.
- `beginOverride` works outside any `cutscene`: keep a permanent base frame in the cutscene stack. The jump after BeginOverride is the skip entry [source `script.cpp`, `script_v5.cpp`].
- V5 `getString` operand is the string ID itself (reading it as a variable showed "Name your SAVE game"); only control codes 4, 5, 6 read variables [source `string.cpp`].
- Resolve an indexed result address before executing an expression; embedded expression opcodes write global 0 [source `script_v5.cpp`].

**Traps found by running the real data**
- CD-audio sounds (ID 100 and up) are 32-byte stubs. With no audio, `VAR_MUSIC_TIMER` must count jiffies or the intro hangs on `Var[14] >= 250/1245/...`. Give one-shot tracks an assumed length, looping tracks never end [source `soundcd.cpp`, verified].
- No explicit `loadRoom` in the boot script: following an actor that is in another room starts that room (`setCameraFollows`) [source].
- Speech position: `actor y - elevation` plus a scaled term, x clamped to 80..240; break lines at the last space that fits (breaking inside words was caught by play) [source `string.cpp`, verified]. A page lasts 60 jiffies plus VAR_CHARINC per character.
- Walking is a fixed-point state machine through `findPathTowards` waypoints, one turn step per cycle; scale is recomputed from the walkbox at every draw, so `ActorOps Scale` only sticks for actors that ignore boxes [source `actor.cpp`].
- Boxes: scripts call `createBoxMatrix` after `setBoxFlags`; locked boxes (0x40) are not excluded from routing; a scale value with bit 15 set selects a zero-based SCAL record; BOXM rows end with FF and a truncated row is possible (room 88) [source `boxes.cpp`, verified].
- Costumes: COST pointers are relative to byte 2 of the block; 0x58 / 0x59 are the two run formats. Audit every limb/cel combination (3,054) rather than sampling [verified].
- Charset: font header at CHAR byte 29; glyph bits packed continuously across rows; color map entries 1-15 at bytes 14-28 [source `charset.cpp`, verified on 583 glyphs]. One open observation: verb font shadow palette differs from the reference run.
- Input: the input script gets (click area, verb or key, button); a dim verb draws but takes no hits; sentences are consumed from the rear of the queue [source].

**Saves and replay**
- Rebuild paused script bindings from resource type, ID and block-relative PC; inventory scripts also need the room they were picked up in; a saved override points to a slot and the jump PC; validate all references before touching live state.
- Snapshot pending work with the VM: walk legs, camera target, current text page and its timer, saved verb groups, queued sentences. JSON round trip loses `Infinity` (it became `null` and killed the music): encode it explicitly [bug found, `check_save_real.mjs`].

**Method that paid off**: a headless ScummVM probe (252-record opening replay, plus a no-click control that proves input delivery) as the oracle, scripted real clicks (`walkthrough.mjs`, 6 stages) as the integration test, and play-testing the browser page to catch text and layout bugs that fixtures miss.

## 4. Starting another SCUMM game (checklist)

1. Identify version and variant: md5 against `scumm-md5.h`; note `_numActors`, variable map (`vars.cpp`), key byte, and which opcode set (`script_v2/v4/v5/v6.cpp`) applies. For V5+ resources are in `.LEC/.LFL`-style containers with block tags (V5 `RNAM/MAXS/DROO/...` [memory]); V6 adds the larger variable space and `.SOU` speech.
2. Unpack the exe if EXEPACK; run it in DOSBox-X once (`scripts/run_dosbox.sh`, always with a hard `timeout`); fix the frame hook (page flip or timer wait) and record variable arrays and script slots per cycle as in `bytecode_vm_games.md` Track A.
3. Read the reference BEFORE writing code: dispatch table, then the helper functions behind each handler. The audit method (section 2.1) is cheaper than finding the same bugs by play.
4. Resource decoders first, with a sweep: every room decodes, mask ends at the next offset (56 of 58 in Zak; two exceptions are real).
5. Object sweep and boot fixtures before any play test; then replayable bug reports.
6. For study-only games (monkey_island_1, day_of_the_tentacle: goal is design lessons for `runes_in_the_snow`, no port decided) steps 1-4 plus a script disassembler are enough; ask before starting a port.
7. Write every fact into the game's `LESSONS.md` the moment you learn it, with the tag from the top of this file.

## 5. Where things are

- `plans/scumm_v2_audit_zak.md`: the audit tables (copied; links point to the ScummVM commit).
- V5: no kit yet; engine modules and checks in `/repos/monkey_island_1/port/` (extract after its M7 is done, as Zak's V2 kit was extracted after the port).
- `port_kit/scumm_v2/`: V2 engine, checks, replay, headless probe. A snapshot of the Zak run (2026-12-02); `boot.mjs` and the checks read `vendor/run/` and `harness/games/zak_mckracken/fixtures`: change the game id and paths in the copy.
- `scripts/exepack_unpack.py`, `third_party/scummvm-engines-scumm-61c30363.tar.xz`.
- Open work for Zak itself (full walkthrough, maze randomness, DOS mouse input) stays in `/repos/zak_mckracken/TODO.md`.
- FM Towns 256-colour version (SCUMM V3, CD): `/repos/zak_mckracken/plans/fm_towns_version.md`.
