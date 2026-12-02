// SCUMM V2 virtual machine: script slots, variables, scheduler and instructions. Behaviour after ScummVM engines/scumm script.cpp,
// script_v2.cpp (GPL-3-or-later); the state layout follows the original (20 slots, status 1 delayed / 2 running, a 24 bit delay counter
// that counts UP and releases the script when it wraps; LESSONS.md). Instructions are added as scripts reach them; an unknown one throws.
import { OPCODE_NAMES } from './opcodes.js';
import { instructions } from './instructions.js';
import { createWorld, moveCamera, findObjectRecord, inRoom } from './engine.js';
import { input } from './input.js';
import { walk } from './walk.js';
import { animate, cels, oldDirection } from './anim.js';
import { say, advance } from './talk.js';
import { Speaker } from './speaker.js';
import { emptySlot, encodeSave, decodeSave, saveKey } from './saves.js';
import { ROOM_TOP } from './lighting.js';

export const SLOTS = 20, DEAD = 0, DELAYED = 1, RUNNING = 2, FROZEN = 0x80, ROOM_SCRIPT = 1, GLOBAL = 2, INVENTORY_SCRIPT = 3;
export const VAR = { EGO: 0, CAMERA_X: 2, HAVE_MSG: 3, ROOM: 4, OVERRIDE: 5, MACHINE_SPEED: 6, CHARCOUNT: 7, NUM_ACTOR: 11, LIGHTS: 12, CURSORSTATE: 21,
  MUSIC_TIMER: 17, ACTOR_RANGE_MIN: 19, ACTOR_RANGE_MAX: 20, CAMERA_MIN_X: 23, CAMERA_MAX_X: 24, TIMER_NEXT: 25, MOUSE_X: 30, MOUSE_Y: 31, ROOM_RESOURCE: 36, LAST_SOUND: 37, KEYPRESS: 39, CUTSCENE_KEY: 40, TALK_ACTOR: 41 };

const isObjectScript = (slot, id) => slot.status !== DEAD && id > 0 && slot.script === id
  && (slot.where === ROOM_SCRIPT || slot.where === INVENTORY_SCRIPT);

function verbOffset(object, verb) {
  if (!object) return 0;
  const { data, code } = object;
  for (let at = code + 15; data[at]; at += 2) {
    if (data[at] === verb || data[at] === 0xff) return data[at + 1];
  }
  return 0;
}

class StateChange {
  constructor(apply) { this.apply = apply; }
}

export class Machine {
  constructor(game, storage = null) {
    this.game = game;
    this.storage = storage;
    this.vars = new Uint16Array(256);
    this.slots = Array.from({ length: SLOTS }, emptySlot);
    this.current = null;
    this.objects = Uint8Array.from(game.objectData);                // owner low nibble, state high nibble
    this.world = createWorld(game);
    this.world.vars = this.vars;                                     // walking asks which actors are players
    this.drawn = null;                                             // what the last cycle put on the screen (see draw())
    this.talkDelay = 0;
    this.haveMsg = 0;
    this.mouse = { x: 160, y: 64 };                               // pointer on the 320x200 screen
    this.click = 0;                                                 // pending button: 1 left, 2 right
    this.key = 0;                                                   // pending key code (27 = Escape)
    this.randomSource = 'dos';
    this.seed = 0x974d;                                             // DOS startup at 0822:02FA
    this.cycle = 0;
    this.revision = 0;                                              // increments on a load or restart for browser audio and replay
    this.speaker = new Speaker(game);
    this.soundBlock = [];
  }

  random(max) {
    if (this.randomSource === 'legacy') {
      this.seed = (Math.imul(this.seed, 1103515245) + 12345) >>> 0;
      return (this.seed >>> 16) % (max + 1);
    }
    // DOS 0822:0698 shifts out eight high bits, then 0822:0718 scales the byte.
    let sample = 0;
    for (let bit = 0; bit < 8; bit++) {
      const high = this.seed >>> 15;
      const feedback = high ^ ((this.seed >> 6) & 1);
      sample = (sample << 1) | high;
      this.seed = ((this.seed << 1) | feedback) & 0xffff;
    }
    return (sample * (max + 1)) >> 8;
  }

  snapshot() { return encodeSave(this); }

  save(slot) {
    if (!this.storage) throw new Error('Save storage is unavailable.');
    this.storage.setItem(saveKey(slot), this.snapshot());
  }

  hasSave(slot) { return this.storage?.getItem(saveKey(slot)) != null; }

  readSave(slot) {
    if (!this.storage) throw new Error('Save storage is unavailable.');
    const text = this.storage.getItem(saveKey(slot));
    if (text == null) throw new Error('This save slot is empty.');
    return decodeSave(this, text);
  }

  load(slot) { this.restore(this.readSave(slot)); }

  restoreSnapshot(text) { this.restore(decodeSave(this, text)); }

