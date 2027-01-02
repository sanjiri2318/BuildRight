import type { Side, View } from "../api/types";
import { type Box, carve, isCourtyard, skylights } from "./buildScene";
import type { Move } from "./real";
import { dress } from "./dress";
import { garden } from "./garden";
import { character } from "./looks";
import { surface } from "./materials";
import { pipe, plate, rod } from "./shapes";
import { towers } from "./temple";
import type { BufferGeometry } from "three";

/** A place to walk on that is not a box in the plan: a strip of a ramp, or a turning tread. */
export interface Tread { x0: number; x1: number; z0: number; z1: number; high: number; corners?: [number, number][] }

/** What a finished house has outside. The terrace, its parapet, the stairs outside and the plinth come from the plan.
 *  Everything else, such as sunshades, compound wall, gate, pergola and plants, is only for looks. It stays inside the plot and never changes the plan. */
export interface Exterior { boxes: Box[]; garden: Exterior["shapes"]; shapes: { kind: Box["kind"]; shape: BufferGeometry; floor: number; deck?: boolean }[]; treads: Tread[]; plate: { at: [number, number, number]; side: Side } | null; gates: { boxes: Box[]; move: Move }[]; curtains: Box[]; plants: { x: number; z: number; size: number; tree: boolean; flower?: boolean; round?: boolean }[]; blocks: Box[]; lamps: [number, number, number][]; tank: { at: [number, number, number]; r: number; h: number } | null }

/** The ground floor stands on a plinth of 450 mm, as in the rules. Heights here are measured from the ground floor. */
export const GROUND = -0.45;
const EDGE = 0.115, COMPOUND = GROUND + 1.5;
type Span = [number, number];

/** What is left of a span after cutting others out of it. */
export function without([a, b]: Span, cuts: Span[]): Span[] {
  let left: Span[] = [[a, b]];
  for (const [p, q] of cuts) left = left.flatMap(([s, e]) => (q <= s || p >= e ? [[s, e]] : [[s, p], [q, e]]) as Span[]).filter(([s, e]) => e - s > 0.02);
  return left;
}

