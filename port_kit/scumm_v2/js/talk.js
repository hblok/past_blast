// Speech: its timing (what scripts can observe: VAR_HAVE_MSG, the character count) and the characters that are on screen.
// After ScummVM actorTalk / CHARSET_1 / handleNextCharsetCode for V2 (GPL-3-or-later).
import { VAR } from './vm.js';
import { startAnim, FRAME } from './anim.js';

const SPEED = 6;                                                     // jiffies per character

/** The speaker's mouth: only an actor of the room that is on screen moves it. */
function mouth(m, frame) {
  const a = m.world.actors[m.vars[VAR.TALK_ACTOR]];
  if (a?.number && a.room === m.world.room && a.frame !== frame) startAnim(m.world, a, frame);
}

export function stopTalk(m) {
  if (m.world.message) { mouth(m, FRAME.talkStop); m.vars[VAR.TALK_ACTOR] = 0xff; }
  m.world.message = null; m.world.text = null; m.talkDelay = 0; m.haveMsg = 0;
}

export function say(m, who, bytes) {
  const speaker = m.world.actors[who];
  if (who !== 0xff && speaker?.room !== m.world.room) return;
  const retained = m.world.message?.keep ? m.world.message : null;
  if (!retained) stopTalk(m);
  const colour = speaker?.number ? speaker.talkColour : m.world.narratorColour;
  m.world.message = { who, bytes, at: 0, keep: !!retained, count: retained?.count ?? 0, colour, x: retained?.x ?? 0, y: retained?.y ?? 0 };
  m.talkDelay = 0;
  m.vars[VAR.TALK_ACTOR] = who;
  m.haveMsg = 0xff;
  m.vars[VAR.HAVE_MSG] = 0xff;
  m.vars[VAR.CHARCOUNT] = 0;
  advance(m);
}

/** Print the next part of the message once the time of the previous one is up. */
export function advance(m) {
  const msg = m.world.message;
  if (!msg || !m.haveMsg || m.talkDelay) return;
  if (m.haveMsg === 1) { stopTalk(m); return; }
  mouth(m, FRAME.talkStart);
  m.talkDelay = 60;
  if (msg.keep) m.talkDelay += msg.count * SPEED;
  else { msg.count = 0; msg.x = msg.y = 0; m.world.text = { characters: [] }; }
  for (;;) {
    const c = msg.at < msg.bytes.length ? msg.bytes[msg.at++] : 0;
    if (c === 0) { m.haveMsg = 1; msg.keep = false; msg.count = 0; return; }
    if (c === 0xff) {
      const code = msg.bytes[msg.at++];
      if (code === 1) { msg.count = 320; msg.x = 0; msg.y += 8; continue; }      // new line
      if (code === 2) { m.haveMsg = 0; msg.keep = true; return; }
      if (code === 3) { m.haveMsg = 0xff; msg.keep = false; msg.count = 0; return; }
      if (code > 3) msg.at += 2;
      continue;
    }
    if (msg.x >= 320) { msg.x = 0; msg.y += 8; }
    m.world.text.characters.push([msg.x, msg.y, c, msg.colour]);
    msg.x += 8;
    msg.count++;
    m.talkDelay += SPEED;
    m.vars[VAR.CHARCOUNT]++;
  }
}
