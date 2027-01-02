import type { Side, View } from "../api/types";
import type { Box } from "./buildScene";
import { farFoot } from "./buildScene";
import type { Exterior } from "./exterior";
import { figure } from "./figures";
import { FACE } from "./garden";
import { surface } from "./materials";
import { adder, type Piece } from "./real";
import { Matrix4 } from "three";
import { block, pipe, plate, rod, soft, turned } from "./shapes";

// A pooja room like a small temple, railings on the stairs, and sliding glass doors.

type Kind = Box["kind"];
type Put = (kind: Kind, g: ReturnType<typeof block>, x: number, y: number, z: number) => void;
const STONE = surface("plaster", "#e6d3ad", 0.75), RED = surface("none", "#a8402c", 0.75), GREEN = surface("none", "#3f7d62", 0.7), TEAK = surface("grain", "#8a5a30", 0.5), DARK = surface("none", "#30363a", 0.4);

/** A tower of smaller and smaller floors with a brass pot on top, as over the gate of a temple. Its back is at z = 0. */
export function gopuram(put: Put, w: number, d: number, low: number, high: number, tiers = 4): void {
  const pot = Math.min(0.16, (high - low) * 0.2), each = (high - low - pot) / tiers;
  for (let k = 0; k < tiers; k++) {
    const a = w * (1 - k * (0.62 / tiers)), b = d * (1 - k * (0.4 / tiers)), y = low + k * each, n = Math.max(3, Math.round(a / 0.16));
    put(STONE, block(a, each * 0.66, b * 0.9, 0.008), 0, y, b * 0.45); put(k % 2 ? GREEN : RED, block(a + 0.05, each * 0.16, b, 0.008), 0, y + each * 0.62, b / 2); put("brass", block(a + 0.02, each * 0.06, b * 0.96, 0.004), 0, y + each * 0.77, b / 2);
    for (let i = 0; i < n; i++) { const x = ((i + 0.5) / n - 0.5) * a; put(i % 2 ? GREEN : "brass", soft((a / n) * 0.62, each * 0.46, 0.05, 0.7, 0.9, 10), x, y + each * 0.08, b * 0.9); put(STONE, soft((a / n) * 0.6, each * 0.24, 0.07, 0.9, 0.9, 10), x, y + each * 0.8, b * 0.82); }
  }
  const n = 3, y = high - pot;
  put(RED, block(w * 0.4, 0.03, d * 0.55, 0.01), 0, y - 0.01, d * 0.3);
  for (let i = 0; i < n; i++) put("brass", turned([[0.018, 0], [0.034, 0.03], [0.036, 0.05], [0.014, 0.075], [0.02, 0.09], [0.006, 0.12], [0, 0.16]].map(([r, h]): [number, number] => [r * (pot / 0.16), h * (pot / 0.16)]), 14), (i - 1) * w * 0.13, y + 0.02, d * 0.3);
}
const COLUMN = (h: number, r = 0.075): [number, number][] => [[0, 0], [r * 1.35, 0], [r * 1.35, 0.08], [r, 0.12], [r * 1.15, 0.2], [r * 0.8, 0.27], [r * 0.85, h * 0.45], [r * 1.05, h * 0.48], [r * 0.8, h * 0.52], [r * 0.75, h - 0.34], [r * 1.2, h - 0.28], [r * 0.8, h - 0.22], [r * 1.5, h - 0.08], [r * 1.5, h], [0, h]];

