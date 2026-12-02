// SCUMM V2 room background and mask decoding. Port of GdiV2::prepareDrawBitmap (ScummVM engines/scumm/gfx.cpp, GPL-3-or-later).
// The picture is one run-length stream, column by column. A run byte: bit 7 set = "dither": every pixel repeats the one the previous
// column had in that row (length in bits 0-6); else length in bits 4-6. The colour is the low nibble; length 0 = length in the next byte.
export function decodeImage(data, offset, width, height) {
  const pixels = new Uint8Array(width * height), row = new Uint8Array(height);
  let src = offset, run = 1, colour = 0, dither = false;
  for (let x = 0; x < width; x++) {
    for (let y = 0; y < height; y++) {
      if (--run === 0) {
        const b = data[src++];
        dither = (b & 0x80) !== 0;
        run = dither ? b & 0x7f : b >> 4;
        colour = b & 0x0f;
        if (run === 0) run = data[src++];
      }
      if (!dither) row[y] = colour;
      pixels[y * width + x] = row[y];
    }
  }
  // The mask follows: one byte per 8 pixels, again column by column; a length byte with bit 7 repeats one byte, else copies literals.
  const strips = width >> 3, mask = new Uint8Array(strips * height);
  for (let n = 0; n < strips * height;) {
    let length = data[src++];
    const repeat = (length & 0x80) !== 0;
    length &= 0x7f;
    let b = repeat ? data[src++] : 0;
    for (; length > 0 && n < strips * height; length--, n++) {
      if (!repeat) b = data[src++];
      mask[(n % height) * strips + Math.floor(n / height)] = b;
    }
  }
  return { width, height, pixels, mask, end: src };
}

/** The room picture with every object that is switched on drawn over it (pixels and mask). states: one byte per global object, state in the
 * high nibble (as in 00.LFL); bit 8 = shown. A child shows only while each parent is in the state it asks for. [source] ScummVM drawRoomObjects. */
export function composeRoom(room, states) {
  const img = decodeImage(room.data, room.imageOffset, room.width, room.height);
  const state = (o) => states[o.id] >> 4;
  for (let i = room.objects.length - 1; i >= 0; i--) {
    let o = room.objects[i];
    if (!(state(o) & 8)) continue;
    const target = o;
    while (o.parent) {
      const parent = room.objects[o.parent - 1];
      if ((state(parent) & 8) !== o.parentState) break;
      o = parent;
    }
    if (!o.parent) drawObject(img, room.data, target);
  }
  return img;
}

function drawObject(img, data, o) {
  if (!o.width || !o.height || o.x + o.width > img.width || o.y + o.height > img.height) return;
  const part = decodeImage(data, o.image, o.width, o.height);
  for (let y = 0; y < o.height; y++) {
    img.pixels.set(part.pixels.subarray(y * o.width, (y + 1) * o.width), (o.y + y) * img.width + o.x);
    img.mask.set(part.mask.subarray(y * (o.width >> 3), (y + 1) * (o.width >> 3)), (o.y + y) * (img.width >> 3) + (o.x >> 3));
  }
}

/** Does the room mask hide an actor's pixel at room position (x, y)? One bit per pixel, bit 7 leftmost. */
export const masked = (img, x, y) => (img.mask[y * (img.width >> 3) + (x >> 3)] & (0x80 >> (x & 7))) !== 0;

export const EGA = [[0, 0, 0], [0, 0, 170], [0, 170, 0], [0, 170, 170], [170, 0, 0], [170, 0, 170], [170, 85, 0], [170, 170, 170],
  [85, 85, 85], [85, 85, 255], [85, 255, 85], [85, 255, 255], [255, 85, 85], [255, 85, 255], [255, 255, 85], [255, 255, 255]];