export function buildExterior(view: View): Exterior {
  const { plan, drawing, interior } = view, FH = drawing.floor_height, W = plan.plot.width_m, D = plan.plot.depth_m, road = plan.plot.road_sides[0];
  const boxes: Box[] = [], curtains: Box[] = [], hung: Exterior["gates"] = [], shapes: Exterior["shapes"] = [], treads: Tread[] = [], terrace = plan.terrace, up = terrace?.outside ?? null, roof = plan.floors;
  const shape = (kind: Box["kind"], g: BufferGeometry, x: number, y: number, low: number, floor = 0) => shapes.push({ kind, shape: g.translate(x - W / 2, low, D / 2 - y), floor });
  /** A box beside one side of a rectangle: from..to along the side, out metres outwards from its face (negative goes inwards). */
  const beside = ([x, y, w, h]: number[], side: Side, from: number, to: number, a: number, b: number, low: number, high: number, floor: number, kind: Box["kind"]) => {
    const [n, m] = a < b ? [a, b] : [b, a];
    const r = { N: [from, y + h + n, to - from, m - n], S: [from, y - m, to - from, m - n], E: [x + w + n, from, m - n, to - from], W: [x - m, from, m - n, to - from] }[side];
    boxes.push({ at: [r[0] + r[2] / 2 - W / 2, floor * FH + (low + high) / 2, D / 2 - r[1] - r[3] / 2], size: [r[2], high - low, r[3]], kind, floor });
  };
  const walls = new Map([...plan.windows, ...plan.doors.filter((d) => !d.to)].map((o) => [o.id, o.wall]));
  const sides: Side[] = ["N", "S", "E", "W"], flat = (s: Side) => s === "N" || s === "S";
  const span = (r: number[], s: Side): Span => (flat(s) ? [r[0], r[0] + r[2]] : [r[1], r[1] + r[3]]);
  const face = (r: number[], s: Side) => ({ N: r[1] + r[3], S: r[1], E: r[0] + r[2], W: r[0] })[s];
  const room = (r: number[], s: Side) => ({ N: D - r[1] - r[3], S: r[1], E: W - r[0] - r[2], W: r[0] })[s];      // from this face to the edge of the plot

  /** The edge of a flat roof, in the chosen kind towards the street and as a wall elsewhere. */
  const edge = (r: number[], s: Side, p: number, q: number, a: number, b: number, high: number, f: number, street: boolean) => {
    const from = boxes.length, kind = interior?.finish.railing ?? "glass", n = Math.max(1, Math.round((q - p) / 1.3)), base = kind === "steel" ? 0.12 : 0.3, posts = (k: number) => p + ((q - p - 0.04) * k) / n;
    if (!street || kind === "wall" || q - p < 0.5) {
      beside(r, s, p, q, -EDGE, 0, FH + 0.002, FH + high - 0.06, f, "outer"); beside(r, s, a, b, -EDGE - 0.03, room(r, s) > 0.1 ? 0.04 : 0, FH + high - 0.06, FH + high, f, "trim");
      if (street) beside(r, s, p, q, 0, room(r, s) > 0.1 ? 0.02 : 0, FH + 0.35, FH + 0.5, f, "second");
    } else {
      beside(r, s, p, q, -EDGE, 0, FH + 0.002, FH + base, f, "outer"); beside(r, s, p, q, -EDGE - 0.02, 0.02, FH + base, FH + base + 0.04, f, "trim");
      if (kind === "jali") {                                                                              // a screen of small squares between short pillars
        for (let i = 0; i <= n; i++) beside(r, s, p + ((q - p - 0.12) * i) / n, p + ((q - p - 0.12) * i) / n + 0.12, -EDGE, 0, FH + base + 0.04, FH + high - 0.06, f, "outer");
        const m = Math.round((q - p) / 0.15), rows = Math.round((high - base - 0.1) / 0.15);
        for (let i = 1; i < m; i++) beside(r, s, p + ((q - p) * i) / m - 0.02, p + ((q - p) * i) / m + 0.02, -0.085, -0.03, FH + base + 0.04, FH + high - 0.06, f, "second");
        for (let i = 1; i < rows; i++) { const y = FH + base + 0.04 + ((high - base - 0.1) * i) / rows; beside(r, s, p, q, -0.08, -0.035, y - 0.02, y + 0.02, f, "second"); }
        beside(r, s, p, q, -EDGE - 0.02, 0.02, FH + high - 0.06, FH + high, f, "trim");
      } else {
        for (let i = 0; i <= n; i++) beside(r, s, posts(i), posts(i) + 0.04, -0.085, -0.045, FH + base + 0.04, FH + high - 0.04, f, "steel");
        if (kind === "glass") beside(r, s, p, q, -0.075, -0.055, FH + base + 0.08, FH + high - 0.05, f, "rail");
        else for (let i = 1; i <= 8; i++) { const y = FH + base + 0.04 + ((high - base - 0.08) * i) / 9; beside(r, s, p, q, -0.072, -0.058, y - 0.007, y + 0.007, f, "steel"); }
        beside(r, s, p, q, -0.09, -0.04, FH + high - 0.04, FH + high, f, "steel");
      }
    }
    if (f === roof - 1) for (const x of boxes.slice(from)) x.floor = roof;                                 // seen with the terrace, not with the rooms under it
  };

  // the open sides of balconies and of a sit-out, and everything else that is not wall in an outer wall
  const look = interior?.finish.look ?? "modern", rails = plan.walls.filter((w) => w.rail), flush = (o: { rect: number[]; floor: number }, s: Side) => { const r = drawing.footprints[o.floor]; return !!r && Math.abs(({ N: o.rect[1] + o.rect[3], S: o.rect[1], E: o.rect[0] + o.rect[2], W: o.rect[0] })[s] - face(r, s)) < 0.02; };
  const gaps = (s: Side, f: number) => [...drawing.openings.filter((o) => o.floor === f && walls.get(o.id) === s && flush(o, s)).map((o) => ({ at: span(o.rect, s), low: o.sill, high: o.sill + o.height })),
    ...rails.filter((w) => w.floor === f && (w.along === "x") === flat(s) && flush({ rect: [w.x, w.y, w.w, w.h], floor: f }, s)).map((w) => ({ at: span([w.x, w.y, w.w, w.h], s), low: 0, high: FH - 0.12 }))];
  /** The house as seen from the wall of an opening: a window in a balcony lies further in than the front of the house. */
  const behind = (o: { rect: number[]; floor: number }, s: Side): number[] | null => {
    const r = drawing.footprints[o.floor], [x, y, w, h] = o.rect;
    if (!r || flush(o, s)) return r ?? null;
    return { N: [r[0], r[1], r[2], y + h - r[1]], S: [r[0], y, r[2], r[1] + r[3] - y], E: [r[0], r[1], x + w - r[0], r[3]], W: [x, r[1], r[0] + r[2] - x, r[3]] }[s];
  };

  // a clad strip round the front door, from the ground to above the roof edge
  const main = plan.doors.find((d) => !d.to && d.kind === "door" && d.wall === road && plan.rooms.find((r) => r.id === d.room)?.floor === 0) ?? plan.doors.find((d) => !d.to && d.kind === "open" && d.wall === road) ?? null, top = plan.floors - 1, front = drawing.footprints[0], last = drawing.footprints[top];
  const doorway = main && drawing.openings.find((o) => o.id === main.id);
  let strip: Span | null = null, tower = false;
  const lamps: Exterior["lamps"] = [];
  if (doorway && main?.kind === "door" && ["modern", "tropical", "minimal"].includes(look) && front && last && room(front, road) > 0.5 && Math.abs(face(front, road) - face(last, road)) < 0.01) {
    const [a, b] = span(doorway.rect, road), [p, q] = span(last, road), far = q - b > a - p;
    strip = [Math.max(p, a - (far ? 0.45 : 1.15)), Math.min(q, b + (far ? 1.15 : 0.45))];
    for (let f = 0; f <= top; f++) {
      const cuts = gaps(road, f);
      for (const [s, e] of without(strip, cuts.map((o) => o.at))) beside(last, road, s, e, 0, 0.045, f ? 0 : GROUND, FH, f, "clad");
      for (const o of cuts) {
        const [s, e] = o.at, from = Math.max(s, strip[0]), to = Math.min(e, strip[1]);
        if (to - from < 0.02) continue;
        beside(last, road, from, to, 0, 0.045, o.high, FH, f, "clad");
        if (o.low > 0) beside(last, road, from, to, 0, 0.045, f ? 0 : GROUND, o.low, f, "clad");
      }
    }
    // the strip goes on above the roof edge, unless the stairs outside arrive there
    tower = look === "modern" && !(up && up.wall === road && up.arrive[0] < strip[1] + 0.05 && up.arrive[1] > strip[0] - 0.05);
    if (tower) { beside(last, road, strip[0], strip[1], -0.23, 0.045, FH, FH + 1.75, top, "clad"); beside(last, road, strip[0] - 0.02, strip[1] + 0.02, -0.26, 0.07, FH + 1.75, FH + 1.81, top, "trim"); }
  }
  for (const p of interior?.points ?? []) if (p.kind === "porch") lamps.push([p.x - W / 2, p.floor * FH + p.z, D / 2 - p.y]);

  // roof, parapet and the bands at slab level
  const deck = (f: number, x: number, y: number) => plan.decks?.find((k) => k.door && k.floor === f + 1 && x > k.x - 0.01 && x < k.x + k.w + 0.01 && y > k.y - 0.01 && y < k.y + k.h + 0.01);
  const walls4 = (r: number[], low: number, high: number, floor: number, deck: boolean) => {                   // a low wall round a hole in the roof
    const e = EDGE, [x, y, w, h] = r, from = boxes.length;
    for (const [a, b, c, d] of [[x - e, y - e, w + 2 * e, e], [x - e, y + h, w + 2 * e, e], [x - e, y, e, h], [x + w, y, e, h]]) {
      beside([a, b, c, 0], "N", a, a + c, 0, d, low, high - 0.05, floor - 1, "outer"); beside([a, b, c, 0], "N", a - 0.02, a + c + 0.02, -0.02, d + 0.02, high - 0.05, high, floor - 1, "trim");
    }
    for (const b of boxes.slice(from)) Object.assign(b, { floor, deck });
  };
  for (let f = 0; f <= roof; f++) {
    const r = drawing.footprints[f], above = drawing.footprints[f + 1], open = plan.rooms.filter((q) => isCourtyard(q) && q.floor === f).map((q) => [q.x, q.y, q.w, q.h]), lights = f === roof - 1 ? skylights(view) : [];
    if (!r) continue;
    const [x, y, w, h] = r;
    // only the part with no floor above it, so that the stairs stay open
    const [a, b, c, d] = above ?? [x + w, y, 0, h];
    const bare = [[x, y, a, y + h], [a + c, y, x + w, y + h], [a, y, a + c, b], [a, b + d, a + c, y + h]].filter(([p, q, s, t]) => s - p > 0.002 && t - q > 0.002);
    for (const o of open) for (const [p, q, s, t] of bare) {                                                  // the sky over a courtyard
      const u = Math.max(o[0], p), v = Math.max(o[1], q), m = Math.min(o[0] + o[2], s), n = Math.min(o[1] + o[3], t);
      if (m - u > 0.3 && n - v > 0.3) walls4([u, v, m - u, n - v], FH + 0.002, FH + (f === roof - 1 || (plan.decks ?? []).some((k) => k.door && k.floor === f + 1) ? 1.2 : 0.3), f + 1, f < roof - 1);
    }
    for (const [x0, y0, x1, y1] of bare.flatMap(([p, q, s, t]) => carve([p, q, s - p, t - q], [...open, ...lights])).map(([p, q, s, t]) => [p, q, p + s, q + t])) {
      if (x1 - x0 < 0.01 || y1 - y0 < 0.01) continue;
      const inset = (v: number, edge: number, by: number) => (Math.abs(v - edge) < 0.001 ? v + by : v);
      const used = f >= roof - 1 || !!deck(f, (x0 + x1) / 2, (y0 + y1) / 2), up = f < roof ? f + 1 : f;      // what nobody can walk on is plain roof
      beside([x, y, w, 0], "N", x0, x1, y0 - y, y1 - y, FH - 0.12, FH - 0.004, f, "outer");
      beside([x, y, w, 0], "N", inset(x0, x, EDGE), inset(x1, x + w, -EDGE), inset(y0, y, EDGE) - y, inset(y1, y + h, -EDGE) - y, FH - 0.004, FH + 0.002, f, used ? "terrace" : "outer");
      Object.assign(boxes[boxes.length - 1], { floor: up, deck: f < roof - 1 });
    }
    for (const s of sides) {
      const out = room(r, s) > 0.1;
      if (out && (look === "modern" || look === "tropical")) for (const [a, b] of without(span(r, s), s === road && strip ? [strip] : [])) { beside(r, s, a, b, 0, 0.035, FH - 0.14, FH + 0.02, f, "trim"); beside(r, s, a, b, 0, 0.018, FH - 0.24, FH - 0.14, f, "second"); }
      if (f === roof) { beside(r, s, ...span(r, s), -EDGE, 0, FH + 0.002, FH + 0.12, f, "trim"); continue; }                  // the room over the stairs has only a low edge
      if (f === roof - 1 && terrace) continue;
      const covered: Span[] = above && Math.abs(face(above, s) - face(r, s)) < 0.01 ? [span(above, s)] : [];
      // a stretch ends where one terrace ends and the next, or plain roof, begins
      const own = span(r, s), cuts = (plan.decks ?? []).filter((k) => k.floor === f + 1).flatMap((k) => span([k.x, k.y, k.w, k.h], s)), part = ([p, q]: Span): Span[] => { const at = [p, ...[...new Set(cuts)].filter((v) => v > p + 0.3 && v < q - 0.3).sort((m, n) => m - n), q]; return at.slice(1).map((v, i): Span => [at[i], v]); };
      for (const [a, b] of without(own, covered).flatMap(part)) {
        // so that corners do not overlap. Where the wall meets the floor above it has no corner.
        const ea = !flat(s) && a - own[0] < 0.01 ? EDGE : 0, eb = !flat(s) && own[1] - b < 0.01 ? EDGE : 0, mid = (a + b) / 2, e = 0.05, from = boxes.length, near: [number, number] = flat(s) ? [mid, face(r, s) + (s === "N" ? -e : e)] : [face(r, s) + (s === "E" ? -e : e), mid];
        if (deck(f, ...near)) edge(r, s, a + ea, b - eb, a, b, terrace?.parapet_height ?? 1.2, f, s === road);
        else beside(r, s, a, b, -EDGE, 0, FH + 0.002, FH + 0.12, f, "trim");
        for (const q of boxes.slice(from)) Object.assign(q, { floor: f + 1, deck: true });
      }
    }
  }
  if (terrace) for (const [x, y, w, h] of terrace.parapet) {
    const whole = [terrace.x, terrace.y, terrace.w, terrace.h], s = w > h ? (Math.abs(y - terrace.y) < 0.01 ? "S" : "N") : Math.abs(x - terrace.x) < 0.01 ? "W" : "E", [a, b] = flat(s) ? [x, x + w] : [y, y + h];
    for (const [p, q] of without([a, b], tower && strip && s === road ? [strip] : [])) edge(whole, s, p, q, p, q, terrace.parapet_height, roof - 1, s === road);
  }

  // sunshades over windows and outer doors, and a full frame round the windows in front
  for (const o of drawing.openings) {
    const s = walls.get(o.id), r = s && behind(o, s), open = !!s && flush(o, s);
    if (!s || !r || !["window", "door", "gate"].includes(o.kind)) continue;
    const out = Math.min(o.kind === "window" ? 0.45 : 0.75, room(r, s) - 0.1), [a, b] = span(o.rect, s), top = o.sill + o.height, [p, q] = span(r, s);
    if (open && look !== "traditional" && (look !== "classic" || o.kind !== "window") && out > 0.2 && top + 0.1 < FH - 0.14) beside(r, s, Math.max(p, a - 0.15), Math.min(q, b + 0.15), 0, out, top + 0.03, top + 0.1, o.floor, "trim");
    if (o.kind === "window") {
      const wet = ["bathroom", "kitchen"].includes(plan.rooms.find((q) => q.id === o.room)?.type ?? "");
      const m = (b - a) * 0.2, high = o.sill + o.height;                                                   // curtains
      if (!wet) for (const [c, d] of [[a, a + m], [b - m, b]]) { beside(r, s, c, d, -0.295, -0.265, o.sill - 0.1, high + 0.05, o.floor, "white"); curtains.push(boxes.pop()!); }
      if (open && look === "modern" && s === road && out > 0.2 && a - 0.1 > p && b + 0.1 < q) {
        for (const c of [a - 0.1, b + 0.04]) beside(r, s, c, c + 0.06, 0, out * 0.7, o.sill - 0.1, top + 0.03, o.floor, "trim");
        beside(r, s, a - 0.1, b + 0.1, 0, out * 0.7, o.sill - 0.16, o.sill - 0.1, o.floor, "trim");
      }
    }
  }

  // the rolling shutter of a shop, pulled up, in its box
  for (const o of drawing.openings) {
    const s = walls.get(o.id), r = s && behind(o, s);
    if (!s || !r || o.kind !== "gate" || plan.rooms.find((q) => q.id === o.room)?.style?.use !== "shop") continue;
    const [a, b] = span(o.rect, s), top = o.sill + o.height;
    beside(r, s, a, b, -0.2, -0.02, top - 0.16, top, o.floor, "steel"); beside(r, s, a + 0.03, b - 0.03, -0.1, -0.08, top - 0.45, top - 0.16, o.floor, surface("ribs", "#aeb6ba", 0.4)); beside(r, s, a + 0.03, b - 0.03, -0.11, -0.07, top - 0.49, top - 0.45, o.floor, "iron");
    for (const u of [a, b - 0.04]) beside(r, s, u, u + 0.04, -0.12, -0.06, 0, top - 0.16, o.floor, "steel");
  }

  // compound wall with a gate for the car and one for people
  /** Turns a box into a place to stand on. */
  const tread = ({ at, size }: Box, more = 0) => treads.push({ x0: at[0] - size[0] / 2 - more, x1: at[0] + size[0] / 2 + more, z0: at[2] - size[2] / 2 - more, z1: at[2] + size[2] / 2 + more, high: at[1] + size[1] / 2 });
  const y1 = (r: number[]) => r[1] + r[3];
  if (terrace) for (const b of boxes) if (b.kind === "terrace") tread(b, EDGE + 0.01);       // up to the outer edge, where the steps arrive in the gap of the parapet

  // the plinth, and steps up to each outer door
  if (front) {
    const [x, y, w, h] = front, out = (s: Side) => (room(front, s) > 0.03 ? 0.012 : 0);
    boxes.push({ at: [x + (w + out("E") - out("W")) / 2 - W / 2, (GROUND - 0.004) / 2, D / 2 - y - (h + out("N") - out("S")) / 2], size: [w + out("E") + out("W"), -GROUND - 0.004, h + out("N") + out("S")], kind: "second", floor: 0 });
    for (const o of drawing.openings) {
      const s = walls.get(o.id), d = plan.doors.find((q) => q.id === o.id);
      if (o.floor !== 0 || !s || (d?.kind !== "door" && d?.kind !== "open")) continue;
      const [a, b] = span(o.rect, s), wide = o.id === main?.id ? 0.3 : 0.12, going = Math.min(0.3, Math.max(0.12, (room(front, s) - 0.02) / 2)), [p, q] = span(front, s), from = Math.max(p, a - wide), to = Math.min(q, b + wide);
      for (const [n, top] of [[2, -0.3], [1, -0.15]]) { beside(front, s, from, to, 0, going * n, GROUND, top, 0, "step"); if (o.id === main?.id) beside(front, s, from, to, going * n - 0.03, going * n + 0.012, top - 0.03, top + 0.002, 0, "trim"); }
      if (o.id === main?.id) beside(front, s, a + 0.1, b - 0.1, 0.01, going - 0.04, -0.15, -0.138, 0, "~cloth|#7a4a2c|1");                 // doormat
    }
  }

  // the stairs outside, exactly as they are planned
  if (up) {
    const deep = up.kind === "spiral" ? 0.06 : 0.12;
    for (const [x, y, w, h, top] of up.steps) {
      const rest = w * h > 0.6, low = Math.max(GROUND, top - (rest ? up.riser + 0.02 : up.riser + deep));
      boxes.push({ at: [x + w / 2 - W / 2, (up.kind === "spiral" ? top - 0.03 : (low + top) / 2), D / 2 - y - h / 2], size: [w, up.kind === "spiral" ? 0.06 : top - low, h], kind: up.kind === "spiral" ? "iron" : "step", floor: 0 });
      tread(boxes[boxes.length - 1]);
      if (rest && up.kind !== "spiral" && low > GROUND + 0.4) {                                             // two posts carry the free edge of a landing
        const s = up.wall, e = 0.09, far = { N: y + h - e, S: y + e, E: x + w - e, W: x + e }[s];
        for (const k of flat(s) ? [x + e, x + w - e] : [y + e, y + h - e]) { const [cx, cy] = flat(s) ? [k, far] : [far, k]; boxes.push({ at: [cx - W / 2, (GROUND + low) / 2, D / 2 - cy], size: [0.15, low - GROUND, 0.15], kind: "outer", floor: 0 }); }
      }
    }
    for (const [corners, top] of up.wedges) {
      const g = plate(corners.map(([x, y]) => [x - W / 2, y - D / 2]), 0.045).rotateX(-Math.PI / 2).translate(0, top - 0.045, 0), xs = corners.map((c) => c[0] - W / 2), zs = corners.map((c) => D / 2 - c[1]);
      shapes.push({ kind: "iron", shape: g, floor: 0 });
      treads.push({ x0: Math.min(...xs), x1: Math.max(...xs), z0: Math.min(...zs), z1: Math.max(...zs), high: top, corners: corners.map(([x, y]) => [x - W / 2, D / 2 - y]) });
    }
    if (up.pole) shape("iron", rod(0.05, roof * FH + 1.1 - GROUND, 0.05, 16), up.pole[0], up.pole[1], GROUND);
    for (const [x, y, z, a, b, c] of up.rails) {
      const n = Math.max(1, Math.round(Math.hypot(a - x, b - y) / 0.9));
      for (const high of up.kind === "spiral" ? [0.95] : [0.95, 0.5]) shapes.push({ kind: high > 0.9 ? "steel" : "iron", shape: pipe([[x - W / 2, z + high, D / 2 - y], [a - W / 2, c + high, D / 2 - b]], high > 0.9 ? 0.021 : 0.01, 8), floor: 0 });
      for (let i = 0; i <= n; i++) shape("iron", rod(0.011, 0.95, 0.011, 8), x + ((a - x) * i) / n, y + ((b - y) * i) / n, z + ((c - z) * i) / n);
    }
  }

  /** Whether a spot in the front garden is clear of the stairs outside. */
  const away = (along: number, inwards: number, r: number) => {
    if (!up) return true;
    const [x, y] = { N: [along, D - inwards], S: [along, inwards], E: [W - inwards, along], W: [inwards, along] }[road];
    return x + r < up.x || x - r > up.x + up.w || y + r < up.y || y - r > up.y + up.h;
  };
  const plot = [0, 0, W, D], house = drawing.footprints[0];
  const plants: Exterior["plants"] = [];
  if (house) {
    const ways: Span[] = drawing.openings.filter((o) => o.floor === 0 && walls.get(o.id) === road && o.kind !== "window")
      .map((o): Span => { const [a, b] = span(o.rect, road); return [a - 0.1, b + 0.1]; }).sort((a, b) => a[0] - b[0]);
    const L = flat(road) ? W : D, gap = room(house, road), gates: Span[] = [];
    for (const g of ways.length ? ways : [[L / 2 - 0.6, L / 2 + 0.6] as Span]) {
      const last = gates[gates.length - 1];
      if (last && g[0] - last[1] < 0.7) last[1] = Math.max(last[1], g[1]); else gates.push([Math.max(0.35, g[0]), Math.min(L - 0.35, g[1])]);
    }
    for (const s of sides) {
      const cuts = s === road ? gates : room(house, s) < 0.15 ? [span(house, s)] : [], [p, q] = span(plot, s), inset = flat(s) ? 0 : EDGE;
      if (s === road && gap < 0.5) continue;
      for (const [a, b] of without([p + inset, q - inset], cuts)) {
        beside(plot, s, a, b, -EDGE, 0, GROUND, COMPOUND, 0, "outer"); if (s === road) beside(plot, s, a, b, 0, 0.012, GROUND + 0.3, GROUND + 0.45, 0, "second");
        beside(plot, s, a, b, -EDGE - 0.03, 0, COMPOUND, COMPOUND + 0.05, 0, "trim");
      }
    }
    /** A path to a door, or a ramp up to the car. */
    const cars = drawing.openings.filter((o) => o.floor === 0 && o.kind === "gate" && walls.get(o.id) === road).map((o) => span(o.rect, road));
    for (const [a, b] of ways) {
      const car = cars.find(([p, q]) => p >= a - 0.11 && q <= b + 0.11);
      if (!car) { if (gap > 0.7) beside(house, road, a, b, 0, gap, GROUND, GROUND + 0.03, 0, "paver"); continue; }
      const long = Math.min(Math.max(gap - 0.1, 0.5), 3.2), n = Math.ceil(long / 0.1);
      if (gap - long > 0.05) beside(house, road, a, b, long, gap, GROUND, GROUND + 0.03, 0, "paver");
      const side = plate([[0, GROUND], [long, GROUND], [long, GROUND + 0.03], [0, -0.004]], b - a), [ox, oy] = { N: [a, y1(house)], S: [b, house[1]], E: [house[0] + house[2], b], W: [house[0], a] }[road];
      // the side view runs away from the house, and its thickness runs along the wall
      shape("paver", side.rotateY({ N: Math.PI / 2, S: -Math.PI / 2, E: 0, W: Math.PI }[road]), ox, oy, 0);
      for (let i = 0; i < n; i++) { beside(house, road, a, b, (long * i) / n, (long * (i + 1)) / n, GROUND, GROUND + (0.45 * (n - i)) / n, 0, "paver"); tread(boxes.pop()!); }
    }
    if (gap >= 0.5) for (const [a, b] of gates) {
      for (const at of [a - 0.3, b]) { beside(plot, road, at, at + 0.3, -0.3, 0, GROUND, GROUND + 1.75, 0, "outer"); beside(plot, road, at - 0.03, at + 0.33, -0.33, 0, GROUND + 1.75, GROUND + 1.81, 0, "trim");
        beside(plot, road, at + 0.07, at + 0.23, -0.23, -0.07, GROUND + 1.81, GROUND + 1.99, 0, "lamp"); const l = boxes[boxes.length - 1].at; lamps.push([l[0], l[1], l[2]]); }
      const leaves: Span[] = b - a > 1.8 ? [[a + 0.03, (a + b) / 2 - 0.015], [(a + b) / 2 + 0.015, b - 0.03]] : [[a + 0.03, b - 0.03]];
      for (const [p, q] of leaves) {
        const from = boxes.length;
        for (const z of [0.05, 0.6, 1.2]) beside(plot, road, p, q, -0.17, -0.13, GROUND + z, GROUND + z + 0.05, 0, "iron");
        const n = Math.max(2, Math.round((q - p) / 0.13));
        for (let i = 0; i <= n; i++) beside(plot, road, p + ((q - p - 0.03) * i) / n, p + ((q - p - 0.03) * i) / n + 0.03, -0.165, -0.135, GROUND + 0.05, GROUND + (i % n ? 1.25 : 1.3), 0, "iron");
        // each leaf hangs on its pillar and opens inwards
        const right = p > (a + b) / 2 - 0.02 && leaves.length > 1, u = right ? q : p, inwards = { N: [0, 1], S: [0, -1], E: [-1, 0], W: [1, 0] }[road], along = (flat(road) ? [1, 0] : [0, -1]).map((k) => (right ? -k : k));
        const [hx, hy] = { N: [u, D - 0.15], S: [u, 0.15], E: [W - 0.15, u], W: [0.15, u] }[road];
        hung.push({ boxes: boxes.splice(from), move: { id: `gate:${hung.length}`, how: "hinge", at: [hx - W / 2, 0, D / 2 - hy], by: 1.45 * Math.sign(along[1] * inwards[0] - along[0] * inwards[1]) } });
      }
    }
    // shrubs along the front wall, and a tree in a corner that is free
    const place = (along: number, inwards: number, size: number, tree: boolean) => {
      const [x, y] = { N: [along, D - inwards], S: [along, inwards], E: [W - inwards, along], W: [inwards, along] }[road];
      plants.push({ x: x - W / 2, z: D / 2 - y, size, tree });
    };
    // the garden as it is planned
    if (drawing.plants.length) drawing.plants.forEach((p, i) => plants.push({ x: p.x - W / 2, z: D / 2 - p.y, size: p.r, tree: p.kind === "tree", flower: p.kind === "flower", round: i % 2 === 1 }));
    const clear = (at: number, r: number) => ways.every(([a, b]) => at + r < a || at - r > b) && gates.every(([a, b]) => at + r < a - 0.3 || at - r > b + 0.3);
    if (gap > 1.4 && !drawing.plants.length) {
      const free = without([0.3, L - 0.3], [...ways, ...gates]).sort((a, b) => b[1] - b[0] - a[1] + a[0])[0];
      if (free && gap > 1.8 && free[1] - free[0] > 1.2 && away(free[1] - 0.55, gap * 0.4, 0.5)) place(free[1] - 0.55, gap * 0.4, 1, true);
      for (let at = 0.5; at < L - 0.4; at += 0.62) if (clear(at, 0.28) && away(at, 0.48, 0.45)) place(at, 0.48, 0.34 + 0.06 * Math.sin(at * 7), false);
      const [p, q] = span(house, road);
      for (let at = p + 0.4; at < q - 0.3; at += 0.52) if (ways.every(([a, b]) => at + 0.62 < a || at - 0.62 > b) && away(at, gap - 0.36, 0.4)) place(at, gap - 0.36, 0.3 + 0.05 * Math.sin(at * 5), false);
    }
  }

  const green = garden(view), blocks = green.blocks, holy = towers(view);
  treads.push(...green.treads); shapes.push(...green.shapes, ...holy.shapes); blocks.push(...holy.blocks); lamps.push(...green.lamps);
  const ground = drawing.yard.filter((f) => !f.floor);
  for (const f of ground) if (f.kind === "tree") plants.push({ x: f.rect[0] + f.rect[2] / 2 - W / 2, z: D / 2 - f.rect[1] - f.rect[3] / 2, size: 0.95, tree: true, round: true });
  const over = (p: { x: number; z: number; size: number }) => ground.some(({ kind, rect: [x, y, w, h] }) => kind !== "tree" && p.x + W / 2 > x - p.size && p.x + W / 2 < x + w + p.size && D / 2 - p.z > y - p.size && D / 2 - p.z < y + h + p.size);
  if (!drawing.plants.length) plants.splice(0, plants.length, ...plants.filter((p) => !over(p)));
  character(view, { shapes, blocks, road, main: doorway ?? null, strip, beside, span, face, room, gaps });
  const at = interior?.tank, h = 1.15, r = interior ? Math.sqrt(interior.tank_litres / 1000 / (Math.PI * h)) : 0, floor = at && at[2] >= roof ? roof + 1 : roof;   // on the terrace, or on the room over the stairs
  const tank: Exterior["tank"] = at ? { at: [at[0] - W / 2, floor * FH + 0.3 + h / 2, D / 2 - at[1]], r, h } : null;
  if (at) for (const dx of [-0.6, 0.45]) boxes.push({ at: [at[0] + (dx + 0.075) * r * 1.2 - W / 2, floor * FH + 0.15, D / 2 - at[1]], size: [0.15, 0.3, r * 1.9], kind: "trim", floor: roof });
  const named = dress(view, { boxes, shapes, beside, shape, span, room, walls, tank, road, behind, main: main?.kind === "door" && doorway ? doorway : null });
  return { boxes, garden: green.shapes, shapes, treads, plate: named, gates: hung, curtains, plants, tank, lamps, blocks };
}
