// Small SCUMM V2 bytecode programs for the engine cases identified in the audit.
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { actorAt, distance, followActor, moveCamera, startScene } from './js/engine.js';
import { Machine, GLOBAL, INVENTORY_SCRIPT, RUNNING, VAR } from './js/vm.js';
import { turnTo, walk } from './js/walk.js';

function machine({ scripts = {}, objects = [], costume = () => null } = {}) {
  const objectData = new Uint8Array(780).fill(15);
  return new Machine({
    objectData,
    script: (n) => Uint8Array.from(scripts[n] ?? [0]),
    costume,
    room: (n) => ({ width: 640, height: 128, data: new Uint8Array(32), objects: n === 1 ? objects : [] }),
  });
}

function run(m, ...code) {
  m.start({ script: 250, where: GLOBAL, pc: 0, code: Uint8Array.from([...code, 0]) });
}

function roomObject() {
  const data = new Uint8Array(24);
  data.set([255, 18, 0, 0x80, 0x2c, 62, 42, 0], 15); // Any verb yields, then assigns 42 to var 62.
  return { id: 20, code: 0, data, name: [65], x: 8, y: 48, walkX: 12, walkY: 24, preposition: 2, direction: 90 };
}

test('coordinate opcodes accept room objects, actors outside the room and missing object IDs', () => {
  const m = machine({ objects: [roomObject()] });
  startScene(m, 1);
  Object.assign(m.world.actors[2], { room: 2, x: 40, y: 10 });
  run(m, 0x43, 60, 20, 0x23, 61, 20, 0x43, 62, 255, 0x23, 63, 255, 0x43, 64, 2, 0x23, 65, 0);
  assert.deepEqual([...m.vars.slice(60, 66)], [12, 24, 0xffff, 0xffff, 40, 0]);
});

test('faceActor aims at the walk point and an actor completes a fixed-facing box turn', () => {
  const m = machine({ objects: [roomObject()] });
  startScene(m, 1);
  const a = m.world.actors[1];
  Object.assign(a, { room: 1, x: 6, y: 24 });
  run(m, 0x09, 1, 20, 0);
  assert.equal(a.targetFacing, 90);
  m.world.boxes.boxes = [{ flags: 3 }];
  a.walk.box = 0;
  turnTo(a, 90);
  for (let i = 0; i < 3; i++) walk(m.world, a);
  assert.equal(a.facing, 270);
  assert.equal(a.moving, 0);
});

test('closest-actor range and signed elevation use the V2 operands', () => {
  const m = machine();
  startScene(m, 1);
  const [a, b] = m.world.actors.slice(1);
  a.room = b.room = 1;
  m.vars[19] = m.vars[20] = 2;
  run(m, 0x66, 60, 1, 0, 0x3d, 1, 255, 0x06, 61, 1, 0x03, 62, 255);
  assert.deepEqual([...m.vars.slice(60, 63)], [2, 0xffff, 0]);
  a.room = b.room = 2;
  assert.equal(distance(m, 1, 2), 0);
});

test('DOS variable delays use an unsigned raw word and yield until the counter wraps', () => {
  const m = machine();
  m.vars[14] = 9;
  m.vars[9] = 100;
  run(m, 0x2b, 14, 0x2c, 60, 42);
  for (let tick = 0; tick < 9; tick++) m.jiffy();
  m.runAll();
  assert.equal(m.vars[60], 0);
  m.jiffy();
  m.runAll();
  assert.equal(m.vars[60], 42);

  m.vars[61] = 0x8000;
  run(m, 0x2b, 61, 0x2c, 60, 7);
  assert.equal(m.slots.find((slot) => slot.script === 250).delay, 0xff7fff);
});

test('pickup refreshes a returned object and room prepositions survive reentry', () => {
  const m = machine({ objects: [roomObject()] });
  startScene(m, 1);
  m.vars[VAR.EGO] = 1;
  run(m, 0x0b, 20, 0, 5, 0x50, 20, 0, 0x29, 20, 0, 15, 0x0b, 20, 0, 4, 0x50, 20, 0);
  assert.equal(m.objects[20] & 15, 1);
  assert.equal(m.world.inventory.length, 1);
  assert.equal(m.world.inventory[0].preposition, 4);
  run(m, 0x29, 20, 0, 15);
  startScene(m, 2);
  startScene(m, 1);
  assert.equal(m.world.objects[0].preposition, 4);
});

