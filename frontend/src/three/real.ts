import { type BufferGeometry, Euler, Matrix4, Quaternion, Vector3 } from "three";
import type { Board, Item, Rect, Room, Side, View } from "../api/types";
import { type Box, SLAB } from "./buildScene";
import { fountain, hanging, potted, statue } from "./garden";
import { deity, glassDoors, gopuram, handrails, temples } from "./temple";
import { HANGS, known, liftDoors, shaft, thing } from "./things";
import { block, drape, pipe, plate, rod, skin, soft, turned } from "./shapes";

/** One shape with its material, already in its place. Items keep the size and place they have on the plan. */
export interface Piece { shape: BufferGeometry; kind: Box["kind"]; floor: number; low: number; high: number; tall?: boolean; over?: boolean;
  item?: string; use?: string; move?: Move }

/** How a part moves when it is used in the walk: it turns on a hinge, slides, spins, tips like a switch, or stretches like a curtain. */
export interface Move { id: string; how: "hinge" | "slide" | "spin" | "tip" | "stretch"; at: [number, number, number]; by: number; along?: [number, number] }
/** Modular switches: one module is a switch, and a socket or a fan regulator takes two. At most eight stand side by side. */
export const SIZE = { switch: 1, big: 1, regulator: 2, socket: 2 } as const, MODULE = 0.0235, ROW = 0.056;
export function modules(keys: Board["keys"], most = 8): { rows: number[][]; across: number } {
  const rows: number[][] = [], wide: number[] = [];
  keys.forEach(([kind], k) => { const i = rows.length - 1; if (i < 0 || wide[i] + SIZE[kind] > most) { rows.push([k]); wide.push(SIZE[kind]); } else { rows[i].push(k); wide[i] += SIZE[kind]; } });
  return { rows: rows.length ? rows : [[]], across: Math.max(2, ...wide) };
}
export interface Screen { item: string; at: [number, number, number]; turn: number; w: number; h: number; floor: number }
export interface Water { item: string; at: [number, number, number]; h: number; wide: number; floor: number }
export interface Real { pieces: Piece[]; screens: Screen[]; water: Water[] }

type Add = ((kind: Box["kind"], shape: BufferGeometry, m: Matrix4) => void) & { tag: Pick<Piece, "use" | "move"> };

const TURN: Record<Side, number> = { N: 0, S: Math.PI, W: Math.PI / 2, E: -Math.PI / 2 };
type Tilt = [number, number, number];
interface Put {
  (kind: Box["kind"], shape: BufferGeometry, u: number, v: number, y: number, tilt?: Tilt): void;
  /** The place on the floor in the 3D view, and 1 or -1: which way u runs when seen from the front. */
  spot: (u: number, v: number) => [number, number];
  hand: number; turn: number;
  /** Marks everything put by the function as something to use, or as a part that moves. */
  as: (tag: Pick<Piece, "use" | "move">, body: () => void) => void;
}

/** Puts shapes against a wall: u runs along it, v comes out from it. */
export function against(add: Add, [x, y, w, h]: Rect, wall: Side, W: number, D: number): Put {
  const spot = (u: number, v: number): [number, number] => {
    const [px, py] = { N: [x + u, y + h - v], S: [x + u, y + v], E: [x + w - v, y + u], W: [x + v, y + u] }[wall];
    return [px - W / 2, D / 2 - py];
  };
  const put = (kind: Box["kind"], shape: BufferGeometry, u: number, v: number, up: number, tilt: Tilt = [0, 0, 0]) => {
    const [px, pz] = spot(u, v);
    const turn = new Quaternion().setFromEuler(new Euler(0, TURN[wall], 0)).multiply(new Quaternion().setFromEuler(new Euler(...tilt)));
    add(kind, shape, new Matrix4().compose(new Vector3(px, up, pz), turn, new Vector3(1, 1, 1)));
  };
  const as = (tag: Pick<Piece, "use" | "move">, body: () => void) => { const old = add.tag; add.tag = { ...old, ...tag }; body(); add.tag = old; };
  return Object.assign(put, { spot, as, hand: wall === "N" || wall === "W" ? 1 : -1, turn: TURN[wall] });
}
/** An upright shape laid on its side, so that it runs along the wall with its middle where it is put. */
const lying = (g: BufferGeometry, long: number): BufferGeometry => g.translate(0, -long / 2, 0).rotateZ(-Math.PI / 2);

function legs(put: Put, w: number, d: number, h: number, inset = 0.07, kind: Box["kind"] = "dark", from = 0) {
  for (const u of [inset, w - inset]) for (const v of [inset, d - inset]) put(kind, rod(0.014, h, 0.022), u, v + from, 0);
}
const bar = (long: number, r = 0.006): BufferGeometry => pipe([[0, 0, 0], [0, 0.004, 0.03], [0, 0.03, 0.036], [0, long - 0.03, 0.036], [0, long - 0.004, 0.03], [0, long, 0]], r, 8);

function bed(put: Put, i: Item, w: number, d: number) {
  const n = i.style === "single" ? 1 : 2, tufts = Math.max(2, Math.round(w / 0.42));
  put("dark", block(w, 1.05, 0.05, 0.02), w / 2, 0.027, 0);
  for (let k = 0; k < tufts; k++) put("shade2", soft(w / tufts - 0.012, 0.52, 0.09, 0.3, 0.22, 18), (w * (k + 0.5)) / tufts, 0.062, 0.48);
  put("wood", block(w, 0.2, d - 0.08, 0.025, 2), w / 2, d / 2 + 0.02, 0.12);
  legs(put, w, d - 0.1, 0.13, 0.1);
  put("linen", block(w - 0.06, 0.24, d - 0.13, 0.075, 4), w / 2, d / 2 + 0.02, 0.31);
  put("cloth", soft(w + 0.03, 0.3, d - 0.78, 0.22, 0.1, 40), w / 2, d - (d - 0.78) / 2 + 0.005, 0.29);                    // quilt
  put("linen", soft(w + 0.035, 0.12, 0.3, 0.45, 0.12, 30), w / 2, 0.86, 0.495);                                              // its turned edge
  put("accent", soft(w + 0.045, 0.26, 0.42, 0.18, 0.1, 30), w / 2, d - 0.45, 0.352);                                           // runner
  const pw = Math.min(0.68, (w - 0.06 * (n + 1)) / n);
  for (let k = 0; k < n; k++) {
    put("linen", soft(pw, 0.17, 0.44, 0.75, 0.42), (w * (2 * k + 1)) / (2 * n), 0.31, 0.54, [0.24, 0, 0]);
    put("pale", soft(pw * 0.72, 0.15, 0.36, 0.75, 0.42), (w * (2 * k + 1)) / (2 * n), 0.47, 0.58, [0.62, 0, 0]);
  }
}

function wardrobe(put: Put, i: Item, w: number, d: number, h: number) {
  const doors = i.parts.filter((p) => p[6] === "pale").length;
  if (!doors) {                                                                                                               // open shelves with clothes
    const sides = i.parts.filter((p) => p[6] === "wood" && p[5] - p[4] > 1).length - 1, n = Math.max(1, sides - 1);
    put("wood", block(w, h, 0.02, 0.004), w / 2, 0.01, 0);
    for (let k = 0; k <= n; k++) put("wood", block(0.022, h, d, 0.005), Math.min(w - 0.011, Math.max(0.011, (w * k) / n)), d / 2, 0);
    for (const y of [0.06, 0.42, 1.78, h - 0.022]) put("wood", block(w, 0.022, d, 0.005), w / 2, d / 2, y);
    put("chrome", lying(rod(0.012, w - 0.05), w - 0.05), w / 2, d / 2, 1.7);
    for (let u = 0.1, k = 0; u < w - 0.08; u += 0.065, k++) put((["cloth", "linen", "accent", "shade2", "pale"] as const)[k % 5], soft(0.045, 0.72 + 0.12 * Math.sin(k * 3), 0.38, 0.35, 0.5, 10), u, d / 2, 0.88 - 0.12 * Math.sin(k * 3));
    return;
  }
  const sliding = i.style === "sliding", one = w / doors;
  put("wood", block(w, h - 0.02, 0.012, 0.004), w / 2, 0.006, 0);
  for (const u of [0.009, w - 0.009, ...(doors > 2 ? [w / 2] : [])]) put("wood", block(0.018, h - 0.02, d - 0.028, 0.004), u, (d - 0.028) / 2, 0);
  for (const y of [0.06, 0.42, h - 0.42, h - 0.05]) put("wood", block(w - 0.02, 0.018, d - 0.05, 0.004), w / 2, (d - 0.05) / 2, y);
  put("chrome", lying(rod(0.011, w - 0.04, 0.011, 10), w - 0.04), w / 2, d / 2, h - 0.5);
  for (let u = 0.12, k = 0; u < w - 0.1; u += 0.14, k++) put((["cloth", "linen", "accent", "shade2", "curtain"] as const)[k % 5], soft(0.06, 0.75 + 0.1 * Math.sin(k * 3), 0.4, 0.35, 0.5, 10), u, d / 2 - 0.02, h - 1.3 - 0.1 * Math.sin(k * 3));
  put("dark", block(w - 0.02, 0.07, 0.02, 0.004), w / 2, d - 0.04, 0);
  put("wood", block(w + 0.02, 0.03, d + 0.01, 0.01), w / 2, d / 2, h - 0.03);
  for (let k = 0; k < doors; k++) {
    const u = one * (k + 0.5), v = d - 0.014 - (sliding && k % 2 ? 0.012 : 0), tall = h - 0.12, left = k % 2 === 0, id = `${i.id}:${k}`;
    const [hx, hz] = put.spot(left ? one * k : one * (k + 1), d - 0.02), [ax, az] = put.spot(0, 0), [bx, bz] = put.spot(one * (left ? 0.94 : -0.94), 0);
    put.as({ use: `open:${id}`, move: sliding ? { id, how: "slide", at: [0, 0, 0], by: 1, along: [bx - ax, bz - az] } : { id, how: "hinge", at: [hx, 0, hz], by: (left ? -1.8 : 1.8) * put.hand } }, () => {
    put("pale", block(one - 0.008, tall, 0.022, 0.005), u, v, 0.08);
    for (const [low, high] of sliding ? [[0.03, tall - 0.03]] : [[0.07, tall * 0.42], [tall * 0.42 + 0.06, tall - 0.07]]) put(sliding && k % 2 ? "mirror" : "pale", block(one - 0.13, high - low, 0.012, 0.005), u, v + 0.012, 0.08 + low);
    const edge = k % 2 ? one * k + 0.035 : one * (k + 1) - 0.035;
    if (sliding) put("chrome", block(0.016, tall, 0.012, 0.004), edge + (k % 2 ? -0.022 : 0.022), v + 0.014, 0.08);
    else put("chrome", bar(0.32), edge, v + 0.01, 0.9);
    });
  }
}

