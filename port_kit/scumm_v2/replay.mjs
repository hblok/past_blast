#!/usr/bin/env node
// Replay a bug report from game.html (its `input` log drives the same machine) and compare the end state and screen with what it saved.
//   node port/replay.mjs reports/zak-bug-….json [--png dir] [--until cycle]
import { readFileSync, writeFileSync, mkdirSync } from 'node:fs';
import { openGame } from './js/resources.js';
import { Machine, VAR } from './js/vm.js';
import { screen, FONT_OFFSET } from './js/screen.js';
import { EGA } from './js/gfx.js';
import { writePngIndexed } from '../port_kit/js/png.mjs';

const arg = (n) => (process.argv.includes('--' + n) ? process.argv[process.argv.indexOf('--' + n) + 1] : null);
const root = new URL('..', import.meta.url).pathname;
const game = openGame((n) => new Uint8Array(readFileSync(root + 'vendor/run/' + n)));
const font = new Uint8Array(readFileSync(root + 'vendor/ref/ZAK_unpacked.exe')).subarray(FONT_OFFSET, FONT_OFFSET + 1024);

export function replay(report, until = report.game.cycle) {
  const m = new Machine(game);
  m.vars[VAR.MACHINE_SPEED] = 1841;                                  // as play.js
  if (report.game.start) m.restoreSnapshot(report.game.start);
  else {
    if ((report.game.randomSource ?? 'legacy') === 'legacy') {
      m.randomSource = 'legacy';
      m.seed = 1;
    }
    m.boot();
  }
  const log = new Map(report.game.input.map(([cycle, x, y, click, key]) => [cycle, { x, y, click, key }]));
  while (m.cycle < until) {
    const e = log.get(m.cycle);
    if (e) m.mouse = { x: e.x, y: e.y };
    m.click = e?.click ?? 0; m.key = e?.key ?? 0;
    m.step();
  }
  return m;
}

const report = JSON.parse(readFileSync(process.argv[2]));
const m = replay(report, Number(arg('until') ?? report.game.cycle));
const differing = report.game.vars.map((v, i) => [i, v, m.vars[i]]).filter(([, a, b]) => a !== b);
console.log(`note: ${report.note}\ncycle ${m.cycle}, room ${m.world.room} (report ${report.game.room}), variables differing: ${differing.length}`, differing.slice(0, 10));
if (arg('png')) {
  mkdirSync(arg('png'), { recursive: true });
  writePngIndexed(arg('png') + '/replay.png', screen(m, font), 320, 200, EGA);
  writeFileSync(arg('png') + '/report.png', Buffer.from(report.screenshot.split(',')[1], 'base64'));
}
console.log('actors', m.drawn?.actors.map((a) => ({ n: a.number, x: a.x, y: a.y, behindMask: a.behindMask, box: m.world.actors[a.number].walk.box, ax: m.world.actors[a.number].x, ay: m.world.actors[a.number].y })));
console.log('boxes', m.world.boxes?.boxes.map((b, i) => `${i}: mask ${b.mask} flags ${b.flags} x ${b.ul[0]}..${b.ur[0]}/${b.ll[0]}..${b.lr[0]} y ${b.ul[1]}..${b.ll[1]}`));
