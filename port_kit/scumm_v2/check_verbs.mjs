#!/usr/bin/env node
// Differential checks against the pinned ScummVM null backend. Both engines run
// script 2 for queued sentences. Probe cases run the same short V2 program.
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { parseArgs } from 'node:util';
import { Machine, GLOBAL, VAR } from './js/vm.js';
import { openGame } from './js/resources.js';
import { startScene } from './js/engine.js';
import { place } from './js/walk.js';

const { values: args } = parseArgs({
  options: { matrix: { type: 'string' }, report: { type: 'string' } },
});
const root = fileURLToPath(new URL('..', import.meta.url));
const gamePath = join(root, 'vendor/run');
const game = openGame((name) => new Uint8Array(readFileSync(join(gamePath, name))));
const boot = ['seed 1', 'step 80', 'escape', 'step 80', 'escape', 'step 120'];
const verb = (id, first, second = 0) => `sentence ${id} ${first} ${second}`;
const probe = (...bytes) => `probe ${Buffer.from([...bytes, 0]).toString('hex')}`;
const checkpoint = (name, commands, { known, room, ...fields } = {}) => ({ name, commands, fields, known, room });
const settle = (name, command, fields) => checkpoint(name, [command, 'step 250'], fields);

function readReference(commands) {
  const directory = mkdtempSync(join(tmpdir(), 'zak-scummvm-'));
  try {
    const config = join(directory, 'scummvm.ini');
    writeFileSync(config, '[scummvm]\nrandom_seed=1\nenhancements=0\n');
    const executable = join(root, 'vendor/scummvm-headless/scummvm');
    const result = spawnSync(executable, [
      `--config=${config}`, `--savepath=${directory}`, `--path=${gamePath}`,
      '--music-driver=pcspk', '--copy-protection', 'zak',
    ], {
      encoding: 'utf8', env: { ...process.env, ZAK_SCUMMVM_PROBE: '1' },
      input: [...commands, 'quit', ''].join('\n'), timeout: 120000, maxBuffer: 128 * 1024 * 1024,
    });
    const speech = [], states = [];
    for (const line of (result.stdout ?? '').split('\n')) {
      if (line.startsWith('ZAK speech ')) {
        const [, , actor, bytes = ''] = line.split(' ');
        speech.push([Number(actor), bytes]);
      } else if (line.startsWith('ZAK state ')) {
        states.push({ ...JSON.parse(line.slice(10)), speech: speech.splice(0) });
      }
    }
    if (result.error || result.status !== 0 || states.length !== commands.length) {
      const failed = commands[states.length] ?? 'quit';
      const error = new Error(`Reference stopped at ${failed} (${states.length}/${commands.length}). ${result.error ?? result.stderr}`);
      error.commandIndex = states.length;
      throw error;
    }
    return states;
  } finally {
    rmSync(directory, { recursive: true, force: true });
  }
}

// Common::RandomSource in the pinned ScummVM common/random.cpp (GPL-3+).
// This adapter is confined to the comparison. Browser saves keep the port RNG.
function referenceRandom(max) {
  let seed = this.seed;
  seed ^= seed >>> 13;
  seed ^= seed << 21;
  seed ^= seed >>> 11;
  this.seed = seed >>> 0;
  return (Math.imul(seed, 0xdeadbf03) >>> 0) % (max + 1);
}

