// Loader for the DOS SCUMM V2 files (00.LFL index, one NN.LFL per room, all XOR 0xFF). Layout [source]: ScummVM engines/scumm (resource_v2.cpp, room.cpp), GPL-3;
// [measured] on our data: LESSONS.md 2026-12-01.
export const u16 = (d, o) => d[o] | (d[o + 1] << 8);
const decrypt = (raw) => raw.map((b) => b ^ 0xff);
const name = (n) => String(n).padStart(2, '0') + '.LFL';

/** read(fileName) -> Uint8Array of the raw file. */
export function openGame(read) {
  const index = decrypt(read('00.LFL'));
  if (u16(index, 0) !== 0x0100) throw new Error('00.LFL: not a SCUMM V2 index');
  const objects = u16(index, 2);
  const objectData = index.subarray(4, 4 + objects);              // one byte per global object: owner in the low nibble, state in the high one
  let at = 4 + objects;
  const directory = () => {                                       // count, room numbers u8[count], offsets u16[count]
    const count = index[at++];
    const list = Array.from({ length: count }, (_, i) => ({ room: index[at + i], offset: u16(index, at + count + 2 * i) }));
    at += 3 * count;
    return list;
  };
  const rooms = directory(), costumes = directory(), scripts = directory(), sounds = directory();
  if (at !== index.length) throw new Error(`00.LFL: ${index.length - at} bytes left over`);

  const files = new Map();
  const file = (n) => {
    if (!files.has(n)) files.set(n, decrypt(read(name(n))));
    return files.get(n);
  };
  /** A global script: u16 size (header included), 2 bytes, bytecode. Null if the slot is empty. */
  const script = (n) => {
    const e = scripts[n];
    if (!e || e.offset === 0xffff || e.room === 0) return null;
    const d = file(e.room);
    return d.subarray(e.offset + 4, e.offset + u16(d, e.offset));
  };
  const room = (n) => {
    const d = file(n);
    const count = d[20];
    // header is 28 bytes, then u16 image offsets[count], u16 code offsets[count]; the object record is at its code offset
    const objects = Array.from({ length: count }, (_, i) => {
      const image = u16(d, 28 + 2 * i), at = u16(d, 28 + 2 * count + 2 * i);
      let end = at + d[at + 14];
      while (d[at + 14] && d[end]) end++;
      return { id: u16(d, at + 4), x: d[at + 7] * 8, y: (d[at + 8] & 0x7f) * 8, parentState: d[at + 8] & 0x80 ? 8 : 0, width: d[at + 9] * 8, parent: d[at + 10], height: d[at + 13] & 0xf8, image, code: at,
        walkX: d[at + 11], walkY: (d[at + 12] & 0x1f) * 4, preposition: d[at + 12] >> 5, direction: [270, 90, 180, 0][d[at + 13] & 3], name: Array.from(d.subarray(at + d[at + 14], end)), data: d };
    });
    return { data: d, width: u16(d, 4), height: u16(d, 6), imageOffset: u16(d, 0x0a), objects, exit: u16(d, 0x18), entry: u16(d, 0x1a) };
  };
  // Costumes and sounds include their size word and resource header.
  const resource = (entries, n) => {
    const e = entries[n];
    if (!e || e.offset === 0xffff || e.room === 0) return null;
    const d = file(e.room);
    return d.subarray(e.offset, e.offset + u16(d, e.offset));
  };
  const costume = (n) => resource(costumes, n);
  const sound = (n) => resource(sounds, n);
  return { objectData, rooms, costumes, scripts, sounds, file, room, script, costume, sound };
}
