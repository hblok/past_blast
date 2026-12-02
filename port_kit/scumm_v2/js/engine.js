// What the instructions act on besides variables and scripts: the current room, objects, actors, the camera and text. Positions are in the
// original's units: x and the camera in 8 pixel strips, y in 2 pixel steps. Behaviour after ScummVM room.cpp, camera.cpp, object.cpp.
import { VAR, ROOM_SCRIPT, DEAD } from './vm.js';
import { newWalk, parseBoxes, appear, nearestPoint } from './walk.js';
import { newPose, hide, costumeOf } from './anim.js';
import { drawsInStrip } from './costume.js';
import { DEFAULT_FLASHLIGHT } from './lighting.js';
import { stopTalk } from './talk.js';
export { stopTalk };

// Ids below this are actors, the rest objects. 13 [source: ScummVM scumm.cpp, 25 is Maniac Mansion only]; our data: the lowest object id is 14.
export const ACTORS = 13;
const HALF_SCREEN = 20;

export function createWorld(game) {
  return {
    game,
    room: 0, roomResource: 0, roomData: null, boxes: null, objects: [],
    roomAliases: new Uint8Array(128), roomPrepositions: new Map(),
    actors: Array.from({ length: ACTORS }, (_, number) => ({ number, room: 0, x: 0, y: 0, elevation: 0, costume: 0, palette: {}, talkColour: 15, sound: 0, name: [], facing: 180, targetFacing: 180, moving: 0, walk: newWalk(), visible: false, frame: 0, pose: newPose() })),
    camera: { x: HALF_SCREEN, dest: HALF_SCREEN, mode: 'normal', follows: 0, toActor: false },
    verbs: new Map(), inventory: [], inventoryOffset: 0, names: new Map(), message: null, userState: 0, userPut: false, cursorOn: false, text: null, narratorColour: 15, flashlight: DEFAULT_FLASHLIGHT, roomColours: {}, sentences: [],
  };
}

export function setCameraAt(m, x) {
  const c = m.world.camera;
  if (c.mode !== 'follow' || Math.abs(x - c.x) > HALF_SCREEN) c.x = x;
  c.dest = x;
  if (c.x < m.vars[VAR.CAMERA_MIN_X]) c.x = m.vars[VAR.CAMERA_MIN_X];
  if (c.x > m.vars[VAR.CAMERA_MAX_X]) c.x = m.vars[VAR.CAMERA_MAX_X];
}

export function followActor(m, n) {
  const c = m.world.camera, a = m.world.actors[n];
  c.mode = 'follow';
  c.follows = n;
  c.toActor = false;
  if (a.room !== m.world.room) {
    startScene(m, a.room);
    c.mode = 'follow';
    setCameraAt(m, c.x = a.x);
  } else if (outsideCameraTriggers(c, a)) setCameraAt(m, a.x);
}

// [source] ScummVM camera.cpp, the DOS V2 triggers are strips 10 and 30.
const outsideCameraTriggers = (camera, actor) => Math.abs(actor.x - camera.x) > 10;

export function moveCamera(m) {
  const c = m.world.camera, min = m.vars[VAR.CAMERA_MIN_X], max = m.vars[VAR.CAMERA_MAX_X];
  if (c.x < min) c.x++;
  else if (c.x > max) c.x--;
  else {
    if (c.mode === 'follow') {
      if (outsideCameraTriggers(c, m.world.actors[c.follows])) c.toActor = true;
    }
    if (c.toActor) c.dest = m.world.actors[c.follows].x;
    c.dest = Math.min(Math.max(c.dest, min), max);
    c.x += Math.sign(c.dest - c.x);
    if (c.toActor && c.x === m.world.actors[c.follows].x) c.toActor = false;
  }
  // [source] ScummVM cameraMoved also clamps to the physical room, independently of script limits.
  const rightEdge = (m.world.roomData.width >> 3) - HALF_SCREEN;
  c.x = Math.max(HALF_SCREEN, Math.min(c.x, rightEdge));
}

/** Leave the current room (exit script) and set up room n (entry script, then global script 5). */
export function startScene(m, n) {
  const w = m.world;
  stopTalk(m);
  if (m.current && m.current.where === ROOM_SCRIPT) m.current = null;
  if (w.roomData?.exit) m.runRoomScript(w.roomData.exit);
  for (const s of m.slots) if (s.status !== DEAD && s.where === ROOM_SCRIPT) m.kill(s);
  w.room = n;
  const resource = n >= 0x80 ? w.roomAliases[n & 0x7f] : n;  // [source] ScummVM pseudoRoom / startScene
  w.roomResource = resource;
  m.vars[VAR.ROOM] = n;
  m.vars[VAR.ROOM_RESOURCE] = resource;
  resetSentence(m);
  // [source] ScummVM killScriptsAndResources drops room-owned and unowned names.
  for (const id of w.names.keys()) if (inRoom(m, id) || !(m.objects[id] & 0x0f)) w.names.delete(id);
  w.roomColours = {};
  for (const a of w.actors) hide(w, a);
  if (!resource) { w.roomData = null; w.boxes = null; w.objects = []; return; }
  w.roomData = m.game.room(resource);
  const prepositions = w.roomPrepositions.get(resource);
  w.objects = w.roomData.objects.map((o) => ({ ...o, resource, preposition: prepositions?.get(o.code) ?? o.preposition }));
  w.boxes = parseBoxes(w.roomData.data);
  m.vars[VAR.CAMERA_MIN_X] = HALF_SCREEN;
  m.vars[VAR.CAMERA_MAX_X] = (w.roomData.width >> 3) - HALF_SCREEN;
  w.camera.mode = 'normal';
  for (const a of w.actors) if (a.number && a.room === n) appear(w, a);
  if (w.roomData.entry) m.runRoomScript(w.roomData.entry);
  m.runScript(5);
}