function readPort(commands) {
  const machine = new Machine(game);
  machine.random = referenceRandom;
  machine.randomSource = 'legacy'; // The comparison's Xorshift seed also uses 32 bits.
  machine.seed = 1;
  machine.vars[VAR.MACHINE_SPEED] = 1841;
  const say = machine.say.bind(machine);
  const speech = [];
  machine.say = (actor, bytes) => {
    const previous = machine.world.message;
    say(actor, bytes);
    if (machine.world.message !== previous) speech.push([actor, Buffer.from(bytes).toString('hex')]);
  };
  machine.boot();
  let saved;
  return commands.map((command) => {
    const [op, ...args] = command.split(' ');
    const [a, b, c, d] = args.map(Number);
    if (op === 'step') {
      for (let i = 0; i < a; i++) machine.step();
    } else if (op === 'sentence') {
      machine.world.sentences.push({ verb: a, objectA: b, objectB: c });
    } else if (op === 'escape') {
      machine.key = 27;
    } else if (op === 'room') {
      startScene(machine, a);
    } else if (op === 'actor') {
      const actor = machine.world.actors[a];
      actor.room = b;
      place(machine.world, actor, c, d);
    } else if (op === 'var') {
      machine.vars[a] = b;
    } else if (op === 'seed') {
      machine.seed = a || 1;
    } else if (op === 'save') {
      saved = machine.snapshot();
    } else if (op === 'load') {
      machine.restoreSnapshot(saved);
    } else if (op === 'probe') {
      const script = game.scripts.length - 1;
      machine.stopScript(script);
      machine.start({ script, where: GLOBAL, pc: 0, code: Buffer.from(args[0], 'hex') });
    } else if (op !== 'state') {
      throw new Error(`Unknown port command: ${command}`);
    }
    return {
      room: machine.world.room, resource: machine.world.roomResource, userPut: Number(machine.world.userPut),
      seed: machine.seed, busy: Number(machine.isScriptRunning(2)),
      vars: Array.from(machine.vars), objects: Array.from(machine.objects),
      actors: machine.world.actors.map((actor) => [actor.room, actor.x, actor.y, actor.facing, actor.moving, actor.costume]),
      speech: speech.splice(0),
    };
  });
}

function change(from, to, start = 0) {
  return Object.fromEntries(to.slice(start).flatMap((value, index) => value === from[index + start] ? [] : [[index + start, value]]));
}

function normalizedSpeech(speech) {
  return speech.flatMap(([actor, hex]) => {
    const text = Buffer.from(hex, 'hex').toString('latin1').replace(/\xff[\x01-\x03]/g, ' ')
      .replace(/@/g, '').replace(/\s+/g, ' ').trim();
    return text ? [[actor, text]] : [];
  });
}

function resultFor(states, first, last, { vars = [], actors = [], seed = false } = {}) {
  const before = states[first - 1], after = states[last];
  return {
    room: [after.room, after.resource],
    ego: after.vars[0],
    objects: change(before.objects, after.objects),
    actors: Object.fromEntries(actors.map((n) => [n, after.actors[n]])),
    variables: Object.fromEntries(vars.map((n) => [n, after.vars[n]])),
    ...(seed ? { seed: after.seed } : {}),
    speech: normalizedSpeech(states.slice(first, last + 1).flatMap((s) => s.speech)),
  };
}

function differences(port, reference) {
  return Object.keys(port).flatMap((key) => {
    try { assert.deepEqual(port[key], reference[key]); return []; }
    catch { return [{ field: key, port: port[key], reference: reference[key] }]; }
  });
}