/** A temple tower with four faces, as it stands on the roof over the shrine. */
function vimana(w: number, h: number): { kind: Kind; shape: ReturnType<typeof block> }[] {
  const out: { kind: Kind; shape: ReturnType<typeof block> }[] = [], tiers = 4, base = h * 0.1, each = (h * 0.62) / tiers, at = (kind: Kind, g: ReturnType<typeof block>, x = 0, y = 0, z = 0) => out.push({ kind, shape: g.translate(x, y, z) });
  at(STONE, block(w, base, w, 0.012)); at(RED, block(w + 0.06, 0.05, w + 0.06, 0.01), 0, base);
  for (let k = 0; k < tiers; k++) {
    const a = w * (0.92 - k * 0.15), y = base + 0.05 + k * each, n = Math.max(3, Math.round(a / 0.22));
    at(STONE, block(a * 0.9, each * 0.68, a * 0.9, 0.01), 0, y); at(k % 2 ? GREEN : RED, block(a + 0.03, each * 0.15, a + 0.03, 0.01), 0, y + each * 0.64); at("brass", block(a, each * 0.07, a, 0.004), 0, y + each * 0.79);
    for (let s = 0; s < 4; s++) for (let i = 0; i < n; i++) {
      const u = ((i + 0.5) / n - 0.5) * a * 0.88, turn = (g: ReturnType<typeof block>, out: number, up: number) => g.translate(u, up, out).rotateY((s * Math.PI) / 2);
      out.push({ kind: i === (n - 1) / 2 ? "dark" : i % 2 ? GREEN : "brass", shape: turn(soft((a / n) * 0.55, each * 0.5, 0.07, 0.7, 0.9, 8), a * 0.45, y + each * 0.08) }, { kind: STONE, shape: turn(soft((a / n) * 0.62, each * 0.3, 0.1, 0.9, 0.9, 8), a * 0.44, y + each * 0.84) });
    }
  }
  const y = base + 0.05 + h * 0.62, r = w * 0.27;
  at(STONE, turned([[0, 0], [r * 0.8, 0], [r * 0.75, h * 0.03], [r * 1.05, h * 0.05], [r * 1.08, h * 0.09], [r * 0.8, h * 0.15], [r * 0.3, h * 0.18], [0, h * 0.19]], 8), 0, y); at(RED, turned([[r * 0.85, 0], [r * 1.12, 0.012], [r * 1.12, 0.035], [r * 0.85, 0.045]], 8), 0, y + h * 0.045);
  at("brass", turned([[0, 0], [0.05, 0], [0.095, 0.05], [0.1, 0.09], [0.04, 0.14], [0.055, 0.17], [0.015, 0.24], [0, 0.32]].map(([p, q]): [number, number] => [p * (h / 2), q * (h / 2)]), 18), 0, y + h * 0.185);
  return out;
}