/** The sentence line goes back to the default verb (VAR_BACKUP_VERB 38) with no objects. */
export const resetSentence = (m) => { m.vars[26] = m.vars[38]; m.vars[27] = m.vars[28] = m.vars[29] = 0; };

export const objectState = (m, id) => m.objects[id] >> 4;
export const setObjectState = (m, id, state) => { m.objects[id] = (m.objects[id] & 0x0f) | ((state & 0x0f) << 4); };
export const setObjectOwner = (m, id, owner) => { m.objects[id] = (m.objects[id] & 0xf0) | (owner & 0x0f); };

export function setUserState(m, state) {
  const w = m.world;
  if (state & 4) w.userState = state & 0xe0;
  if (state & 1) { if (state & 8) m.freeze(); else m.unfreeze(); }
  if (state & 2) w.userPut = w.cursorOn = (state & 16) !== 0;
}

// ---- looking things up, in actor units (strips, 2 pixel steps)
// An object's owner says where its record is: 15 means it is the room's, anything else it is in the inventory. A room still lists the record of
// an object that was picked up there, which must not be used. [source] ScummVM whereIsObject.
export const inRoom = (m, id) => (m.objects[id] & 0x0f) === 0x0f;
export const findObjectRecord = (m, id) => (inRoom(m, id) ? m.world.objects : m.world.inventory).find((o) => o.id === id);
export const isActor = (id) => id >= 0 && id < ACTORS;
export const objectName = (m, id) => (isActor(id) ? m.world.actors[id].name : m.world.names.get(id) ?? findObjectRecord(m, id)?.name ?? []);
/** Where an actor is, or where one has to stand for an object. Null if it is not here. */
export function position(m, id) {
  if (isActor(id)) { const a = m.world.actors[id]; return a.room === m.world.room ? { x: a.x, y: a.y } : null; }
  const o = findObjectRecord(m, id), owner = m.objects[id] & 0x0f;
  if (!o) return null;
  if (inRoom(m, id)) return { x: o.walkX, y: o.walkY, direction: o.direction };
  return owner < ACTORS ? position(m, owner) : null;
}
export function distance(m, a, b) {
  // [source] ScummVM getObjActToObjActDist treats actors together offscreen as co-located.
  if (isActor(a) && isActor(b)) {
    const room = m.world.actors[a].room;
    if (room && room !== m.world.room && room === m.world.actors[b].room) return 0;
  }
  const p = position(m, a);
  let q = position(m, b);
  if (!p || !q) return 0xff;
  if (isActor(a) && !isActor(b)) q = nearestPoint(m.world, m.world.actors[a], q.x, q.y);
  return Math.max(Math.abs(p.x - q.x), Math.abs(p.y - q.y));
}
/** The topmost touchable object at screen-room position (x, y) in actor units. */
export function objectAt(m, x, y) {
  const px = x * 8, py = y * 2, objects = m.world.objects;
  for (const target of objects) {
    if (objectState(m, target.id) & 2) continue;                     // untouchable
    let o = target;
    while (o.parent) {
      const parent = objects[o.parent - 1];
      if ((objectState(m, parent.id) & 8) !== o.parentState) { o = null; break; }
      o = parent;
    }
    if (o && px >= target.x && px < target.x + target.width && py >= target.y && py < target.y + target.height) return target.id;
  }
  return 0;
}
/** The first actor other than ego whose draw covers the queried strip and whose vertical range includes the point. */
export function actorAt(m, x, y) {
  const { world: w, drawn } = m;
  if (!drawn || drawn.scene !== w.room || !w.roomData) return 0;
  for (const a of w.actors) {
    if (!a.number || !a.visible || a.room !== w.room || a.number === m.vars[VAR.EGO]) continue;
    // [source] ScummVM getActorFromPos checks the drawn strip and clamps the V2 vertical range.
    const bottom = a.y * 2, top = (bottom - 80) & 0xffff;
    if (y * 2 < (top > 128 ? 1 : top) || y * 2 > bottom) continue;
    const sprite = drawn.actors.find((s) => s.number === a.number);
    const costume = sprite && costumeOf(w, sprite.costume);
    if (costume && drawsInStrip(costume, sprite, x - (drawn.left >> 3), w.roomData.height)) return a.number;
  }
  return 0;
}
export const owned = (m) => m.world.inventory.filter((o) => (m.objects[o.id] & 0x0f) === m.vars[VAR.EGO]);
