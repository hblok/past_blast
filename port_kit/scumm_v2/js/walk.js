// Actors walking between the walk boxes of a room, and turning. Port of ScummVM's V2 paths (actor.cpp Actor / Actor_v3 / Actor_v2,
// boxes.cpp; GPL-3-or-later). x in strips, y in 2 pixel steps. Directions: 0 back, 90 right, 180 front, 270 left.
import { oldDirection, setDirection, startAnim, show, hide, FRAME } from './anim.js';

const TURN = 8, LAST_LEG = 2, IN_LEG = 4, NEW_LEG = 1;
const NO_BOX = 0xff;

/** Boxes of a room: offset in header byte 15h; count, 8 bytes per box, then the "next box" matrix (row offsets, then count*count). */
export function parseBoxes(data) {
  const at = data[0x15], count = data[at];
  const boxes = Array.from({ length: count }, (_, i) => {
    const [uy, ly, ulx, urx, llx, lrx, mask, flags] = data.subarray(at + 1 + 8 * i, at + 9 + 8 * i);
    return { ul: [ulx, uy], ur: [urx, uy], ll: [llx, ly], lr: [lrx, ly], mask, flags };
  });
  return { boxes, matrix: data.subarray(at + 1 + 8 * count) };
}
const nextBox = (w, from, to) => {
  if (from === to) return to;
  if (to === NO_BOX) return -1;
  if (from === NO_BOX) return to;
  const n = w.boxes.boxes.length, v = w.boxes.matrix[n + w.boxes.matrix[from] + to];
  return (v << 24) >> 24;
};
const cdiv = (a, b) => Math.trunc(a / b);

function closestOnLine([sx, sy], [ex, ey], px, py) {
  const dx = ex - sx, dy = ey - sy;
  let x, y;
  if (ex === sx) { x = sx; y = py; } else if (ey === sy) { x = px; y = sy; } else {
    const dist = dx * dx + dy * dy;
    if (Math.abs(dx) > Math.abs(dy)) {
      const a = cdiv(sx * dy, dx), b = cdiv(px * dx, dy), c = cdiv((a + b - sy + py) * dy * dx, dist);
      x = c; y = cdiv(c * dy, dx) - a + sy;
    } else {
      const a = cdiv(sy * dx, dy), b = cdiv(py * dy, dx), c = cdiv((a + b - sx + px) * dy * dx, dist);
      x = cdiv(c * dx, dy) - a + sx; y = c;
    }
  }
  const [v, lo, hi, d] = Math.abs(dy) < Math.abs(dx) ? [x, sx, ex, dx] : [y, sy, ey, dy];
  if (d > 0 ? v < lo : v > lo) return [sx, sy];
  if (d > 0 ? v > hi : v < hi) return [ex, ey];
  return [x, y];
}
function closestOnBox(b, x, y) {
  let best = 0xffffff, out = [x, y];
  for (const [s, e] of [[b.ul, b.ur], [b.ur, b.lr], [b.lr, b.ll], [b.ll, b.ul]]) {
    const p = closestOnLine(s, e, x, y), d = (p[0] - x) ** 2 + (p[1] - y) ** 2;
    if (d < best) { best = d; out = p; }
  }
  return out;
}
/** The point of a box nearest to (x, y) and the original's distance measure (y counts a quarter). */
function nearestInBox(b, x, y) {
  let destX, destY, min, max;
  if (y < b.ul[1]) { destY = b.ul[1]; min = b.ul[0]; max = b.ur[0]; } else if (y >= b.ll[1]) { destY = b.ll[1]; min = b.ll[0]; max = b.lr[0]; } else if (x >= b.ul[0] && x >= b.ll[0] && x < b.ur[0] && x < b.lr[0]) { destY = y; min = max = x; } else {
    destY = y;
    let [ul] = b.ul, [ll] = b.ll, [ur] = b.ur, [lr] = b.lr, top = b.ul[1], bottom = b.ll[1], middle;
    do {                                                              // binary search for the slanted sides, as the original does
      min = (ul + ll) >> 1; max = (ur + lr) >> 1; middle = (top + bottom) >> 1;
      if (middle < y) { top = middle; ul = min; ur = max; } else if (middle > y) { bottom = middle; ll = min; lr = max; }
    } while (middle !== y);
  }
  destX = Math.min(Math.max(x, min), max);
  const dx = Math.abs(x - destX), dy = Math.abs(y - destY) >> 2;
  return { x: destX, y: destY, distance: dx < dy ? (dx >> 1) + dy : (dy >> 1) + dx };
}
// Box flags 80 (invisible) and 40 (locked) bar every actor, except that with bit 20 they bar only the players: the actors numbered from
// variable 42 to variable 43. [source] ScummVM Actor_v2::adjustXYToBeInBox, walkActor, isPlayer.
const bars = (w, a, flags, bit) => (flags & bit) !== 0 && !(flags & 0x20 && !(a.number >= w.vars[42] && a.number <= w.vars[43]));
export const nearestPoint = (w, a, x, y) => nearestBox(w, a, x, y);
function nearestBox(w, a, x, y) {
  let best = { x, y, box: NO_BOX, distance: 0xff };
  const boxes = w.boxes?.boxes ?? [];
  for (let i = boxes.length - 1; i >= 0; i--) {
    const f = boxes[i].flags;
    if (bars(w, a, f, 0x80)) continue;
    const p = nearestInBox(boxes[i], x, y);
    if (p.distance === 0) return { ...p, box: i };
    if (p.distance < best.distance) best = { ...p, box: i };
  }
  return best;
}

