// PC-speaker sound bytecode and priority queue. Adapted from ScummVM's
// Player_V2Base and Player_V2 (GPL-3.0-or-later), PC speaker and old bundle paths.
import { u16 } from './resources.js';
import { DIVISORS, HULLS, HULL_OFFSETS, MOD_LENGTHS, MOD_OFFSETS, MOD_TABLE, NOTE_LENGTHS } from './speaker-tables.js';

export const SPEAKER_HZ = 236;
const PIT_HZ = 1193000;
// Parameter operands in sound bytecode address these words by their byte offsets.
const TIME = 0, PC = 1, BASE = 2, PITCH_DELTA = 3, PITCH = 4, VOLUME = 5, VOLUME_DELTA = 6,
  TEMPO = 7, GAP = 8, TRANSPOSE = 9, NOTE = 10, HULL = 11, HULL_POS = 12, HULL_TIME = 13,
  MOD = 14, MOD_POS = 15, MOD_STEP = 16, MOD_DEPTH = 17, MOD_PERIOD = 18, TIMER = 23, SOUND_ID = 24;
const blank = () => new Array(25).fill(0);

export class Speaker {
  constructor(game) {
    this.game = game;
    this.state = { current: 0, queued: 0, returnPC: 0, fraction: 0, channels: Array.from({ length: 5 }, blank) };
  }

  resource(id) { return id ? this.game.sound?.(id) : null; }

  begin(id) {
    const data = this.resource(id);
    const s = this.state;
    s.current = id;
    s.returnPC = 0;
    for (let i = 0; i < 4; i++) {
      const channel = s.channels[i] = blank();
      channel[SOUND_ID] = id;
      channel[PC] = data ? u16(data, 6 + i * 2) : 0;
      channel[TIME] = Number(!!channel[PC]);
    }
  }

  next() {
    const id = this.state.queued;
    this.state.queued = 0;
    this.begin(id);
  }

  start(id) {
    const data = this.resource(id);
    if (!data) return;
    const s = this.state;
    const active = this.resource(s.current);
    const queued = this.resource(s.queued);
    let candidate = id, candidateData = data;
    if (!active || active[4] <= data[4]) {
      candidate = s.current;
      candidateData = active;
      this.begin(id);
    }
    if (candidate !== s.current && candidateData?.[5] && (!queued || queued[4] <= candidateData[4])) s.queued = candidate;
  }

  stop(id) {
    if (this.state.queued === id) this.state.queued = 0;
    if (this.state.current === id) this.next();
  }

  stopAll() { this.state.queued = 0; this.begin(0); }

  running(id) { return !!id && (this.state.current === id || this.state.queued === id); }

  get musicTimer() { return this.state.channels[0][TIMER]; }

