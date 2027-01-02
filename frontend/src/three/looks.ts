import { BufferGeometry, Float32BufferAttribute } from "three";
import type { Opening, Side, View } from "../api/types";
import type { Box } from "./buildScene";
import type { Exterior } from "./exterior";
import { GROUND, without } from "./exterior";
import { FACE } from "./garden";
import { surface } from "./materials";
import { block, plate, soft, turned } from "./shapes";

type Span = [number, number];
type P = [number, number, number];
export interface Tools {
  shapes: Exterior["shapes"]; blocks: Box[]; road: Side; main: Opening | null; strip: Span | null;
  beside: (r: number[], side: Side, from: number, to: number, a: number, b: number, low: number, high: number, floor: number, kind: Box["kind"]) => void;
  span: (r: number[], s: Side) => Span; face: (r: number[], s: Side) => number; room: (r: number[], s: Side) => number;
  /** Doors, windows and open sides of balconies in one outer wall of a floor. */
  gaps: (s: Side, f: number) => { at: Span; low: number; high: number }[];
}
const SIDES: Side[] = ["N", "S", "E", "W"], flat = (s: Side) => s === "N" || s === "S", NEXT: Record<Side, [Side, Side]> = { N: ["W", "E"], S: ["W", "E"], E: ["S", "N"], W: ["S", "N"] };
const TILES = surface("roof", "#b5532f", 0.72), TEAK = surface("grain", "#8a5a30", 0.55), SOFFIT = surface("slats", "#9a6236", 0.6), WHITE = surface("plaster", "#fbf9f3", 0.7);

/** A flat piece with four corners, given a thickness downwards. */
function panel(c: P[], thick: number): BufferGeometry {
  const low = c.map(([x, y, z]): P => [x, y - thick, z]), faces: P[][] = [[c[0], c[1], c[2], c[3]], [low[3], low[2], low[1], low[0]], ...[0, 1, 2, 3].map((k) => [c[k], low[k], low[(k + 1) % 4], c[(k + 1) % 4]])], at: number[] = [];
  const [a, b, d] = c, up = (b[2] - a[2]) * (d[0] - a[0]) - (b[0] - a[0]) * (d[2] - a[2]) > 0;          // corners may go round either way
  for (const q of faces) for (const k of up ? [0, 1, 2, 0, 2, 3] : [0, 2, 1, 0, 3, 2]) at.push(...q[k]);
  const g = new BufferGeometry();
  g.setAttribute("position", new Float32BufferAttribute(at, 3)); g.computeVertexNormals();
  return g;
}

