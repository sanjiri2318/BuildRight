import type { Side, View } from "../api/types";
import type { Box } from "./buildScene";
import { surface } from "./materials";
import { adder, against, type Piece } from "./real";
import { block, rod, soft, turned } from "./shapes";

type Span = [number, number];
const SIDES: Side[] = ["N", "S", "E", "W"], flat = (s: Side) => s === "N" || s === "S";
const minus = ([a, b]: Span, cuts: Span[]): Span[] => cuts.reduce<Span[]>((left, [p, q]) => left.flatMap(([s, e]): Span[] => (q <= s || p >= e ? [[s, e]] : [[s, p], [q, e]])).filter(([s, e]) => e - s > 0.05), [[a, b]]);

/** The small things of a home that is lived in: rugs, pictures, a clock, shelves with books, plants, towels, jars and mats.
 *  They are only for looks. They stand only where the plan leaves the wall and the floor free, so they never cover a switch or block a door. */
export function decorate(view: View): Piece[] {
  const { plan, drawing, interior: fit } = view, { width_m: W, depth_m: D } = plan.plot, FH = drawing.floor_height, out: Piece[] = [];
  if (!fit) return out;
  const { accent, second } = fit.finish;
  plan.rooms.forEach((r, n) => {
    const add = adder(out, FH, r.floor), rect: [number, number, number, number] = [r.x, r.y, r.w, r.h], put = (s: Side) => against(add, rect, s, W, D), long = (s: Side) => (flat(s) ? r.w : r.h);
    const items = fit.items.filter((i) => i.room === r.id), swings = drawing.swings.filter((s) => s.floor === r.floor);
    const edge = (s: Side, [x, y, w, h]: number[]) => ({ N: r.y + r.h - y - h, S: y - r.y, E: r.x + r.w - x - w, W: x - r.x })[s], span = (s: Side, [x, y, w, h]: number[]): Span => (flat(s) ? [x - r.x, x + w - r.x] : [y - r.y, y + h - r.y]);
    const taken: Record<string, Span[]> = { N: [], S: [], E: [], W: [] };
    /** Free stretches of a wall between two heights, away from its ends. */
    const free = (s: Side, low: number, high: number, deep = 0.25): Span[] => {
      const wall = plan.walls.some((w) => !w.rail && w.floor === r.floor && (w.along === "x") === flat(s) && Math.abs({ N: w.y - r.y - r.h, S: r.y - w.y - w.h, E: w.x - r.x - r.w, W: r.x - w.x - w.w }[s]) < 0.02);
      if (!wall) return [];
      const cuts: Span[] = [...taken[s]], wide = ([a, b]: Span, e: number): Span => [a - e, b + e];
      for (const o of drawing.openings) if (o.floor === r.floor && edge(s, o.rect) < 0.02 && edge(s, o.rect) > -0.35 && o.sill < high && o.sill + o.height > low) cuts.push(wide(span(s, o.rect), o.kind === "window" ? 0.35 : 0.12));
      for (const i of items) if (edge(s, i.rect) < deep && (i.kind === "counter" || i.h > low)) cuts.push(wide(span(s, i.rect), 0.05));
      for (const b of fit.boards) if (b.room === r.id && b.wall === s && low < 1.95 && high > 0.6) cuts.push([(flat(s) ? b.x - r.x : b.y - r.y) - 0.32, (flat(s) ? b.x - r.x : b.y - r.y) + 0.32]);
      for (const p of fit.points) if (p.room === r.id && p.wall === s && p.kind !== "porch" && p.z > low - 0.3 && p.z < high + 0.3) { const at = flat(s) ? p.x - r.x : p.y - r.y, e = p.kind === "light" ? 0.7 : p.kind === "ac" ? 0.55 : 0.2; cuts.push([at - e, at + e]); }
      for (const w of swings) for (const [x, y] of [w.open, w.hinge]) if (edge(s, [x, y, 0, 0]) < deep && edge(s, [x, y, 0, 0]) > -0.05) { const [a, b] = [span(s, [...w.open, 0, 0])[0], span(s, [...w.hinge, 0, 0])[0]]; cuts.push([Math.min(a, b) - 0.1, Math.max(a, b) + 0.1]); }
      for (const c of plan.columns) if (c.top_floor >= r.floor && edge(s, [c.x, c.y, c.w, c.h]) < 0.02 && edge(s, [c.x, c.y, c.w, c.h]) > -0.5) { const inside = { N: r.y + r.h - c.y, S: c.y + c.h - r.y, E: r.x + r.w - c.x, W: c.x + c.w - r.x }[s]; if (inside > 0.01) cuts.push(wide(span(s, [c.x, c.y, c.w, c.h]), 0.04)); }
      return minus([0.12, long(s) - 0.12], cuts);
    };
    /** The widest free stretch on any wall, not on the designed wall of a room with patterns on it. */
    const best = (low: number, high: number, need: number, deep?: number) => SIDES.flatMap((s) => free(s, low, high, deep).map((q) => ({ s, q, n: q[1] - q[0] }))).filter((x) => x.n >= need).sort((a, b) => b.n - a.n)[0];
    /** Whether nothing stands on a piece of floor and no door sweeps over it. x and y are in the plan. */
    const open = (x: number, y: number, w: number, h: number) => x > r.x && y > r.y && x + w < r.x + r.w && y + h < r.y + r.h && !items.some(({ rect: q }) => x < q[0] + q[2] && x + w > q[0] && y < q[1] + q[3] && y + h > q[1])
      && !swings.some((s) => { const far = Math.hypot(s.open[0] - s.hinge[0], s.open[1] - s.hinge[1]) + 0.1; return Math.hypot(Math.max(x - s.hinge[0], 0, s.hinge[0] - x - w), Math.max(y - s.hinge[1], 0, s.hinge[1] - y - h)) < far; })
      && !drawing.openings.some((o) => o.floor === r.floor && o.kind !== "window" && x < o.rect[0] + o.rect[2] + 0.2 && x + w > o.rect[0] - 0.2 && y < o.rect[1] + o.rect[3] + 0.7 && y + h > o.rect[1] - 0.7);
    const mat = (x: number, y: number, w: number, h: number, colour: string, border: string) => {                              // a rug with a border, lying on the floor
      const p = against(add, [x, y, w, h], "S", W, D);
      p(surface("cloth", border, 1), block(w, 0.01, h, 0.004), w / 2, h / 2, 0.006); p(surface("rug", colour, 1), block(w - 0.14, 0.012, h - 0.14, 0.004), w / 2, h / 2, 0.006);
    };
    const picture = (s: Side, u: number, w: number, h: number, y: number, k: number) => {
      const p = put(s), frame = k % 2 ? "dark" : "wood";
      p(frame, block(w, h, 0.022, 0.006, 2), u, 0.016, y); p("linen", block(w - 0.05, h - 0.05, 0.004, 0.001), u, 0.0285, y + 0.025); p(surface("art", [accent, second, "#6f93a8", "#c98a4b"][k % 4], 0.8), block(w - 0.15, h - 0.15, 0.003, 0.001), u, 0.031, y + 0.075);
    };
    const pot = (x: number, y: number, tall: number) => {
      const p = against(add, [x, y, 0, 0], "S", W, D);
      p("ceramic2", turned([[0, 0], [0.1, 0], [0.15, 0.1], [0.165, 0.26], [0.15, 0.27], [0.14, 0.24], [0, 0.24]], 26), 0, 0, 0.004); p("soil", rod(0.142, 0.01, 0.142, 18), 0, 0, 0.235);
      for (let k = 0; k < 13; k++) { const a = k * 2.4, lean = 0.12 + 0.05 * (k % 5), h = tall * (0.62 + 0.09 * (k % 5)); p("leaf", soft(0.085, h, 0.012, 0.7, 1, 12).rotateX(lean).translate(0, 0, 0.03).rotateY(a), 0, 0, 0.23); }
    };
    const books = (p: ReturnType<typeof put>, u: number, v: number, y: number, many: number, k: number) => { let at = u; for (let j = 0; j < many; j++) { const w = 0.022 + 0.008 * ((j * 7 + k) % 3), h = 0.18 + 0.02 * ((j * 5 + k) % 4); p((["cloth", "tail", "shade2", "accent", "dark", "pale2"] as Box["kind"][])[(j * 3 + k) % 6], block(w, h, 0.14, 0.003), at + w / 2, v, y); at += w + 0.002; } };

    const yard = r.style?.use === "courtyard";
    if (yard && Math.min(r.w, r.h) > 1.8) {                                                                                     // a bed of grass in the middle, with a stone edge
      const [w, h] = [r.w * 0.42, r.h * 0.42], [x, y] = [r.x + (r.w - w) / 2, r.y + (r.h - h) / 2];
      if (open(x, y, w, h)) { const p = against(add, [x, y, w, h], "S", W, D); p(surface("stone", "#b9b2a4", 0.9), block(w, 0.05, h, 0.012), w / 2, h / 2, 0.004); p(surface("grass", "#7fa650", 1), block(w - 0.16, 0.06, h - 0.16, 0.012), w / 2, h / 2, 0.006); }
    }
    if (yard || r.style?.use === "balcony" || r.style?.use === "sitout") {                                                              // plants at the ends, and two chairs where there is space
      const e = 0.08, s = 0.4, seat = 0.62, spots = [[r.x + e, r.y + e], [r.x + r.w - e - s, r.y + e], [r.x + e, r.y + r.h - e - s], [r.x + r.w - e - s, r.y + r.h - e - s]].filter(([x, y]) => open(x, y, s, s));
      spots.slice(0, Math.min(3, Math.floor((r.w * r.h) / 1.6))).forEach(([x, y], k) => pot(x + s / 2, y + s / 2, 0.75 + 0.12 * (k % 2)));
      const across = r.h > r.w, mid = across ? r.y + r.h / 2 : r.x + r.w / 2;
      if (Math.min(r.w, r.h) > 1.15 && Math.max(r.w, r.h) > 2.6) for (const k of [-1, 1]) {
        const at = mid + k * 0.75 - seat / 2, back = [0.1, (across ? r.w : r.h) - 0.1 - seat].map((n): [number, number] => (across ? [r.x + n, at] : [at, r.y + n])).find(([x, y]) => open(x, y, seat, seat));
        if (!back) continue;
        const p = against(add, [back[0], back[1], seat, seat], "S", W, D), turn = across ? (k > 0 ? 0 : Math.PI) : k > 0 ? -Math.PI / 2 : Math.PI / 2, part = (kind: Box["kind"], g: ReturnType<typeof block>) => p(kind, g.rotateY(turn), seat / 2, seat / 2, 0);
        part("wood", block(0.56, 0.05, 0.54, 0.015).translate(0, 0.3, 0)); part("shade2", soft(0.54, 0.13, 0.52, 0.35, 0.25, 18).translate(0, 0.33, 0)); part("shade2", soft(0.54, 0.46, 0.12, 0.3, 0.25, 18).rotateX(-0.16).translate(0, 0.4, -0.24));
        for (const a of [-1, 1]) { part("wood", block(0.05, 0.03, 0.54, 0.012).translate(a * 0.28, 0.54, 0)); for (const b of [-1, 1]) part("wood", rod(0.017, 0.54, 0.02, 8).translate(a * 0.28, 0, b * 0.23)); }
      }
      return;
    }
    // a rug in the hall under the low table, and one beside the bed
    const low = items.find((i) => i.kind === "coffee") ?? (r.type === "hall" ? undefined : items.find((i) => i.kind === "bed"));
    if (low) {
      const [x, y, w, h] = low.rect, e = low.kind === "coffee" ? 0.5 : 0.42, x0 = Math.max(r.x + 0.1, x - e), y0 = Math.max(r.y + 0.1, y - e), x1 = Math.min(r.x + r.w - 0.1, x + w + e), y1 = Math.min(r.y + r.h - 0.1, y + h + e);
      mat(x0, y0, x1 - x0, y1 - y0, accent, second);
    }
    if (r.type === "hall" || r.type === "bedroom" || r.type === "dining" || r.type === "passage") {
      if (r.type === "hall") {                                                                                                  // the clock shows the time of day when the view was opened
        const c = best(1.75, 2.2, 0.5);
        if (c) {
          const u = c.n > 2.4 ? c.q[0] + 0.45 : (c.q[0] + c.q[1]) / 2, p = put(c.s), now = new Date(), at = (a: number, l: number, w: number, v: number) => p("black", block(w, l, 0.003, 0.001).translate(0, -0.012, 0).rotateZ(-a), u, v, 1.98);
          p("black", turned([[0, 0], [0.16, 0], [0.165, 0.02], [0.15, 0.028], [0.148, 0.02], [0, 0.02]], 36).rotateX(Math.PI / 2), u, 0.004, 1.98); p("linen", rod(0.148, 0.004, 0.148, 36).rotateX(Math.PI / 2), u, 0.022, 1.98);
          for (let k = 0; k < 12; k++) p("black", block(k % 3 ? 0.004 : 0.008, 0.018, 0.002, 0.0005).translate(0, 0.118, 0).rotateZ((k / 6) * Math.PI), u, 0.028, 1.98);
          at(((now.getHours() % 12) + now.getMinutes() / 60) * (Math.PI / 6), 0.085, 0.009, 0.03); at((now.getMinutes() * Math.PI) / 30, 0.125, 0.006, 0.033);
          taken[c.s].push([u - 0.25, u + 0.25]);
        }
      }
      const a = best(1.2, 1.95, 0.7);
      if (a) {
        const mid = (a.q[0] + a.q[1]) / 2, many = Math.min(r.type === "passage" ? 2 : 3, Math.max(1, Math.floor(a.n / 0.75)));
        for (let k = 0; k < many; k++) { const w = many === 1 ? Math.min(0.8, a.n - 0.12) : 0.5, h = many === 1 ? 0.55 : 0.66; picture(a.s, mid + (k - (many - 1) / 2) * 0.64, w, h, 1.28, n + k); }
        taken[a.s].push([mid - many * 0.36, mid + many * 0.36]);
      }
      if (r.type === "bedroom" || r.type === "hall") {                                                                            // a shelf with books
        const b = best(1.3, 1.85, 0.95);
        if (b) {
          const w = Math.min(1.1, b.n - 0.1), u = (b.q[0] + b.q[1]) / 2, p = put(b.s);
          for (const [y, d] of [[1.38, 0], [1.72, 0.12]]) p("wood", block(w - d, 0.03, 0.2, 0.006, 2), u, 0.102, y);
          books(p, u - w / 2 + 0.05, 0.1, 1.41, 8, n); p("ceramic2", turned([[0, 0], [0.03, 0], [0.05, 0.05], [0.025, 0.12], [0.03, 0.14], [0, 0.13]], 20), u + w * 0.28, 0.1, 1.41); books(p, u + 0.06, 0.1, 1.75, 5, n + 3);
          p("clay", turned([[0, 0], [0.035, 0], [0.05, 0.07], [0, 0.065]], 16), u - w * 0.27, 0.1, 1.75); for (let k = 0; k < 7; k++) p("leaf", soft(0.03, 0.13, 0.008, 0.8, 1, 8).rotateX(0.5).rotateY(k * 0.9), u - w * 0.27, 0.1, 1.81);
          taken[b.s].push([u - w / 2 - 0.05, u + w / 2 + 0.05]);
        }
      }
      if (r.type !== "passage") {                                                                                                // a plant in a free corner
        const e = 0.06, s = 0.42, spot = [[r.x + e, r.y + e], [r.x + r.w - e - s, r.y + e], [r.x + e, r.y + r.h - e - s], [r.x + r.w - e - s, r.y + r.h - e - s]].find(([x, y]) => open(x, y, s, s) && !plan.columns.some((c) => c.top_floor >= r.floor && x < c.x + c.w && x + s > c.x && y < c.y + c.h && y + s > c.y));
        if (spot) pot(spot[0] + s / 2, spot[1] + s / 2, r.type === "bedroom" ? 0.62 : 0.95);
      }
    }
    if (r.type === "bathroom") {
      const t = best(0.95, 1.5, 0.7, 0.4);
      if (t) {                                                                                                                    // a rail with two towels
        const u = (t.q[0] + t.q[1]) / 2, p = put(t.s);
        p("chrome", rod(0.009, 0.6, 0.009, 10).translate(0, -0.3, 0).rotateZ(Math.PI / 2), u, 0.07, 1.42); for (const k of [-0.29, 0.29]) p("chrome", rod(0.007, 0.07).rotateX(Math.PI / 2), u + k, 0, 1.42);
        p("accent", block(0.25, 0.52, 0.03, 0.012, 2), u - 0.14, 0.07, 0.92); p("linen", block(0.2, 0.38, 0.032, 0.012, 2), u + 0.13, 0.07, 1.06);
      }
      const bath = items.find((i) => i.kind === "shower");
      if (bath?.wall) {                                                                                                          // a bucket with a mug in the corner of the shower
        const flatWall = flat(bath.wall), wide = flatWall ? bath.rect[2] : bath.rect[3], p = against(add, bath.rect, bath.wall, W, D), u = wide - 0.2;
        p(surface("none", second, 0.45), turned([[0, 0], [0.105, 0], [0.135, 0.26], [0.145, 0.27], [0.137, 0.275], [0.1, 0.012], [0, 0.012]], 28), u, 0.2, 0.014); p("chrome", turned([[0.139, 0.24], [0.142, 0.243], [0.142, 0.249], [0.139, 0.252]], 28), u, 0.2, 0.014);
        p(surface("none", accent, 0.45), turned([[0, 0], [0.04, 0], [0.05, 0.1], [0.046, 0.1], [0.037, 0.008], [0, 0.008]], 20), u - 0.12, 0.33, 0.014);
      }
      const door = drawing.openings.find((o) => o.floor === r.floor && o.kind === "door" && plan.doors.some((d) => d.id === o.id && (d.room === r.id || d.to === r.id)));
      const next = door && plan.doors.find((d) => d.id === door.id), other = next && plan.rooms.find((q) => q.id === (next.room === r.id ? next.to : next.room));
      if (door && other) {                                                                                                       // a mat outside the bathroom door
        const [x, y, w, h] = door.rect, along = w > h, side = along ? (other.y >= y ? [x + 0.1, y + h + 0.05, w - 0.2, 0.4] : [x + 0.1, y - 0.45, w - 0.2, 0.4]) : other.x >= x ? [x + w + 0.05, y + 0.1, 0.4, h - 0.2] : [x - 0.45, y + 0.1, 0.4, h - 0.2];
        if (side[2] > 0.2 && side[3] > 0.2) against(add, side as [number, number, number, number], "S", W, D)(surface("cloth", second, 1), block(side[2], 0.014, side[3], 0.005), side[2] / 2, side[3] / 2, 0.006);
      }
    }
    // jars, a kettle, a board and fruit on the free parts of the kitchen counter
    for (const i of items) if (i.kind === "counter") {
      const tops = i.parts.filter((p) => p[6] === "stone" && Math.abs(p[5] - 0.85) < 0.002), used = i.parts.filter((p) => p[4] > 0.84 && p[4] < 1.2);
      tops.forEach(([x0, y0, x1, y1], j) => {
        const along = x1 - x0 >= y1 - y0, s: Side = along ? (Math.abs(y1 - r.y - r.h) < 0.05 ? "N" : "S") : Math.abs(x1 - r.x - r.w) < 0.05 ? "E" : "W", p = against(add, [x0, y0, x1 - x0, y1 - y0], s, W, D), from = along ? x0 : y0;
        const left = minus([0.08, (along ? x1 - x0 : y1 - y0) - 0.08], used.filter((u) => u[0] < x1 && u[2] > x0 && u[1] < y1 && u[3] > y0).map((u): Span => [(along ? u[0] : u[1]) - from - 0.1, (along ? u[2] : u[3]) - from + 0.1])).sort((a, b) => b[1] - b[0] - a[1] + a[0]);
        left.slice(0, 2).forEach(([a, b], k) => {
          if (b - a < 0.35) return;
          if ((j + k) % 2 === 0) for (let m = 0; m < Math.min(4, Math.floor((b - a) / 0.12)); m++) { const h = 0.13 + 0.03 * (m % 3); p((["clay", "pale2", "tail", "shade2"] as Box["kind"][])[m], rod(0.042, h, 0.042, 18), a + 0.08 + m * 0.11, 0.11, 0.85); p("steel", rod(0.044, 0.022, 0.044, 18), a + 0.08 + m * 0.11, 0.11, 0.85 + h); }
          else {
            p("chrome", turned([[0, 0], [0.085, 0], [0.09, 0.02], [0.075, 0.13], [0.03, 0.165], [0.012, 0.17], [0.014, 0.185], [0, 0.19]], 28), a + 0.13, 0.2, 0.85); p("black", block(0.02, 0.12, 0.02, 0.008, 2), a + 0.235, 0.2, 0.875);
            if (b - a > 0.6) p("wood", block(0.26, 0.36, 0.018, 0.01, 2).rotateX(-0.14), a + 0.42, 0.075, 0.85);
          }
        });
      });
    }
  });
  // fruit on the dining table, books on the low table
  for (const i of fit.items) {
    const wall = i.wall ?? "S", w = flat(wall) ? i.rect[2] : i.rect[3], d = flat(wall) ? i.rect[3] : i.rect[2];
    if (i.kind !== "table" && i.kind !== "coffee") continue;
    const p = against(adder(out, FH, i.floor, { item: i.id }), i.rect, wall, W, D);
    if (i.kind === "table") {
      for (let k = 0; k < 6; k++) p((["tail", "accent", "leaf"] as Box["kind"][])[k % 3], soft(0.07, 0.066, 0.07, 1, 1, 12), w / 2 + Math.cos(k * 1.1) * 0.07 * (k < 5 ? 1 : 0), d / 2 + Math.sin(k * 1.1) * 0.07 * (k < 5 ? 1 : 0), 0.785 + (k === 5 ? 0.045 : 0));
      const n = i.parts.filter((q) => q[6] === "cloth").length / 2;
      for (let k = 0; k < n; k++) for (const v of [0.17, d - 0.17]) { const u = (w * (2 * k + 1)) / (2 * n); p("accent", block(0.4, 0.004, 0.28, 0.0015), u, v, 0.751); p("ceramic", turned([[0, 0], [0.07, 0], [0.115, 0.014], [0.11, 0.017], [0.068, 0.006], [0, 0.006]], 28), u, v, 0.755); }
    } else { p("cloth", block(0.2, 0.025, 0.14, 0.004), w * 0.26, d * 0.68, 0.42, [0, 0.3, 0]); p("tail", block(0.17, 0.02, 0.12, 0.004), w * 0.26, d * 0.68, 0.445, [0, 0.1, 0]); }
  }
  return out;
}
