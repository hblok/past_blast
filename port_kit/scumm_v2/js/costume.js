// SCUMM V2 costumes: cel lookup and drawing. Port of ClassicCostumeLoader / ClassicCostumeRenderer / BaseCostumeRenderer (ScummVM
// engines/scumm costume.cpp, base-costume.cpp, GPL-3-or-later), V2 paths only. The animation state machine is not ported yet.
import { u16 } from './resources.js';
const s16 = (d, o) => (u16(d, o) << 16) >> 16;

export function parseCostume(d) {
  return { d, anims: d[4], mirror: (d[5] & 0x80) !== 0, colour: d[6], commands: u16(d, 7) };
}

/** limb 0..15, code 0..0x77 -> the cel, or null if the offsets do not lead to a plausible one. */
export function cel(c, limb, code) {
  const frames = u16(c.d, 9 + 2 * limb);
  if (frames + 2 * code + 2 > c.d.length) return null;
  const at = u16(c.d, frames + 2 * code);
  if (at + 12 > c.d.length) return null;
  const width = u16(c.d, at), height = u16(c.d, at + 2);
  if (!width || !height || width > 320 || height > 128) return null;
  return { width, height, relX: s16(c.d, at + 4), relY: s16(c.d, at + 6), moveX: s16(c.d, at + 8), moveY: s16(c.d, at + 10), data: at + 12 };
}

/** Every (limb, code) an animation of this costume can show: from the animation definitions (costumeDecodeData). */
export function usedCels(c) {
  const out = new Map(), { d } = c;
  for (let anim = 0; anim <= c.anims; anim++) {
    let r = u16(d, 41 + 2 * anim);
    if (r === 0 || r + 2 > d.length) continue;
    let mask = u16(d, r); r += 2;
    for (let limb = 0; mask & 0xffff && limb < 16; limb++, mask <<= 1) {
      if (!(mask & 0x8000)) continue;
      const start = d[r++];
      if (start === 0xff) continue;
      const last = start + (d[r++] & 0x7f);
      for (let i = start; i <= last && c.commands + i < d.length; i++) {
        const code = d[c.commands + i] & 0x7f;
        if (code < 0x78) out.set(limb * 128 + code, { limb, code });
      }
    }
  }
  return [...out.values()];
}

function placeCel(c, k, actor) {
  const xMove = actor.move[0] + k.relX, yMove = actor.move[1] + k.relY;
  actor.move[0] += k.moveX; actor.move[1] -= k.moveY;
  const step = actor.right || c.mirror ? 1 : -1;
  const x = step > 0 ? actor.x + xMove : actor.x + 7 - xMove;    // [measured] facing left the original mirrors about the 8th pixel of the strip
  return { x, top: actor.y + yMove, step };
}

/** [source] ScummVM ClassicCostumeRenderer records the strips touched by each cel's rectangle for actor picking. */
export function drawsInStrip(c, drawn, strip, height) {
  const actor = { ...drawn, move: [-72, -100] };
  for (const [limb, code] of drawn.cels) {
    const shape = cel(c, limb, code);
    if (!shape) continue;
    const { x, top, step } = placeCel(c, shape, actor);
    if (top > height || top + shape.height < 0) continue;
    const end = x + step * (shape.width - 1);
    const first = Math.trunc(Math.min(x, end) / 8);
    const last = Math.floor((Math.max(x, end) + 2) / 8);
    if (strip >= first && strip <= last) return true;
  }
  return false;
}

/** Calls plot(x, y, colour) for every opaque pixel. actor = {x, y, right, move: [x, y], palette: {index: colour}}; move accumulates over limbs and
 * starts at [-72, -100]; palette = the actor's own colour changes (actorOps), none by default. */
export function drawCel(c, k, actor, plot) {
  const { x, top, step } = placeCel(c, k, actor);
  let px = x;
  let src = k.data, run = 0, colour = 0;
  for (let column = 0; column < k.width; column++, px += step) {
    for (let row = 0; row < k.height; row++, run--) {
      if (run === 0) {
        if (src >= c.d.length) return;
        const b = c.d[src++];
        colour = b >> 4;
        run = b & 15 || c.d[src++];
      }
      if (colour) {
        // [original] 0822:8BCE uses dark grey for all opaque colours except black at index 12.
        const shade = actor.dark ? (colour === 12 ? 0 : 8)
          : (colour === c.colour ? 0 : actor.palette?.[colour] ?? colour);
        plot(px, top + row, shade);
      }
    }
  }
}