/** What makes a house traditional, classic, minimal or tropical from outside: roofs, a porch, columns, cornices, screens and creepers. For looks only. */
export function character(view: View, { shapes, blocks, road, main, strip, beside, span, face, room, gaps }: Tools): void {
  const { plan, drawing, interior: fit } = view, look = fit?.finish.look ?? "modern", FH = drawing.floor_height, W = plan.plot.width_m, D = plan.plot.depth_m, top = plan.floors - 1, front = drawing.footprints[0], up = plan.terrace?.outside;
  if (look === "modern" || !front) return;
  const add = (kind: Box["kind"], shape: BufferGeometry, floor: number) => shapes.push({ kind, shape, floor });
  /** A place beside a wall, out metres away from it, in the 3D view. */
  const spot = (r: number[], s: Side, u: number, out: number, y: number): P => { const f = face(r, s); const [x, z] = { N: [u, f + out], S: [u, f - out], E: [f + out, u], W: [f - out, u] }[s]; return [x - W / 2, y, D / 2 - z]; };
  /** A shape with its front, +z, away from the wall. */
  const hang = (r: number[], s: Side, u: number, out: number, y: number, floor: number, kind: Box["kind"], g: BufferGeometry) => add(kind, g.rotateY(FACE[s]).translate(...spot(r, s, u, out, floor * FH + y)), floor);
  const stairs = (s: Side): Span[] => (up?.wall === s ? [flat(s) ? [up.x - 0.05, up.x + up.w + 0.05] : [up.y - 0.05, up.y + up.h + 0.05]] : []);
  /** A roof edge that goes all round a floor and meets itself at the corners. */
  const eaves = (f: number, far: number, inner: number, outer: number, thick: number, kind: Box["kind"], under: Box["kind"], only?: (s: Side) => boolean) => {
    const r = drawing.footprints[f], above = drawing.footprints[f + 1];
    if (!r) return;
    const out = (s: Side) => { const n = Math.min(far, room(r, s) - 0.12); return n < 0.2 || (only && !only(s)) ? 0 : n; };
    for (const s of SIDES) {
      const n = out(s);
      if (!n) continue;
      const own = span(r, s), ground = f < top && above && Math.abs(face(above, s) - face(r, s)) > 0.01;
      for (const [a, b] of without(own, stairs(s))) {
        const [p, q] = NEXT[s].map((k) => out(k)), ea = Math.abs(a - own[0]) < 0.01 ? p : 0, eb = Math.abs(b - own[1]) < 0.01 ? q : 0, z = f * FH, lift = ground ? 0.22 : 0;
        const c: P[] = [spot(r, s, a, 0, z + inner + lift), spot(r, s, b, 0, z + inner + lift), spot(r, s, b + eb, n, z + outer), spot(r, s, a - ea, n, z + outer)];
        add(kind, panel(c, thick), f); add(under, panel(c.map(([x, y, w]): P => [x, y - thick, w]), 0.015), f);
      }
    }
  };
  /** A stretch of the street wall without any opening, on every floor. */
  const blank = (need: number, taken: Span[]): Span | undefined => {
    const last = drawing.footprints[top];
    if (!last || Math.abs(face(last, road) - face(front, road)) > 0.01) return undefined;
    const [p, q] = span(last, road);
    const holy = plan.rooms.filter((r) => r.type === "pooja" && r.style?.look === "temple").map((r): Span => (flat(road) ? [r.x - 0.1, r.x + r.w + 0.1] : [r.y - 0.1, r.y + r.h + 0.1]));      // it has a tower of its own
    return without([p, q], [...taken, ...holy, ...stairs(road), ...Array.from({ length: plan.floors }, (_, f) => gaps(road, f).map((g): Span => [g.at[0] - 0.12, g.at[1] + 0.12])).flat()]).filter(([a, b]) => b - a >= need).sort((a, b) => b[1] - b[0] - a[1] + a[0])[0];
  };
  /** Stone, brick or wood on the lowest part of the walls. */
  const dado = (high: number) => {
    for (const s of SIDES) if (room(front, s) > 0.1) {
      const cuts = gaps(s, 0), tall = cuts.filter((g) => g.low < high), own = span(front, s);
      for (const [a, b] of without(own, [...tall.map((g) => g.at), ...stairs(s)])) { beside(front, s, a, b, 0, 0.035, GROUND, high, 0, "clad"); beside(front, s, a, b, 0, 0.055, high, high + 0.05, 0, "trim"); }
      for (const g of tall) if (g.low > 0.05) beside(front, s, g.at[0], g.at[1], 0, 0.035, GROUND, g.low, 0, "clad");
    }
  };

  // the space for a porch in front of the door, clear of the car, the garden and the stairs outside
  let porch: { a: number; b: number; out: number; posts: boolean } | null = null;
  if (main) {
    const [a, b] = span(main.rect, road), others = gaps(road, 0).filter((g) => g.low < 0.05 && Math.abs(g.at[0] - a) > 0.02).map((g): Span => [g.at[0] - 0.12, g.at[1] + 0.12]), [p, q] = span(front, road), free = without([p, q], [...others, ...stairs(road)]).find(([c, d]) => c < b && d > a);
    if (free) {
      const c = Math.max(free[0], a - 0.75), d = Math.min(free[1], b + 0.75), most = Math.min(1.5, room(front, road) - 0.6);
      const clear = (n: number) => { const [x0, , z0] = spot(front, road, c, 0, 0), [x1, , z1] = spot(front, road, d, n, 0); return !drawing.yard.some(({ floor, rect: [x, y, w, h] }) => !floor && Math.min(x0, x1) < x + w - W / 2 && Math.max(x0, x1) > x - W / 2 && Math.min(z0, z1) < D / 2 - y && Math.max(z0, z1) > D / 2 - y - h); };
      const out = [most, 1.2, 0.9].find((n) => n <= most && n >= 0.8 && clear(n));
      if (out) porch = { a: c, b: d, out, posts: c <= a - 0.28 && d >= b + 0.28 };
    }
  }
  const pillar = (u: number, out: number, high: number, kind: Box["kind"], profile: [number, number][]) => { const [x, , z] = spot(front, road, u, out, 0); add(kind, turned(profile, 22).translate(x, GROUND, z), 0); blocks.push({ at: [x, high / 2, z], size: [0.24, high - GROUND, 0.24], kind: "outer", floor: 0 }); };

  if (look === "traditional") {
    for (let f = 0; f <= top; f++) eaves(f, f === top ? 0.8 : 0.65, f === top ? 0.2 + FH : FH - 0.02, f === top ? FH - 0.24 : FH - 0.36, 0.05, TILES, TEAK);
    for (let f = 0; f <= top; f++) { const r = drawing.footprints[f]; if (r) for (const s of SIDES) { const n = Math.min(f === top ? 0.8 : 0.65, room(r, s) - 0.12) * 0.7; if (n > 0.2) for (const [a, b] of without(span(r, s), stairs(s))) for (let k = 0, m = Math.max(1, Math.round((b - a) / 1.3)); k <= m; k++) hang(r, s, a + 0.06 + ((b - a - 0.12) * k) / m, 0, FH - (f === top ? 0.1 : 0.12), f, TEAK, plate([[0, 0], [n, -0.16], [n, -0.22], [0.05, -0.52], [0, -0.52]], 0.055).translate(0, 0, -0.0275).rotateY(-Math.PI / 2)); } }
    dado(0.75);
    if (porch) {                                                                                             // a gable on two turned pillars
      const { a, b, out, posts } = porch, mid = (a + b) / 2, half = (b - a) / 2 + 0.22, eave = 2.42, rise = Math.min(0.95, half * 0.62), far = out + 0.25;
      for (const k of [-1, 1]) {
        const c: P[] = [spot(front, road, mid, 0, eave + rise), spot(front, road, mid, far, eave + rise), spot(front, road, mid + k * half, far, eave), spot(front, road, mid + k * half, 0, eave)];
        add(TILES, panel(c, 0.05), 0); add(TEAK, panel(c.map(([x, y, z]): P => [x, y - 0.05, z]), 0.02), 0);
      }
      const inner = half - 0.2, h = rise * (inner / half);
      hang(front, road, mid, out, eave - 0.02, 0, SOFFIT, plate([[-inner, 0], [inner, 0], [0, h]], 0.04)); hang(front, road, mid, out + 0.045, eave + h * 0.3, 0, "brass", soft(0.2, 0.2, 0.02, 1, 1, 20));
      beside(front, road, mid - inner, mid + inner, out - 0.06, out + 0.06, eave - 0.14, eave - 0.01, 0, TEAK); for (const u of [mid - inner, mid + inner - 0.1]) beside(front, road, u, u + 0.1, 0, out, eave - 0.14, eave - 0.02, 0, TEAK);
      if (posts) for (const u of [a + 0.1, b - 0.1]) { const n = eave - 0.12 - GROUND; pillar(u, out - 0.02, eave, TEAK, [[0, 0.3], [0.12, 0.3], [0.1, 0.36], [0.085, 0.5], [0.1, 1.0], [0.085, 1.7], [0.07, n - 0.42], [0.1, n - 0.36], [0.08, n - 0.3], [0.13, n - 0.16], [0.14, n - 0.14], [0.14, n], [0, n]]); pillar(u, out - 0.02, eave, "stone", [[0, 0], [0.17, 0], [0.17, 0.1], [0.13, 0.16], [0.14, 0.3], [0, 0.3]]); }
    }
    const head = drawing.footprints[plan.floors], tank = fit?.tank;
    if (head && !(tank && tank[2] >= plan.floors)) {                                                                  // the room over the stairs gets its own tiled roof
      const [x, y, w, h] = head, e = 0.35, z = (plan.floors + 1) * FH, tip = z + 0.12 + Math.min(w, h) * 0.32, long = w > h, n = Math.abs(w - h) / 2;
      const A: P = [x - e - W / 2, z - 0.06, D / 2 - y + e], B: P = [x + w + e - W / 2, z - 0.06, D / 2 - y + e], C: P = [x + w + e - W / 2, z - 0.06, D / 2 - y - h - e], E: P = [x - e - W / 2, z - 0.06, D / 2 - y - h - e], cx = x + w / 2 - W / 2, cz = D / 2 - y - h / 2, F: P = long ? [cx - n, tip, cz] : [cx, tip, cz + n], G: P = long ? [cx + n, tip, cz] : [cx, tip, cz - n];
      for (const c of long ? [[A, B, G, F], [C, E, F, G], [E, A, F, F], [B, C, G, G]] : [[B, C, G, F], [E, A, F, G], [A, B, F, F], [C, E, G, G]]) add(TILES, panel(c as P[], 0.06), plan.floors);
    }
  }

  if (look === "classic") {
    const lines = (r: number[], s: Side, y: number, f: number, steps: [number, number][]) => { let at = y; for (const [n, out] of steps) { if (room(r, s) > out + 0.02) for (const [a, b] of without(span(r, s), stairs(s))) beside(r, s, a - (room(r, NEXT[s][0]) > 0.3 ? out : 0), b + (room(r, NEXT[s][1]) > 0.3 ? out : 0), 0, out, at, at + n, f, "trim"); at += n; } };
    for (let f = 0; f <= top; f++) { const r = drawing.footprints[f]; if (r) for (const s of SIDES) lines(r, s, FH - 0.3, f, f === top ? [[0.07, 0.07], [0.07, 0.13], [0.08, 0.2], [0.1, 0.28], [0.05, 0.32]] : [[0.07, 0.05], [0.09, 0.1], [0.06, 0.13]]); }
    dado(0.6);
    for (let f = 0; f <= top; f++) {                                                                       // larger stones at the corners
      const r = drawing.footprints[f];
      if (r) for (const s of SIDES) for (const end of [0, 1]) {
        const side = NEXT[s][end], e = span(r, s)[end], from = f ? 0 : 0.66, n = Math.floor((FH - 0.32 - from) / 0.3);
        if (room(r, s) < 0.1 || room(r, side) < 0.1 || gaps(s, f).some((g) => Math.abs(g.at[end] - e) < 0.5)) continue;
        for (let k = 0; k < n; k++) { const long = (k + (flat(s) ? 0 : 1)) % 2 ? 0.42 : 0.26; beside(r, s, end ? e - long : e - 0.028, end ? e + 0.028 : e + long, 0, 0.028, from + k * 0.3 + 0.012, from + k * 0.3 + 0.288, f, WHITE); }
      }
    }
    for (const o of drawing.openings) {                                                                   // a frame and a small gable for each window
      if (o.kind !== "window") continue;
      const s = plan.windows.find((w) => w.id === o.id)?.wall, r = drawing.footprints[o.floor];
      if (!s || !r || room(r, s) < 0.15 || !gaps(s, o.floor).some((g) => Math.abs(g.at[0] - span(o.rect, s)[0]) < 0.01)) continue;
      const [a, b] = span(o.rect, s), t = o.sill + o.height, wide = (b - a) / 2 + 0.16;
      for (const c of [a - 0.1, b]) beside(r, s, c, c + 0.1, 0, 0.05, o.sill, t, o.floor, WHITE); beside(r, s, a - 0.14, b + 0.14, 0, 0.09, o.sill - 0.09, o.sill, o.floor, WHITE); beside(r, s, a - 0.14, b + 0.14, 0, 0.09, t, t + 0.09, o.floor, WHITE);
      hang(r, s, (a + b) / 2, 0, t + 0.09, o.floor, WHITE, plate([[-wide, 0], [wide, 0], [0, Math.min(0.34, wide * 0.42)]], 0.075));
    }
    const t = plan.terrace;
    if (t) for (const x of [t.x + 0.08, t.x + t.w - 0.08]) for (const y of [t.y + 0.08, t.y + t.h - 0.08]) if (!drawing.footprints[plan.floors]?.length || !(x > drawing.footprints[plan.floors][0] - 0.1 && x < drawing.footprints[plan.floors][0] + drawing.footprints[plan.floors][2] + 0.1 && y > drawing.footprints[plan.floors][1] - 0.1 && y < drawing.footprints[plan.floors][1] + drawing.footprints[plan.floors][3] + 0.1)) add(WHITE, turned([[0, 0], [0.13, 0], [0.13, 0.05], [0.06, 0.09], [0.13, 0.2], [0.15, 0.3], [0.1, 0.4], [0.03, 0.45], [0, 0.52]], 20).translate(x - W / 2, plan.floors * FH + t.parapet_height, D / 2 - y), plan.floors);
    if (porch) {                                                                                             // columns with a gable, as on a temple front
      const { a, b, out, posts } = porch, mid = (a + b) / 2, half = (b - a) / 2 + 0.12, low = 2.45, n = low - GROUND;
      beside(front, road, mid - half, mid + half, 0, out + 0.12, low, low + 0.16, 0, WHITE); beside(front, road, mid - half - 0.05, mid + half + 0.05, 0, out + 0.18, low + 0.16, low + 0.24, 0, "trim");
      const rise = Math.min(0.62, half * 0.42); hang(front, road, mid, out + 0.02, low + 0.24, 0, WHITE, plate([[-half, 0], [half, 0], [0, rise]], 0.08)); hang(front, road, mid, 0, low + 0.24, 0, "trim", plate([[-half - 0.06, 0], [half + 0.06, 0], [0, rise + 0.05]], out + 0.02));
      hang(front, road, mid, out + 0.1, low + 0.24 + rise * 0.18, 0, "trim", soft(0.24, 0.24, 0.03, 1, 1, 20));
      if (posts) for (const u of [a + 0.06, b - 0.06]) pillar(u, out - 0.02, low, WHITE, [[0, 0], [0.19, 0], [0.19, 0.1], [0.15, 0.13], [0.17, 0.17], [0.125, 0.22], [0.13, n * 0.4], [0.105, n - 0.24], [0.13, n - 0.22], [0.11, n - 0.18], [0.17, n - 0.1], [0.18, n], [0, n]]);
    }
  }

  if (look === "minimal") {
    eaves(top, 0.55, FH + 0.05, FH + 0.05, 0.13, WHITE, "trim");
    const free = blank(0.75, [...(strip ? [strip] : []), ...(porch ? [[porch.a, porch.b] as Span] : [])]);
    if (free && room(front, road) > 0.5) { const [a, b] = free, n = Math.min(6, Math.floor((b - a - 0.2) / 0.2)), from = (a + b) / 2 - ((n - 1) * 0.2) / 2; for (let k = 0; k < n; k++) beside(front, road, from + k * 0.2 - 0.025, from + k * 0.2 + 0.025, 0, 0.28, GROUND, plan.floors * FH - 0.08, 0, "trim"); }
    if (porch) { const { a, b, out } = porch; beside(front, road, a, b, 0, out, 2.36, 2.46, 0, WHITE); beside(front, road, a, a + 0.08, 0, out, GROUND, 2.36, 0, WHITE); const [x, , z] = spot(front, road, a + 0.04, out / 2, 0); blocks.push({ at: [x, 1, z], size: flat(road) ? [0.08, 3, out] : [out, 3, 0.08], kind: "outer", floor: 0 }); }
  }

  if (look === "tropical") {
    eaves(top, 0.95, FH + 0.03, FH - 0.03, 0.1, "trim", SOFFIT);
    const last = drawing.footprints[top], free = blank(0.9, [...(strip ? [strip] : []), ...(porch ? [[porch.a, porch.b] as Span] : [])]);
    if (free) { const wide = Math.min(2.1, free[1] - free[0] - 0.1), from = (free[0] + free[1] - wide) / 2, n = Math.round(wide / 0.11); for (let k = 0; k <= n; k++) beside(front, road, from + (wide * k) / n - 0.02, from + (wide * k) / n + 0.02, 0.05, 0.1, GROUND + 0.1, plan.floors * FH - 0.12, 0, TEAK); for (let y = 0.4; y < plan.floors * FH - 0.3; y += 1.3) beside(front, road, from - 0.02, from + wide + 0.02, 0, 0.055, y, y + 0.06, 0, TEAK); }
    const trail = (r: number[], s: Side, u: number, y: number, f: number, k: number) => { const long = 0.35 + 0.28 * Math.abs(Math.sin(k * 2.3)); for (let j = 0; j * 0.085 < long; j++) hang(r, s, u + 0.05 * Math.sin(j * 1.9 + k), 0.05 + 0.03 * Math.sin(j + k), y - j * 0.085, f, "leaf", soft(0.1, 0.14, 0.012, 0.8, 1, 8).rotateX(0.4).rotateZ(Math.sin(j * 2.4 + k) * 0.7).translate(0, -0.12, 0)); };
    if (last && plan.terrace) for (const [a, b] of without(span(last, road), stairs(road))) for (let u = a + 0.3, k = 0; u < b - 0.2; u += 0.27, k++) if (Math.sin(k * 0.55) > -0.25) trail(last, road, u, FH + plan.terrace.parapet_height + 0.03, top, k);
    for (const w of plan.walls) if (w.rail && w.floor > 0) for (const s of SIDES) if ((w.along === "x") === flat(s)) { const r = drawing.footprints[w.floor]; if (r && Math.abs(face(r, s) - { N: w.y + w.h, S: w.y, E: w.x + w.w, W: w.x }[s]) < 0.01) { const [a, b] = flat(s) ? [w.x, w.x + w.w] : [w.y, w.y + w.h]; for (let u = a + 0.25, k = 0; u < b - 0.2; u += 0.3, k++) trail(r, s, u, 0.18, w.floor, k + 3); } }
    if (porch) {
      const { a, b, out, posts } = porch, high = 2.42, n = Math.round((b - a) / 0.2);
      for (let k = 0; k <= n; k++) { const u = a + ((b - a - 0.06) * k) / n; beside(front, road, u, u + 0.06, 0, out + 0.15, high + 0.1, high + 0.2, 0, TEAK); }
      beside(front, road, a - 0.1, b + 0.1, out - 0.1, out, high, high + 0.1, 0, TEAK); beside(front, road, a - 0.1, b + 0.1, 0, 0.06, high, high + 0.1, 0, TEAK);
      for (let k = 0; k < 34; k++) { const [x, , z] = spot(front, road, a + (b - a) * ((k * 0.618) % 1), out * ((k * 0.37) % 1), 0); add(k % 5 ? "leaf" : surface("none", "#d8417b", 0.7), soft(0.17, 0.12, 0.17, 0.8, 0.9, 8).translate(x, high + 0.18 + 0.05 * (k % 3), z), 0); }
      if (posts) for (const u of [a + 0.05, b - 0.05]) { const [x, , z] = spot(front, road, u, out - 0.05, 0); add(TEAK, block(0.13, high - GROUND, 0.13, 0.012).translate(x, GROUND, z), 0); blocks.push({ at: [x, 1, z], size: [0.13, 3, 0.13], kind: "outer", floor: 0 }); for (let k = 0; k < 16; k++) add("leaf", soft(0.12, 0.1, 0.12, 0.8, 0.9, 8).translate(x + Math.cos(k * 1.3) * 0.1, GROUND + 0.15 + k * 0.17, z + Math.sin(k * 1.3) * 0.1), 0); }
    }
  }
}