/** What shows from outside that a pooja room is a small temple: a tower on the roof over it, or a carved one on its outer wall when there is a floor above. */
export function towers(view: View): { shapes: Exterior["shapes"]; blocks: Box[] } {
  const { plan, drawing } = view, W = plan.plot.width_m, D = plan.plot.depth_m, FH = drawing.floor_height, shapes: Exterior["shapes"] = [], blocks: Box[] = [], road = plan.plot.road_sides[0];
  for (const [x, y, w, d, f] of drawing.towers ?? []) {
    const cx = x + w / 2 - W / 2, cz = D / 2 - y - d / 2, h = Math.min(2.4, w * 1.45);
    for (const m of vimana(w, h)) shapes.push({ kind: m.kind, shape: m.shape.translate(cx, f * FH, cz), floor: f, deck: f < plan.floors });
    blocks.push({ at: [cx, f * FH + h / 2, cz], size: [w, h, d], kind: "outer", floor: f });
  }
  for (const r of plan.rooms) if (r.type === "pooja" && r.style?.look === "temple") {
    if ((drawing.towers ?? []).some(([x, y, , , f]) => f === r.floor + 1 && x > r.x - 0.2 && x < r.x + r.w && y > r.y - 0.2 && y < r.y + r.h)) continue;
    const foot = drawing.footprints[r.floor], sides = (["S", "N", "E", "W"] as Side[]).filter((s) => foot && Math.abs({ N: foot[1] + foot[3] - r.y - r.h, S: r.y - foot[1], E: foot[0] + foot[2] - r.x - r.w, W: r.x - foot[0] }[s]) < 0.3), s = sides.find((k) => k === road) ?? sides[0];
    if (!foot || !s) continue;
    const flat = s === "N" || s === "S", [lo, hi] = flat ? [r.x, r.x + r.w] : [r.y, r.y + r.h], o = drawing.openings.find((q) => q.kind === "window" && q.room === r.id && (flat ? Math.abs(q.rect[1] - (s === "N" ? r.y + r.h : r.y)) < 0.3 && q.rect[2] > q.rect[3] : Math.abs(q.rect[0] - (s === "E" ? r.x + r.w : r.x)) < 0.3 && q.rect[3] > q.rect[2]));
    const u = o ? (flat ? o.rect[0] + o.rect[2] / 2 : o.rect[1] + o.rect[3] / 2) : (lo + hi) / 2, wide = Math.min(1.9, 2 * Math.min(u - lo, hi - u) + 0.2), free = { N: D - foot[1] - foot[3], S: foot[1], E: W - foot[0] - foot[2], W: foot[0] }[s], post = o ? o.sill + o.height + 0.06 : 2.1;
    if (wide < 0.8 || free < 0.35 || post > FH - 0.5) continue;
    const [px, py] = { N: [u, foot[1] + foot[3]], S: [u, foot[1]], E: [foot[0] + foot[2], u], W: [foot[0], u] }[s];
    const put: Put = (kind, g, a, low, v) => shapes.push({ kind, shape: g.translate(a, low, v).rotateY(FACE[s]).translate(px - W / 2, r.floor * FH, D / 2 - py), floor: r.floor });
    for (const k of [-1, 1]) put(STONE, turned(COLUMN(post - 0.5, 0.06), 18), k * (wide / 2 - 0.1), 0.5, 0.1), put(RED, block(0.26, 0.5, 0.24, 0.012), k * (wide / 2 - 0.1), 0, 0.1);
    put(STONE, block(wide, 0.1, 0.24, 0.01), 0, post, 0.12); put(RED, block(wide + 0.08, 0.04, 0.28, 0.008), 0, post + 0.1, 0.14); gopuram(put, wide * 0.95, 0.24, post + 0.14, Math.min(post + 1.5, FH * (plan.floors - r.floor) + 0.9), 4);
  }
  return { shapes, blocks };
}

