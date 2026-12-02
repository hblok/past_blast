// The parts of the screen that are not the room: the speech line on top; sentence line, verbs and inventory below. Layout after ScummVM's
// V2 verb screen (verbs.cpp initV2MouseOver, drawVerb, redrawV2Inventory; string.cpp drawSentence; GPL-3-or-later).
import { objectName, owned } from './engine.js';

const SHOW = { sentence: 0x20, inventory: 0x40, verbs: 0x80 };
const PREPOSITIONS = ['', 'in', 'with', 'on', 'to'];
const inventoryBox = (i) => ({ x: i % 2 ? 176 : 0, y: 176 + 8 * (i >> 1), width: 144 });
const latin = (bytes) => String.fromCharCode(...bytes);

export function verbAt(m, x, y) {
  return [...m.world.verbs.values()].reverse().find((v) => v.mode === 1 && v.id && x >= v.x * 8 && x < v.x * 8 + 8 * v.name.length && y >= v.y * 8 && y < v.y * 8 + 8);
}
export const inventoryItem = (m, i) => owned(m)[m.world.inventoryOffset + i]?.id ?? 0;
export function scrollInventory(m, direction) {
  const w = m.world;
  if (direction < 0 && w.inventoryOffset >= 2) w.inventoryOffset -= 2;
  if (direction > 0 && w.inventoryOffset + 4 < owned(m).length) w.inventoryOffset += 2;
}

export function inventoryAt(m, x, y) {
  if (x >= 144 && x < 176) {                                         // the arrows
    scrollInventory(m, y < 184 ? -1 : 1);
    return 0;
  }
  for (let i = 0; i < 4; i++) {
    const b = inventoryBox(i);
    if (x >= b.x && x < b.x + b.width && y >= b.y && y < b.y + 8) return inventoryItem(m, i);
  }
  return 0;
}

export function sentenceText(m) {
  const verb = [...m.world.verbs.values()].find((v) => v.id === m.vars[26]);   // VAR_SENTENCE_VERB, _OBJECT1, _OBJECT2, _PREPOSITION
  if (!verb) return '';
  let text = latin(verb.name);
  const [first, second] = [m.vars[27], m.vars[28]];
  if (first) text += ' ' + latin(objectName(m, first));
  const preposition = PREPOSITIONS[m.vars[29]];
  if (preposition) text += ' ' + preposition;
  if (second) text += ' ' + latin(objectName(m, second));
  return text.replaceAll('@', '').slice(0, 40);
}

/** font: 8 bytes per character code, bit 7 leftmost (the table inside the unpacked executable). */
export function drawText(pixels, font, x, y, text, colour) {
  for (const ch of text) {
    const code = typeof ch === 'number' ? ch : ch.charCodeAt(0);
    if (code === 64) continue;                                       // '@' pads names and takes no room
    for (let row = 0; row < 8; row++) for (let bit = 0; bit < 8; bit++) {
      if (font[code * 8 + row] & (0x80 >> bit) && x + bit < 320 && y + row < 200) pixels[(y + row) * 320 + x + bit] = colour;
    }
    x += 8;
  }
}

/** Speech and the verb screen onto a 320x200 picture. */
export function drawInterface(m, font, pixels) {
  const text = m.world.text;
  if (text) for (const [x, y, c, colour] of text.characters) if (y < 16) drawText(pixels, font, x, y, [c], colour);
  const show = m.world.userState, { x: mx, y: my } = m.mouse;
  if (show & SHOW.sentence) drawText(pixels, font, 0, 144, sentenceText(m), my >= 144 && my <= 152 && m.world.cursorOn ? 14 : 13);
  if (show & SHOW.verbs) {
    const over = m.world.cursorOn ? verbAt(m, mx, my) : null;
    for (const v of m.world.verbs.values()) if (v.mode && v.id) drawText(pixels, font, v.x * 8, v.y * 8, latin(v.name), v.mode === 2 ? 8 : v === over ? 14 : 2);
  }
  if (show & SHOW.inventory) {
    const items = owned(m), offset = m.world.inventoryOffset;
    for (let i = 0; i < 4 && items[offset + i]; i++) {
      const b = inventoryBox(i), lit = m.world.cursorOn && mx >= b.x && mx < b.x + b.width && my >= b.y && my < b.y + 8;
      drawText(pixels, font, b.x, b.y, latin(objectName(m, items[offset + i].id)).replaceAll('@', '').slice(0, 18), lit ? 14 : 13);
    }
    if (offset) drawText(pixels, font, 144, 176, [32, 1, 2].map((c) => String.fromCharCode(c)).join(''), 1);
    if (offset + 4 < items.length) drawText(pixels, font, 144, 184, [32, 3, 4].map((c) => String.fromCharCode(c)).join(''), 1);
  }
}