function sofa(put: Put, i: Item, w: number, d: number) {
  const inner = w - 0.36, seats = Math.max(1, Math.round(inner / 0.66)), one = inner / seats, longer = i.parts.find((p, k) => k > 3 && p[6] === "pale");
  put("cloth", block(w - 0.02, 0.2, d - 0.03, 0.05, 3), w / 2, d / 2, 0.1);
  put("cloth", soft(w - 0.05, 0.62, 0.24, 0.24, 0.16, 32), w / 2, 0.12, 0.22, [-0.07, 0, 0]);
  for (const u of [0.095, w - 0.095]) put("cloth", soft(0.2, 0.5, d - 0.02, 0.3, 0.16, 26), u, d / 2 + 0.01, 0.12);
  for (let k = 0; k < seats; k++) {
    const u = 0.18 + one * (k + 0.5);
    put("cloth", soft(one - 0.008, 0.2, d - 0.24, 0.32, 0.18, 26), u, 0.2 + (d - 0.22) / 2, 0.27);
    put("cloth", soft(one - 0.015, 0.44, 0.2, 0.5, 0.3, 22), u, 0.3, 0.43, [-0.2, 0, 0]);
  }
  put("accent", soft(0.42, 0.42, 0.14, 0.62, 0.4, 18), 0.36, 0.44, 0.44, [-0.32, 0.35 * put.hand, 0]);
  if (seats > 1) put("pale", soft(0.4, 0.4, 0.13, 0.62, 0.4, 18), w - 0.36, 0.44, 0.44, [-0.32, -0.35 * put.hand, 0]);
  legs(put, w, d, 0.11, 0.08);
  return longer;
}

function tv(put: Put, i: Item, w: number, d: number, h: number) {
  const screen = i.parts.find((p) => p[6] === "screen")!, size = Math.max(screen[2] - screen[0], screen[3] - screen[1]), tall = screen[5] - screen[4];
  const back = i.style === "slab" ? Math.max(size, w) : i.style === "cabinet" ? 0 : size + 0.2, y = screen[4];
  if (back) {
    const n = Math.round(back / 0.075), low = i.style === "slab" ? 0.7 : 0.45, high = i.style === "slab" ? y + tall + 0.15 : h;
    put("dark", block(back, high - low, 0.012, 0.003), w / 2, 0.007, low);
    for (let k = 0; k < n; k++) put("wood", block(back / n - 0.014, high - low, 0.016, 0.005), w / 2 - back / 2 + (back * (k + 0.5)) / n, 0.018, low);
  }
  put.as({ use: `tv:${i.id}` }, () => {
    put("black", block(size, tall, 0.022, 0.008, 2), w / 2, 0.055, y);
    put("screen", block(size - 0.016, tall - 0.022, 0.006, 0.003), w / 2, 0.066, y + 0.014);
  });
  put("black", block(size * 0.5, tall * 0.4, 0.03, 0.01), w / 2, 0.035, y + tall * 0.3);
  const low = i.style === "slab" ? 0.45 : i.style === "cabinet" ? 0.1 : 0, high = i.style === "slab" ? 0.6 : 0.45, n = Math.max(2, Math.round(w / 0.6));
  put("wood", block(w, high - low, d - 0.02, 0.012, 2), w / 2, (d - 0.02) / 2, low);
  for (let k = 0; k < n; k++) {
    put("pale", block(w / n - 0.014, high - low - 0.03, 0.018, 0.005), (w * (k + 0.5)) / n, d - 0.012, low + 0.015);
    put("brass", block(0.12, 0.008, 0.014, 0.003), (w * (k + 0.5)) / n, d + 0.002, high - 0.045);
  }
  if (i.style === "cabinet") legs(put, w, d, 0.11);
  const side = (w - size - 0.2) / 2;
  if (i.style !== "slab" && i.style !== "cabinet" && side > 0.1) for (const u of [side / 2, w - side / 2]) {
    put("wood", block(side, h - 0.45, d - 0.1, 0.01), u, (d - 0.1) / 2, 0.45);
    put("pale", block(side - 0.012, h - 0.47, 0.018, 0.005), u, d - 0.092, 0.46); put("chrome", bar(0.25), u + (u < w / 2 ? side / 2 - 0.04 : 0.04 - side / 2), d - 0.082, 1);
  }
}

function chair(put: Put, u: number, v: number, away: boolean) {
  // away: its back is on the far side from the wall
  const s = away ? 1 : -1, turn = away ? 0 : Math.PI;
  put("cloth", soft(0.45, 0.085, 0.43, 0.4, 0.3, 18), u, v, 0.405);
  put("wood", block(0.43, 0.03, 0.42, 0.012), u, v, 0.385);
  for (const x of [-0.18, 0.18]) {
    put("wood", rod(0.012, 0.39, 0.02), u + x, v - s * 0.175, 0);
    put("wood", pipe([[0, 0, 0.03], [0, 0.4, 0], [0, 0.66, 0.02], [0, 0.9, 0.055]], 0.016, 8), u + x, v + s * 0.185, 0, [0, turn, 0]);
  }
  put("cloth", soft(0.37, 0.34, 0.05, 0.45, 0.3, 16), u, v + s * 0.215, 0.54, [0.09 * s, 0, 0]);
  put("wood", pipe([[-0.185, 0, 0], [0, 0.012, 0.018], [0.185, 0, 0]], 0.018, 8), u, v + s * 0.24, 0.89, [0, turn, 0]);
}

function table(put: Put, i: Item, w: number, d: number) {
  put("wood", block(w, 0.04, d, 0.018, 3), w / 2, d / 2, 0.71);
  put("dark", block(w - 0.16, 0.07, d - 0.16, 0.01), w / 2, d / 2, 0.64);
  for (const u of [0.085, w - 0.085]) for (const v of [0.085, d - 0.085]) put("wood", rod(0.02, 0.71, 0.036), u, v, 0);
  const n = i.parts.filter((p) => p[6] === "cloth").length / 2;
  for (let k = 0; k < n; k++) { const u = (w * (2 * k + 1)) / (2 * n); chair(put, u, -0.055, false); chair(put, u, d + 0.055, true); }
  put("ceramic", turned([[0, 0], [0.07, 0], [0.09, 0.012], [0.15, 0.05], [0.165, 0.075], [0.155, 0.075], [0.09, 0.025], [0, 0.018]]), w / 2, d / 2, 0.75);
}

function toilet(put: Put, i: Item, w: number, d: number) {
  if (i.style !== "western") {                                                                                                  // Indian pan, set in the floor
    put("ceramic", block(w, 0.03, d, 0.028, 3), w / 2, d / 2, 0);
    put("black", soft(0.2, 0.012, d - 0.2, 0.4, 0.9, 28), w / 2, d / 2 + 0.01, 0.026);
    put("ceramic", soft(0.17, 0.012, d - 0.24, 0.5, 0.9, 28), w / 2, d / 2 + 0.01, 0.0275);
    for (const u of [0.068, w - 0.068]) { put("ceramic", soft(0.1, 0.03, 0.3, 0.4, 0.5), u, d / 2 + 0.02, 0.022); for (let k = 0; k < 7; k++) put("ceramic", block(0.08, 0.006, 0.012, 0.003), u, d / 2 - 0.09 + k * 0.036, 0.05); }
    put("ceramic", block(0.36, 0.3, 0.13, 0.035, 3), w / 2, 0.07, 0.9); put("chrome", pipe([[0, 0.9, 0], [0, 0.3, 0], [0, 0.06, 0.03]], 0.016), w / 2, 0.05, 0);
    return;
  }
  const c = 0.2 + (d - 0.2) / 2;
  put("ceramic", block(w, 0.38, 0.17, 0.035, 4), w / 2, 0.09, 0.4);
  put("ceramic", block(w + 0.012, 0.03, 0.185, 0.014, 2), w / 2, 0.092, 0.775);
  put("chrome", rod(0.022, 0.012), w / 2, 0.09, 0.803);
  put("ceramic", turned([[0.115, 0], [0.12, 0.02], [0.1, 0.1], [0.105, 0.2], [0.15, 0.3], [0.182, 0.37], [0.185, 0.395], [0, 0.395]], 32).scale(1, 1, 1.36), w / 2, c, 0);
  put("ceramic", block(0.2, 0.36, 0.22, 0.05, 3), w / 2, 0.18, 0);
  put("linen", soft(w, 0.045, d - 0.19, 0.3, 0.86, 32), w / 2, c + 0.005, 0.392);
  put("chrome", pipe([[0, 0, 0], [0, 0.12, 0.05], [0, 0.32, 0.03]], 0.008), w - 0.0, 0.03, 0.42);                                 // hand spray
}

const tap = (): BufferGeometry => pipe([[0, 0, 0], [0, 0.12, 0], [0, 0.2, 0.03], [0, 0.215, 0.08], [0, 0.17, 0.12]], 0.011, 10);

function basin(put: Put, w: number, d: number) {
  put("ceramic", turned([[0.1, 0], [0.105, 0.02], [0.07, 0.12], [0.062, 0.5], [0.09, 0.7]], 28), w / 2, 0.15, 0);
  const bowl: [number, number][] = [[0.07, 0], [0.17, 0.04], [0.245, 0.1], [0.272, 0.145], [0.275, 0.16], [0.262, 0.163], [0.225, 0.12], [0.14, 0.05], [0.03, 0.035], [0, 0.035]];
  put("ceramic", turned(bowl, 40).scale(w / 0.55, 1, (d - 0.06) / 0.55), w / 2, d / 2 + 0.03, 0.66);
  put("ceramic", block(w * 0.8, 0.06, 0.12, 0.02, 2), w / 2, 0.06, 0.765);
  put("chrome", rod(0.02, 0.008), w / 2, d / 2 + 0.03, 0.695); put("chrome", tap(), w / 2, 0.075, 0.82); put("chrome", block(0.012, 0.012, 0.06, 0.005), w / 2, 0.05, 0.96);
  put("mirror", block(0.46, 0.62, 0.012, 0.005), w / 2, 0.016, 1.2);
  put("chrome", pipe([[-0.23, 0.05, 0], [-0.23, 0.57, 0], [-0.18, 0.62, 0], [0.18, 0.62, 0], [0.23, 0.57, 0], [0.23, 0.05, 0], [0.18, 0, 0], [-0.18, 0, 0], [-0.23, 0.05, 0]], 0.009, 8), w / 2, 0.02, 1.2);
}

