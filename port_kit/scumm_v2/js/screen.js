// The whole 320x200 picture of a machine after a cycle.
import { renderFrame } from './render.js';
import { drawInterface } from './ui.js';
import { ROOM_TOP } from './lighting.js';

export const FONT_OFFSET = 0x107f0;                                  // [measured] the 8x8 font in the unpacked executable (file offset)

export function screen(m, font) {
  const pixels = new Uint8Array(320 * 200);
  if (m.drawn) pixels.set(renderFrame(m.world.game, m.drawn).pixels, ROOM_TOP * 320);
  drawInterface(m, font, pixels);
  return pixels;
}
