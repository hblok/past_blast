// One game picture: room and objects, then the actors in the given order. A description comes from the machine (Machine.draw) or from the
// fit: {room, left (pixels), actors: [{costume, x, y, right, palette, behindMask, cels: [[limb, code]]}]}, optionally the object states and
// positions and the room's changed colours; x/y of an actor are screen pixels of the room area.
import { composeRoom, masked } from './gfx.js';
import { parseCostume, cel, drawCel } from './costume.js';
import { ACTOR_COLOURS, FLASHLIGHT, ROOM_LIGHTS } from './lighting.js';

// [source] ScummVM gfx.cpp v2FwdCurveData / v2BkwdCurveData, expanded to pixels.
const LEFT_CORNERS = [8, 5, 4, 3, 2, 1, 1, 0];
const RIGHT_CORNERS = [8, 6, 4, 4, 2, 2, 2, 0];
const clamp = (n, limit) => Math.min(Math.max(n, 0), limit);

function flashlightWindow({ xStrips, yStrips, x, y }, width, height) {
  const w = Math.min(xStrips * 8, width), h = Math.min(yStrips * 8, height);
  // [original] 0822:A1A7 halves the width in whole strips, keeping odd-width beams strip-aligned.
  const halfWidth = (w >> 4) * 8;
  return { x: clamp((x & ~7) - halfWidth, width - w), y: clamp((y & ~1) - (h >> 1), height - h), w, h };
}

function drawBackground(out, background, left, width, colours, lights, flashlight) {
  const { height } = background;
  const lit = lights & ROOM_LIGHTS;
  if (!lit && (!(lights & FLASHLIGHT) || !flashlight)) return;
  const area = lit ? { x: 0, y: 0, w: width, h: height } : flashlightWindow(flashlight, width, height);
  const remap = Object.keys(colours).length > 0;
  for (let row = 0; row < area.h; row++) {
    const corner = lit ? 8 : Math.min(row, area.h - row - 1);
    const from = area.x + (LEFT_CORNERS[corner] ?? 0);
    const to = area.x + area.w - (RIGHT_CORNERS[corner] ?? 0);
    if (from >= to) continue;
    const y = area.y + row;
    const source = y * background.width + left, target = y * width;
    if (!remap) out.set(background.pixels.subarray(source + from, source + to), target + from);
    else for (let x = from; x < to; x++) {
      const colour = background.pixels[source + x];
      out[target + x] = colours[colour] ?? colour;
    }
  }
}

export function renderFrame(game, { room, left, actors, states = game.objectData, objects, colours = {}, lights = ROOM_LIGHTS | ACTOR_COLOURS, flashlight }, width = 320) {
  const data = game.room(room);
  const background = composeRoom(objects ? { ...data, objects } : data, states);
  const height = background.height, out = new Uint8Array(width * height);
  drawBackground(out, background, left, width, colours, lights, flashlight);
  for (const a of actors) {
    const c = parseCostume(game.costume(a.costume));
    const actor = { x: a.x, y: a.y, right: a.right, palette: a.palette, move: [-72, -100], dark: !(lights & ACTOR_COLOURS) };
    for (const [limb, code] of a.cels) {
      const shape = cel(c, limb, code);
      if (shape) drawCel(c, shape, actor, (x, y, colour) => {
        if (x >= 0 && x < width && y >= 0 && y < height && !(a.behindMask && masked(background, left + x, y))) out[y * width + x] = colour;
      });
    }
  }
  return { width, height, pixels: out };
}