const curated = [
  { name: 'apartment', setup: [], cases: [
    settle('open desk drawer', verb(1, 94), { actors: [1] }),
    settle('pick up kazoo', verb(14, 16)),
    settle('close desk drawer', verb(2, 94)),
    settle('pick up wallpaper', verb(14, 17)),
    settle('use wallpaper to retrieve CashCard', verb(11, 17, 106)),
    settle('open bedroom door', verb(1, 84)),
    checkpoint('walk through the door and finish the cutscene', [verb(13, 84), 'step 1500'], { actors: [1] }),
    settle('lift the cushion covering the remote', verb(14, 119)),
    settle('pick up remote', verb(14, 21)),
    settle('walk to the TV', verb(13, 113), { actors: [1] }),
    settle('use remote from away from where it lay', verb(11, 21)),
    settle('two identical operands', verb(11, 21, 21)),
    settle('open kitchen cabinet', verb(1, 121)),
    settle('pick up crayons', verb(14, 25)),
  ] },
  { name: 'bytecode edges', setup: [], independent: true, cases: [
    checkpoint('missing actor and object coordinates', [
      probe(0x43, 60, 255, 0x23, 61, 255, 0x03, 62, 255), 'step 1',
    ], { vars: [60, 61, 62] }),
    checkpoint('room and inventory preposition', [
      probe(0x0b, 17, 0, 3, 0x6c, 60, 17, 0, 0x50, 17, 0, 0x6c, 61, 17, 0), 'step 1',
    ], { vars: [60, 61] }),
    checkpoint('room object name through a room change', [
      'var 62 17', probe(0x54, 17, 0, 88, 0, 0xd8, 6, 62, 0),
      'actor 1 2 5 56', 'room 2', 'actor 1 1 21 56', 'room 1', probe(0xd8, 6, 62, 0), 'step 1',
    ]),
    checkpoint('high-bit variable delay, one cycle', [
      'var 60 0', probe(0x1a, 61, 0, 0x80, 0x2b, 61, 0x2c, 60, 42), 'step 1',
    ], { vars: [60], known: {
      reason: 'DOS 0822:5B1E uses an unsigned word. ScummVM promotes the signed immediate before delaying.',
      differences: [{ field: 'variables', port: { 60: 0 }, reference: { 60: 42 } }],
    } }),
    checkpoint('variable delay through a pointer variable', [
      'var 14 60', 'var 60 0', probe(0x2b, 14, 0x2c, 61, 42), 'step 1',
    ], { vars: [61], known: {
      reason: 'DOS 0822:5B1E reads the raw word. ScummVM dereferences variables 14–16 for this opcode.',
      differences: [{ field: 'variables', port: { 61: 0 }, reference: { 61: 42 } }],
    } }),
    checkpoint('unsigned ordered comparison', [
      probe(0x1a, 61, 0xff, 0xff, 0x44, 61, 1, 0, 3, 0, 0x2c, 60, 42), 'step 1',
    ], { vars: [60] }),
    checkpoint('reproducible random opcodes', [
      'seed 12345', probe(0x16, 60, 255, 0x16, 61, 3, 0x16, 62, 0), 'step 1',
    ], { vars: [60, 61, 62], seed: true }),
    checkpoint('actor 7 after the disguise cutscene', [
      'var 245 28', probe(0x27, 88, 1, 0x2d, 7, 4), 'step 1',
    ], { vars: [245], actors: [7], known: {
      reason: "ScummVM's Zak-specific disguise workaround sets variable 245 in putActorInRoom (bug #2285).",
      differences: [{ field: 'variables', port: { 245: 28 }, reference: { 245: 24 } }],
    } }),
  ] },
  { name: 'room 31 entry', setup: [], cases: [
    checkpoint('ocean with actor 5 placed before entry', ['actor 5 31 0 48', 'actor 1 31 8 48', 'room 31', 'step 30'],
      { actors: [1, 5] }),
  ] },
  { name: 'parachute setup', setup: ['actor 1 131 23 52', 'room 131', 'step 60'], cases: [
    checkpoint('parachute script sets up the ocean actors', [probe(0x50, 77, 0), verb(11, 77), 'step 600'], { room: 31, actors: [1, 5] }),
  ] },
  { name: 'airport reservations', independent: true, setup: [
    verb(14, 17), 'step 150', verb(11, 17, 106), 'step 150',
    'actor 1 144 17 56', 'room 144', 'step 1600', verb(11, 18, 194), 'step 100',
  ], cases: [
    checkpoint('confirm San Francisco after the fare quote', ['var 121 663', 'step 4', 'var 121 1', 'step 120'],
      { room: 144, vars: [62, 79, 155] }),
    checkpoint('premature confirmation discards the destination', [
      'var 121 663', 'step 1', 'var 121 1', 'step 4', 'var 121 1', 'step 120',
    ],
      { room: 52, vars: [79, 155] }),
  ] },
];

const playerVerbs = new Map([
  [1, 'Open'], [2, 'Close'], [3, 'Give'], [4, 'Turn on'], [5, 'Turn off'], [6, 'Put on'], [7, 'Take off'],
  [9, 'Push'], [10, 'Pull'], [11, 'Use'], [12, 'Read'], [13, 'Walk to'], [14, 'Pick up'],
]);

function matrixGroup(room) {
  // The first three scenes use their normal setup. Other room numbers allow
  // forced entry experiments, so the report identifies those baselines.
  const apartment = curated[0].cases.slice(0, 7).flatMap((entry) => entry.commands);
  const setup = room === 1 ? [] : room === 2 ? apartment : room === 3 ? [
    ...apartment, verb(1, 112), 'step 250', verb(13, 112), 'step 250',
  ] : [
    `actor 1 ${room} 20 56`, `room ${room}`, 'step 30',
  ];
  const base = readPort([...boot, ...setup]).at(-1);
  assert.equal(base.room, room, 'matrix must start from the requested room');
  const objects = game.room(base.resource).objects.filter(({ id, width, height, name }) =>
    width && height && name.length && (base.objects[id] & 0x2f) === 0x0f);
  const inventory = base.objects.flatMap((state, id) => (state & 15) === base.vars[0] ? [id] : []);
  const name = ({ id, name }) => `${Buffer.from(name).toString('latin1').replace(/@/g, '').trim()} (${id})`;
  const cases = objects.flatMap((object) => [
    ...Array.from(playerVerbs, ([id, action]) => settle(`${action} ${name(object)}`, verb(id, object.id), { actors: [1], vars: [12] })),
    ...inventory.map((id) => settle(`Use inventory ${id} with ${name(object)}`, verb(11, id, object.id), { actors: [1], vars: [12] })),
  ]);
  return { name: `matrix room ${room}${room <= 3 ? '' : ' (forced entry)'}`, setup, cases, independent: true };
}