export function temples(view: View, out: Piece[]): void {
  const { plan, drawing, interior: fit } = view, W = plan.plot.width_m, D = plan.plot.depth_m, FH = drawing.floor_height, H = FH - 0.12;
  for (const r of plan.rooms) if (r.type === "pooja" && r.style?.look === "temple") {
    const add = adder(out, FH, r.floor), clear = Math.min(H, fit?.ceilings.find((c) => c.room === r.id)?.clear ?? H);
    // the gate of the temple, on the side people come from
    for (const o of drawing.openings) {
      const door = plan.doors.find((d) => d.id === o.id);
      if (o.kind === "window" || o.floor !== r.floor || !door || (door.room !== r.id && door.to !== r.id)) continue;
      const [x, y, w, h] = o.rect, along = w > h, from: Side = along ? (y > r.y + r.h / 2 ? "N" : "S") : x > r.x + r.w / 2 ? "E" : "W", mx = x + w / 2, my = y + h / 2, face = (along ? h : w) / 2, wide = along ? w : h;
      const put: Put = (kind, g, u, low, v) => add(kind, g, new Matrix4().makeTranslation(mx - W / 2, 0, D / 2 - my).multiply(new Matrix4().makeRotationY(FACE[from])).multiply(new Matrix4().makeTranslation(u, low, v + face)));
      const boards = (fit?.boards ?? []).filter((b) => b.floor === r.floor && b.room !== r.id && Math.hypot(b.x - mx, b.y - my) < wide / 2 + 0.45).map((b) => ({ N: -(b.x - mx), S: b.x - mx, E: b.y - my, W: -(b.y - my) })[from] * (from === "N" || from === "S" ? 1 : 1));
      const free = (k: number) => !boards.some((u) => Math.sign(u) === k), post = o.height + 0.05;
      for (const k of [-1, 1]) if (free(k)) { put(STONE, turned(COLUMN(post, 0.052), 18), k * (wide / 2 + 0.115), 0, 0.075); put("brass", turned([[0.05, 0], [0.056, 0.012], [0.05, 0.024]], 18), k * (wide / 2 + 0.115), post * 0.5, 0.075); }
      put(STONE, block(wide + 0.4, 0.1, 0.17, 0.01), 0, post, 0.085); put(RED, block(wide + 0.46, 0.035, 0.2, 0.006), 0, post + 0.1, 0.1);
      gopuram(put, wide + 0.34, 0.17, post + 0.135, Math.max(post + 0.4, Math.min(H, fit?.ceilings.find((c) => c.room === (door.room === r.id ? door.to : door.room))?.clear ?? H) - 0.03), 3);
      for (const k of [-0.3, 0.3]) put("brass", turned([[0, 0.12], [0.012, 0.115], [0.02, 0.08], [0.036, 0.02], [0.042, 0], [0.036, 0]], 16), k * wide, post - 0.17, 0.11);
    }
    // carved columns in the free corners, bells, and a kolam on the floor
    const e = 0.15, items = (fit?.items ?? []).filter((i) => i.room === r.id), at: Put = (kind, g, x, y, z) => add(kind, g, new Matrix4().makeTranslation(x - W / 2, y, D / 2 - z));
    for (const x of [r.x + e, r.x + r.w - e]) for (const y of [r.y + e, r.y + r.h - e]) {
      const hit = (q: number[], n: number) => x > q[0] - n && x < q[0] + q[2] + n && y > q[1] - n && y < q[1] + q[3] + n;
      if (items.some((i) => hit(i.rect, 0.12)) || drawing.openings.some((o) => o.floor === r.floor && o.kind !== "window" && hit(o.rect, 0.35)) || (fit?.boards ?? []).some((b) => b.floor === r.floor && Math.hypot(b.x - x, b.y - y) < 0.35) || drawing.swings.some((s) => s.floor === r.floor && Math.hypot(s.hinge[0] - x, s.hinge[1] - y) < 0.35)) continue;
      at(STONE, turned(COLUMN(clear, 0.085), 20), x, 0, y); at(RED, block(0.27, 0.06, 0.27, 0.01), x, clear - 0.14, y);
    }
    const altar = items.find((i) => i.kind === "altar"), ax = altar ? altar.rect[0] + altar.rect[2] / 2 : r.x + r.w / 2, ay = altar ? altar.rect[1] + altar.rect[3] / 2 : r.y + r.h / 2, cx = r.x + r.w / 2, cy = r.y + r.h / 2, dx = Math.sign(cx - ax) * Math.min(1.15, Math.abs(cx - ax)), dy = Math.sign(cy - ay) * Math.min(1.15, Math.abs(cy - ay)), side = altar?.wall === "N" || altar?.wall === "S", kx = side ? ax : ax + dx, ky = side ? ay + dy : ay, size = Math.min(0.55, r.w / 2 - 0.3, r.h / 2 - 0.3);
    if (size > 0.2) {
      for (const [k, n, kind] of [[1, 24, "linen"], [0.78, 16, "tail"], [0.52, 12, "linen"], [0.26, 6, "brass"]] as [number, number, Kind][]) for (let i = 0; i < n; i++) { const a = (i / n) * 6.283; at(kind, soft(size * 0.16 * (k + 0.3), 0.006, size * 0.09, 0.9, 1, 8).rotateY(a), kx + Math.cos(a) * size * k * 0.92, 0.004, ky - Math.sin(a) * size * k * 0.92); }
      for (const k of [-1, 1]) { const bx = side ? kx + k * 0.42 : kx, by = side ? ky : ky + k * 0.42, y = Math.max(1.95, clear - 0.75); at("brass", rod(0.005, clear - y - 0.1, 0.005, 6), bx, y + 0.1, by); at("brass", turned([[0, 0.13], [0.016, 0.125], [0.028, 0.09], [0.05, 0.025], [0.06, 0], [0.052, 0]], 18), bx, y, by); at("brass", soft(0.02, 0.03, 0.02, 1, 1, 8), bx, y - 0.02, by); }
    }
  }
}
/** Ganesha in brass, for the altar of a temple pooja. */
export const deity = () => figure("ganesha", 0.34, 0.44, 0.24);