  restore({ speaker, ...state }) {
    this.changeState(() => {
      Object.assign(this, state);
      this.speaker.state = speaker;
      this.current = null;
      this.click = this.key = 0;
      this.soundBlock = [];
      this.revision++;
    });
  }

  restart() {
    this.changeState(() => {
      const fresh = new Machine(this.game, this.storage);
      fresh.vars[VAR.MACHINE_SPEED] = this.vars[VAR.MACHINE_SPEED];
      fresh.boot();
      Object.assign(this, fresh, { revision: this.revision + 1 });
    });
  }

  // Loading or restarting from an opcode unwinds the current instructions and the rest of the frame.
  changeState(apply) {
    if (this.current) throw new StateChange(apply);
    apply();
  }

  runFrame(action) {
    try {
      action();
    } catch (error) {
      if (!(error instanceof StateChange)) throw error;
      error.apply();
    }
  }

  playSound(id) {
    this.vars[VAR.LAST_SOUND] = id;
    this.speaker.start(id);
  }

  // ---- instruction stream: as the original stores it, a global script's pc counts from the first instruction (after the 4 header bytes)
  fetch() { const s = this.current; if (s.pc >= s.code.length) throw new Error(`script ${s.script}: ran past the end`); return s.code[s.pc++]; }
  fetchWord() { const low = this.fetch(); return low | (this.fetch() << 8); }
  /** The value of the variable named by the next byte. [original, 0822:4E3A] variables 14..16 are pointers: reading one reads the
   * variable it points to (writing does not). */
  readVar(v) { return this.vars[v >= 14 && v <= 16 ? this.vars[v] & 0xff : v]; }
  variable() { return this.readVar(this.fetch()); }
  byteArg(mask) { return this.opcode & mask ? this.variable() : this.fetch(); }
  wordArg(mask) { return this.opcode & mask ? this.variable() : this.fetchWord(); }
  /** Every test is followed by a signed offset that is taken when the test FAILS. */
  jumpUnless(condition) { const offset = this.fetchWord(); if (!condition) this.current.pc = (this.current.pc + offset) & 0xffff; }

  // ---- slots
  runScript(n) {
    if (!n) return;
    this.stopScript(n);
    const bytes = this.game.script(n);
    if (!bytes) throw new Error(`no global script ${n}`);
    this.start({ script: n, pc: 0, where: GLOBAL, code: bytes });
  }

  /** A room's entry or exit script: it runs in a slot of its own, from its offset in the room resource. */
  runRoomScript(offset) {
    this.start({ script: 0, pc: offset, where: ROOM_SCRIPT, resource: this.world.roomResource, code: this.world.roomData.data });
  }

  /** The script an object of this room has for a verb: pairs (verb, offset from the object record) from byte 15 of the record, ended by 0;
   * verb 255 catches the rest. */
  runObjectScript(id, verb) {
    const o = findObjectRecord(this, id);
    const background = verb === 250;
    const special = background || verb === 253;
    const offset = verbOffset(o, special ? 253 : verb);
    if (!offset) return;
    // [source] ScummVM o2_doSentence reuses the slot for the same object and flags.
    const existing = this.slots.findIndex((s) => isObjectScript(s, id) && s.background === background && s.special === special);
    const where = inRoom(this, id) ? ROOM_SCRIPT : INVENTORY_SCRIPT;
    this.start({ script: id, pc: o.code + offset, where, resource: o.resource, code: o.data, background, special }, existing);
  }

  hasVerb(id, verb) { return !!verbOffset(findObjectRecord(this, id), verb); }

  stopObjectScript(id) { for (const s of this.slots) if (isObjectScript(s, id)) this.kill(s); }

  start(fields, index = -1) {
    const caller = this.current, opcode = this.opcode;
    if (index < 0) index = this.slots.findIndex((s, i) => i > 0 && s.status === DEAD);
    if (index < 0) throw new Error('too many scripts');
    // A reused slot gets a new identity so suspended callers cannot resume a replacement script.
    this.kill(this.slots[index]);
    const slot = { status: RUNNING, delay: 0, ...fields };
    this.slots[index] = slot;
    this.execute(slot);                                             // a started script runs at once, until it yields
    this.current = caller && caller.status !== DEAD ? caller : null;
    this.opcode = opcode;
  }

  stopScript(n) {
    for (const s of this.slots) if (n && s.script === n && s.where === GLOBAL && s.status !== DEAD) this.kill(s);
  }

  isScriptRunning(n) { return this.slots.some((s) => s.script === n && s.where === GLOBAL && s.status !== DEAD); }

  kill(s) {
    s.status = DEAD;
    if (this.current === s) this.current = null;
    if (this.override?.slot === s) this.override = null;
  }

  freeze() { for (const s of this.slots) if (s !== this.current && s.status !== DEAD && !s.background) s.status |= FROZEN; }

  unfreeze() { for (const s of this.slots) s.status &= ~FROZEN; }