function shower(put: Put, w: number, d: number) {
  put("tilewet", block(w, 0.012, d, 0.004), w / 2, d / 2, 0);
  put("chrome", block(0.11, 0.004, 0.11, 0.002), w / 2, d / 2, 0.012);
  put("chrome", pipe([[0, 0, 0], [0, 0.95, 0], [0, 1.05, 0.05], [0, 1.07, 0.27]], 0.011), w / 2, 0.035, 1.03);
  put("chrome", turned([[0, 0.03], [0.02, 0.03], [0.03, 0.014], [0.105, 0.01], [0.11, 0], [0, 0]], 32), w / 2, 0.3, 2.065);
  put("chrome", block(0.2, 0.05, 0.05, 0.022, 3), w / 2, 0.035, 1.0);
  for (const s of [-1, 1]) put("chrome", turned([[0.024, 0], [0.028, 0.02], [0.018, 0.045], [0, 0.047]], 16), w / 2 + s * 0.1, 0.035, 1.025, [0, 0, -s * put.hand * Math.PI / 2]);
  put("chrome", pipe([[0, 0, 0], [0.05, -0.3, 0.02], [0.13, -0.42, 0.02], [0.19, -0.1, 0.02], [0.2, 0.18, 0.01]].map(([a, b, c]): Tilt => [a * put.hand, b, c]), 0.007, 8), w / 2, 0.05, 1.0);
  put("chrome", turned([[0, 0.02], [0.03, 0.018], [0.035, 0], [0, 0]], 16), w / 2 + 0.2, 0.05, 1.18, [1.1, 0, 0]);
}

function fridge(put: Put, id: string, w: number, d: number, h: number) {
  const deep = d - 0.075;
  for (const u of [0.018, w - 0.018]) put("steel", block(0.036, h - 0.03, deep, 0.008), u, deep / 2, 0.03);
  put("steel", block(w, h - 0.03, 0.03, 0.008), w / 2, 0.015, 0.03);
  for (const y of [0.03, 1.13, h - 0.035]) put("ceramic", block(w - 0.03, 0.035, deep - 0.01, 0.005), w / 2, deep / 2, y);
  put("ceramic", block(w - 0.07, h - 0.1, 0.006, 0.002), w / 2, 0.034, 0.05); put("glow", block(0.12, 0.015, 0.05, 0.005), w / 2, deep / 2, 1.112);
  for (const y of [0.36, 0.62, 0.88, 1.45]) put("rail", block(w - 0.08, 0.008, deep - 0.08, 0.003), w / 2, deep / 2, y);
  for (const [k, u, y] of [["accent", 0.2, 0.368], ["ceramic", 0.42, 0.368], ["brass", 0.3, 0.628], ["cloth", 0.5, 0.628], ["linen", 0.24, 0.888]] as const) put(k, turned([[0, 0], [0.045, 0], [0.048, 0.1], [0.025, 0.14], [0.025, 0.17], [0, 0.17]], 14), Math.min(u, w - 0.1), deep * 0.55, y);
  put("black", block(w - 0.04, 0.05, d - 0.09, 0.01), w / 2, (d - 0.05) / 2, 0);
  const [hx, hz] = put.spot(w - 0.01, d - 0.06);
  [[0.05, 1.15], [1.162, h]].forEach(([low, high], k) => put.as({ use: `open:${id}:${k}`, move: { id: `${id}:${k}`, how: "hinge", at: [hx, 0, hz], by: 1.8 * put.hand } }, () => {
    put("steel", block(w, high - low, 0.065, 0.025, 4), w / 2, d - 0.035, low); put("chrome", bar(k ? 0.3 : 0.5, 0.011), 0.06, d - 0.004, k ? 1.2 : 0.6);
  }));
}

function altar(put: Put, w: number, d: number, h: number, temple = 0) {
  put("wood", block(w, 0.72, d - 0.03, 0.012), w / 2, (d - 0.03) / 2, 0); put("wood", block(w + 0.02, 0.035, d + 0.01, 0.014, 2), w / 2, d / 2, 0.715);
  for (const k of [0, 1]) { put("pale2", block(w / 2 - 0.05, 0.56, 0.018, 0.006), w * (0.25 + k * 0.5), d - 0.024, 0.08); put("wood", block(w / 2 - 0.15, 0.42, 0.014, 0.006), w * (0.25 + k * 0.5), d - 0.014, 0.15);
    put("brass", soft(0.022, 0.022, 0.022, 1, 1, 10), w / 2 + (k ? 0.05 : -0.05), d + 0.002, 0.4); }
  const top = h - 0.15, post: [number, number][] = [[0.034, 0], [0.034, 0.03], [0.022, 0.05], [0.026, 0.12], [0.018, 0.2], [0.018, top - 1.0], [0.026, top - 0.92], [0.02, top - 0.86], [0.034, top - 0.8], [0.034, top - 0.75]];
  for (const u of [0.04, w - 0.04]) { put("wood", turned(post, 18), u, d - 0.045, 0.75); put("wood", turned(post, 18), u, 0.04, 0.75); }
  put("pale2", block(w - 0.06, top - 0.75, 0.018, 0.004), w / 2, 0.012, 0.75);
  const arch: [number, number][] = [[-w / 2 + 0.05, 0], ...Array.from({ length: 13 }, (_, k): [number, number] => { const a = Math.PI - (k / 12) * Math.PI; return [Math.cos(a) * (w / 2 - 0.09), 0.02 + Math.sin(a) * 0.12]; }), [w / 2 - 0.05, 0], [w / 2 - 0.05, 0.17], [-w / 2 + 0.05, 0.17]];
  put("wood", plate(arch, 0.02, 0.003), w / 2, d - 0.055, top - 0.15);
  if (temple) {                                                                                          // the tower over the shrine goes up to the ceiling
    gopuram((kind, g, u, y, v) => put(kind, g, w / 2 + u, v + 0.01, y), w * 0.98, d * 0.92, top + 0.02, temple, 4);
    for (const m of deity()) put(m.kind, m.shape, w / 2, d * 0.36, 0.75);
    for (const u of [0.2, 0.8]) { put("brass", turned([[0.05, 0], [0.055, 0.012], [0.02, 0.03], [0.01, 0.2], [0.045, 0.22], [0.05, 0.235], [0, 0.23]], 16), w * u, d * 0.72, 0.75); put("glow", soft(0.014, 0.04, 0.014, 1, 1, 8), w * u, d * 0.72, 0.985); }
    return;
  }
  [[1.03, 0.045], [0.82, 0.045], [0.6, 0.04], [0.38, 0.035]].forEach(([k, n], j, all) => put("wood", block(w * k, n, d * k, 0.012, 2), w / 2, d / 2, top + all.slice(0, j).reduce((s, a) => s + a[1], 0)));
  put("brass", turned([[0.05, 0], [0.055, 0.02], [0.02, 0.05], [0.012, 0.09], [0, 0.11]], 18), w / 2, d / 2, h - 0.005);
  // brass lamp with a flame
  put("brass", turned([[0.07, 0], [0.075, 0.012], [0.03, 0.03], [0.012, 0.05], [0.018, 0.09], [0.01, 0.12], [0.012, 0.2], [0.07, 0.225], [0.075, 0.24], [0.03, 0.235], [0.012, 0.25], [0.016, 0.28], [0, 0.32]], 20), w / 2, d / 2 + 0.03, 0.75);
  for (let k = 0; k < 5; k++) { const a = (k / 5) * 6.28; put("glow", soft(0.012, 0.035, 0.012, 1, 1, 8), w / 2 + Math.cos(a) * 0.062, d / 2 + 0.03 + Math.sin(a) * 0.062, 0.985); }
  put("brass", turned([[0, 0.09], [0.014, 0.085], [0.022, 0.05], [0.036, 0], [0.03, 0]], 16), w * 0.8, d / 2 + 0.05, 0.75);
}

function lamp(put: Put, id: string, u: number, v: number, y: number) {
  put.as({ use: `lamp:${id}` }, () => {
  put("brass", turned([[0.055, 0], [0.058, 0.01], [0.02, 0.022], [0.012, 0.05], [0.026, 0.09], [0.01, 0.13], [0.008, 0.2]], 20), u, v, y);
  put("shade", turned([[0.076, 0], [0.052, 0.14]], 28), u, v, y + 0.16);
  });
}

