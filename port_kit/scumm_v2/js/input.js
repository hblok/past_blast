// The player's input: clicks on scene, verbs, sentence line and inventory, and keys; and the queued "sentences" (verb + objects) that the
// sentence script carries out. After ScummVM's V2 paths (verbs.cpp checkExecVerbs, script.cpp runInputScript /
// checkAndRunSentenceScript / abortCutscene; GPL-3-or-later).
import { VAR, RUNNING } from './vm.js';
import { verbAt, inventoryAt, inventoryItem, scrollInventory } from './ui.js';

const AREA = { verb: 1, scene: 2, inventory: 3, key: 4, sentence: 5 };
const INPUT_SCRIPT = 4, SENTENCE_SCRIPT = 2;

function runInput(m, area, value, mode) {
  m.vars[32] = area;                                                 // VAR_CLICK_AREA
  if (area === AREA.verb) m.vars[33] = value;                        // VAR_CLICK_VERB
  if (area === AREA.inventory) m.vars[35] = value;                   // VAR_CLICK_OBJECT
  m.runScript(INPUT_SCRIPT);
}

function keyInput(m, key) {
  const verb = [...m.world.verbs].find(([slot, v]) => v.mode === 1 && 'qwertasdfgzxcvb'.charCodeAt(slot - 1) === key)?.[1];
  if (verb) {
    runInput(m, AREA.verb, verb.id, 1);
    return;
  }
  const letter = String.fromCharCode(key);
  if (letter === 'u' || letter === 'j') {
    scrollInventory(m, letter === 'u' ? -1 : 1);
    return;
  }
  const index = 'iokl'.indexOf(letter);
  if (index >= 0) {
    const id = inventoryItem(m, index);
    if (id) runInput(m, AREA.inventory, id, 0);
  } else runInput(m, AREA.key, key, 1);
}

export const input = {
  /** Escape cuts a scene short, if the scene allows it. */
  beforeScripts(m) {
    // [source] ScummVM V2 processKeyboard stores nonzero key and button events.
    const status = m.key === 27 ? m.vars[VAR.CUTSCENE_KEY] : m.key || (m.click === 1 ? 0x8000 : m.click === 2 ? 0x4000 : 0);
    if (status) m.vars[VAR.KEYPRESS] = status;
    if (m.key !== 27) return;
    m.key = 0;
    const o = m.override;
    if (!o || !m.vars[VAR.CUTSCENE_KEY]) return;
    o.slot.pc = o.pc;
    o.slot.status = RUNNING;
    m.vars[VAR.OVERRIDE] = 1;
    m.override = null;
  },

  afterScripts(m) {
    const { click, key } = m;
    m.click = m.key = 0;
    if (m.world.userPut && click) {
      const { x, y } = m.mouse;
      if (y >= 144 && y <= 152) runInput(m, AREA.sentence, 0, 0);
      else if (y >= 176) {
        const id = inventoryAt(m, x, y);
        if (id) runInput(m, AREA.inventory, id, 0);
      } else {
        const verb = verbAt(m, x, y);
        if (verb) runInput(m, AREA.verb, verb.id, click);
        else if (y >= 16) runInput(m, y < 144 ? AREA.scene : AREA.verb, 0, click);
      }
    } else if (m.world.userPut && key) keyInput(m, key);
    sentence(m);
  },
};

/** The sentence script carries out the newest queued sentence once it is free. */
function sentence(m) {
  const queue = m.world.sentences;
  if (!queue.length || m.isScriptRunning(SENTENCE_SCRIPT)) return;
  const { verb, objectA, objectB } = queue.pop();
  if (objectB && objectB === objectA) return;
  m.vars[8] = verb;                                                  // VAR_ACTIVE_VERB, _OBJECT1, _OBJECT2
  m.vars[9] = objectA;
  m.vars[10] = objectB;
  m.vars[18] = m.hasVerb(objectA, verb) ? 1 : 0;                     // VAR_VERB_ALLOWED
  m.runScript(SENTENCE_SCRIPT);
}