const newDirection = (d) => [270, 90, 180, 0][d];
// [source] ScummVM Actor_v2::remapDirection and Actor::updateActorDirection.
const legDirectionByBox = [
  [4, 1, 2, 0, 1, 2, 3, 0],
  [6, 1, 3, 0, 1, 2, 3, 0],
  [7, 0, 3, 0, 1, 2, 3, 0],
  [5, 0, 2, 0, 1, 2, 3, 0],
];
const walkingTurns = [
  [0, 1, 3, 2, 3, 0, 2, 0],
  [0, 1, 3, 2, 1, 3, 1, 2],
  [0, 1, 3, 2, 1, 0, 2, 2],
  [0, 1, 3, 2, 3, 3, 1, 1],
];
const standingTurns = [
  [0, 0, 2, 0, 1, 3, 2, 0],
  [1, 1, 2, 0, 1, 3, 2, 0],
  [2, 1, 2, 0, 1, 3, 2, 0],
  [3, 0, 3, 0, 1, 3, 2, 0],
];
const turnIntermediate = [0, 2, 2, 3, 2, 1, 2, 3, 0, 1, 2, 1, 0, 1, 0, 3];
function turnStep(w, a) {
  const flags = (w.boxes?.boxes[a.walk.box]?.flags ?? 0) & 7;
  const wanted = oldDirection(a.targetFacing);
  const target = a.moving & ~TURN
    ? walkingTurns[wanted][legDirectionByBox[a.walk.facing][flags]]
    : standingTurns[wanted][flags];
  a.targetFacing = newDirection(target);
  return newDirection(turnIntermediate[target | (oldDirection(a.facing) << 2)]);
}
export function turnTo(a, dir) { if (dir >= 0) { a.targetFacing = dir; a.moving |= TURN; } }

/** animateActor: the value packs a chore and a direction: stop, face at once, turn, or (any other) start that animation. */
export function animateActor(w, a, value) {
  const chore = 0x3f - (value >> 2) + 2, dir = newDirection(value & 3);
  if (chore === 2) {
    startAnim(w, a, FRAME.stand);
    a.moving = 0;
  } else if (chore === 3) {
    a.moving &= ~TURN;
    setDirection(w, a, dir);
  } else if (chore === 4) turnTo(a, dir);
  else startAnim(w, a, value >> 2);
}

export const newWalk = () => ({ box: NO_BOX, destX: -1, destY: 0, destBox: NO_BOX, destDir: -1, curBox: NO_BOX, curX: 0, curY: 0, nextX: 0, nextY: 0, xAdd: 0, yAdd: 0, xFrac: 0, yFrac: 0, signX: 0, signY: 0, stepX: 1, threshold: 0, facing: 0 });