function smaller(put: Put, i: Item, w: number, d: number, h: number): boolean {
  if (i.kind === "coffee") {
    put("wood", block(w, 0.035, d, 0.016, 3), w / 2, d / 2, 0.385); put("dark", block(w - 0.14, 0.018, d - 0.12, 0.006), w / 2, d / 2, 0.13);
    for (const u of [0.07, w - 0.07]) for (const v of [0.07, d - 0.07]) put("dark", rod(0.013, 0.39, 0.02), u, v, 0);
    put("ceramic", turned([[0, 0], [0.05, 0], [0.1, 0.035], [0.115, 0.06], [0.106, 0.06], [0.05, 0.012], [0, 0.01]]), w * 0.64, d / 2, 0.42);
  } else if (i.kind === "bedside") {
    put("wood", block(w, 0.42, d - 0.02, 0.014, 2), w / 2, (d - 0.02) / 2, 0.13); legs(put, w, d, 0.14, 0.05);
    for (const y of [0.15, 0.345]) { put("pale", block(w - 0.03, 0.18, 0.016, 0.006), w / 2, d - 0.014, y); put("brass", block(0.1, 0.009, 0.018, 0.004), w / 2, d + 0.002, y + 0.09); }
    lamp(put, i.id, w - 0.085, 0.17, 0.55);                          // beside the bedside switches, not in front of them
  } else if (i.kind === "study" || i.kind === "dresser") {
    put("wood", block(w, 0.035, d, 0.012, 2), w / 2, d / 2, 0.705); put("pale", block(w - 0.1, 0.11, 0.018, 0.006), w / 2, d - 0.03, 0.59); put("wood", block(w - 0.08, 0.12, d - 0.06, 0.006), w / 2, d / 2 - 0.02, 0.585);
    for (const u of [0.04, w - 0.04]) for (const v of [0.05, d - 0.05]) put("wood", rod(0.013, 0.705, 0.022), u, v, 0);
    for (const u of [w * 0.3, w * 0.7]) put("brass", block(0.1, 0.009, 0.018, 0.004), u, d - 0.016, 0.64);
    if (i.kind === "study") { chair(put, w / 2, d + 0.12, true); lamp(put, i.id, w - 0.16, 0.16, 0.74); }
    else {
      put("mirror", soft(w - 0.24, 0.92, 0.014, 0.12, 0.9, 40), w / 2, 0.022, 0.82); put("brass", soft(w - 0.2, 0.96, 0.012, 0.12, 0.9, 40), w / 2, 0.014, 0.8);
      put("cloth", soft(0.36, 0.13, 0.34, 0.4, 0.85, 24), w / 2, d - 0.07, 0.34); for (const a of [0.8, 2.4, 3.9, 5.5]) put("dark", rod(0.011, 0.36, 0.016), w / 2 + Math.cos(a) * 0.12, d - 0.07 + Math.sin(a) * 0.12, 0);
    }
  } else if (i.kind === "washer") {
    put("ceramic", block(w, h, d - 0.01, 0.025, 3), w / 2, d / 2, 0); put("chrome", turned([[0.13, 0], [0.175, 0], [0.18, 0.02], [0.14, 0.03]], 32), w / 2, d - 0.005, h * 0.48, [Math.PI / 2, 0, 0]);
    put("screen", soft(0.29, 0.05, 0.29, 1, 1, 24), w / 2, d - 0.02, h * 0.48, [Math.PI / 2, 0, 0]); put("black", block(w * 0.4, 0.05, 0.006, 0.002), w * 0.7, d - 0.004, h - 0.1); put("chrome", rod(0.026, 0.02), w * 0.28, d - 0.006, h - 0.075, [Math.PI / 2, 0, 0]);
  } else if (i.kind === "shoes") {
    put("wood", block(w, h - 0.03, d - 0.02, 0.01), w / 2, (d - 0.02) / 2, 0); put("wood", block(w + 0.02, 0.03, d + 0.01, 0.012, 2), w / 2, d / 2, h - 0.03);
    for (const k of [0, 1]) { for (let j = 0; j * 0.055 < h - 0.16; j++) put("pale", block(w / 2 - 0.05, 0.042, 0.014, 0.005), w * (0.25 + k * 0.5), d - 0.014, 0.05 + j * 0.055, [0.3, 0, 0]); put("brass", soft(0.022, 0.022, 0.022, 1, 1, 10), w / 2 + (k ? 0.03 : -0.03), d + 0.006, h * 0.6); }
  } else return false;
  return true;
}