/** A handrail between the two flights of the stairs, in the material of the stairs. */
export function handrails(view: View, out: Piece[]): void {
  const { plan, drawing } = view, W = plan.plot.width_m, D = plan.plot.depth_m, FH = drawing.floor_height;
  for (const r of plan.rooms) if (r.type === "stair" && plan.rooms.some((o) => o.type === "stair" && o.floor === r.floor + 1)) {
    const add = adder(out, FH, r.floor), look = r.style?.look ?? "", long = r.h >= r.w, run = long ? r.h : r.w, half = (long ? r.w : r.h) / 2, first = run - 0.9 - 2, rise = FH / 18, far = farFoot(r);
    const spot = (s: number, a: number, y: number): [number, number, number] => { const v = far ? run - s : s; return long ? [r.x + a - W / 2, y, D / 2 - r.y - v] : [r.x + v - W / 2, y, D / 2 - r.y - a]; };
    const put = (kind: Kind, g: ReturnType<typeof block>, p: [number, number, number] = [0, 0, 0]) => add(kind, g, new Matrix4().makeTranslation(...p));
    const top: Kind = look === "steel" ? "chrome" : look === "glass" ? "chrome" : look === "stone" ? "stone" : look === "wood" ? TEAK : "wood", thin: Kind = look === "wood" ? TEAK : look === "steel" || look === "glass" ? "chrome" : look === "stone" ? "stone" : "iron", fat = look === "wood" || look === "stone" ? 0.032 : 0.02;
    for (const [a, up] of [[half - 0.05, 0], [half + 0.03, 1]] as const) {
      const y = (k: number) => (up ? FH - rise * (k + 1) : rise * (k + 1)), s = (k: number) => first + (k + 0.5) * 0.25;
      put(top, pipe([spot(s(0) - 0.1, a, y(0) + 0.88 + (up ? rise * 0.4 : -rise * 0.4)), spot(s(7) + 0.1, a, y(7) + 0.88 + (up ? -rise * 0.4 : rise * 0.4))], fat, 10));
      for (let k = 0; k < 8; k++) {
        if (look === "glass") continue;
        if (look === "steel") { if (k % 3 === 0 || k === 7) put(thin, rod(0.016, 0.88, 0.016, 10), spot(s(k), a, y(k))); continue; }
        if (look === "wood" || look === "stone") put(thin, turned([[0.012, 0], [0.022, 0.02], [0.022, 0.12], [0.012, 0.16], [0.024, 0.38], [0.012, 0.62], [0.018, 0.72], [0.013, 0.88]], 10), spot(s(k), a, y(k)));
        else for (const q of [-0.06, 0.06]) put(thin, rod(0.007, 0.88 + (up ? -1 : 1) * q * (rise / 0.25), 0.007, 8), spot(s(k) + q, a, y(k)));
      }
      if (look === "steel") for (const h of [0.25, 0.46, 0.67]) put("chrome", pipe([spot(s(0), a, y(0) + h), spot(s(7), a, y(7) + h)], 0.007, 8));
      if (look === "glass") for (const [p, q] of [[0, 3], [4, 7]]) { const c = [spot(s(p) - 0.1, a, y(p) + 0.1), spot(s(q) + 0.1, a, y(q) + 0.1), spot(s(q) + 0.1, a, y(q) + 0.84), spot(s(p) - 0.1, a, y(p) + 0.84)], along = (c0: [number, number, number]) => (long ? c0[2] : c0[0]), m = along(c[0]); put("rail", plate(c.map((v): [number, number] => [along(v) - m, v[1]]), 0.012).rotateY(long ? -Math.PI / 2 : 0), long ? [c[0][0], 0, m] : [m, 0, c[0][2]]); }
      if (look === "wood" || look === "steel" || look === "glass") for (const b of [up ? half + 0.03 : 0.03, up ? half * 2 - 0.03 : half - 0.05]) {                        // beams under the open steps
        const p = spot(s(0) - 0.13, b, y(0) + (up ? 0 : -rise) - 0.02), q = spot(s(7) + 0.13, b, y(7) + (up ? -rise : 0) - 0.02), along = (v: [number, number, number]) => (long ? v[2] : v[0]);
        put(look === "wood" ? TEAK : DARK, plate([[0, p[1] - 0.12], [along(q) - along(p), q[1] - 0.12], [along(q) - along(p), q[1] + 0.05], [0, p[1] + 0.05]], 0.04).rotateY(long ? -Math.PI / 2 : 0), long ? [p[0] + 0.02, 0, p[2]] : [p[0], 0, p[2] - 0.02]);
      }
    }
    if (look === "wood" || look === "stone") for (const [s, y, h] of [[first - 0.03, 0, 1.08], [run - 0.9 + 0.04, FH / 2, 1.05]]) { put(top, turned([[0.05, 0], [0.05, 0.2], [0.034, 0.26], [0.048, 0.5], [0.032, h - 0.22], [0.05, h - 0.16], [0.05, h - 0.03], [0, h]], 16), spot(s, half - 0.01, y)); put(top, soft(0.09, 0.09, 0.09, 1, 1, 14), spot(s, half - 0.01, y + h - 0.02)); }
  }
}

