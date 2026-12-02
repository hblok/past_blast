// One function per instruction name (ScummVM's names). m = the Machine; m.opcode tells which operands are variables.
import { RUNNING, DELAYED, VAR } from './vm.js';
import { place, startWalk, turnTo, animateActor, appear, nearestPoint } from './walk.js';
import { setCostume, hide, setDirection, oldDirection } from './anim.js';
import { startScene, setCameraAt, followActor, objectState, setObjectState, setObjectOwner, setUserState, stopTalk,
  findObjectRecord, objectName, position, distance, objectAt, actorAt, resetSentence, isActor, inRoom } from './engine.js';
const P1 = 0x80, P2 = 0x40, P3 = 0x20;
const STATE = { pickupable: 1, untouchable: 2, locked: 4, shown: 8 };
const actor = (m, n) => { const a = m.world.actors[n]; if (!a) throw new Error(`no actor ${n}`); return a; };
const setState = (bit, on) => (m) => { const id = m.wordArg(P1), s = objectState(m, id); setObjectState(m, id, on ? s | bit : s & ~bit); };
const ifState = (bit, wanted) => (m) => m.jumpUnless(((objectState(m, m.wordArg(P1)) & bit) !== 0) === wanted);
// [source] ScummVM convertMessageToString expands codes 4..7 using the var in their operand.
function textValue(m, code, variable) {
  if (code === 7) {
    const bytes = [];
    for (let i = variable; i < m.vars.length && (m.vars[i] & 0xff); i++) bytes.push(m.vars[i] & 0xff);
    return bytes;
  }
  const value = m.readVar(variable);
  if (code === 4) return Array.from(String((value << 16) >> 16), (ch) => ch.charCodeAt(0));
  if (code === 5) return [...m.world.verbs.values()].find((v) => v.id && v.id === value)?.name ?? [];
  return value ? objectName(m, value) : [];
}

/** A zero terminated string in the script. Bit 7 appends a space after the character or control code. */
const text = (m) => {
  const out = [];
  for (let b = m.fetch(); b; b = m.fetch()) {
    const c = b & 0x7f;
    if (c < 4) out.push(0xff, c);
    else if (c < 8) out.push(...textValue(m, c, m.fetch()).filter((ch) => ch !== 64));
    else if (c !== 64) out.push(c);
    if (b & 0x80) out.push(32);
  }
  return out;
};
const name = (m) => { const out = []; for (let b = m.fetch(); b; b = m.fetch()) out.push(b); return out; };
const bit = (m, first, index) => { const n = first + index; return { word: n >> 4, mask: 1 << (n & 15) }; };

const result = (m) => m.fetch();
const indirect = (m) => m.vars[m.fetch()];
// [source] ScummVM o2_getActorX/Y call getObjX/Y. Actors keep their coordinates offscreen.
const coordinate = (axis) => (m) => {
  const r = result(m), id = m.byteArg(P1);
  const target = isActor(id) ? m.world.actors[id] : position(m, id);
  m.vars[r] = id === 0 ? 0 : target?.[axis] ?? 0xffff;
};
const compare = (test) => (m) => { const a = m.variable(), b = m.wordArg(P1); m.jumpUnless(test(b, a)); };