test('repeating a background verb reuses the slot and it stays runnable in a cutscene', () => {
  const m = machine({ objects: [roomObject()] });
  startScene(m, 1);
  const execute = [0x19, 250, 20, 0, 0, 0, 1];
  run(m, ...execute, ...execute, 0x40);
  const slots = m.slots.filter((s) => s.script === 20 && s.status);
  assert.equal(slots.length, 1);
  assert.equal(slots[0].status, RUNNING);
  m.runAll();
  assert.equal(m.vars[62], 42);
});

test('inventory scripts and queued commands survive a room change', () => {
  const m = machine({ objects: [roomObject()] });
  startScene(m, 1);
  m.vars[VAR.EGO] = 1;
  run(m, 0x50, 20, 0);
  m.runObjectScript(20, 1);
  const sentence = { verb: 1, objectA: 20, objectB: 0 };
  m.world.sentences.push(sentence);
  run(m, 0x68, 60, 20, 0x62, 20);
  assert.equal(m.vars[60], 0);
  startScene(m, 2);
  assert.deepEqual(m.world.sentences, [sentence]);
  assert.ok(m.slots.some((s) => s.script === 20 && s.where === INVENTORY_SCRIPT && s.status === RUNNING));
  m.runAll();
  assert.equal(m.vars[62], 42);
});

test('a nested replacement script stays yielded after its caller is stopped', () => {
  const m = machine({ scripts: { 1: [0x42, 2, 0], 2: [0x62, 1, 0x42, 3, 0], 3: [0x80, 0x2c, 60, 42, 0] } });
  m.runScript(1);
  assert.equal(m.vars[60], 0);
  m.runAll();
  assert.equal(m.vars[60], 42);
});

test('room aliases, sentence display, camera triggers and save queries use V2 semantics', () => {
  const m = machine();
  run(m, 0xcc, 1, 0x83, 0, 0x72, 0x83);
  assert.equal(m.world.room, 0x83);
  assert.equal(m.vars[VAR.ROOM_RESOURCE], 1);
  run(m, 0x19, 3, 20, 0, 21, 0, 2, 0x22, 60, 0, 0x22, 61, 0x20, 0x22, 62, 0xc0);
  assert.deepEqual([...m.vars.slice(26, 29)], [3, 20, 21]);
  assert.deepEqual([...m.vars.slice(60, 63)], [100, 3, 7]);
  const a = m.world.actors[1];
  Object.assign(a, { room: 0x83, x: 33 });
  Object.assign(m.world.camera, { x: 30, dest: 30 });
  followActor(m, 1);
  assert.equal(m.world.camera.dest, 30);
  m.world.camera.x = 80;
  moveCamera(m);
  assert.equal(m.world.camera.x, 60);
});

test('actor picking uses strips covered by the last drawn costume', () => {
  const data = new Uint8Array(90);
  data[7] = 80;  // Animation command table.
  data[9] = 48;  // Limb 0's cel offsets.
  data[48] = 60; // Its first cel.
  data.set([8, 0, 8, 0, 72, 0, 92, 0], 60);
  const m = machine({ costume: () => data });
  startScene(m, 1);
  m.vars[VAR.EGO] = 1;
  const a = m.world.actors[2];
  Object.assign(a, { room: 1, x: 10, y: 40, visible: true });
  m.draw();
  assert.equal(actorAt(m, 11, 30), 0);
  a.costume = 1;
  Object.assign(a.pose.limbs[0], { at: 0, start: 0, end: 0 });
  m.draw();
  assert.equal(actorAt(m, 11, 30), 2);
  assert.equal(actorAt(m, 9, 30), 0);
  assert.equal(actorAt(m, 11, 41), 0);
});

test('speech expands variables, retains earlier text and ignores offscreen speakers', () => {
  const m = machine({ objects: [roomObject()] });
  startScene(m, 1);
  m.vars[60] = 0xfffe;
  m.vars[61] = 20;
  m.vars[62] = 66;
  run(m, 0x14, 255, 4, 60, 6, 61, 7, 62, 2, 0);
  run(m, 0x14, 2, 67, 0, 0x14, 255, 68, 0);
  const displayed = m.world.text.characters.map(([, , ch]) => ch);
  assert.equal(String.fromCharCode(...displayed), '-2ABD');
});

test('inventory shortcuts and the sentence click boundary pass through script 4', () => {
  const m = machine({ objects: [roomObject()] });
  startScene(m, 1);
  m.vars[VAR.EGO] = 1;
  m.world.userPut = true;
  run(m, 0x50, 20, 0);
  m.key = 'i'.charCodeAt(0);
  m.step();
  assert.equal(m.vars[VAR.KEYPRESS], 105);
  assert.equal(m.vars[32], 3);
  assert.equal(m.vars[35], 20);
  m.mouse.y = 152;
  m.click = 1;
  m.step();
  assert.equal(m.vars[32], 5);
});