/** Two tall panes. One of them slides over the other when the door is used. */
export function glassDoors(view: View, out: Piece[]): void {
  const { plan, drawing } = view, W = plan.plot.width_m, D = plan.plot.depth_m, FH = drawing.floor_height, trim: Kind = surface("none", view.interior?.finish.trim ?? "#454b4e", 0.4);
  for (const o of drawing.openings) if (o.kind === "glass") {
    const [x, y, w, h] = o.rect, along = w > h, long = along ? w : h, add = adder(out, FH, o.floor), H = o.height;
    const put = (kind: Kind, g: ReturnType<typeof block>, u: number, low: number, v: number) => add(kind, g, new Matrix4().makeTranslation(x + w / 2 - W / 2, 0, D / 2 - y - h / 2).multiply(new Matrix4().makeRotationY(along ? 0 : Math.PI / 2)).multiply(new Matrix4().makeTranslation(u, low, v)));
    const pane = (u: number, v: number) => { const n = long / 2 + 0.03; put("rail", block(n - 0.08, H - 0.16, 0.01, 0.002), u, 0.09, v); for (const k of [-1, 1]) put(trim, block(0.05, H - 0.05, 0.032, 0.006), u + k * (n / 2 - 0.025), 0.02, v); for (const q of [0.02, H - 0.09]) put(trim, block(n - 0.05, 0.06, 0.032, 0.006), u, q, v); };
    put(trim, block(long, 0.05, 0.12, 0.006), 0, H - 0.05, 0); put(trim, block(long, 0.018, 0.12, 0.004), 0, 0, 0); for (const k of [-1, 1]) put(trim, block(0.04, H, 0.12, 0.006), k * (long / 2 - 0.02), 0, 0);
    pane(long / 4 - 0.01, -0.025);
    add.tag = { use: `door:${o.id}`, move: { id: `door:${o.id}`, how: "slide", at: [0, 0, 0], by: 1, along: along ? [long / 2 - 0.05, 0] : [0, -(long / 2 - 0.05)] } };
    pane(-long / 4 + 0.01, 0.025); for (const v of [0.05, -0.0]) put("chrome", block(0.018, 0.3, 0.018, 0.006), -long / 2 + 0.07, 0.95, v);
  }
}