export const instructions = {
  move: (m) => { const r = result(m); m.vars[r] = m.wordArg(P1); },
  add: (m) => { const r = result(m); m.vars[r] += m.wordArg(P1); },
  subtract: (m) => { const r = result(m); m.vars[r] -= m.wordArg(P1); },
  addIndirect: (m) => { const r = indirect(m); m.vars[r] += m.wordArg(P1); },
  subIndirect: (m) => { const r = indirect(m); m.vars[r] -= m.wordArg(P1); },
  increment: (m) => { const r = result(m); m.vars[r] = m.readVar(r) + 1; },
  decrement: (m) => { const r = result(m); m.vars[r] = m.readVar(r) - 1; },
  assignVarByte: (m) => { const r = result(m); m.vars[r] = m.fetch(); },
  assignVarWordIndirect: (m) => { const r = indirect(m); m.vars[r] = m.wordArg(P1); },
  setVarRange: (m) => {
    let r = result(m), n = m.fetch();
    do { m.vars[r++] = m.opcode & P1 ? m.fetchWord() : m.fetch(); } while (--n > 0);
  },
  isEqual: compare((b, a) => b === a),
  isNotEqual: compare((b, a) => b !== a),
  isLess: compare((b, a) => b < a),
  isLessEqual: compare((b, a) => b <= a),
  isGreater: compare((b, a) => b > a),
  isGreaterEqual: compare((b, a) => b >= a),
  equalZero: (m) => m.jumpUnless(m.variable() === 0),
  notEqualZero: (m) => m.jumpUnless(m.variable() !== 0),
  jumpRelative: (m) => m.jumpUnless(false),
  breakHere: (m) => m.yield(),
  delay: (m) => {                                                  // the three bytes are the counter's start value
    const low = m.fetchWord();
    m.current.delay = low | (m.fetch() << 16);
    m.current.status = DELAYED;
    m.yield();
  },
  delayVariable: (m) => {                                         // DOS 0822:5B1E subtracts the raw word, even for variables 14–16.
    m.current.delay = 0xffffff - m.vars[m.fetch()];
    m.current.status = DELAYED;
    m.yield();
  },
  startScript: (m) => m.runScript(m.byteArg(P1)),
  stopScript: (m) => {
    const n = m.byteArg(P1);
    if (!n || n === m.current.script) m.kill(m.current);
    else m.stopScript(n);
  },
  stopObjectCode: (m) => m.kill(m.current),
  chainScript: (m) => { const n = m.byteArg(P1); m.kill(m.current); m.runScript(n); },
  getBitVar: (m) => { const r = result(m), first = m.fetchWord(), b = bit(m, first, m.byteArg(P1)); m.vars[r] = m.vars[b.word] & b.mask ? 1 : 0; },
  setBitVar: (m) => {
    const first = m.fetchWord(), b = bit(m, first, m.byteArg(P1));
    if (m.byteArg(P2)) m.vars[b.word] |= b.mask; else m.vars[b.word] &= ~b.mask;
  },
  getRandomNr: (m) => { const r = result(m); m.vars[r] = m.random(m.byteArg(P1)); },
  dummy: () => {},
  switchCostumeSet: () => {},

  // ---- objects
  setStateIntrinsicOn: setState(STATE.shown, true), setStateIntrinsicOff: setState(STATE.shown, false),
  setStateLocked: setState(STATE.locked, true), setStateUnlocked: setState(STATE.locked, false),
  setStateUntouchable: setState(STATE.untouchable, true), setStateTouchable: setState(STATE.untouchable, false),
  setStatePickupable: setState(STATE.pickupable, true), setStateUnpickupable: setState(STATE.pickupable, false),
  // [source] the names are misleading: in ScummVM o2_ifState...On/Locked/Untouchable/Pickupable the body runs when the bit is CLEAR
  ifStateIntrinsicOn: ifState(STATE.shown, false), ifStateIntrinsicOff: ifState(STATE.shown, true),
  ifStateLocked: ifState(STATE.locked, false), ifStateUnlocked: ifState(STATE.locked, true),
  ifStateUntouchable: ifState(STATE.untouchable, false), ifStateTouchable: ifState(STATE.untouchable, true),
  ifStatePickupable: ifState(STATE.pickupable, false), ifStateUnpickupable: ifState(STATE.pickupable, true),
  setOwnerOf: (m) => {
    const id = m.wordArg(P1), owner = m.byteArg(P2);
    if (!owner) {                                                    // [source] ScummVM clearOwnerOf: gone from the inventory, its scripts stop
      m.stopObjectScript(id);
      m.world.inventory = m.world.inventory.filter((o) => o.id !== id);
    }
    setObjectOwner(m, id, owner);
  },
  drawObject: (m) => {
    const id = m.wordArg(P1), x = m.byteArg(P2), y = m.byteArg(P3), objects = m.world.objects;
    const o = objects.find((q) => q.id === id);
    if (!o) return;
    if (x !== 0xff) { o.walkX += x - (o.x >> 3); o.walkY += y * 4 - (o.y >> 1); }
    if (x !== 0xff) { o.x = x * 8; o.y = y * 8; }
    for (const q of objects) if (q.x === o.x && q.y === o.y && q.width === o.width && q.height === o.height) setObjectState(m, q.id, objectState(m, q.id) & ~STATE.shown);
    setObjectState(m, id, objectState(m, id) | STATE.shown);
  },

  // ---- actors
  actorOps: (m) => {
    const n = m.byteArg(P1), value = m.byteArg(P2), what = m.fetch();
    if (n === 0 && what === 5) { m.world.narratorColour = value; return; }
    const a = actor(m, n);
    if (what === 1) a.sound = value;
    else if (what === 2) a.palette[m.fetch()] = value;
    else if (what === 3) a.name = name(m);
    else if (what === 4) setCostume(m.world, a, value);
    else if (what === 5) a.talkColour = value;
    else throw new Error(`actorOps ${what}`);
  },
  putActor: (m) => { const a = actor(m, m.byteArg(P1)), x = m.byteArg(P2), y = m.byteArg(P3); place(m.world, a, x, y); },
  walkActorTo: (m) => { const a = actor(m, m.byteArg(P1)), x = m.byteArg(P2), y = m.byteArg(P3); startWalk(m.world, a, x, y, -1); },
  faceActor: (m) => {
    const a = m.world.actors[m.byteArg(P1)], id = m.wordArg(P2);
    const p = position(m, id);
    if (!p || a?.room !== m.world.room) return;
    const { x, y } = p;
    turnTo(a, Math.abs(a.x - x) < 2 ? (a.y > y ? 0 : 180) : a.x < x ? 90 : 270);
  },
  putActorInRoom: (m) => {
    const a = actor(m, m.byteArg(P1));
    a.room = m.byteArg(P2);
    if (!a.room) { hide(m.world, a); Object.assign(a, { x: 0, y: 0, moving: 0 }); }
  },
  animateActor: (m) => {
    const a = m.world.actors[m.byteArg(P1)], animation = m.byteArg(P2);
    if (a) animateActor(m.world, a, animation);
  },
  setActorElevation: (m) => { const a = actor(m, m.byteArg(P1)); a.elevation = (m.byteArg(P2) << 24) >> 24; },

  // ---- room and camera
  loadRoom: (m) => { const room = m.byteArg(P1); if (room !== m.world.room) startScene(m, room); },
  setCameraAt: (m) => { const c = m.world.camera; c.mode = 'normal'; c.toActor = false; setCameraAt(m, c.x = m.byteArg(P1)); },
  panCameraTo: (m) => { Object.assign(m.world.camera, { dest: m.byteArg(P1), mode: 'pan', toActor: false }); },
  actorFollowCamera: (m) => followActor(m, m.byteArg(P1)),
  roomOps: (m) => {
    const a = m.byteArg(P1), b = m.byteArg(P2);
    m.opcode = m.fetch();
    if ((m.opcode & 0x1f) === 1) {                                   // scroll limits
      const clamp = (v) => Math.min(Math.max(v, 20), (m.world.roomData.width >> 3) - 20);
      m.vars[VAR.CAMERA_MIN_X] = clamp(a); m.vars[VAR.CAMERA_MAX_X] = clamp(b);
    } else if ((m.opcode & 0x1f) === 2) m.world.roomColours[b] = a;
  },
  lights: (m) => {
    const x = m.byteArg(P1), y = m.fetch(), command = m.fetch();
    if (command === 0) m.vars[VAR.LIGHTS] = x;
    else if (command === 1) m.world.flashlight = { xStrips: x, yStrips: y };
  },
  resourceRoutines: (m) => { m.byteArg(P1); m.fetch(); },           // loading and locking: everything is in memory here

  // ---- interface, sound, text, cutscenes
  cursorCommand: (m) => { const command = m.wordArg(P1); if (command & 0xff) m.vars[VAR.CURSORSTATE] = command & 0xff; setUserState(m, command >> 8); },
  verbOps: (m) => {
    const verb = m.fetch(), verbs = m.world.verbs;
    if (verb === 0) verbs.delete(m.byteArg(P1) + 1);
    else if (verb === 0xff) { const id = m.fetch(), mode = m.fetch(); for (const v of verbs.values()) if (v.id === id) v.mode = mode; }
    else {
      const x = m.fetch(), y = m.fetch(), slot = m.byteArg(P1) + 1;
      m.fetch();
      verbs.set(slot, { id: verb, x, y, mode: 1, name: name(m) });
    }
  },
  startSound: (m) => {
    const n = m.byteArg(P1);
    m.vars[VAR.MUSIC_TIMER] = 0;                                    // [source] ScummVM o5_startSound
    m.playSound(n);
  },
  startMusic: (m) => m.playSound(m.byteArg(P1)),
  stopSound: (m) => m.speaker.stop(m.byteArg(P1)),
  stopMusic: (m) => m.speaker.stopAll(),
  print: (m) => { const who = m.byteArg(P1); m.say(who, text(m)); },
  printEgo: (m) => m.say(m.vars[VAR.EGO], text(m)),
  waitForMessage: (m) => { if (m.vars[VAR.HAVE_MSG]) { m.current.pc--; m.yield(); } },
  waitForActor: (m) => { if (actor(m, m.byteArg(P1)).moving) { m.current.pc -= 2; m.yield(); } },
  cutscene: (m) => {
    m.cutscene = { userState: m.world.userState | (m.world.userPut ? 16 : 0), cursor: m.vars[VAR.CURSORSTATE] };
    m.vars[VAR.CURSORSTATE] = 200;
    setUserState(m, 4 | 2 | 1 | 8);
    m.world.sentences.length = 0;
    m.stopScript(2);
    resetSentence(m);
    m.override = null;
  },
  endCutscene: (m) => {
    m.override = null;
    m.vars[VAR.OVERRIDE] = 0;
    m.vars[VAR.CURSORSTATE] = m.cutscene.cursor;
    setUserState(m, m.cutscene.userState | 4 | 2 | 1);
    followActor(m, m.vars[VAR.EGO]);
  },
  beginOverride: (m) => { m.override = { slot: m.current, pc: m.current.pc }; m.fetch(); m.fetchWord(); },
  getActorCostume: (m) => { const r = result(m); m.vars[r] = actor(m, m.byteArg(P1)).costume; },
  getActorRoom: (m) => { const r = result(m); m.vars[r] = m.world.actors[m.byteArg(P1)]?.room ?? 0; },
  getActorX: coordinate('x'),
  getActorY: coordinate('y'),
  getActorElevation: (m) => { const r = result(m); m.vars[r] = actor(m, m.byteArg(P1)).elevation; },
  getActorMoving: (m) => { const r = result(m); m.vars[r] = actor(m, m.byteArg(P1)).moving; },
  getObjectOwner: (m) => { const r = result(m); m.vars[r] = m.objects[m.wordArg(P1)] & 0x0f; },
  isScriptRunning: (m) => { const r = result(m); m.vars[r] = Number(m.isScriptRunning(m.byteArg(P1))); },
  isSoundRunning: (m) => { const r = result(m); m.vars[r] = Number(m.speaker.running(m.byteArg(P1))); },
  pickupObject: (m) => {
    const id = m.wordArg(P1), w = m.world;
    const o = w.objects.find((q) => q.id === id);
    if (!o || (!inRoom(m, id) && findObjectRecord(m, id))) return;
    // [source] ScummVM checks ownership and copies the room object into inventory.
    const old = w.inventory.findIndex((q) => q.id === id);
    if (old >= 0) w.inventory.splice(old, 1);
    w.inventory.push({ ...o });
    setObjectOwner(m, id, m.vars[VAR.EGO]);
    setObjectState(m, id, objectState(m, id) | STATE.shown | STATE.untouchable);
  },
  doSentence: (m) => {
    const verb = m.byteArg(P1);
    if (verb === 0xfc) { m.world.sentences.length = 0; m.stopScript(2); return; }
    if (verb === 0xfb) { resetSentence(m); return; }
    const objectA = m.wordArg(P2), objectB = m.wordArg(P3);
    m.opcode = m.fetch();
    if (m.opcode === 0) {
      if (m.world.sentences.length >= 6) throw new Error('too many queued sentences');
      m.world.sentences.push({ verb, objectA, objectB });
    }
    else if (m.opcode === 1 && verb === 254) m.stopObjectScript(objectA);
    else if (m.opcode === 1) {                                       // run an object's script now; 250 and 253 both mean its verb 253
      if (verb !== 253 && verb !== 250) { m.vars[8] = verb; m.vars[9] = objectA; m.vars[10] = objectB; }
      m.runObjectScript(objectA, verb);
    } else if (m.opcode === 2) {
      m.vars[26] = verb;
      m.vars[27] = objectA;
      m.vars[28] = objectB;
    } else throw new Error(`doSentence ${m.opcode}`);
  },
  walkActorToObject: (m) => {
    const a = actor(m, m.byteArg(P1)), id = m.wordArg(P2);
    const o = findObjectRecord(m, id) && m.world.objects.findLast((record) => record.id === id);
    if (!o) return;
    const p = nearestPoint(m.world, a, o.walkX, o.walkY);
    startWalk(m.world, a, p.x, p.y, o.direction);
  },
  walkActorToActor: (m) => {
    const n = m.byteArg(P1), other = m.byteArg(P2), gap = m.fetch(), a = m.world.actors[n], b = m.world.actors[other];
    if (!a || !b || a.room !== m.world.room || b.room !== m.world.room) return;
    startWalk(m.world, a, b.x + (b.x < a.x ? gap : -gap), b.y, -1);
  },
  putActorAtObject: (m) => {
    const a = actor(m, m.byteArg(P1)), id = m.wordArg(P2);
    const o = findObjectRecord(m, id) && m.world.objects.findLast((record) => record.id === id);
    const p = o ? nearestPoint(m.world, a, o.walkX, o.walkY) : { x: 30, y: 60 };
    place(m.world, a, p.x, p.y);
  },
  loadRoomWithEgo: (m) => {
    const id = m.wordArg(P1), room = m.byteArg(P2), a = actor(m, m.vars[VAR.EGO]);
    hide(m.world, a);
    Object.assign(a, { room, x: 0, y: 0 });
    const x = m.fetch(), y = m.fetch();
    startScene(m, room);
    const p = position(m, id) ?? { x: a.x, y: a.y };
    place(m.world, a, p.x, p.y);
    appear(m.world, a);
    if (p.direction !== undefined) setDirection(m.world, a, p.direction + 180);
    a.moving = 0;
    followActor(m, a.number);
    m.world.camera.x = m.world.camera.dest = a.x;
    setCameraAt(m, a.x);
    resetSentence(m);
    if (x < 128 && y < 128) startWalk(m.world, a, x, y, -1);
    m.runScript(5);
  },
  findObject: (m) => { const r = result(m), x = m.byteArg(P1); m.vars[r] = objectAt(m, x, m.byteArg(P2)); },
  actorFromPos: (m) => { const r = result(m), x = m.byteArg(P1); m.vars[r] = actorAt(m, x, m.byteArg(P2)); },
  getDist: (m) => { const r = result(m), a = m.wordArg(P1); m.vars[r] = distance(m, a, m.wordArg(P2)); },
  getClosestObjActor: (m) => {
    const r = result(m), who = m.wordArg(P1);
    let best = 0xff, closest = 0xff;
    let id = m.vars[VAR.ACTOR_RANGE_MAX];
    do {
      const d = distance(m, who, id);
      if (d < closest) { closest = d; best = id; }
    } while (--id >= m.vars[VAR.ACTOR_RANGE_MIN]);
    m.vars[r] = best;
  },
  getActorFacing: (m) => { const r = result(m); m.vars[r] = oldDirection(actor(m, m.byteArg(P1)).facing); },
  getActorWalkBox: (m) => { const r = result(m), a = actor(m, m.byteArg(P1)); m.vars[r] = a.room === m.world.room ? a.walk.box : 0xff; },
  setBoxFlags: (m) => { const box = m.byteArg(P1), flags = m.byteArg(P2), b = m.world.boxes?.boxes[box]; if (b) b.flags = flags; },
  setObjectName: (m) => { const id = m.wordArg(P1); m.world.names.set(id, name(m)); },
  setObjPreposition: (m) => {
    const id = m.wordArg(P1), value = m.fetch() & 7, object = findObjectRecord(m, id);
    if (!object) return;
    object.preposition = value;
    if (inRoom(m, id)) {
      // [source] ScummVM changes the room resource and copies that value on pickup.
      const w = m.world, room = w.roomResource;
      if (!w.roomPrepositions.has(room)) w.roomPrepositions.set(room, new Map());
      w.roomPrepositions.get(room).set(object.code, value);
    }
  },
  getObjPreposition: (m) => { const r = result(m), o = findObjectRecord(m, m.wordArg(P1)); m.vars[r] = o ? o.preposition : 0xff; },
  ifClassOfIs: (m) => {
    const o = findObjectRecord(m, m.wordArg(P1)), wanted = m.byteArg(P2);
    m.jumpUnless(!!o && (o.data[o.code + 6] & wanted) === wanted);
  },
  drawSentence: () => {},                                            // the screen composes the sentence line from the variables each time
  waitForSentence: (m) => { if (m.world.sentences.length || m.isScriptRunning(2)) { m.current.pc--; m.yield(); } },
  pseudoRoom: (m) => {
    const resource = m.fetch();
    for (let alias = m.fetch(); alias; alias = m.fetch()) {
      if (alias >= 0x80) m.world.roomAliases[alias & 0x7f] = resource;
    }
  },
  saveLoadGame: (m) => {
    // [source] ScummVM o4_saveLoadGame. The DOS command addresses slots 0 through 31.
    const r = result(m), operand = m.byteArg(P1), slot = operand & 31, command = operand & 0xe0;
    switch (command) {
      case 0x00: m.vars[r] = 100; break;
      case 0x20: m.vars[r] = 3; break;
      case 0x40: {
        let saved;
        try { saved = m.readSave(slot); } catch { m.vars[r] = 5; break; }
        m.restore(saved);
        break;
      }
      case 0x80:
        m.vars[r] = 0;
        try { m.save(slot); } catch { m.vars[r] = 2; }
        break;
      case 0xc0:
        try { m.vars[r] = m.hasSave(slot) ? 6 : 7; } catch { m.vars[r] = 7; }
        break;
      default: throw new Error(`saveLoadGame command ${command}`);
    }
  },
  restart: (m) => m.restart(),
};
