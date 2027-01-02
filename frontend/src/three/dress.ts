import type { BufferGeometry } from "three";
import type { Opening, Side, View } from "../api/types";
import type { Box } from "./buildScene";
import type { Exterior } from "./exterior";
import { GROUND, without } from "./exterior";
import { surface } from "./materials";
import { block, pipe, rod, soft, turned } from "./shapes";

type Span = [number, number];
interface Tools {
  boxes: Box[]; shapes: Exterior["shapes"]; tank: Exterior["tank"]; road: Side; main: Opening | null; walls: Map<string, Side>;
  beside: (r: number[], side: Side, from: number, to: number, a: number, b: number, low: number, high: number, floor: number, kind: Box["kind"]) => void;
  shape: (kind: Box["kind"], g: BufferGeometry, x: number, y: number, low: number, floor?: number) => void;
  span: (r: number[], s: Side) => Span; room: (r: number[], s: Side) => number; behind: (o: Opening, s: Side) => number[] | null;
}

/** Small things on the outside of the house, only for looks: window grills, AC units, rainwater pipes, a name plate, and a pergola, planters and seats on the terrace. */
export function dress(view: View, { boxes, shapes, shape, beside, span, room, behind, walls, tank, road, main }: Tools): Exterior["plate"] {
  const { plan, drawing, interior: fit } = view, FH = drawing.floor_height, W = plan.plot.width_m, D = plan.plot.depth_m, roof = plan.floors, terrace = plan.terrace, up = terrace?.outside;
  const flat = (s: Side) => s === "N" || s === "S", way: Record<Side, [number, number]> = { N: [0, 1], S: [0, -1], E: [1, 0], W: [-1, 0] }, turn: Record<Side, number> = { N: Math.PI, S: 0, E: Math.PI / 2, W: -Math.PI / 2 };
  const point = (r: number[], s: Side, u: number, out: number): [number, number] => (flat(s) ? [u, s === "N" ? r[1] + r[3] + out : r[1] - out] : [s === "E" ? r[0] + r[2] + out : r[0] - out, u]);
  /** Puts a shape on a wall, with its front, +z, turned away from the house. */
  const hang = (r: number[], s: Side, u: number, out: number, low: number, floor: number, kind: Box["kind"], g: BufferGeometry) => { const [x, y] = point(r, s, u, out); shape(kind, g.rotateY(turn[s]), x, y, floor * FH + low, floor); };
  const touches = (r: number[], s: Side, u: number, out: number, wide: number) => { if (!up) return false; const [x, y] = point(r, s, u, out / 2), e = wide / 2; return x + e > up.x && x - e < up.x + up.w && y + e > up.y && y - e < up.y + up.h; };

  // grills in the windows
  for (const o of drawing.openings) {
    const s = walls.get(o.id), r = s && behind(o, s);
    if (o.kind !== "window" || !s || !r) continue;
    const [a, b] = span(o.rect, s), n = Math.max(2, Math.round((b - a) / 0.13)), high = o.sill + o.height;
    for (let i = 1; i < n; i++) beside(r, s, a + ((b - a) * i) / n - 0.006, a + ((b - a) * i) / n + 0.006, -0.05, -0.038, o.sill, high, o.floor, "iron");
    for (const k of [0.33, 0.67]) beside(r, s, a, b, -0.052, -0.036, o.sill + o.height * k - 0.008, o.sill + o.height * k + 0.008, o.floor, "iron");
  }

  // the outdoor part of each AC, on brackets on an outer wall of its room
  const taken: { s: Side; floor: number; at: Span }[] = [];
  for (const p of fit?.points ?? []) {
    const q = plan.rooms.find((x) => x.id === p.room), r = drawing.footprints[p.floor];
    if (p.kind !== "ac" || !q || !r) continue;
    const spots = (["N", "S", "E", "W"] as Side[]).filter((s) => plan.walls.some((w) => w.outer && w.floor === p.floor && (w.along === "x") === flat(s) && Math.abs({ N: w.y - q.y - q.h, S: q.y - w.y - w.h, E: w.x - q.x - q.w, W: q.x - w.x - w.w }[s]) < 0.02) && room(r, s) > 0.45)
      .flatMap((s) => {
        const cuts = drawing.openings.filter((o) => o.floor === p.floor && walls.get(o.id) === s).map((o): Span => [span(o.rect, s)[0] - 0.12, span(o.rect, s)[1] + 0.12]);
        return without(flat(s) ? [q.x, q.x + q.w] : [q.y, q.y + q.h], [...cuts, ...taken.filter((t) => t.s === s && t.floor === p.floor).map((t) => t.at)]).filter(([a, b]) => b - a > 0.95).map(([a, b]) => ({ s, u: (a + b) / 2, cost: s === road ? 5 : 0 })).filter(({ s, u }) => !touches(r, s, u, 0.45, 0.9));
      }).sort((a, b) => a.cost - b.cost);
    const at = spots[0];
    if (!at) continue;
    taken.push({ s: at.s, floor: p.floor, at: [at.u - 0.5, at.u + 0.5] });
    const put = (kind: Box["kind"], g: BufferGeometry, u: number, out: number, y: number) => hang(r, at.s, at.u + u, out, y, p.floor, kind, g), low = 2.02;
    put("ceramic2", block(0.82, 0.55, 0.28, 0.02, 2), 0, 0.2, low); put("black", rod(0.2, 0.004, 0.2, 28).rotateX(Math.PI / 2), 0.0, 0.341, low + 0.275);
    for (let k = 0; k < 5; k++) put("steel", turned([[0.036 * (k + 1), 0], [0.036 * (k + 1) + 0.004, 0.003], [0.036 * (k + 1), 0.006]], 28).rotateX(Math.PI / 2), 0, 0.345, low + 0.275);
    for (const u of [-0.28, 0.28]) { put("steel", block(0.035, 0.035, 0.36, 0.004), u, 0.18, low - 0.035); put("steel", block(0.03, 0.24, 0.02, 0.003), u, 0.012, low - 0.26); }
  }

  // rainwater pipes from the terrace to the ground, at two corners away from the street
  const first = drawing.footprints[0], last = drawing.footprints[roof - 1];
  if (first && last) {
    const back = ({ N: "S", S: "N", E: "W", W: "E" } as const)[road], [a, b] = span(last, back);
    if (room(last, back) > 0.15 && Math.abs(room(last, back) - room(first, back)) < 0.01) for (const u of [a + 0.18, b - 0.18]) {
      if (touches(last, back, u, 0.12, 0.12) || drawing.openings.some((o) => walls.get(o.id) === back && span(o.rect, back)[0] < u + 0.08 && span(o.rect, back)[1] > u - 0.08)) continue;
      const [x, y] = point(last, back, u, 0.065), [dx, dy] = way[back];
      shape("ceramic2", rod(0.045, roof * FH - 0.3 - GROUND, 0.045, 14), x, y, GROUND + 0.05); shape("ceramic2", rod(0.075, 0.14, 0.09, 14), x, y, roof * FH - 0.28);
      shape("ceramic2", pipe([[0, 0.1, 0], [0, 0.03, 0], [dx * 0.12, 0, -dy * 0.12]], 0.045, 12), x, y, GROUND + 0.04);
      for (let z = 0.6; z < roof * FH - 0.4; z += 1.4) shape("steel", turned([[0.05, 0], [0.053, 0.002], [0.053, 0.028], [0.05, 0.03]], 16), x, y, z);
    }
  }

  /** A small table with two chairs that face each other. */
  const seats = (mx: number, my: number, z: number, f: number, long: boolean) => {
      const seat = long ? [[-0.85, 0, 0], [0.85, 0, Math.PI]] : [[0, -0.85, Math.PI / 2], [0, 0.85, -Math.PI / 2]];
      shape("wood", turned([[0, 0.4], [0.32, 0.4], [0.33, 0.42], [0.32, 0.44], [0, 0.44]], 28), mx, my, z, f); shape("iron", turned([[0, 0], [0.2, 0], [0.19, 0.02], [0.03, 0.04], [0.025, 0.38], [0.1, 0.4]], 20), mx, my, z, f);
      shape("clay", turned([[0, 0], [0.05, 0], [0.07, 0.1], [0.06, 0.1], [0, 0.09]], 18), mx, my, z + 0.44, f); shape("leaf", soft(0.16, 0.14, 0.16, 0.9, 0.9, 10), mx, my, z + 0.52, f);
      for (const [dx, dy, a] of seat) {                                                                       // chairs that face each other
        const part = (kind: Box["kind"], g: BufferGeometry) => shape(kind, g.rotateY(a), mx + dx, my + dy, z, f);
        part("shade2", soft(0.6, 0.14, 0.56, 0.35, 0.25, 18).translate(0, 0.32, 0)); part("wood", block(0.62, 0.05, 0.6, 0.02).translate(0, 0.29, 0)); part("shade2", soft(0.13, 0.5, 0.56, 0.3, 0.25, 18).rotateZ(0.16).translate(-0.27, 0.36, 0));
        for (const u of [-0.27, 0.27]) for (const v of [-0.26, 0.26]) part("wood", rod(0.018, 0.3, 0.022, 8).translate(u, 0, v)); for (const v of [-0.3, 0.3]) part("wood", block(0.6, 0.03, 0.06, 0.012).translate(0, 0.52, v));
      }
  };
  /** Pots of plants along the inside of a parapet. */
  const pots = (whole: number[], sides: Side[], f: number, busy: [number, number, number, number][]) => {
    for (const s of sides) {
      const [a, b] = span(whole, s);
      for (let u = a + 0.9, k = 0; u < b - 0.9; u += s === road ? 1.15 : 2.6, k++) {
        const [x, y] = point(whole, s, u, -0.33), r = 0.15;
        if (busy.some(([p, q, c, d]) => x + r > p && x - r < c && y + r > q && y - r < d)) continue;
        shape("clay", turned([[0, 0], [0.1, 0], [0.145, 0.24], [0.16, 0.24], [0.16, 0.28], [0.135, 0.28], [0.13, 0.24], [0, 0.24]], 20), x, y, f * FH + 0.002, f); shape("soil", rod(0.13, 0.01, 0.13, 16), x, y, f * FH + 0.24, f);
        for (let j = 0; j < 9; j++) { const t = j * 2.4 + k, out = 0.05 + 0.05 * (j % 3); shape("leaf", soft(0.05, 0.34 + 0.05 * (j % 3), 0.012, 0.8, 1, 10).rotateX(0.35 + 0.12 * (j % 3)).translate(0, 0, out).rotateY(t), x, y, f * FH + 0.25, f); }
      }
    }
  };

  // the terrace: a pergola with seats in the best free corner, plants along the edge
  if (terrace) {
    const e = 0.32, x0 = terrace.x + e, y0 = terrace.y + e, x1 = terrace.x + terrace.w - e, y1 = terrace.y + terrace.h - e, head = drawing.footprints[roof];
    const busy: [number, number, number, number][] = [];                                                     // x y x y that stays free
    if (head) busy.push([head[0] - 0.05, head[1] - 0.05, head[0] + head[2] + 0.05, head[1] + head[3] + 0.05]);
    for (const o of drawing.openings) if (o.floor === roof) busy.push([o.rect[0] - 1, o.rect[1] - 1, o.rect[0] + o.rect[2] + 1, o.rect[1] + o.rect[3] + 1]);
    if (tank && tank.at[1] < roof * FH + 2) busy.push([tank.at[0] + W / 2 - tank.r - 0.4, D / 2 - tank.at[2] - tank.r - 0.4, tank.at[0] + W / 2 + tank.r + 0.4, D / 2 - tank.at[2] + tank.r + 0.4]);
    for (const { floor, rect: [x, y, w, h] } of drawing.yard) if (floor) busy.push([x - 0.35, y - 0.35, x + w + 0.35, y + h + 0.35]);
    if (up) { const [a, b] = up.arrive, whole = [terrace.x, terrace.y, terrace.w, terrace.h], [p, q] = point(whole, up.wall, a, 0), [s, t] = point(whole, up.wall, b, -1.2); busy.push([Math.min(p, s) - 0.3, Math.min(q, t) - 0.3, Math.max(p, s) + 0.3, Math.max(q, t) + 0.3]); }
    const free = (a: number, b: number, c: number, d: number) => a >= x0 - 0.01 && b >= y0 - 0.01 && c <= x1 + 0.01 && d <= y1 + 0.01 && !busy.some(([p, q, r, s]) => a < r && c > p && b < s && d > q);
    let done = false;
    for (const [w, h] of [[3, 2.6], [2.6, 3], [2.4, 2.2], [2, 2]]) {
      if (done) break;
      const spots: [number, number][] = [];
      for (let i = 0; i <= 8; i++) for (let j = 0; j <= 8; j++) { const x = x0 + ((x1 - w - x0) * i) / 8, y = y0 + ((y1 - h - y0) * j) / 8; if (x1 - x0 >= w && y1 - y0 >= h && free(x, y, x + w, y + h)) spots.push([x, y]); }
      const near = ([x, y]: [number, number]) => ({ N: terrace.y + terrace.h - y - h, S: y - terrace.y, E: terrace.x + terrace.w - x - w, W: x - terrace.x })[road] * 2 + Math.min(x - x0, x1 - x - w) + Math.min(y - y0, y1 - y - h);
      spots.sort((a, b) => near(a) - near(b));
      if (!spots[0]) continue;
      const [x, y] = spots[0], z = roof * FH, high = 2.4;
      done = true; busy.push([x, y, x + w, y + h]);
      const box = (a: number, b: number, c: number, d: number, low: number, top: number, kind: Box["kind"]) => boxes.push({ at: [a + c / 2 - W / 2, z + (low + top) / 2, D / 2 - b - d / 2], size: [c, top - low, d], kind, floor: roof });
      for (const a of [x, x + w - 0.1]) for (const b of [y, y + h - 0.1]) box(a, b, 0.1, 0.1, 0, high, "wood");
      const long = w >= h, n = Math.round((long ? w : h) / 0.28);
      for (const k of [0, 1]) if (long) box(x - 0.12, y + k * (h - 0.08) + 0.01, w + 0.24, 0.06, high, high + 0.16, "wood"); else box(x + k * (w - 0.08) + 0.01, y - 0.12, 0.06, h + 0.24, high, high + 0.16, "wood");
      for (let k = 0; k <= n; k++) if (long) box(x + ((w - 0.05) * k) / n, y - 0.15, 0.05, h + 0.3, high + 0.16, high + 0.26, "wood"); else box(x - 0.15, y + ((h - 0.05) * k) / n, w + 0.3, 0.05, high + 0.16, high + 0.26, "wood");
      const mx = x + w / 2, my = y + h / 2;
      seats(mx, my, z, roof, long);
    }
    // planters stand along the inside of the parapet
    pots([terrace.x, terrace.y, terrace.w, terrace.h], ["N", "S", "E", "W"], roof, busy);
  }

  // the open terrace beside a smaller upper floor: plants along its edge, and two chairs where there is space
  for (const k of plan.decks ?? []) {
    const r = [k.x, k.y, k.w, k.h], way = drawing.openings.find((o) => o.id === k.door), above = drawing.footprints[k.floor];
    if (!way || !above) continue;
    const from = shapes.length, [x, y, w, h] = way.rect, long = k.w > k.h, [cx, cy] = [x + w / 2, y + h / 2], busy: [number, number, number, number][] = [[x - 0.9, y - 0.9, x + w + 0.9, y + h + 0.9]];
    const side = (s: Side) => Math.abs({ N: k.y + k.h - above[1], S: k.y - above[1] - above[3], E: k.x + k.w - above[0], W: k.x - above[0] - above[2] }[s]) > 0.01;
    const at = (u: number) => (long ? [k.x + u, k.y + k.h / 2] : [k.x + k.w / 2, k.y + u]) as [number, number], free = [0.25, 0.75, 0.5].map((t) => at(t * Math.max(k.w, k.h))).filter(([a, b]) => Math.hypot(a - cx, b - cy) > 2);
    if (free[0] && Math.max(k.w, k.h) > 3.4 && Math.min(k.w, k.h) > 1.5) { const [a, b] = free[0]; seats(a, b, k.floor * FH, k.floor, long); busy.push(long ? [a - 1.3, b - 0.4, a + 1.3, b + 0.4] : [a - 0.4, b - 1.3, a + 0.4, b + 1.3]); }
    pots(r, (["N", "S", "E", "W"] as Side[]).filter(side), k.floor, busy);
    for (const x of shapes.slice(from)) x.deck = true;                                                       // seen with the rooms of this floor too
  }

  // a string of mango leaves and marigolds over the front door, and two pots beside its steps
  if (main && first) {
    const [a, b] = span(main.rect, road), n = Math.max(5, Math.round((b - a) / 0.1)), top = main.height;
    for (let i = 0; i <= n; i++) {
      const u = a + ((b - a) * i) / n, sag = 0.05 * (1 - (2 * i / n - 1) ** 2);
      hang(first, road, u, 0.062, top - sag, 0, i % 2 ? surface("none", "#e8962e", 0.9) : surface("none", "#f0b93a", 0.9), soft(0.034, 0.034, 0.034, 1, 1, 8));
      if (i % 2) hang(first, road, u, 0.062, top - sag - 0.13, 0, "leaf", soft(0.036, 0.14, 0.006, 0.7, 1, 8));
    }
    for (const [u, dir] of [[a - 0.5, -1], [b + 0.5, 1]]) {
      const [p, q] = span(first, road), [x, y] = point(first, road, u, 0.24);
      if (u - 0.18 < p || u + 0.18 > q || room(first, road) < 0.8 || touches(first, road, u, 0.5, 0.4) || drawing.openings.some((o) => o.id !== main.id && o.kind !== "window" && o.floor === 0 && walls.get(o.id) === road && span(o.rect, road)[0] < u + 0.25 && span(o.rect, road)[1] > u - 0.25)) continue;
      shape("clay", turned([[0, 0], [0.12, 0], [0.18, 0.3], [0.2, 0.3], [0.2, 0.35], [0.17, 0.35], [0.16, 0.31], [0, 0.31]], 24), x, y, GROUND); shape("soil", rod(0.165, 0.01, 0.165, 18), x, y, GROUND + 0.31);
      for (let j = 0; j < 15; j++) shape("leaf", soft(0.07, 0.42 + 0.06 * (j % 4), 0.012, 0.75, 1, 10).rotateX(0.18 + 0.1 * (j % 4)).translate(0, 0, 0.03).rotateY(j * 2.4 + dir), x, y, GROUND + 0.31);
    }
  }

  // name plate beside the front door, on the side of its hinges
  if (!main || !first) return null;
  const lamp = fit?.points.find((p) => p.kind === "porch" && p.floor === 0), [a, b] = span(main.rect, road), [p, q] = span(first, road), u0 = lamp ? (flat(road) ? lamp.x : lamp.y) : b + 0.2, low = u0 > (a + b) / 2, u = low ? a - 0.36 : b + 0.36;
  if (u - 0.22 < p || u + 0.22 > q || drawing.openings.some((o) => o.id !== main.id && o.floor === 0 && walls.get(o.id) === road && span(o.rect, road)[0] < u + 0.22 && span(o.rect, road)[1] > u - 0.22)) return null;
  const [x, y] = point(first, road, u, 0.062);
  return { at: [x - W / 2, 1.6, D / 2 - y], side: road };
}