type Ring = [x: number, low: number, high: number, wide: number];
/** The shape of a type of car, in shares of its length, height and half width. The nose is at 0.5. */
interface Form { body: Ring[]; cabin: Ring[]; roof: Ring[]; sharp: number; wheels: [number, number]; r: number; belt: number; doors: number[]; handles: number[]; screenFoot: number; screenTop: number; rear: [number, number]; roofLow: number; light: number }
const SHAPES: Record<string, Form> = {
  hatchback: { sharp: 0.42, wheels: [-0.305, 0.31], r: 0.3, belt: 0.61, doors: [0.12, -0.1, -0.32], handles: [-0.06, -0.27], screenFoot: 0.25, screenTop: 0.06, rear: [-0.41, -0.34], roofLow: -0.35, light: 0.39,
    body: [[-0.5, 0.38, 0.55, 0.76], [-0.488, 0.24, 0.62, 0.87], [-0.44, 0.17, 0.655, 0.95], [-0.3, 0.14, 0.655, 1], [0, 0.13, 0.63, 1], [0.2, 0.14, 0.61, 1], [0.34, 0.15, 0.575, 0.98], [0.43, 0.16, 0.52, 0.93], [0.483, 0.2, 0.46, 0.84], [0.5, 0.27, 0.4, 0.72]],
    cabin: [[-0.478, 0.6, 0.63, 0.8], [-0.44, 0.6, 0.84, 0.86], [-0.38, 0.58, 0.945, 0.88], [-0.2, 0.58, 0.985, 0.89], [0, 0.58, 0.96, 0.88], [0.09, 0.57, 0.88, 0.87], [0.2, 0.57, 0.71, 0.85], [0.265, 0.56, 0.6, 0.82]],
    roof: [[-0.455, 0.85, 0.862, 0.6], [-0.4, 0.915, 0.952, 0.655], [-0.2, 0.955, 1, 0.69], [-0.02, 0.94, 0.975, 0.675], [0.07, 0.885, 0.905, 0.63]] },
  sedan: { sharp: 0.42, wheels: [-0.3, 0.315], r: 0.315, belt: 0.62, doors: [0.14, -0.06, -0.25], handles: [-0.02, -0.21], screenFoot: 0.24, screenTop: 0.07, rear: [-0.36, -0.22], roofLow: -0.22, light: 0.42,
    body: [[-0.5, 0.36, 0.6, 0.74], [-0.488, 0.24, 0.68, 0.87], [-0.44, 0.17, 0.7, 0.95], [-0.3, 0.14, 0.685, 1], [0, 0.13, 0.64, 1], [0.2, 0.14, 0.625, 1], [0.34, 0.15, 0.585, 0.98], [0.44, 0.17, 0.53, 0.92], [0.485, 0.21, 0.47, 0.82], [0.5, 0.28, 0.42, 0.7]],
    cabin: [[-0.385, 0.62, 0.66, 0.8], [-0.33, 0.62, 0.78, 0.83], [-0.23, 0.6, 0.94, 0.86], [-0.1, 0.6, 0.985, 0.88], [0, 0.6, 0.97, 0.88], [0.08, 0.59, 0.9, 0.87], [0.18, 0.58, 0.74, 0.85], [0.255, 0.57, 0.61, 0.82]],
    roof: [[-0.27, 0.875, 0.89, 0.62], [-0.22, 0.925, 0.955, 0.655], [-0.1, 0.955, 1, 0.685], [0, 0.945, 0.985, 0.675], [0.07, 0.895, 0.915, 0.63]] },
  suv: { sharp: 0.34, wheels: [-0.3, 0.31], r: 0.355, belt: 0.62, doors: [0.13, -0.09, -0.31], handles: [-0.05, -0.26], screenFoot: 0.235, screenTop: 0.09, rear: [-0.45, -0.41], roofLow: -0.42, light: 0.46,
    body: [[-0.5, 0.34, 0.56, 0.84], [-0.488, 0.24, 0.63, 0.92], [-0.44, 0.19, 0.65, 0.97], [-0.3, 0.17, 0.645, 1], [0, 0.17, 0.63, 1], [0.2, 0.17, 0.62, 1], [0.34, 0.18, 0.6, 0.99], [0.44, 0.19, 0.57, 0.95], [0.485, 0.22, 0.53, 0.88], [0.5, 0.27, 0.48, 0.8]],
    cabin: [[-0.485, 0.61, 0.64, 0.86], [-0.465, 0.6, 0.84, 0.88], [-0.43, 0.6, 0.93, 0.89], [-0.2, 0.6, 0.96, 0.9], [0.02, 0.6, 0.94, 0.89], [0.1, 0.59, 0.87, 0.88], [0.18, 0.58, 0.73, 0.87], [0.25, 0.57, 0.61, 0.85]],
    roof: [[-0.475, 0.875, 0.89, 0.67], [-0.43, 0.905, 0.945, 0.71], [-0.2, 0.93, 0.975, 0.735], [0.02, 0.915, 0.955, 0.725], [0.1, 0.865, 0.885, 0.69]] },
  muv: { sharp: 0.36, wheels: [-0.31, 0.32], r: 0.33, belt: 0.57, doors: [0.17, -0.05, -0.27], handles: [-0.01, -0.22], screenFoot: 0.3, screenTop: 0.13, rear: [-0.45, -0.42], roofLow: -0.43, light: 0.41,
    body: [[-0.5, 0.32, 0.5, 0.82], [-0.488, 0.22, 0.57, 0.91], [-0.44, 0.16, 0.6, 0.97], [-0.3, 0.14, 0.595, 1], [0, 0.13, 0.58, 1], [0.24, 0.14, 0.57, 1], [0.36, 0.15, 0.55, 0.98], [0.44, 0.17, 0.51, 0.93], [0.485, 0.2, 0.46, 0.85], [0.5, 0.26, 0.41, 0.74]],
    cabin: [[-0.485, 0.56, 0.6, 0.86], [-0.47, 0.55, 0.84, 0.88], [-0.43, 0.55, 0.95, 0.89], [-0.2, 0.55, 0.985, 0.9], [0.05, 0.55, 0.96, 0.89], [0.14, 0.54, 0.88, 0.88], [0.24, 0.54, 0.7, 0.86], [0.315, 0.53, 0.56, 0.84]],
    roof: [[-0.475, 0.88, 0.9, 0.67], [-0.43, 0.925, 0.965, 0.71], [-0.2, 0.955, 1, 0.735], [0.05, 0.935, 0.975, 0.725], [0.14, 0.875, 0.895, 0.69]] },
  "4x4": { sharp: 0.22, wheels: [-0.29, 0.31], r: 0.39, belt: 0.64, doors: [0.14, -0.07, -0.28], handles: [-0.03, -0.23], screenFoot: 0.215, screenTop: 0.12, rear: [-0.45, -0.435], roofLow: -0.44, light: 0.49,
    body: [[-0.475, 0.3, 0.6, 0.92], [-0.465, 0.24, 0.655, 0.97], [-0.42, 0.22, 0.66, 0.985], [-0.3, 0.2, 0.655, 1], [0, 0.2, 0.65, 1], [0.2, 0.2, 0.65, 1], [0.34, 0.21, 0.64, 1], [0.44, 0.22, 0.625, 0.985], [0.488, 0.24, 0.6, 0.95], [0.5, 0.28, 0.56, 0.9]],
    cabin: [[-0.468, 0.62, 0.66, 0.92], [-0.46, 0.62, 0.86, 0.925], [-0.44, 0.62, 0.915, 0.93], [-0.2, 0.62, 0.925, 0.93], [0.06, 0.62, 0.92, 0.93], [0.12, 0.61, 0.89, 0.925], [0.175, 0.61, 0.76, 0.92], [0.225, 0.6, 0.64, 0.91]],
    roof: [[-0.465, 0.885, 0.9, 0.77], [-0.44, 0.895, 0.93, 0.795], [-0.2, 0.9, 0.945, 0.8], [0.06, 0.895, 0.935, 0.795], [0.125, 0.875, 0.895, 0.77]] },
};
interface Made { kind: Box["kind"]; shape: BufferGeometry }
/** A car of one type in the size drawn on the plan. Its nose points along x. */
export function car(long: number, wide: number, tall: number, style = "hatchback"): Made[] {
  const half = wide / 2, out: Made[] = [], add = (kind: Box["kind"], shape: BufferGeometry, x = 0, y = 0, z = 0) => out.push({ kind, shape: shape.translate(x, y, z) });
  /** A wheel on each side. The spare one is flat against the back. */
  const wheel = (x: number, r: number, s: number, y = r, broad = 1) => {
    const put = (kind: Box["kind"], g: BufferGeometry, away: number) => add(kind, s ? g.rotateX((s * Math.PI) / 2) : g.rotateZ(Math.PI / 2), x + (s ? 0 : -away), y, s ? s * half + s * away : 0), k = r / 0.3;
    if (s) put("black", rod(r * 1.16, 0.2, r * 1.16, 32), -0.205);
    put("tyre", turned([[0.19 * k, 0], [r - 0.02, 0], [r, 0.03], [r, 0.15 * broad], [r - 0.025, 0.185 * broad], [0.2 * k, 0.19 * broad]], 36), -0.175 * broad);
    put("black", rod(0.2 * k, 0.15, 0.2 * k, 28), -0.165); put("chrome", turned([[0.185 * k, 0.15], [0.205 * k, 0.16], [0.205 * k, 0.178], [0.188 * k, 0.178]], 32), -0.165); put("chrome", turned([[0.05, 0.15], [0.05, 0.17], [0, 0.178]], 16), -0.165);
    for (let i = 0; i < 5; i++) put("chrome", block(0.036 * k, 0.02, 0.17 * k, 0.007).translate(0, 0.15, 0.108 * k).rotateY((i / 5) * Math.PI * 2), -0.165);
  };
  const plates = (y: number, front = 0.506, back = 0.498) => { for (const e of [1, -1]) add("linen", block(0.012, 0.1, 0.46, 0.005), e * (e > 0 ? front : back) * long, y * tall); };
  if (style === "jeep") {
    const deck = 0.52 * tall, r = 0.38;
    add("paint", skin(([[-0.45, 0.27, 0.5, 0.86], [-0.44, 0.25, 0.53, 0.88], [-0.2, 0.24, 0.53, 0.88], [0.14, 0.24, 0.53, 0.88], [0.16, 0.24, 0.555, 0.86], [0.3, 0.26, 0.55, 0.72], [0.44, 0.28, 0.53, 0.6], [0.455, 0.3, 0.51, 0.58]] as Ring[]).map(([x, a, b, k]) => ({ x: x * long, low: a * tall, high: b * tall, half: half * k })), 0.2, 44));
    add("black", block(0.58 * long, 0.012, wide * 0.8, 0.004), -0.145 * long, deck + 0.004);                                                            // the open floor
    for (const s of [-1, 1]) {
      for (const x of [-0.3, 0.33]) add("black", soft(0.95, 0.09, 0.3, 0.3, 0.5, 20), x * long, 0.43 * tall, s * half * 0.84);                            // flat mudguards
      add("black", block(0.36 * long, 0.05, 0.16, 0.02, 2), 0.02 * long, 0.2 * tall, s * half * 0.9);                                                    // the step
      add("paint", block(0.3 * long, 0.075 * tall, 0.03, 0.012, 2), -0.29 * long, deck, s * half * 0.86);
      add("black", pipe([[0.15 * long, deck, s * half * 0.8], [0.115 * long, 0.92 * tall, s * half * 0.74]], 0.026, 8));                                    // the front glass stands up
      add("black", pipe([[-0.16 * long, deck, s * half * 0.8], [-0.16 * long, 0.9 * tall, s * half * 0.76], [-0.18 * long, 0.965 * tall, s * half * 0.66], [-0.18 * long, 0.975 * tall, 0]], 0.03, 10)); add("black", pipe([[-0.17 * long, 0.95 * tall, s * half * 0.7], [-0.42 * long, deck + 0.02, s * half * 0.8]], 0.026, 8));
      add("black", pipe([[-0.17 * long, 0.95 * tall, s * half * 0.7], [0.115 * long, 0.92 * tall, s * half * 0.74]], 0.022, 8));
      add("glow", turned([[0, 0], [0.09, 0], [0.1, 0.03], [0, 0.03]], 24).rotateZ(-Math.PI / 2), 0.452 * long, 0.435 * tall, s * half * 0.4); add("tail", block(0.03, 0.14, 0.1, 0.01, 2), -0.452 * long, 0.38 * tall, s * half * 0.76);
      add("black", block(0.06, 0.13, 0.17, 0.03, 2), 0.13 * long, 0.62 * tall, s * (half * 0.84 + 0.08));
      add("cloth", soft(0.46, 0.17, 0.48, 0.35, 0.3, 18), 0.0, deck, s * half * 0.42); add("cloth", soft(0.16, 0.56, 0.46, 0.4, 0.3, 18).rotateZ(0.16), -0.055 * long, deck + 0.1, s * half * 0.42); add("cloth", soft(0.11, 0.17, 0.26, 0.5, 0.4, 14), -0.08 * long, deck + 0.64, s * half * 0.42);
      for (const x of [-0.3, 0.33]) wheel(x * long, r, s, r, 1.15);
    }
    add("cloth", soft(0.42, 0.17, wide * 0.72, 0.35, 0.3, 18), -0.3 * long, deck); add("cloth", soft(0.14, 0.46, wide * 0.72, 0.4, 0.3, 18).rotateZ(0.14), -0.365 * long, deck + 0.1);
    for (const y of [0.545, 0.92]) add("black", lying(rod(0.024, wide * 0.76), wide * 0.76).rotateY(Math.PI / 2), (y > 0.6 ? 0.115 : 0.148) * long, y * tall);
    add("shade", block(0.008, 0.36 * tall, wide * 0.74, 0.003).rotateZ(0.075), 0.146 * long, 0.55 * tall);
    add("black", block(0.05, 0.11 * tall, wide * 0.62, 0.01), 0.15 * long, deck); add("black", turned([[0.17, 0], [0.185, 0.012], [0.17, 0.024], [0.155, 0.012], [0.17, 0]], 28).rotateZ(1.2), 0.1 * long, deck + 0.24, -half * 0.42);
    for (let i = -3; i <= 3; i++) add("black", block(0.02, 0.15 * tall, 0.045, 0.008), 0.456 * long, 0.36 * tall, i * 0.075);                                 // upright slots in front
    add("black", block(0.13, 0.13, wide * 0.86, 0.03, 3), 0.475 * long, 0.23 * tall); add("black", block(0.11, 0.12, wide * 0.8, 0.03, 3), -0.465 * long, 0.23 * tall);
    wheel(-0.455 * long, r * 0.95, 0, 0.5 * tall, 0.9); plates(0.245, 0.496, 0.482);
    return out.filter((p) => p.kind !== "shade");
  }
  const c = SHAPES[style] ?? SHAPES.hatchback, high = style === "suv" || style === "4x4", box = style === "4x4";
  const rings = (list: Ring[], top: number) => list.map(([x, a, b, k]) => ({ x: x * long, low: a * tall, high: b * tall, half: half * k, top: half * k * top }));
  add("paint", skin(rings(c.body, 0.93), c.sharp, 44)); add("screen", skin(rings(c.cabin, box ? 0.88 : high ? 0.82 : 0.76), box ? 0.2 : 0.4, 40)); add("paint", skin(rings(c.roof, 1), box ? 0.25 : 0.45, 32));
  const cabin = c.cabin, roof = c.roof, edge = roof[2][3], up = (x: number) => { const i = Math.max(1, roof.findIndex((q) => q[0] >= x)), [p, q] = [roof[i - 1], roof[i]], k = (x - p[0]) / (q[0] - p[0]); return p[1] + (q[1] - p[1]) * k; };
  const foot = cabin[cabin.length - 1][3], mid = (c.screenFoot + c.screenTop) / 2, pillar = c.doors[1], last = c.doors[2];
  for (const s of [-1, 1]) {
    const side = (points: [number, number, number][], r: number, kind: Box["kind"] = "paint") => add(kind, pipe(points.map(([x, y, k]) => [x * long, y * tall, s * half * k]), r, 8));
    side([[c.screenFoot, c.belt - 0.005, foot + 0.01], [mid, (c.belt + up(roof[4][0])) / 2 + 0.02, (foot + edge) / 2], [c.screenTop, up(roof[4][0]) + 0.015, roof[4][3] + 0.03], [roof[3][0], roof[3][1], roof[3][3]]], 0.026);
    side([[pillar, c.belt, cabin[3][3]], [pillar - 0.01, (c.belt + 0.95) / 2, (cabin[3][3] + edge) / 2 + 0.01], [pillar - 0.02, up(pillar - 0.02), edge]], 0.03, "black");
    side([[c.rear[0], c.belt + 0.01, cabin[1][3] + 0.01], [(c.rear[0] + c.rear[1]) / 2, (c.belt + 0.95) / 2 + 0.01, (cabin[1][3] + edge) / 2], [c.rear[1], up(Math.max(roof[0][0], c.rear[1])), roof[1][3]]], box ? 0.04 : 0.05);
    if (high || style === "muv") side([[last, c.belt, cabin[3][3]], [last - 0.005, (c.belt + 0.93) / 2, (cabin[3][3] + edge) / 2 + 0.01], [last - 0.01, up(last), edge - 0.01]], 0.028, "black");
    side([[roof[3][0], roof[3][1] + 0.005, roof[3][3]], [roof[2][0], roof[2][1] + 0.01, roof[2][3]], [c.roofLow, roof[1][1] + 0.02, roof[1][3]]], 0.024);
    for (const x of c.doors) side([[x, c.belt, 0.955], [x + 0.004, 0.42, 1.003], [x, 0.21, 0.975]], 0.0035, "black");                                      // door lines
    for (const x of c.handles) add("chrome", block(0.17, 0.022, 0.022, 0.01, 2), x * long, (c.belt - 0.08) * tall, s * half * 0.985);
    side([[0.36, 0.17 + (high ? 0.03 : 0), 0.95], [0, 0.155 + (high ? 0.03 : 0), 0.985], [-0.36, 0.165 + (high ? 0.03 : 0), 0.96]], high ? 0.05 : 0.028, "black");
    add("paint", soft(0.13, high ? 0.15 : 0.12, 0.17, 0.6, 0.6, 14), (c.screenFoot - 0.075) * long, (c.belt + 0.02) * tall, s * (half + 0.045));
    if (box) add("glow", turned([[0, 0], [0.1, 0], [0.11, 0.03], [0, 0.04]], 24).rotateZ(-Math.PI / 2), 0.5 * long, c.light * tall, s * half * 0.68); else add("glow", soft(0.3, 0.13, 0.3, 0.7, 0.7, 16).rotateY(s * 0.5), 0.447 * long, c.light * tall, s * half * (high ? 0.74 : 0.68));
    add("tail", soft(0.12, high || style === "muv" ? 0.34 : style === "sedan" ? 0.16 : 0.26, style === "sedan" ? 0.36 : 0.2, 0.5, 0.5, 14), (box ? -0.462 : -0.476) * long, (style === "sedan" ? 0.52 : 0.42) * tall, s * half * (box ? 0.82 : 0.74));
    for (const x of c.wheels) { wheel(x * long, c.r, s); if (high) add("black", turned([[c.r * 1.14, 0], [c.r * 1.26, 0], [c.r * 1.26, 0.03], [c.r * 1.14, 0.03]], 40).rotateX(Math.PI / 2), x * long, c.r, s > 0 ? half * 0.985 : -half * 0.985 - 0.03); }
    if (high || style === "muv") { const a = (c.roofLow + 0.03) * long, b = 0.02 * long, y = (roof[2][2] - 0.005) * tall, z = s * half * (edge - 0.09); add("chrome", pipe([[a, y - 0.02, z], [a + 0.1, y + 0.045, z], [b - 0.1, y + 0.045, z], [b, y - 0.02, z]], 0.014, 8)); }
  }
  add("black", soft(0.12, 0.15, wide * 0.5, 0.4, 0.3, 18), 0.478 * long, (high ? 0.24 : 0.205) * tall); add("chrome", soft(0.05, high ? 0.1 : 0.028, wide * (high ? 0.42 : 0.36), 0.5, 0.4, 14), 0.5 * long - (high ? 0.02 : 0), (high ? 0.42 : 0.365) * tall);
  if (box) {
    wheel(-0.462 * long, c.r * 0.9, 0, 0.55 * tall, 0.9);
    for (let i = 0; i < 6; i++) add("black", block(0.03, 0.02, wide * 0.68, 0.006), (-0.38 + i * 0.075) * long, 0.962 * tall);                                 // the rack on the roof
    add("black", block(0.09, 0.14, wide * 0.94, 0.03, 3), 0.488 * long, 0.23 * tall);
  }
  plates(high ? 0.3 : 0.27, box ? 0.512 : 0.506, box ? 0.476 : 0.498);
  return out;
}