function adjustPosition(w, a) {
  const p = nearestBox(w, a, a.x, a.y);
  Object.assign(a, { x: p.x, y: p.y, moving: 0 });
  Object.assign(a.walk, { destBox: p.box, box: p.box, destX: -1 });
  if (p.box !== NO_BOX && w.boxes.boxes[p.box].flags & 7) turnTo(a, a.facing);
}
/** Put an actor somewhere (its room stays): in the current room it appears, or stops and is moved onto the boxes. */
export function place(w, a, x, y) {
  a.x = x; a.y = y;
  if (a.visible && a.room === w.room) {
    if (a.moving) { a.moving = 0; startAnim(w, a, FRAME.stand); }
    adjustPosition(w, a);
  } else if (a.visible) hide(w, a);
  else if (a.room === w.room && w.room) appear(w, a);
}
/** An actor of the current room becomes visible. */
export function appear(w, a) { if (a.visible || !w.room) return; adjustPosition(w, a); show(w, a); a.moving = 0; }

export function startWalk(w, a, x, y, dir) {
  if (a.room !== w.room) { a.x = x; a.y = y; if (dir !== -1) a.facing = dir; return; }
  const p = nearestBox(w, a, x, y);
  if (a.x === p.x && a.y === p.y && (dir === -1 || a.facing === dir)) return;
  Object.assign(a.walk, { destX: p.x, destY: p.y, destBox: p.box, destDir: dir, curBox: a.walk.box });
  a.moving = (a.moving & ~LAST_LEG) | IN_LEG | NEW_LEG;
}

function step(a) {
  const k = a.walk;
  if ((k.xFrac += k.xAdd) >= k.threshold) { if (a.x !== k.nextX) a.x += k.signX * k.stepX; k.xFrac -= k.threshold; }
  if ((k.yFrac += k.yAdd) >= k.threshold) { if (a.y !== k.nextY) a.y += k.signY; k.yFrac -= k.threshold; }
  if (a.x === k.nextX && a.y === k.nextY) a.moving |= IN_LEG;
}
function aim(w, a, x, y) {
  const k = a.walk;
  if (a.x === x && a.y === y) { a.moving |= IN_LEG; return; }
  const dx = x - a.x, dy = y - a.y;
  k.facing = dx >= 0 ? (dy >= 0 ? 1 : 0) : (dy >= 0 ? 2 : 3);
  k.threshold = Math.max(Math.abs(dy), Math.trunc(Math.abs(dx) / k.stepX));
  k.signX = Math.sign(dx); k.signY = Math.sign(dy);
  k.xFrac = k.xAdd = dx ? Math.trunc(dx / (k.signX * k.stepX)) : 0;
  k.yFrac = k.yAdd = Math.abs(dy);
  Object.assign(k, { curX: a.x, curY: a.y, nextX: x, nextY: y });
  a.targetFacing = newDirection(Math.abs(dy) > Math.abs(dx) ? 3 - (dy >= 0 ? 1 : 0) : dx >= 0 ? 1 : 0);
  a.moving &= ~IN_LEG;
  if (a.facing !== a.targetFacing) a.moving |= TURN;
  if (a.frame !== FRAME.walk || a.facing !== a.targetFacing) startAnim(w, a, FRAME.walk);
  if (!(a.moving & TURN)) step(a);
}

/** One cycle of one actor. */
export function walk(w, a) {
  const k = a.walk;
  if (a.moving & TURN) {
    const dir = turnStep(w, a);
    if (a.targetFacing === dir) a.moving &= ~TURN;
    setDirection(w, a, dir);
    return;
  }
  if (!(a.moving & NEW_LEG)) return;
  if (!(a.moving & IN_LEG)) { step(a); return; }
  if (a.moving & LAST_LEG) { a.moving = TURN; startAnim(w, a, FRAME.stand); if (k.destDir !== -1) turnTo(a, k.destDir); return; }
  if (k.curBox !== NO_BOX) k.box = k.curBox;
  let target;
  if (k.box === k.destBox) { target = [k.destX, k.destY]; a.moving |= LAST_LEG; } else {
    const next = nextBox(w, k.box, k.destBox);
    if (next < 0) { a.moving |= LAST_LEG; return; }
    const flags = w.boxes.boxes[next].flags;
    if (bars(w, a, flags, 0x40)) { a.moving |= LAST_LEG; k.destDir = -1; }
    k.curBox = next;
    const near = closestOnBox(w.boxes.boxes[next], a.x, a.y);
    target = closestOnBox(w.boxes.boxes[k.box], near[0], near[1]);
  }
  aim(w, a, target[0], target[1]);
}
