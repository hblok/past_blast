// A save refers to immutable resources by ID. It contains no LFL bytes.
import { parseBoxes } from './walk.js';
import { DEAD, DELAYED, RUNNING, FROZEN, GLOBAL, INVENTORY_SCRIPT, ROOM_SCRIPT, VAR } from './vm.js';
import { DEFAULT_FLASHLIGHT, ROOM_TOP } from './lighting.js';

const FORMAT = 'zak-v2-browser-save';
const VERSION = 1;
const copyWords = (list, length, max, Type) => {
  if (!Array.isArray(list) || list.length !== length || list.some((n) => !Number.isInteger(n) || n < 0 || n > max)) {
    throw new Error('Invalid save data.');
  }
  return Type.from(list);
};

export function saveKey(slot) {
  if (!Number.isInteger(slot) || slot < 0 || slot >= 32) throw new Error('Choose a save slot from 1 to 32.');
  return `${FORMAT}:${slot}`;
}

const objectState = ({ data, ...object }) => object;
const scriptState = ({ code, ...slot }) => slot.status ? slot : null;

export function encodeSave(m) {
  const { world: w, drawn } = m;
  const { game, vars, roomData, boxes, objects, inventory, verbs, names, roomAliases, roomPrepositions, ...runtime } = w;
  return JSON.stringify({
    format: FORMAT, version: VERSION,
    cycle: m.cycle, seed: m.seed, randomSource: m.randomSource, mouse: m.mouse, vars: Array.from(m.vars), objects: Array.from(m.objects),
    haveMsg: m.haveMsg, talkDelay: m.talkDelay, cutscene: m.cutscene ?? null,
    override: m.override ? { slot: m.slots.indexOf(m.override.slot), pc: m.override.pc } : null,
    slots: m.slots.map(scriptState),
    speaker: m.speaker.state,
    world: {
      ...runtime, boxes: boxes?.boxes ?? null, objects: objects.map(objectState), inventory: inventory.map(objectState),
      verbs: [...verbs], names: [...names], roomAliases: Array.from(roomAliases),
      roomPrepositions: [...roomPrepositions].map(([room, entries]) => [room, [...entries]]),
    },
    drawn: drawn ? { ...drawn, states: Array.from(drawn.states), objects: drawn.objects.map(objectState) } : null,
  });
}

export const emptySlot = () => ({ status: DEAD, script: 0, pc: 0, where: 0, delay: 0, code: null });

export function decodeSave(m, text) {
  let saved;
  try { saved = JSON.parse(text); } catch { throw new Error('Invalid save data.'); }
  if (saved?.format !== FORMAT || saved.version !== VERSION) throw new Error('This save format is unsupported.');
  const randomSource = saved.randomSource ?? 'legacy';
  const { game } = m, { world: w, drawn } = saved;
  if (!w || !Array.isArray(w.actors) || w.actors.length !== m.world.actors.length
    || w.actors.some((a, i) => a?.number !== i || !a.walk || a.pose?.limbs?.length !== 16)
    || !Array.isArray(w.objects) || !Array.isArray(w.inventory) || !Array.isArray(w.sentences)
    || !Array.isArray(w.verbs) || !Array.isArray(w.names) || !Array.isArray(w.roomPrepositions) || !w.camera
    || !Array.isArray(saved.slots) || saved.slots.length !== m.slots.length
    || !Number.isSafeInteger(saved.cycle) || saved.cycle < 0
    || !['dos', 'legacy'].includes(randomSource) || !Number.isInteger(saved.seed)
    || saved.seed < 0 || saved.seed > (randomSource === 'dos' ? 0xffff : 0xffffffff)
    || !Number.isFinite(saved.mouse?.x) || !Number.isFinite(saved.mouse?.y)
    || !Array.isArray(saved.speaker?.channels) || saved.speaker.channels.length !== 5
    || saved.speaker.channels.some((c) => !Array.isArray(c) || c.length !== 25)) {
    throw new Error('Invalid save data.');
  }
  const vars = copyWords(saved.vars, m.vars.length, 0xffff, Uint16Array);
  const objects = copyWords(saved.objects, game.objectData.length, 0xff, Uint8Array);
  const rooms = new Map();
  const room = (id) => {
    if (!Number.isInteger(id) || id <= 0 || (game.rooms && id >= game.rooms.length)) throw new Error('Invalid room in save.');
    if (!rooms.has(id)) rooms.set(id, game.room(id));
    return rooms.get(id);
  };
  const restoreObject = (object) => {
    const source = room(object.resource);
    if (!source.objects.some((o) => o.id === object.id && o.code === object.code)) throw new Error('Invalid object in save.');
    return { ...object, data: source.data };
  };
  const roomData = w.roomResource ? room(w.roomResource) : null;
  const boxes = roomData ? parseBoxes(roomData.data) : null;
  if (boxes) {
    if (w.boxes?.length !== boxes.boxes.length) throw new Error('Invalid walk boxes in save.');
    boxes.boxes = w.boxes;
  }
  const slots = saved.slots.map((slot) => {
    if (!slot) return emptySlot();
    if (![GLOBAL, INVENTORY_SCRIPT, ROOM_SCRIPT].includes(slot.where) || ![RUNNING, DELAYED].includes(slot.status & ~FROZEN)) {
      throw new Error('Invalid script in save.');
    }
    const code = slot.where === GLOBAL ? game.script(slot.script) : room(slot.resource).data;
    if (!code || !Number.isInteger(slot.pc) || slot.pc < 0 || slot.pc >= code.length) throw new Error('Invalid script in save.');
    return { ...slot, code };
  });
  const overrideSlot = saved.override && slots[saved.override.slot];
  if (saved.override && !overrideSlot?.status) throw new Error('Invalid cutscene in save.');
  const flashlight = w.flashlight ?? DEFAULT_FLASHLIGHT;
  return {
    vars, objects, slots, cycle: saved.cycle, seed: saved.seed, randomSource, mouse: saved.mouse,
    talkDelay: saved.talkDelay, haveMsg: saved.haveMsg, cutscene: saved.cutscene,
    override: saved.override ? { slot: overrideSlot, pc: saved.override.pc } : null,
    speaker: saved.speaker,
    world: {
      ...w, flashlight, game, vars, roomData, boxes, objects: w.objects.map(restoreObject), inventory: w.inventory.map(restoreObject),
      verbs: new Map(w.verbs), names: new Map(w.names), roomAliases: copyWords(w.roomAliases, 128, 255, Uint8Array),
      roomPrepositions: new Map(w.roomPrepositions.map(([id, entries]) => [id, new Map(entries)])),
    },
    drawn: drawn ? {
      ...drawn,
      lights: drawn.lights ?? vars[VAR.LIGHTS],
      flashlight: drawn.flashlight ?? { ...flashlight, x: saved.mouse.x, y: saved.mouse.y - ROOM_TOP },
      states: copyWords(drawn.states, objects.length, 0xff, Uint8Array), objects: drawn.objects.map(restoreObject),
    } : null,
  };
}