/** The kitchen counter follows its parts, which can run along up to three walls. */
function counter(i: Item, room: Room, water: Water[], FH: number, add: Add, W: number, D: number) {
  const wallOf = (x: number, y: number, w: number, h: number, along = w >= h): Side => (along ? (y - room.y < room.y + room.h - y - h ? "S" : "N") : x - room.x < room.x + room.w - x - w ? "W" : "E");
  for (const [x0, y0, x1, y1, low, high, kind] of i.parts) {
    const w = x1 - x0, h = y1 - y0, along = w >= h, n = along ? w : h, d = along ? h : w, box: Rect = [x0, y0, w, h];
    const is = (a: number, b: number) => Math.abs(low - a) < 0.002 && Math.abs(high - b) < 0.002;
    const flat = (r = 0.006, k: Box["kind"] = kind as Box["kind"], smooth = 1) => add(k, block(w, high - low, h, r, smooth), new Matrix4().makeTranslation(x0 + w / 2 - W / 2, low, D / 2 - y0 - h / 2));
    if (kind === "white" && d < 0.03) {                                                                                         // shutters with a handle on top
      const mid = room[along ? "y" : "x"] + room[along ? "h" : "w"] / 2, side: Side = along ? (y0 < mid ? "S" : "N") : x0 < mid ? "W" : "E", put = against(add, box, side, W, D);
      put("ceramic2", block(n, high - low, d, 0.004), n / 2, d / 2, low); put("chrome", lying(bar(Math.min(0.2, n * 0.4)), Math.min(0.2, n * 0.4)), n / 2, d, high - 0.06);
    } else if (is(0.85, 0.856)) {                                                                                               // sink
      const put = against(add, box, wallOf(x0, y0, w, h), W, D);
      for (const [a, b, u, v] of [[n, 0.03, n / 2, 0.015], [n, 0.03, n / 2, d - 0.015], [0.03, d, 0.015, d / 2], [0.03, d, n - 0.015, d / 2]]) put("chrome", block(a, 0.012, b, 0.005, 2), u, v, 0.848);
      put("sink", block(n - 0.05, 0.004, d - 0.05, 0.002), n / 2, d / 2, 0.8505); put("chrome", turned([[0, 0.004], [0.034, 0.004], [0.04, 0]], 20), n / 2, d / 2, 0.8545);
    } else if (is(0.85, 1.1)) { const put = against(add, box, wallOf(...(i.parts.filter((p) => Math.abs(p[5] - 0.856) < 0.002).map((p) => [p[0], p[1], p[2] - p[0], p[3] - p[1]])[0] as [number, number, number, number])), W, D); put.as({ use: `tap:${i.id}` }, () => put("chrome", tap().scale(1.2, 1.15, 1.2), n / 2, 0, 0.85)); const [tx, tz] = put.spot(n / 2, 0.144); water.push({ item: i.id, at: [tx, i.floor * FH + 0.856, tz], h: 0.19, wide: 0.007, floor: i.floor }); put("chrome", block(0.014, 0.014, 0.07, 0.006), n / 2 + 0.03, 0.02, 0.9); }
    else if (is(0.85, 0.87)) {                                                                                                  // glass hob with two burners
      const put = against(add, box, wallOf(x0, y0, w, h), W, D);
      put("screen", block(n, 0.018, d, 0.008, 2), n / 2, d / 2, 0.85);
      for (const u of [0.17, 0.43]) {
        put("chrome", turned([[0.085, 0], [0.085, 0.004], [0.05, 0.006], [0, 0.006]], 28), u, 0.25, 0.868); put("black", turned([[0.045, 0], [0.047, 0.014], [0.03, 0.02], [0, 0.02]], 24), u, 0.25, 0.872);
        for (let k = 0; k < 4; k++) put("black", block(0.012, 0.012, 0.075, 0.004), u + Math.sin((k * Math.PI) / 2) * 0.07, 0.25 + Math.cos((k * Math.PI) / 2) * 0.07, 0.892, [0, (k * Math.PI) / 2, 0]);
        put("chrome", rod(0.019, 0.022, 0.016), u, d - 0.05, 0.866);
      }
    } else if (is(0.87, 0.89)) continue;
    else if (is(1.55, 1.62)) {                                                                                                  // chimney
      const put = against(add, box, wallOf(x0, y0, w, h), W, D);
      put("chrome", block(n, 0.05, d, 0.01, 2), n / 2, d / 2, 1.55); put("black", block(n - 0.08, 0.004, d - 0.08, 0.002), n / 2, d / 2, 1.547);
      const a = n / 2, b = 0.12, side: [number, number][] = [[-a, 0], [a, 0], [b + 0.04, 0.13], [b, 0.2], [-b, 0.2], [-b - 0.04, 0.13]];
      put("chrome", plate(side, 0.24, 0.004), n / 2, 0.01, 1.6); put("glow", block(0.05, 0.004, 0.05, 0.002), n * 0.25, d * 0.7, 1.545); put("glow", block(0.05, 0.004, 0.05, 0.002), n * 0.75, d * 0.7, 1.545);
    } else if (kind === "pale" && low > 1.2) {                                                                                  // wall cupboards: carcass and shutters
      const put = against(add, box, wallOf(x0, y0, w, h), W, D), doors = Math.max(1, Math.round(n / 0.45)), one = n / doors;
      put("wood", block(n, high - low, d - 0.02, 0.005), n / 2, (d - 0.02) / 2, low);
      for (let k = 0; k < doors; k++) { put("pale", block(one - 0.005, high - low - 0.004, 0.02, 0.005), one * (k + 0.5), d - 0.01, low + 0.002); put("chrome", bar(0.16), k % 2 ? one * k + 0.04 : one * (k + 1) - 0.04, d, low + 0.05); }
    } else flat(kind === "stone" ? 0.012 : 0.005, kind as Box["kind"], kind === "stone" ? 2 : 1);
  }
}

/** Takes shapes in the plan's own heights and lifts them to their floor. */
export function adder(out: Piece[], FH: number, floor: number, more: Partial<Piece> = {}): Add {
  const add = Object.assign((kind: Box["kind"], shape: BufferGeometry, m: Matrix4) => {
    shape.applyMatrix4(m).computeBoundingBox();
    const { min, max } = shape.boundingBox!, low = min.y, high = max.y;      // before the shape goes up to its floor, which moves these too
    out.push({ shape: shape.translate(0, floor * FH, 0), kind, floor, low, high, ...more, ...add.tag });
  }, { tag: {} as Add["tag"] });
  return add;
}

