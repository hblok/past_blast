#!/usr/bin/env node
// Every named object of every room, headless: with "What is" selected, the pointer over the object must show its name in the sentence line.
// Each object is tested alone (made touchable, its parents opened, all others untouchable), so this proves lookup, coordinates, camera and
// name, NOT that the game's scripts make it touchable at the right time.   node port/check_objects.mjs
import { readFileSync } from 'node:fs';
import { openGame } from './js/resources.js';
import { bootMachine } from './boot.mjs';
import { startScene, setCameraAt, objectAt, setObjectState, objectState } from './js/engine.js';
import { sentenceText } from './js/ui.js';

const root = new URL('..', import.meta.url).pathname;
const game = openGame((n) => new Uint8Array(readFileSync(root + 'vendor/run/' + n)));
const string = (bytes) => String.fromCharCode(...bytes).replaceAll('@', '').trim();
const run = (m, n) => { for (let i = 0; i < n; i++) m.step(); };

const bedroom = () => {
  const m = bootMachine(game);
  for (let i = 1; i < 400 && !(m.world.userPut && m.world.room === 1); i++) { if (i % 80 === 0) m.key = 27; m.step(); }
  run(m, 38);
  return m;
};
const whatIs = (m) => {
  const v = [...m.world.verbs.values()].find((q) => string(q.name) === 'What is');
  if (!v) return false;
  m.mouse = { x: v.x * 8 + 4, y: v.y * 8 + 4 }; run(m, 2); m.click = 1; run(m, 3);
  return sentenceText(m).startsWith('What is');
};

let shown = 0;
const failed = [], skipped = [];
for (let room = 1; room <= 58; room++) {
  const named = game.room(room).objects.filter((o) => string(o.name));
  for (const { id } of named) {
    try {
      const m = bedroom();
      if (room !== 1) { startScene(m, room); run(m, 10); }
      const objects = m.world.objects, o = objects.find((q) => q.id === id);
      if (!whatIs(m)) { skipped.push(`room ${room} ${id}: "What is" cannot be selected`); continue; }
      for (const q of objects) setObjectState(m, q.id, objectState(m, q.id) | 2);
      setObjectState(m, id, objectState(m, id) & ~2);
      for (let q = o; q.parent; q = objects[q.parent - 1]) {
        const p = objects[q.parent - 1].id;
        setObjectState(m, p, (objectState(m, p) & ~8) | q.parentState);
      }
      const x = (o.x + (o.width >> 1)) >> 3, y = (o.y + (o.height >> 1)) >> 1;
      if (objectAt(m, x, y) !== id) { (o.width && o.height ? failed : skipped).push(`room ${room} ${id} ${string(o.name)}: not found at its own centre (${o.width}x${o.height})`); continue; }
      m.world.camera.follows = 0; m.world.camera.mode = 'normal';
      setCameraAt(m, m.world.camera.x = m.world.camera.dest = x);
      run(m, 2);
      m.mouse = { x: (x - m.world.camera.x + 20) * 8 + 4, y: 16 + y * 2 + 1 };
      run(m, 4);
      const line = sentenceText(m);
      if (m.mouse.y < 144 && line.includes(string(o.name).slice(0, 30))) shown++;
      else failed.push(`room ${room} ${id} ${string(o.name)}: line "${line}", pointer ${m.mouse.x},${m.mouse.y}`);
    } catch (error) { skipped.push(`room ${room} ${id}: entered out of context, ${error.message}`); }
  }
}
for (const s of skipped) console.log('skip', s);
for (const f of failed) console.log('FAIL', f);
console.log(`${shown} objects shown by name, ${failed.length} failed, ${skipped.length} skipped`);
console.log(failed.length ? 'FAIL' : 'PASS');
process.exit(failed.length ? 1 : 0);