  execute(slot) {
    this.current = slot;
    for (let budget = 100000; this.current === slot; budget--) {   // a script that never yields is a fault, not a hang
      if (!budget) throw new Error(`script ${slot.script} never yields (at ${slot.pc.toString(16)})`);
      const at = slot.pc;
      this.opcode = this.fetch();
      const name = OPCODE_NAMES[this.opcode], run = instructions[name];
      if (!run) throw new Error(`script ${slot.script} at ${at.toString(16)}: instruction ${this.opcode.toString(16)} ${name} not implemented`);
      this.trace?.push(`${slot.where === ROOM_SCRIPT ? 'room' : slot.script} @${at.toString(16)} ${this.opcode.toString(16)} ${name}`);
      run(this);
    }
  }

  /** An actor (or nobody) says something. */
  say(who, bytes) { say(this, who, bytes); }

  /** Give up the processor until the next cycle. */
  yield() { this.current = null; }

  /** One jiffy of the delay counters (original routine 0822:5026). */
  jiffy() {
    for (const s of this.slots) if (s.status === DELAYED && (s.delay = (s.delay + 1) & 0xffffff) === 0) s.status = RUNNING;
  }

  runAll() {
    const done = new Set();
    for (const s of this.slots) if (s.status === RUNNING && !done.has(s)) { done.add(s); this.execute(s); }
  }

  /** Move every visible actor's animation on and note what this cycle shows: the room, the camera and the cels, back to front.
   * Footsteps are sounds an animation asks for. */
  draw() {
    const w = this.world;
    if (!w.roomData) { this.drawn = null; return; }
    const actors = w.actors.filter((a) => a.number && a.visible && a.room === w.room && a.costume).sort((a, b) => a.y - b.y || a.number - b.number);
    for (const a of actors) animate(w, a);                         // [measured] the picture shows the pose after this step
    this.drawn = {
      room: w.roomResource, scene: w.room, left: (w.camera.x - 20) * 8, states: Uint8Array.from(this.objects), objects: w.objects.map((o) => ({ ...o })), colours: { ...w.roomColours },
      lights: this.vars[VAR.LIGHTS], flashlight: { ...w.flashlight, x: this.mouse.x, y: this.mouse.y - ROOM_TOP },
      actors: actors.map((a) => ({ number: a.number, costume: a.costume, x: (a.x - (w.camera.x - 20)) * 8 + 8, y: (a.y - a.elevation) * 2,
        right: oldDirection(a.facing) !== 0, palette: { ...a.palette }, behindMask: (w.boxes.boxes[a.walk.box]?.mask ?? 0) !== 0, cels: cels(w, a) })),
    };
    const noisy = actors.find((a) => a.pose.sound);
    if (noisy) {
      this.playSound(noisy.sound);
      for (const a of w.actors) a.pose.sound = 0;
    }
  }

  /** The state at the first recorded frame hook: the harness records from the second hit, so one whole cycle has run after the boot script. */
  boot() {
    if (this.randomSource === 'dos') {
      // The DOS speed measurement at 0822:0060 draws 20 numbers per iteration.
      const warmup = this.vars[VAR.MACHINE_SPEED] * 20;
      for (let i = 0; i < warmup; i++) this.random(32);
    }
    this.runFrame(() => {
      this.vars[VAR.TALK_ACTOR] = 0xff;
      this.runScript(1);
      this.advanceFrame();
    });
  }

  /** One game cycle, as long as TIMER_NEXT jiffies. */
  step() { this.runFrame(() => this.advanceFrame()); }

  advanceFrame() {
    for (let i = 0; i < this.vars[VAR.TIMER_NEXT]; i++) this.jiffy();
    this.talkDelay = Math.max(0, this.talkDelay - this.vars[VAR.TIMER_NEXT]);
    advance(this);                                                   // [measured] the next part of a message appears here, before the scripts
    // the original copies these into the variables at the start of the cycle, before any script runs (main loop at 0822:017D on)
    this.vars[VAR.CAMERA_X] = this.world.camera.x;
    this.vars[VAR.HAVE_MSG] = this.haveMsg;
    if (this.cycle > 0) {                                           // the pointer (screen pixels) in room units
      this.vars[VAR.MOUSE_X] = (this.mouse.x >> 3) + this.world.camera.x - 20;
      this.vars[VAR.MOUSE_Y] = Math.max(0, this.mouse.y - ROOM_TOP) >> 1;
    }
    input.beforeScripts(this);
    this.runAll();
    input.afterScripts(this);
    const w = this.world;
    if (w.roomData) {
      for (const a of w.actors) if (a.number && a.room === w.room) walk(w, a);
      moveCamera(this);
    }
    this.draw();
    this.soundBlock = this.speaker.advance(this.vars[VAR.TIMER_NEXT]);
    if (this.game.sound) this.vars[VAR.MUSIC_TIMER] = this.speaker.musicTimer;
    this.cycle++;
  }
}