/** Every fitting of the plan as a real shape. */
export function buildReal(view: View): Real {
  const { plan, drawing, interior: fit } = view, { width_m: W, depth_m: D } = plan.plot, FH = drawing.floor_height, H = FH - SLAB, out: Piece[] = [], screens: Screen[] = [], water: Water[] = [];
  const adding = (floor: number, more: Partial<Piece> = {}) => adder(out, FH, floor, more);
  for (const i of fit?.items ?? []) {
    if (i.kind === "car") continue;
    const room = plan.rooms.find((r) => r.id === i.room), [, , rw, rh] = i.rect, wall = i.wall ?? "S", flat = wall === "N" || wall === "S", w = flat ? rw : rh, d = flat ? rh : rw;
    const add = adding(i.floor, { item: i.id, tall: ["wardrobe", "fridge", "altar"].includes(i.kind) }), put = against(add, i.rect, wall, W, D);
    if (i.kind === "counter" && room) counter(i, room, water, FH, add, W, D);
    else if (i.kind === "bed") bed(put, i, w, d);
    else if (i.kind === "wardrobe") wardrobe(put, i, w, d, i.h);
    else if (i.kind === "sofa") {
      const longer = sofa(put, i, w, Math.min(d, 0.9));
      if (longer) { const [x0, y0, x1, y1] = longer, p = against(add, [x0, y0, x1 - x0, y1 - y0], wall, W, D), a = flat ? x1 - x0 : y1 - y0, b = flat ? y1 - y0 : x1 - x0; p("cloth", block(a - 0.02, 0.2, b, 0.05, 3), a / 2, b / 2 - 0.02, 0.1); p("cloth", soft(a - 0.02, 0.2, b, 0.32, 0.16, 26), a / 2, b / 2 - 0.02, 0.27); legs(p, a, b, 0.11, 0.08); }
    } else if (i.kind === "tv") {
      tv(put, i, w, d, i.h);
      const s = i.parts.find((p) => p[6] === "screen")!, wide = Math.max(s[2] - s[0], s[3] - s[1]), [x, z] = put.spot(w / 2, 0.0735);
      screens.push({ item: i.id, at: [x, i.floor * FH + (s[4] + s[5]) / 2 + 0.003, z], turn: put.turn, w: wide - 0.024, h: s[5] - s[4] - 0.03, floor: i.floor });
      // the remote lies on the coffee table, or on the TV unit
      const by = fit!.items.find((o) => o.kind === "coffee" && o.room === i.room), on = by ? against(adding(i.floor, { item: by.id }), by.rect, by.wall ?? "S", W, D) : put, y = by ? 0.42 : i.style === "slab" ? 0.6 : 0.45;
      on.as({ use: `tv:${i.id}` }, () => { on("black", block(0.05, 0.018, 0.17, 0.008, 2), 0.3, by ? 0.25 : d - 0.12, y, [0, 0.4, 0]); on("tail", rod(0.007, 0.004), 0.3 - 0.025 * on.hand, (by ? 0.25 : d - 0.12) - 0.058, y + 0.017); for (let k = 0; k < 6; k++) on("linen", rod(0.005, 0.003, 0.005, 8), 0.3 + ((k % 2) - 0.5) * 0.018, (by ? 0.25 : d - 0.12) - 0.01 + Math.floor(k / 2) * 0.02, y + 0.017); });
    }
    else if (i.kind === "table") table(put, i, w, d);
    else if (i.kind === "toilet") toilet(put, i, w, d);
    else if (i.kind === "basin") put.as({ use: `tap:${i.id}` }, () => { basin(put, w, d); const [x, z] = put.spot(w / 2, 0.195); water.push({ item: i.id, at: [x, i.floor * FH + 0.7, z], h: 0.27, wide: 0.007, floor: i.floor }); });
    else if (i.kind === "shower") put.as({ use: `tap:${i.id}` }, () => { shower(put, w, d); const [x, z] = put.spot(w / 2, 0.3); water.push({ item: i.id, at: [x, i.floor * FH + 0.02, z], h: 2.04, wide: 0.1, floor: i.floor }); });
    else if (i.kind === "fridge") fridge(put, i.id, w, d, i.h);
    else if (i.kind === "altar") altar(put, w, d, i.h, room?.style?.look === "temple" ? Math.min(H, fit?.ceilings.find((c) => c.room === i.room)?.clear ?? H) - 0.04 : 0);
    else if (["statue", "swing", "plant", "fountain"].includes(i.kind)) {
      const top = Math.min(H, fit?.ceilings.find((c) => c.room === i.room && c.style === "full")?.clear ?? H);
      for (const m of i.kind === "statue" ? statue(i.style, w, d, i.h, 0.36) : i.kind === "swing" ? hanging(w, d, top) : i.kind === "plant" ? potted(Math.min(w, d) / 2, i.h) : fountain(Math.min(w, d) / 2, i.h)) put(m.kind, m.shape, w / 2, d / 2, 0);
    }
    else if (known(i.kind) || i.kind === "custom") {
      const low = i.parts[0]?.[4] ?? 0, top = Math.min(H, fit?.ceilings.find((c) => c.room === i.room)?.clear ?? H), up = HANGS.has(i.kind) ? top - i.h : low > 0.1 ? low : 0;
      for (const m of thing(i.kind, w, d, i.h)) put(m.kind, m.shape, w / 2, d / 2, up);
    }
    else if (!smaller(put, i, w, d, i.h)) for (const [x0, y0, x1, y1, low, high, kind] of i.parts) add(kind as Box["kind"], block(x1 - x0, high - low, y1 - y0), new Matrix4().makeTranslation((x0 + x1) / 2 - W / 2, low, D / 2 - (y0 + y1) / 2));
  }
  if (drawing.lift) for (let f = 0; f < plan.floors; f++) {
    const { rect, wall } = drawing.lift, flat = wall === "N" || wall === "S", put = against(adding(f), rect, wall, W, D), w = flat ? rect[2] : rect[3], d = flat ? rect[3] : rect[2];
    for (const m of shaft(w, d, H)) put(m.kind, m.shape, w / 2, d / 2, 0);
    liftDoors(w, H, f, plan.floors).forEach(({ to, made }) => put.as(to === null ? {} : { use: `lift:${f}:${to}` }, () => { for (const m of made) put(m.kind, m.shape, w / 2, d, 0); }));
  }
  const spot = (x: number, y: number): Rect => [x, y, 0, 0];
  const socket = (put: Put, u: number, y: number, v = 0.012) => { put("black", rod(0.006, 0.003), u, v, y + 0.012, [Math.PI / 2, 0, 0]); for (const s of [-1, 1]) put("black", rod(0.0045, 0.003), u + s * 0.011, v, y - 0.009, [Math.PI / 2, 0, 0]); };
  for (const b of fit?.boards ?? []) {
    const put = against(adding(b.floor), spot(b.x, b.y), b.wall, W, D);
    if (b.kind === "panel") { put("steel", block(0.4, 0.3, 0.035, 0.012, 2), 0, 0.018, 1.5); put("screen", block(0.3, 0.07, 0.006, 0.003), 0, 0.036, 1.62); for (let k = 0; k < 8; k++) put("linen", block(0.024, 0.045, 0.01, 0.003), -0.12 + k * 0.034, 0.037, 1.633); continue; }
    // every switch has the same size, so a board with more switches is a larger board
    const { rows, across } = modules(b.keys), wide = across * MODULE + 0.032, tall = rows.length * ROW + 0.026, mid = b.kind === "bedside" ? 0.76 : 1.31, low = mid - tall / 2;
    put.as({ use: `board:${b.id}` }, () => { put("steel", block(wide + 0.01, tall + 0.01, 0.006, 0.003), 0, 0.003, low - 0.005); put("ceramic", block(wide, tall, 0.012, 0.008, 2), 0, 0.007, low); });
    rows.forEach((row, line) => {
      let u = -(row.reduce((s, k) => s + SIZE[b.keys[k][0]], 0) * MODULE) / 2;
      const y = low + tall - 0.013 - ROW * (line + 0.5);
      for (const k of row) {
        const kind = b.keys[k][0], n = SIZE[kind] * MODULE, id = `${b.id}:${k}`, at = u + n / 2, [x, z] = put.spot(at, 0.013);
        u += n;
        if (kind === "socket") { socket(put, at, y, 0.013); continue; }
        put.as({ use: `switch:${id}`, ...(kind === "regulator" ? {} : { move: { id, how: "tip", at: [x, b.floor * FH + y, z], by: put.turn } }) }, () => {
          if (kind === "regulator") { put("steel", rod(0.017, 0.014, 0.015), at, 0.012, y, [Math.PI / 2, 0, 0]); put("black", block(0.003, 0.012, 0.003, 0.001), at, 0.027, y + 0.002); }
          else { put("ceramic", block(MODULE - 0.003, 0.046, 0.012, 0.004), at, 0.015, y - 0.023); put("tail", block(0.006, 0.003, 0.003, 0.001), at, 0.0215, y + 0.014); }
        });
      }
    });
  }
  const clear = new Map((fit?.ceilings ?? []).map((c) => [c.room, c.clear]));
  for (let p of fit?.points ?? []) {
    const add = adding(p.floor, { over: !p.wall, use: `point:${p.id}` }), put = against(add, spot(p.x, p.y), p.wall ?? "S", W, D), centre: [number, number, number] = [p.x - W / 2, p.floor * FH + p.z, D / 2 - p.y], under = Math.min(H, clear.get(p.room) ?? H);
    if (p.kind === "fan") {
      const y = p.z - 0.16;
      put("fan", turned([[0.012, H - y], [0.055, H - y], [0.06, H - y - 0.02], [0.03, H - y - 0.07], [0.012, H - y - 0.08]], 20), 0, 0, y); put("fan", rod(0.011, H - y - 0.12), 0, 0, y + 0.12);
      put.as({ move: { id: p.id, how: "spin", at: centre, by: 1 } }, () => {
      put("fan", turned([[0, 0], [0.04, 0.004], [0.075, 0.022], [0.112, 0.04], [0.118, 0.055], [0.118, 0.085], [0.105, 0.105], [0.05, 0.125], [0.02, 0.17], [0, 0.17]], 32), 0, 0, y); put("brass", turned([[0.1185, 0.06], [0.1205, 0.066], [0.1205, 0.074], [0.1185, 0.08]], 32), 0, 0, y);
      const blade: [number, number][] = [[0.17, -0.045], [0.3, -0.062], [0.5, -0.068], [0.575, -0.06], [0.597, -0.03], [0.6, 0.01], [0.585, 0.045], [0.54, 0.062], [0.32, 0.052], [0.17, 0.04]];
      for (let k = 0; k < 3; k++) {
        const a = (k / 3) * Math.PI * 2 + 0.4;
        put("fan", plate(blade, 0.004, 0.0015).rotateX(-Math.PI / 2 + 0.2).translate(0, 0.055, 0).rotateY(a), 0, 0, y); put("brass", block(0.12, 0.006, 0.035, 0.002).translate(0.155, 0.052, 0).rotateY(a), 0, 0, y);
      }
      });
    } else if (p.kind === "light" && !p.wall) {
      put("ceramic", turned([[0.075, 0], [0.088, 0.003], [0.09, 0.012], [0.085, 0.02], [0, 0.02]], 32), 0, 0, p.z - 0.018); put("glow", turned([[0, 0], [0.074, 0], [0.076, 0.004]], 32), 0, 0, p.z - 0.02);
    } else if (p.kind === "downlight") {
      for (const [x, y] of p.spots) { const at = against(add, spot(x, y), "S", W, D); at("ceramic", turned([[0.05, 0], [0.062, 0.002], [0.064, 0.008], [0, 0.012]], 24), 0, 0, p.z - 0.009); at("glow", turned([[0, 0], [0.049, 0], [0.05, 0.003]], 24), 0, 0, p.z - 0.011); }
    } else if (p.kind === "cove") {                                                                                               // a strip of light on top of the edge of the false ceiling
      const r = plan.rooms.find((q) => q.id === p.room)!, e = 0.6, x0 = r.x + e, y0 = r.y + e, x1 = r.x + r.w - e, y1 = r.y + r.h - e;
      for (const [a, b, c, d] of [[x0, y0, x1, y0], [x0, y1, x1, y1], [x0, y0, x0, y1], [x1, y0, x1, y1]]) {
        const out = [Math.sign(a + c - x0 - x1), Math.sign(b + d - y0 - y1)];
        add("glow", block(Math.max(0.012, c - a), 0.02, Math.max(0.012, d - b), 0.004), new Matrix4().makeTranslation((a + c) / 2 - W / 2 + out[0] * 0.008, p.z + 0.02, D / 2 - (b + d) / 2 - out[1] * 0.008));
        add("white", block(Math.max(0.012, c - a), 0.018, Math.max(0.012, d - b), 0.003), new Matrix4().makeTranslation((a + c) / 2 - W / 2 - out[0] * 0.004, p.z + 0.002, D / 2 - (b + d) / 2 + out[1] * 0.004));
      }
    } else if (p.kind === "porch") {                                                                                              // a lantern on a bracket
      put("iron", block(0.09, 0.2, 0.02, 0.006, 2), 0, 0.01, p.z - 0.06); put("iron", pipe([[0, 0, 0], [0, 0.03, 0.06], [0, 0.02, 0.11]], 0.008), 0, 0.01, p.z + 0.06);
      put("iron", turned([[0.075, 0], [0.02, 0.06], [0, 0.065]], 4), 0, 0.12, p.z + 0.02); put("glow", rod(0.045, 0.15, 0.055, 4), 0, 0.12, p.z - 0.13); put("iron", turned([[0, 0], [0.055, 0], [0.055, 0.015], [0, 0.015]], 4), 0, 0.12, p.z - 0.145);
    } else if (p.kind === "light") {                                                                                             // tube light
      put("ceramic", block(1.2, 0.05, 0.03, 0.012, 2), 0, 0.015, p.z - 0.025); put("glow", lying(rod(0.014, 1.12, 0.014, 12), 1.12), 0, 0.044, p.z); for (const u of [-0.58, 0.58]) put("ceramic", block(0.035, 0.05, 0.055, 0.012, 2), u, 0.03, p.z - 0.025);
    } else if (p.kind === "wall_light" && p.wall) {
      put("brass", turned([[0, 0.018], [0.03, 0.016], [0.042, 0]], 20), 0, 0, p.z, [Math.PI / 2, 0, 0]); put("brass", pipe([[0, 0, 0], [0, 0.005, 0.06], [0, 0.03, 0.09]], 0.007), 0, 0.01, p.z); put("glow", soft(0.1, 0.12, 0.1, 1, 1, 18), 0, 0.1, p.z + 0.03);
    } else if (p.kind === "wall_light") put("glow", block(0.26, 0.012, 0.03, 0.005), 0, 0, p.z - 0.014);
    else if (p.kind === "ac") {
      p = { ...p, z: Math.min(p.z + 0.14, under - 0.32) };                                                                    // above a tube light on the same wall
      put("ceramic", block(0.88, 0.29, 0.2, 0.05, 5), 0, 0.105, p.z); put("black", block(0.76, 0.012, 0.03, 0.004), 0, 0.17, p.z + 0.012, [0.5, 0, 0]); put("ceramic", block(0.78, 0.008, 0.07, 0.003), 0, 0.185, p.z + 0.02, [0.45, 0, 0]);
      put("glow", block(0.03, 0.008, 0.004, 0.001), 0.34, 0.206, p.z + 0.12); put("steel", block(0.8, 0.003, 0.004, 0.001), 0, 0.205, p.z + 0.09);
    } else if (p.kind === "geyser") {
      const y = Math.min(p.z, under - 0.24);
      put("ceramic", turned([[0, 0], [0.08, 0.004], [0.15, 0.03], [0.18, 0.08], [0.18, 0.44], [0.15, 0.49], [0.08, 0.516], [0, 0.52]], 32).translate(0, -0.26, 0).rotateZ(-Math.PI / 2), 0, 0.2, y);
      put("chrome", turned([[0.1815, 0], [0.183, 0.004], [0.183, 0.014], [0.1815, 0.018]], 32).rotateZ(-Math.PI / 2), 0, 0.2, y); put("glow", rod(0.006, 0.006), 0.12, 0.372, y - 0.04, [Math.PI / 2, 0, 0]);
      for (const u of [-0.09, 0.09]) put("chrome", pipe([[0, 0, 0.15], [0, -0.28, 0.12], [0, -0.36, 0]], 0.008), u, 0, y - 0.12);
    } else if (p.kind === "exhaust") {
      put("ceramic", turned([[0.12, 0.03], [0.15, 0.02], [0.155, 0], [0.12, 0]], 32), 0, 0, p.z, [Math.PI / 2, 0, 0]); put("black", rod(0.12, 0.004, 0.12, 32), 0, 0, p.z, [Math.PI / 2, 0, 0]); put("steel", rod(0.03, 0.02, 0.022), 0, 0.004, p.z, [Math.PI / 2, 0, 0]);
      const [ox, oz] = put.spot(0, 0), [ix, iz] = put.spot(0, 1);
      put.as({ move: { id: p.id, how: "spin", at: centre, by: 1, along: [ix - ox, iz - oz] } }, () => { for (let k = 0; k < 5; k++) put("steel", soft(0.06, 0.004, 0.09, 0.5, 0.9, 10).rotateZ(0.35).translate(0, 0.012, 0.065).rotateY((k / 5) * 6.283), 0, 0, p.z, [Math.PI / 2, 0, 0]); });
    } else if (p.kind.startsWith("socket") && p.wall && !fit!.boards.some((b) => b.kind !== "panel" && b.floor === p.floor && Math.hypot(b.x - p.x, b.y - p.y) < 0.02)) { put("ceramic", block(0.088, 0.088, 0.011, 0.008, 2), 0, 0.006, p.z - 0.044); socket(put, 0, p.z); }
  }
  temples(view, out); handrails(view, out); glassDoors(view, out);
  return { pieces: out, screens, water };
}

