// Costume animation: which cel every limb of an actor shows. Port of ScummVM ClassicCostumeLoader::costumeDecodeData / increaseAnim and
// the V2 paths of Actor::startAnimActor / setDirection / showActor / hideActor (engines/scumm, GPL-3-or-later).
// w = the world (w.game gives the costumes), a = an actor. A limb's state: current command index (bit 15: stop at the end), start, end,
// and the animation that set it.
import { u16 } from './resources.js';
import { parseCostume } from './costume.js';

export const FRAME = { walk: 0, stand: 1, init: 2, talkStop: 4, talkStart: 5 };
const OFF = 0xffff;
export const oldDirection = (d) => (d >= 71 && d <= 109 ? 1 : d >= 109 && d <= 251 ? 2 : d >= 251 && d <= 289 ? 0 : 3);

export const newPose = () => ({ stopped: 0, sound: 0, limbs: Array.from({ length: 16 }, () => ({ at: OFF, start: OFF, end: OFF, anim: OFF })) });

const costumes = new WeakMap();
export function costumeOf(w, n) {
  let cache = costumes.get(w);
  if (!cache) costumes.set(w, (cache = new Map()));
  if (!cache.has(n)) { const d = n ? w.game.costume(n) : null; cache.set(n, d ? parseCostume(d) : null); }
  return cache.get(n);
}

function decode(w, a, frame) {
  const c = costumeOf(w, a.costume);
  if (!c) return;
  const anim = oldDirection(a.facing) + frame * 4, d = c.d;
  if (anim > c.anims) return;
  let r = u16(d, 41 + 2 * anim);
  if (!r) return;
  let mask = u16(d, r); r += 2;
  for (let i = 0; mask & 0xffff; i++, mask <<= 1) {
    if (!(mask & 0x8000)) continue;
    const start = d[r++], limb = a.pose.limbs[i];
    if (start === 0xff) { Object.assign(limb, { at: OFF, start: 0, anim }); continue; }
    const extra = d[r++], command = d[c.commands + start];
    if (command === 0x7a) a.pose.stopped &= ~(1 << i);
    else if (command === 0x79) a.pose.stopped |= 1 << i;
    else Object.assign(limb, { at: start | (extra & 0x80 ? 0x8000 : 0), start, end: start + (extra & 0x7f), anim });
  }
}

export function startAnim(w, a, frame) {
  if (frame >= 56 && frame <= 60) frame = [FRAME.init, FRAME.walk, FRAME.stand, FRAME.talkStart, FRAME.talkStop][frame - 56];
  if (a.room !== w.room || !a.costume) return;
  // no pose reset for the init animation in V2: with it actors lose limbs (ScummVM Actor::startAnimActor)
  decode(w, a, frame);
  a.frame = frame;
}

export function setDirection(w, a, direction) {
  direction = (direction + 360) % 360;
  if (a.facing === direction) return;
  a.facing = direction;
  if (!a.costume) return;
  for (const limb of a.pose.limbs) {
    let v = limb.anim;
    if (v === OFF) continue;
    if ((v & 3) === oldDirection(direction) && v >> 2 === a.frame) continue;
    v >>= 2;
    a.frame = v;
    decode(w, a, v);
  }
}

/** One animation step of every limb. */
export function animate(w, a) {
  const c = costumeOf(w, a.costume);
  if (!c) return;
  const d = c.d;
  for (const limb of a.pose.limbs) {
    if (limb.at === OFF) continue;
    const stop = limb.at & 0x8000;
    let i = limb.at & 0x7fff;
    const from = i;
    for (let guard = 0; guard < 256; guard++) {
      if (!stop) { if (i++ >= limb.end) i = limb.start; } else if (i !== limb.end) i++;
      const next = d[c.commands + i];
      if (next === 0x7c && limb.start !== limb.end) continue;
      if (next === 0x78) { a.pose.sound++; if (limb.start !== limb.end) continue; }
      break;
    }
    // [measured] a footstep sounds when the animation ARRIVES at a command with bit 7 (cycle 54 of the boot recording)
    if (i !== from && d[c.commands + i] & 0x80) a.pose.sound++;
    limb.at = i | stop;
  }
}

/** The cels an actor shows now, in drawing order: [limb, code]. */
export function cels(w, a) {
  const c = costumeOf(w, a.costume), out = [];
  if (!c) return out;
  a.pose.limbs.forEach((limb, i) => {
    if (limb.at === OFF || a.pose.stopped & (1 << i)) return;
    const code = c.d[c.commands + (limb.at & 0x7fff)] & 0x7f;
    if (code !== 0x7b) out.push([i, code]);
  });
  return out;
}

export function show(w, a) {
  if (!w.room || a.visible) return;
  a.pose = newPose();
  a.visible = true;
  startAnim(w, a, FRAME.stand);
  startAnim(w, a, FRAME.init);
  startAnim(w, a, FRAME.talkStop);
}
export function hide(w, a) {
  if (!a.visible) return;
  if (a.moving) { a.moving = 0; startAnim(w, a, FRAME.stand); }
  a.pose.sound = 0;
  a.visible = false;
}
export function setCostume(w, a, costume) {
  const was = a.visible;
  if (was) hide(w, a);
  a.pose = newPose();
  a.costume = costume;
  a.palette = {};
  if (was) show(w, a);
}
