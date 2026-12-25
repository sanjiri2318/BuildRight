/** Changes to the rooms found in a drawing. The rooms always fill the house, so every change keeps them edge to edge. */
import type { Box, Point } from "./read";
import { join } from "./read";

export type DrawnKind = "hall" | "bedroom" | "kitchen" | "dining" | "bathroom" | "parking" | "pooja" | "stair" | "passage" | "store" | "utility" | "sitout" | "balcony" | "study";
export const KINDS: DrawnKind[] = ["hall", "bedroom", "kitchen", "dining", "bathroom", "pooja", "study", "store", "utility", "sitout", "balcony", "passage", "stair", "parking"];
/** across and down are the clear sizes the user knows, in metres. */
export interface DrawnRoom { box: Box; kind: DrawnKind; label: string; across: number | null; down: number | null; spaces: number }

const E = 1e-4, LEAST = 0.05;
export const room = (box: Box, kind: DrawnKind = "bedroom"): DrawnRoom => ({ box, kind, label: "", across: null, down: null, spaces: 1 });

/** Moves one side of a room, with every wall in the same line that hangs together with it. side: 0 left, 1 top, 2 right, 3 bottom. */
export function moveSide(rooms: DrawnRoom[], i: number, side: number, to: number): DrawnRoom[] {
  const p = side % 2, at = rooms[i].box[side], lo = 1 - p, hi = lo + 2;
  if (at < E || at > 1 - E) return rooms;
  const on = rooms.map((r, k) => ({ k, b: r.box, before: Math.abs(r.box[p + 2] - at) < E, after: Math.abs(r.box[p] - at) < E })).filter((r) => r.before || r.after);
  const move = new Set([i]);
  for (let n = 0; n !== move.size;) { n = move.size; for (const a of on) if (!move.has(a.k) && on.some((b) => move.has(b.k) && Math.min(a.b[hi], b.b[hi]) - Math.max(a.b[lo], b.b[lo]) > E)) move.add(a.k); }
  const mine = on.filter((r) => move.has(r.k));
  const least = Math.max(...mine.filter((r) => r.before).map((r) => r.b[p])) + LEAST, most = Math.min(...mine.filter((r) => r.after).map((r) => r.b[p + 2])) - LEAST;
  if (least > most) return rooms;
  const v = Math.min(most, Math.max(least, to));
  return rooms.map((r, k) => { const m = mine.find((x) => x.k === k); if (!m) return r; const box = [...r.box] as Box; box[m.before ? p + 2 : p] = v; return { ...r, box }; });
}

/** Cuts a room in two. The new part gets no size, and the old one loses the size that is no longer true. */
export function split(rooms: DrawnRoom[], i: number, upright: boolean): DrawnRoom[] {
  const r = rooms[i], [a, b, c, d] = r.box, x = (a + c) / 2, y = (b + d) / 2;
  if ((upright ? c - a : d - b) < 2 * LEAST) return rooms;
  const [p, q]: Box[] = upright ? [[a, b, x, d], [x, b, c, d]] : [[a, b, c, y], [a, y, c, d]];
  const next = { ...r, box: p, across: upright ? null : r.across, down: upright ? r.down : null };
  return [...rooms.slice(0, i), next, ...rooms.slice(i + 1), room(q, r.kind === "parking" || r.kind === "stair" ? "passage" : r.kind)];
}

/** Neighbours that make one rectangle together with this room. */
export const joinable = (rooms: DrawnRoom[], i: number) => rooms.flatMap((r, k) => (k !== i && rooms[i] && join(rooms[i].box, r.box, E) ? [k] : []));
export function joinRooms(rooms: DrawnRoom[], i: number, k: number): DrawnRoom[] {
  const box = join(rooms[i].box, rooms[k].box, E);
  return box ? rooms.flatMap((r, n) => (n === k ? [] : n === i ? [{ ...r, box, across: null, down: null }] : [r])) : rooms;
}

/** The nearest place on a wall to a point, or null when it is not near one. k is the height of the picture for a width of 1. */
export function onWall(rooms: DrawnRoom[], [x, y]: Point, k: number): Point | null {
  let best: { d: number; at: Point } | null = null;
  const clamp = (v: number, a: number, b: number) => Math.min(b, Math.max(a, v));
  for (const { box: [a, b, c, d] } of rooms) for (const at of [[a, clamp(y, b, d)], [c, clamp(y, b, d)], [clamp(x, a, c), b], [clamp(x, a, c), d]] as Point[]) {
    const dist = Math.hypot(at[0] - x, (at[1] - y) * k);
    if (!best || dist < best.d) best = { d: dist, at };
  }
  return best && best.d < 0.05 ? best.at : null;
}

/** What rooms probably are, from their size and shape. The user checks this. */
export function guess(boxes: Box[], doors: Point[], k: number): DrawnRoom[] {
  const area = (b: Box) => (b[2] - b[0]) * (b[3] - b[1]) * k, mean = boxes.reduce((s, b) => s + area(b), 0) / boxes.length;
  const out = boxes.map((b) => { const w = b[2] - b[0], h = (b[3] - b[1]) * k; return room(b, Math.max(w, h) > 3 * Math.min(w, h) ? "passage" : area(b) < 0.5 * mean ? "bathroom" : "bedroom"); });
  const large = out.filter((r) => r.kind === "bedroom").sort((a, b) => area(b.box) - area(a.box));
  const front = large.find((r) => doors.some(([x, y]) => (x === 0 || x === 1 || y === 0 || y === 1) && x >= r.box[0] - E && x <= r.box[2] + E && y >= r.box[1] - E && y <= r.box[3] + E)) ?? large[0];
  if (front) front.kind = "hall";
  const last = large.filter((r) => r !== front).pop();
  if (last && large.length > 2) last.kind = "kitchen";
  return out;
}