/** Curtains come in pairs, one pair for each window. */
export function hang(curtains: Box[], floorHeight: number): Piece[] {
  const out: Piece[] = [];
  const add = (b: Box, kind: Box["kind"], shape: BufferGeometry, more: Partial<Piece> = {}) => { shape.computeBoundingBox(); out.push({ shape, kind, floor: b.floor, low: shape.boundingBox!.min.y - b.floor * floorHeight, high: shape.boundingBox!.max.y - b.floor * floorHeight, ...more }); };
  curtains.forEach((b, k) => {
    const along = b.size[0] > b.size[2], w = along ? b.size[0] : b.size[2], place = (g: BufferGeometry, x: number, y: number, z: number) => (along ? g : g.rotateY(Math.PI / 2)).translate(x, y, z);
    const reach = 0.02, o = curtains[k ^ 1], id = `${k >> 1}`, dx = Math.sign(b.at[0] - o.at[0]) * (along ? w / 2 : 0), dz = Math.sign(b.at[2] - o.at[2]) * (along ? 0 : w / 2);
    // drawn, each curtain reaches a little past the middle of the window, so that no gap is left
    add(b, "curtain", place(drape(w, b.size[1]), b.at[0], b.at[1] - b.size[1] / 2, b.at[2]), { use: `curtain:${id}`, move: { id: `curtain:${id}`, how: "stretch", at: [b.at[0] + dx, 0, b.at[2] + dz], by: (Math.hypot(o.at[0] - b.at[0], o.at[2] - b.at[2]) / 2 + w / 2 + reach) / w, along: along ? [1, 0] : [0, 1] } });
    if (k % 2) return;
    const far = Math.hypot(o.at[0] - b.at[0], o.at[2] - b.at[2]) + w + 0.12;
    add(b, "brass", place(rod(0.011, far).rotateZ(Math.PI / 2).translate(far / 2, 0, 0), (b.at[0] + o.at[0]) / 2, b.at[1] + b.size[1] / 2, (b.at[2] + o.at[2]) / 2));
  });
  return out;
}

/** A panelled door with a lever handle on both sides. The hinge is at x = 0. */
export function doorLeaf(w: number, h: number): { kind: Box["kind"]; shape: BufferGeometry }[] {
  const out: { kind: Box["kind"]; shape: BufferGeometry }[] = [{ kind: "door", shape: block(w, h, 0.035, 0.004).translate(w / 2, 0, 0) }];
  if (h < 1.5) return out;
  for (const [low, high] of [[0.14, 0.86], [1.04, h - 0.14]]) for (const u of [0, 1]) {
    const wide = (w - 0.3) / 2, x = 0.12 + wide / 2 + u * (wide + 0.06);
    out.push({ kind: "door", shape: block(wide, high - low, 0.052, 0.012, 2).translate(x, low, 0) }, { kind: "doorin", shape: block(wide - 0.07, high - low - 0.07, 0.06, 0.012, 2).translate(x, low + 0.035, 0) });
  }
  for (const s of [1, -1]) {
    out.push({ kind: "brass", shape: block(0.042, 0.2, 0.008, 0.004, 2).translate(w - 0.065, 0.9, s * 0.021) }, { kind: "brass", shape: pipe([[0, 0, 0], [0, 0, 0.045], [-0.03, 0, 0.056], [-0.125, -0.004, 0.054]], 0.009, 8).scale(1, 1, s).translate(w - 0.065, 1.02, s * 0.022) });
    if (s < 0) out[out.length - 1].shape.index!.array.reverse();
  }
  for (const y of [0.25, h / 2, h - 0.25]) out.push({ kind: "brass", shape: rod(0.009, 0.1).translate(0, y - 0.05, 0.02) });
  return out;
}