function compareGroup(group) {
  if (!group.cases.length) return [];
  const commands = [...boot, ...group.setup];
  if (group.independent) commands.push('save');
  const ranges = group.cases.map((entry) => {
    if (group.independent) commands.push('load', 'seed 1');
    const first = commands.length;
    commands.push(...entry.commands);
    return [first, commands.length - 1];
  });
  let reference;
  try {
    reference = readReference(commands);
  } catch (error) {
    const failed = ranges.findIndex(([first, last]) => error.commandIndex >= first && error.commandIndex <= last);
    if (group.independent && failed >= 0) {
      // A native assert can terminate the process. Keep the failing case in
      // the report and run the other cases from fresh copies of the baseline.
      return [
        ...compareGroup({ ...group, cases: group.cases.slice(0, failed) }),
        { group: group.name, name: group.cases[failed].name, error: error.message },
        ...compareGroup({ ...group, cases: group.cases.slice(failed + 1) }),
      ];
    }
    if (failed >= 0) error.message = `${group.cases[failed].name}: ${error.message}`;
    throw error;
  }
  const port = readPort(commands);
  assert.equal(reference[boot.length - 1].room, 1, 'reference boot checkpoint');
  assert.equal(port[boot.length - 1].room, 1, 'port boot checkpoint');
  return group.cases.map(({ name, fields, known, room }, i) => {
    const [first, last] = ranges[i];
    const actual = resultFor(port, first, last, fields);
    const expected = resultFor(reference, first, last, fields);
    const observed = differences(actual, expected);
    if (room !== undefined && actual.room[0] !== room) {
      return { group: group.name, name, differences: observed, error: `Expected room ${room}, reached ${actual.room[0]}` };
    }
    if (!known) return { group: group.name, name, differences: observed };
    try {
      assert.deepEqual(observed, known.differences);
      return { group: group.name, name, differences: observed, known: known.reason };
    } catch {
      return { group: group.name, name, differences: observed, error: `Changed known behavior: ${known.reason}` };
    }
  });
}

const cases = [];
const requestedRooms = args.matrix ? [...new Set(args.matrix.split(',').map(Number))] : [];
assert(requestedRooms.every((room) => Number.isInteger(room) && room > 0 && room < 256), 'Use a comma-separated list of room IDs');
const groups = args.matrix ? requestedRooms.map((room) => () => matrixGroup(room)) : curated.map((group) => () => group);
for (const [index, createGroup] of groups.entries()) {
  let group;
  try {
    group = createGroup();
    cases.push(...compareGroup(group));
  } catch (error) {
    cases.push({ group: group?.name ?? `matrix room ${requestedRooms[index]}`, error: error.message });
  }
}

for (const item of cases) {
  if (item.error) console.log(`ERROR ${item.group}${item.name ? ' / ' + item.name : ''} ${item.error}`);
  else if (item.known) console.log(`KNOWN ${item.group} / ${item.name} ${item.known}`);
  else if (item.differences.length) console.log(`DIFF  ${item.group} / ${item.name} ${JSON.stringify(item.differences)}`);
  else if (!args.matrix) console.log(`MATCH ${item.group} / ${item.name}`);
}
const known = cases.filter((item) => item.known).length;
const unmatched = cases.filter((item) => item.error || (!item.known && item.differences.length)).length;
console.log(`${cases.length - known - unmatched}/${cases.length} match, ${known} documented differences, ${unmatched} unexpected`);
if (args.report) writeFileSync(args.report, JSON.stringify(cases, null, 2) + '\n');
process.exitCode = unmatched ? 1 : 0;