  commands(origin) {
    const s = this.state;
    const data = this.resource(s.current);
    let channel = origin, pc = origin[PC], opcode;
    let budget = 4096;
    const byte = () => {
      if (pc < 0 || pc >= data.length || --budget < 0) throw new Error('invalid PC-speaker instruction stream');
      return data[pc++];
    };
    const word = () => byte() | (byte() << 8);

    if (pc) {
      commandLoop: for (;;) {
        opcode = byte();
        if (opcode < 0xf8) {
          for (;;) {
            const dest = s.channels[(opcode >> 5) & 3];
            let note, last;
            if (opcode < 0x80) {
              channel[TIME] = ((channel[TEMPO] || 1) * NOTE_LENGTHS[opcode & 31]) & 0xffff;
              note = byte();
              last = note & 0x80;
              note &= 0x7f;
              if (note === 0x7f) break commandLoop;
            } else {
              channel[TIME] = ((opcode & 7) << 8) | byte();
              if (opcode & 0x10) break commandLoop;
              note = byte() & 0x7f;
              last = false;
            }
            dest[TIME] = channel[TIME];
            dest[NOTE] = (dest[TIME] - dest[GAP]) & 0xffff;
            note += (dest[TRANSPOSE] << 16) >> 16;
            while (note < 0) note += 12;
            dest[HULL_POS] = 0;
            dest[HULL_TIME] = 1;
            dest[PITCH] = dest[BASE] = Math.trunc(DIVISORS[note % 12] / 2 ** Math.floor(note / 12));
            if (last) break commandLoop;
            opcode = byte();
          }
        }
        switch (opcode) {
          case 0xf8: channel[HULL] = HULL_OFFSETS[byte() >> 1]; break;
          case 0xf9: {
            const curve = byte() >> 2;
            channel[MOD] = MOD_OFFSETS[curve];
            channel[MOD_PERIOD] = MOD_LENGTHS[curve];
            break;
          }
          case 0xfd:
            channel = s.channels[Math.min(4, Math.floor(word() / 50))];
            // fall through to clear the selected channel
          case 0xfa:
            channel[PC] = 0;
            channel.fill(0, BASE, TEMPO);
            channel.fill(0, GAP, NOTE);
            channel.fill(0, HULL, MOD_PERIOD + 1);
            break;
          case 0xfb: pc = s.returnPC; break;
          case 0xfc: { const target = word(); s.returnPC = pc; pc = target; break; }
          case 0xfe: {
            const parameter = byte() >> 1;
            const offset = (word() << 16) >> 16;
            if (!channel[parameter] || --channel[parameter]) pc += offset;
            break;
          }
          case 0xff: {
            const parameter = byte() >> 1;
            channel[parameter] = word();
            if (parameter === TIME) break commandLoop;
            break;
          }
        }
      }
    }
    origin[PC] = origin[TIME] ? pc : 0;
    if (!s.channels.slice(0, 4).some((c) => c[TIME])) this.next();
  }

  update(channel) {
    channel[VOLUME] = (channel[VOLUME] + channel[VOLUME_DELTA]) & 0xffff;
    channel[BASE] = (channel[BASE] + channel[PITCH_DELTA]) & 0xffff;
    channel[MOD_POS] = channel[MOD_PERIOD] ? (channel[MOD_POS] + channel[MOD_STEP]) % channel[MOD_PERIOD] : 0;
    const modulation = MOD_TABLE[channel[MOD] + (channel[MOD_POS] >> 4)] ?? 0;
    channel[PITCH] = (channel[BASE] + Math.trunc(modulation * channel[MOD_DEPTH] / 256)) & 0xffff;
    if (channel[NOTE] && !--channel[NOTE]) {
      channel[HULL_POS] = 8;
      channel[HULL_TIME] = 1;
    }
    if (!--channel[TIME]) this.commands(channel);
    if (channel[HULL_TIME] && !--channel[HULL_TIME]) {
      for (;;) {
        const at = channel[HULL] + channel[HULL_POS];
        const value = HULLS[at] ?? 0, duration = HULLS[at + 1] ?? 0;
        channel[HULL_POS] += 2;
        if (duration !== -1) {
          channel[VOLUME_DELTA] = value;
          channel[HULL_TIME] = duration;
          break;
        }
        channel[VOLUME] = value;
        if (!value) channel[VOLUME_DELTA] = 0;
      }
    }
  }

  /** Return the PIT divisor for each run of equal-length audio ticks. Zero represents silence. */
  advance(jiffies) {
    const s = this.state, spans = [];
    const total = s.fraction + jiffies * SPEAKER_HZ;
    s.fraction = total % 60;
    for (let i = Math.floor(total / 60); i > 0;) {
      if (!s.current) { spans.push([0, i]); break; }
      for (let ch = 0; ch < 4 && s.current; ch++) {
        const channel = s.channels[ch];
        if (channel[TIME]) this.update(channel);
      }
      const channel = s.channels.slice(0, 4).find((c) => c[TIME] && c[VOLUME]);
      const divisor = channel ? channel[PITCH] || 1 : 0;
      if (spans.at(-1)?.[0] === divisor) spans.at(-1)[1]++;
      else spans.push([divisor, 1]);
      i--;
    }
    return spans;
  }
}

export const speakerFrequency = (divisor) => divisor ? PIT_HZ / divisor : 0;
