// A machine booted like the recordings of the original (`--startup boot`, no input). Two things come from the original's first frame
// instead of being computed: the machine speed variable and where the mouse rests.
import { readFileSync } from 'node:fs';
import { gunzipSync } from 'node:zlib';
import { Machine, VAR } from './js/vm.js';

export const recording = () => gunzipSync(readFileSync(new URL('../harness/games/zak_mckracken/fixtures/boot_vm.jsonl.gz', import.meta.url))).toString().trim().split('\n').map(JSON.parse);

export function bootMachine(game, frames = recording()) {
  const m = new Machine(game);
  m.vars[VAR.MACHINE_SPEED] = frames[0].vars[VAR.MACHINE_SPEED];
  m.vars[VAR.MOUSE_Y] = frames[0].vars[VAR.MOUSE_Y];
  // the screen pixel that gives the recorded pointer variables (camera still at the left edge then)
  m.mouse = { x: frames[1].vars[VAR.MOUSE_X] * 8, y: 16 + frames[1].vars[VAR.MOUSE_Y] * 2 };
  m.boot();
  return m;
}
