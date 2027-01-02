import type { BufferGeometry } from "three";
import type { Side, View, Yard } from "../api/types";
import type { Box } from "./buildScene";
import { GROUND, type Tread } from "./exterior";
import { figure, lotusSeat, type Made } from "./figures";
import { surface } from "./materials";
import { block, pipe, plate, rod, soft, turned } from "./shapes";
import { ONTOP, OPEN, thing } from "./things";

// Everything the plan has in the garden, as real shapes in the size and place of the plan. A shape is made round its own middle: x along its long side, +z its front.

type Kind = Box["kind"];
const ROCK = surface("none", "#a8a196", 0.9), ROCK2 = surface("none", "#8f8a80", 0.9), PETAL = surface("none", "#f0a8c0", 0.6), TILE = surface("roof", "#b5532f", 0.7), POOL = surface("small", "#4fa6bd", 0.2), BRICK = surface("brick", "#a95a3c", 0.9), TEAK = surface("grain", "#8a5a30", 0.5), RED = surface("none", "#d23b33", 0.35), YELLOW = surface("none", "#f0b323", 0.35), BLUE = surface("none", "#2f6fae", 0.4), CARVED = surface("none", "#d8cfbd", 0.8), KOI = surface("none", "#e8762c", 0.4);
export const FACE: Record<Side, number> = { S: 0, N: Math.PI, E: Math.PI / 2, W: -Math.PI / 2 };

const at = (kind: Kind, shape: BufferGeometry, x = 0, y = 0, z = 0): Made => ({ kind, shape: shape.translate(x, y, z) });
/** A chain or a rod that hangs down from a beam. */
const chain = (x: number, z: number, from: number, to: number, kind: Kind = "brass"): Made[] => {
  const n = Math.max(2, Math.round((to - from) / 0.05));
  return Array.from({ length: n }, (_, k) => at(kind, soft(k % 2 ? 0.024 : 0.01, 0.062, k % 2 ? 0.01 : 0.024, 0.9, 0.9, 8), x, from + ((to - from) * k) / n, z));
};
/** A pitched roof of four sides that meet in a point or a ridge. */
export function hipped(w: number, d: number, rise: number, kind: Kind, thick = 0.05): Made[] {
  const ridge = Math.max(0, w - d) / 2, side = (a: number, r: number, run: number): BufferGeometry => {
    const long = Math.hypot(run, rise);
    return plate([[-a, 0], [a, 0], [r + 0.001, long], [-r - 0.001, long]], thick).rotateX(-Math.PI / 2 + Math.atan2(rise, run)).translate(0, 0, run);
  };
  return [...[0, Math.PI].map((t): Made => ({ kind, shape: side(w / 2, ridge, d / 2).rotateY(t) })), ...[Math.PI / 2, -Math.PI / 2].map((t): Made => ({ kind, shape: side(d / 2, 0, w / 2 - ridge).translate(0, 0, ridge).rotateY(t) }))];
}

/** A swing seat that hangs from high above. A plank of teak with brass chains, a low back and cushions. */
export function hanging(w: number, d: number, top: number, seat = 0.46): Made[] {
  const out: Made[] = [at(TEAK, block(w, 0.055, d, 0.02, 3), 0, seat - 0.055), at("brass", block(w + 0.012, 0.018, d + 0.012, 0.004), 0, seat - 0.05)];
  out.push(at("accent", soft(w - 0.1, 0.11, d - 0.08, 0.28, 0.18, 26), 0, seat - 0.01));
  for (const x of [-1, 1]) { out.push(at("cloth", soft(0.17, 0.17, d - 0.1, 0.9, 0.35, 18), x * (w / 2 - 0.14), seat + 0.07)); for (const z of [-1, 1]) out.push(...chain(x * (w / 2 - 0.05), z * (d / 2 - 0.05), seat, top), at("brass", soft(0.05, 0.04, 0.05, 1, 1, 10), x * (w / 2 - 0.05), seat - 0.09, z * (d / 2 - 0.05))); }
  const n = Math.max(5, Math.round(w / 0.16));
  out.push(at(TEAK, block(w - 0.14, 0.05, 0.035, 0.014, 2), 0, seat + 0.4, -d / 2 + 0.05));
  for (let k = 0; k <= n; k++) out.push(at(TEAK, turned([[0.011, 0], [0.018, 0.08], [0.01, 0.17], [0.018, 0.28], [0.011, 0.4]], 10), -w / 2 + 0.09 + ((w - 0.18) * k) / n, seat, -d / 2 + 0.05));
  return out;
}

function leaves(r: number, high: number, n: number, seed = 0): Made[] {
  return Array.from({ length: n }, (_, k) => { const a = k * 2.4 + seed, lean = 0.12 + 0.13 * (k % 5); return at("leaf", soft(r * 0.5, high * (0.62 + 0.09 * (k % 5)), 0.012, 0.7, 1, 10).rotateX(lean).translate(0, 0, r * 0.12).rotateY(a)); });
}
/** A plant in a pot. */
export const potted = (r: number, h: number): Made[] => [at("clay", turned([[0, 0], [r * 0.62, 0], [r * 0.9, h * 0.24], [r, h * 0.25], [r, h * 0.29], [r * 0.86, h * 0.29], [r * 0.8, h * 0.25], [0, h * 0.25]], 26)), at("soil", rod(r * 0.8, 0.01, r * 0.8, 18), 0, h * 0.245), ...leaves(r * 0.62, h * 0.72, 17).map((m) => at(m.kind, m.shape, 0, h * 0.24))];

/** Bowls above each other with water that runs down. */
export function fountain(r: number, h: number): Made[] {
  const k = r, out: Made[] = [at(CARVED, turned([[0, 0], [k, 0], [k, h * 0.2], [k * 0.96, h * 0.24], [k * 0.86, h * 0.24], [k * 0.84, h * 0.08], [0, h * 0.08]], 44)), at("water", rod(k * 0.85, 0.01, k * 0.85, 40), 0, h * 0.185), at(CARVED, turned([[k * 0.16, 0], [k * 0.2, h * 0.1], [k * 0.08, h * 0.2], [k * 0.12, h * 0.34], [k * 0.07, h * 0.46], [k * 0.5, h * 0.55], [k * 0.52, h * 0.585], [k * 0.44, h * 0.58], [k * 0.06, h * 0.52], [k * 0.05, h * 0.72], [k * 0.26, h * 0.8], [k * 0.27, h * 0.825], [k * 0.2, h * 0.82], [k * 0.03, h * 0.78], [k * 0.03, h * 0.9], [k * 0.06, h * 0.94], [0, h]], 36)), at("water", rod(k * 0.44, 0.008, k * 0.44, 30), 0, h * 0.565), at("water", rod(k * 0.2, 0.008, k * 0.2, 24), 0, h * 0.805)];
  for (const [n, from, y, low] of [[14, 0.52, 0.575, 0.19], [9, 0.27, 0.815, 0.575]]) for (let j = 0; j < n; j++) { const a = (j / n) * 6.283, x = Math.cos(a), z = Math.sin(a); out.push(at("spray", pipe([[x * k * (from - 0.03), h * y, z * k * (from - 0.03)], [x * k * (from + 0.07), h * (y - 0.03), z * k * (from + 0.07)], [x * k * (from + 0.13), h * (low + (y - low) * 0.45), z * k * (from + 0.13)], [x * k * (from + 0.15), h * low, z * k * (from + 0.15)]], 0.007, 6))); }
  return out;
}

/** A person's height decides how a statue stands: on a stone base with a brass line. */
export function statue(style: string, w: number, d: number, h: number, base = 0.32): Made[] {
  const b = h * base, r = Math.min(w, d);
  return [at(CARVED, block(w, b * 0.16, d, 0.012, 2)), at(CARVED, block(w * 0.86, b * 0.7, d * 0.86, 0.01, 2), 0, b * 0.14), at(CARVED, block(w * 0.96, b * 0.16, d * 0.96, 0.014, 2), 0, b * 0.84), at("brass", block(w * 0.875, 0.012, d * 0.875, 0.003), 0, b * 0.76),
    ...[0, 1, 2, 3].map((k) => ({ kind: surface("none", "#c3b69c", 0.8), shape: block((k % 2 ? d : w) * 0.6, b * 0.42, 0.012, 0.005).translate(0, b * 0.24, (k % 2 ? w : d) * 0.43).rotateY((k * Math.PI) / 2) })), ...figure(style, r * 1.02, h - b, d * 1.1).map((m) => at(m.kind, m.shape, 0, b))];
}

function make(f: Yard, w: number, d: number, holds: boolean): Made[] {
  const h = f.tall, out: Made[] = [];
  if (f.kind === "pond") {
    const a = w / 2, b = d / 2, n = Math.round(Math.PI * (a + b) / 0.27), rim = (k: number, y: number) => turned([[0, 0], [k, 0], [k, y], [0, y]], 48).scale(a, 1, b);
    out.push(at(surface("none", "#3b5a52", 0.8), rim(0.93, 0.02), 0, 0.01), at("water", rim(0.92, 0.006), 0, h * 0.58));
    for (let k = 0; k < n; k++) { const t = (k / n) * 6.283, s = 0.9 + 0.35 * Math.abs(Math.sin(k * 5.1)); out.push(at(k % 3 ? ROCK : ROCK2, soft(0.3 * s, h * (0.86 + 0.25 * Math.sin(k * 2.7)), 0.24 * s, 0.55, 0.6, 12).rotateY(-t + Math.PI / 2 + Math.sin(k) * 0.3), Math.cos(t) * (a - 0.13), 0, Math.sin(t) * (b - 0.13))); }
    const free = holds ? 0.58 : 0.2;
    for (let k = 0; k < 11; k++) {                                                                     // lily pads, flowers and fish
      const t = k * 2.4 + 0.5, q = free + (0.78 - free) * ((k * 0.37) % 1), x = Math.cos(t) * q * a, z = Math.sin(t) * q * b, y = h * 0.6;
      out.push(at("leaf", turned([[0, 0.004], [0.1 + 0.03 * (k % 3), 0], [0.11 + 0.03 * (k % 3), 0.012]], 16), x, y, z));
      if (k % 3 === 0) out.push(...lotusSeat(0.055, 0.075, PETAL).map((m) => at(m.kind, m.shape, x + 0.03, y + 0.01, z)));
      if (k % 4 === 1) out.push(at(KOI, soft(0.06, 0.045, 0.2, 0.8, 0.9, 12).rotateY(t * 1.7), x * 0.8 + 0.12, y - 0.035, z * 0.8 + 0.14));
    }
  } else if (f.kind === "fountain") out.push(...fountain(Math.min(w, d) / 2, h));
  else if (f.kind === "pool") {
    const e = 0.28, n = 0.09;
    for (const z of [-1, 1]) out.push(at(CARVED, block(w, n, e, 0.02, 2), 0, 0, z * (d / 2 - e / 2)));
    for (const x of [-1, 1]) out.push(at(CARVED, block(e, n, d - 2 * e, 0.02, 2), x * (w / 2 - e / 2), 0, 0));
    out.push(at(POOL, block(w - 2 * e + 0.02, 0.006, d - 2 * e + 0.02, 0.001), 0, 0.012), at("water", block(w - 2 * e + 0.02, 0.006, d - 2 * e + 0.02, 0.001), 0, 0.055));
    for (const z of [-0.22, 0.22]) out.push(at("chrome", pipe([[-w / 2 + 0.12, n, z], [-w / 2 + 0.14, 0.75, z], [-w / 2 + 0.3, 0.86, z], [-w / 2 + 0.42, 0.6, z], [-w / 2 + 0.42, 0.04, z]], 0.02)));
    for (const x of [w * 0.12, w * 0.34]) { out.push(at("wood", block(0.62, 0.05, 0.02, 0.008), x, 0.3, -d / 2 + 0.06)); }
  } else if (f.kind === "swing") {
    const top = h - 0.08;
    for (const x of [-1, 1]) {
      for (const z of [-1, 1]) out.push(at(TEAK, pipe([[x * (w / 2 - 0.06), 0, z * (d / 2 - 0.07)], [x * (w / 2 - 0.16), top, z * 0.05]], 0.045, 10)));
      out.push(at(TEAK, block(0.05, 0.06, d * 0.62, 0.015), x * (w / 2 - 0.1), 0.42, 0));
    }
    out.push(at(TEAK, rod(0.055, w - 0.1, 0.055, 14).translate(0, -(w - 0.1) / 2, 0).rotateZ(Math.PI / 2), 0, top, 0), ...hanging(w - 0.72, Math.min(0.6, d * 0.45), top));
    out.push(...hipped(w + 0.16, d * 0.86, 0.32, TILE, 0.035).map((m) => at(m.kind, m.shape, 0, top + 0.05)));
  } else if (f.kind === "statue") out.push(...statue(f.style, w, d, h));
  else if (f.kind === "gazebo") {
    const e = 0.14, post = h * 0.72;
    out.push(at(CARVED, block(w, 0.12, d, 0.02, 2)));
    for (const x of [-1, 1]) for (const z of [-1, 1]) out.push(at(TEAK, turned([[0.075, 0], [0.075, 0.12], [0.05, 0.2], [0.05, post - 0.4], [0.075, post - 0.28], [0.06, post - 0.2], [0.09, post - 0.12]], 14), x * (w / 2 - e), 0.12, z * (d / 2 - e)));
    for (const z of [-1, 1]) { out.push(at(TEAK, block(w - 0.1, 0.13, 0.08, 0.012), 0, post - 0.03, z * (d / 2 - e))); out.push(at(TEAK, block(0.08, 0.13, d - 0.1, 0.012), z * (w / 2 - e), post - 0.03, 0)); }
    out.push(...hipped(w + 0.3, d + 0.3, h - post - 0.1, TILE).map((m) => at(m.kind, m.shape, 0, post + 0.06)), at("brass", turned([[0.05, 0], [0.07, 0.06], [0.02, 0.11], [0, 0.18]], 16), 0, h - 0.04));
    for (const x of [-1, 1]) out.push(at("wood", block(0.4, 0.05, d - 0.7, 0.015), x * (w / 2 - 0.38), 0.52), ...[-1, 1].map((z) => at(TEAK, block(0.34, 0.42, 0.06, 0.01), x * (w / 2 - 0.38), 0.11, z * (d / 2 - 0.6))));
    out.push(at("wood", turned([[0, 0.62], [0.38, 0.62], [0.39, 0.64], [0.38, 0.66], [0, 0.66]], 28), 0, 0.1), at(TEAK, turned([[0.2, 0], [0.05, 0.05], [0.045, 0.55], [0.14, 0.62]], 16), 0, 0.12));
  } else if (f.kind === "bench") {
    for (const x of [-1, 1]) out.push(at("iron", pipe([[x * (w / 2 - 0.1), 0, d / 2 - 0.06], [x * (w / 2 - 0.1), 0.42, d / 2 - 0.08], [x * (w / 2 - 0.1), 0.4, -d / 2 + 0.16], [x * (w / 2 - 0.1), h, -d / 2 + 0.05]], 0.02)), at("iron", pipe([[x * (w / 2 - 0.1), 0, -d / 2 + 0.04], [x * (w / 2 - 0.1), 0.4, -d / 2 + 0.16]], 0.02)), at("iron", pipe([[x * (w / 2 - 0.1), 0.42, d / 2 - 0.08], [x * (w / 2 - 0.1), 0.62, d / 2 - 0.1], [x * (w / 2 - 0.1), 0.63, -d / 2 + 0.12]], 0.016)));
    for (let k = 0; k < 5; k++) out.push(at("wood", block(w, 0.03, 0.07, 0.01), 0, 0.42, d / 2 - 0.1 - k * 0.082));
    for (let k = 0; k < 4; k++) out.push(at("wood", block(w, 0.07, 0.025, 0.01), 0, 0.5 + k * 0.088, -d / 2 + 0.125 - k * 0.018));
  } else if (f.kind === "well") {
    const r = Math.min(w, d) / 2, high = 0.8;
    out.push(at(BRICK, turned([[r * 0.76, 0], [r, 0], [r, high], [r * 0.76, high], [r * 0.76, 0]], 36)), at(CARVED, turned([[r * 0.72, high], [r * 1.02, high], [r * 1.02, high + 0.07], [r * 0.72, high + 0.07], [r * 0.72, high]], 36)), at("water", rod(r * 0.76, 0.006, r * 0.76, 30), 0, 0.3));
    for (const x of [-1, 1]) out.push(at(TEAK, block(0.09, h - 0.42, 0.09, 0.012), x * r * 0.88, 0));
    out.push(at(TEAK, block(r * 2 + 0.1, 0.09, 0.09, 0.012), 0, h - 0.46), at("iron", turned([[0.03, 0], [0.12, 0], [0.09, 0.02], [0.12, 0.04], [0.03, 0.04]], 24).rotateX(Math.PI / 2), 0, h - 0.62, -0.02), at("pale", rod(0.009, h - 0.72 - 0.72, 0.009, 8), 0.1, 0.72, 0), at("steel", turned([[0, 0], [0.09, 0], [0.12, 0.2], [0.115, 0.2], [0.085, 0.01], [0, 0.01]], 22), 0.1, high - 0.3 + 0.15, 0));
    out.push(...hipped(r * 2 + 0.5, r * 1.7, 0.34, TILE, 0.035).map((m) => at(m.kind, m.shape, 0, h - 0.37)));
  } else if (f.kind === "tulsi") {
    const p = 0.62, tiers: [number, number, Kind][] = [[1, 0.1, CARVED], [0.82, 0.1, surface("none", "#a63a2c", 0.8)], [0.62, 0.42, CARVED], [0.74, 0.08, surface("none", "#a63a2c", 0.8)], [0.56, 0.12, CARVED]];
    let y = 0;
    for (const [k, n, kind] of tiers) { out.push(at(kind, block(w * k, n, d * k, 0.012, 2), 0, y)); y += n; }
    for (let k = 0; k < 4; k++) { out.push({ kind: "brass", shape: soft(0.1, 0.13, 0.02, 0.7, 1, 12).translate(0, 0.32, (k % 2 ? w : d) * 0.31).rotateY((k * Math.PI) / 2) }, { kind: "glow", shape: soft(0.016, 0.045, 0.012, 1, 1, 8).translate(0, 0.45, (k % 2 ? w : d) * 0.315).rotateY((k * Math.PI) / 2) }); }
    out.push(at("soil", block(w * 0.46, 0.01, d * 0.46, 0.002), 0, y - 0.004));
    for (let k = 0; k < 46; k++) { const t = k * 2.4, up = (k % 12) / 12, r = 0.04 + 0.14 * Math.sin(Math.PI * Math.min(1, up + 0.15)); out.push(at("leaf", soft(0.05, 0.075, 0.01, 0.8, 1, 8).rotateX(0.9).rotateY(t), Math.cos(t) * r, y + 0.08 + up * p * 0.68, Math.sin(t) * r)); }
    for (let k = 0; k < 6; k++) out.push(at("wood", pipe([[0, y - 0.02, 0], [Math.cos(k) * 0.05, y + 0.2, Math.sin(k) * 0.05], [Math.cos(k * 1.05) * 0.12, y + 0.44, Math.sin(k * 1.05) * 0.12]], 0.008, 6)));
  } else if (f.kind === "slide") {
    const top = h * 0.68, x0 = -w / 2 + 0.5;
    for (const x of [-w / 2 + 0.08, x0]) for (const z of [-1, 1]) out.push(at(BLUE, rod(0.035, h - 0.05, 0.035, 12), x, 0, z * (d / 2 - 0.12)));
    out.push(at(YELLOW, block(0.62, 0.05, d - 0.2, 0.015), (x0 - w / 2 + 0.08) / 2, top));
    for (let k = 1; k < 6; k++) out.push(at(YELLOW, rod(0.02, d - 0.24, 0.02, 10).translate(0, -(d - 0.24) / 2, 0).rotateX(Math.PI / 2), -w / 2 + 0.08, (top * k) / 6, 0));
    const wide = Math.min(0.6, d - 0.4), run: [number, number][] = [[x0 + 0.05, top + 0.05], [x0 + 0.4, top - 0.08], [w / 2 - 0.65, 0.3], [w / 2 - 0.3, 0.16], [w / 2 - 0.04, 0.15]];
    out.push(at(RED, plate([...run, ...[...run].reverse().map(([x, y]): [number, number] => [x, y - 0.035])], wide), 0, 0, -wide / 2)); for (const z of [-1, 1]) out.push(at(RED, plate([...run.map(([x, y]): [number, number] => [x, y + 0.13]), ...[...run].reverse().map(([x, y]): [number, number] => [x, y - 0.03])], 0.03), 0, 0, z * (wide / 2) - 0.015));
    out.push(...hipped(0.85, d, 0.3, RED, 0.03).map((m) => at(m.kind, m.shape, (x0 - w / 2 + 0.08) / 2, h - 0.08)));
  } else if (f.kind === "planter") {                                                                        // a raised bed with leaves and flowers
    out.push(at(BRICK, block(w, 0.4, d, 0.012, 2)), at(CARVED, block(w + 0.05, 0.05, d + 0.05, 0.012, 2), 0, 0.4), at("soil", block(w - 0.14, 0.012, d - 0.14, 0.002), 0, 0.445));
    const n = Math.max(3, Math.round(w / 0.36));
    for (let k = 0; k < n; k++) { const x = -w / 2 + ((k + 0.5) * w) / n; for (const m of leaves(0.17, h - 0.45, 11, k)) out.push(at(m.kind, m.shape, x, 0.44, 0.06 * (k % 2 ? 1 : -1))); if (k % 2) for (let j = 0; j < 5; j++) out.push(at(k % 4 === 1 ? RED : YELLOW, soft(0.06, 0.05, 0.06, 1, 1, 8), x + Math.cos(j * 1.3) * 0.11, h - 0.12 - 0.05 * (j % 3), Math.sin(j * 1.3) * 0.13)); }
  } else if (f.kind === "lamp") out.push(at("iron", turned([[0.1, 0], [0.1, 0.05], [0.05, 0.1], [0.028, 0.4], [0.024, h - 0.35], [0.06, h - 0.3], [0.09, h - 0.27]], 16)), at("lamp", soft(0.24, 0.26, 0.24, 1, 1, 18), 0, h - 0.27), at("iron", turned([[0.1, 0], [0.03, 0.05], [0, 0.07]], 16), 0, h - 0.03));
  else if (f.kind !== "tree") out.push(...thing(f.kind, w, d, h));
  return out;
}

/** The garden of the plan: shapes, solid blocks for the walk, and lamps. */
export function garden(view: View): { shapes: { kind: Kind; shape: BufferGeometry; floor: number }[]; blocks: Box[]; treads: Tread[]; lamps: [number, number, number][] } {
  const { plan, drawing } = view, W = plan.plot.width_m, D = plan.plot.depth_m, road = plan.plot.road_sides[0], shapes: ReturnType<typeof garden>["shapes"] = [], blocks: Box[] = [], treads: Tread[] = [], lamps: [number, number, number][] = [];
  for (const f of drawing.yard) {
    if (f.kind === "lift") continue;                                                                       // it is in the house
    const [x, y, w, h] = f.rect, long = w >= h, cx = x + w / 2 - W / 2, cz = D / 2 - y - h / 2, face = Math.abs(w - h) < 0.01 ? road : long ? (road === "N" ? "N" : "S") : road === "W" ? "W" : "E", inside = drawing.yard.find((q) => q.id === f.within), storey = f.floor ?? 0, base = storey ? storey * drawing.floor_height : GROUND, low = inside ? base + inside.tall * 0.2 : base, tall = f.tall;
    if (f.kind === "lamp") lamps.push([cx, base + tall - 0.14, cz]);
    for (const m of make(f, Math.max(w, h), Math.min(w, h), drawing.yard.some((q) => q.within === f.id))) shapes.push({ kind: m.kind, shape: m.shape.rotateY(FACE[face]).translate(cx, low, cz), floor: storey });
    const block = (bw: number, bh: number, ox = 0, oz = 0, high = tall) => blocks.push({ at: [cx + ox, base + high / 2, cz + oz], size: [bw, high, bh], kind: "outer", floor: storey });
    if (f.kind === "gazebo") for (const a of [-1, 1]) for (const b of [-1, 1]) block(0.16, 0.16, a * (w / 2 - 0.14), b * (h / 2 - 0.14));
    else if (f.kind === "tree") block(0.3, 0.3);
    else if (OPEN[f.kind]) for (const [u, v, a, b, high] of OPEN[f.kind](Math.max(w, h), Math.min(w, h))) { const turn = FACE[face], c = Math.round(Math.cos(turn)), s = Math.round(Math.sin(turn)); block(c ? a : b, c ? b : a, u * c + v * s, v * c - u * s, high ?? tall); }
    else if (f.kind !== "pool") block(w, h, 0, 0, f.kind === "pond" ? 0.6 : Math.max(0.6, tall)); else block(w, h, 0, 0, 0.6);
  }
  for (const f of drawing.yard) if (f.kind in ONTOP) { const [x, y, w, h] = f.rect, high = ONTOP[f.kind] ?? f.tall; treads.push({ x0: x - W / 2, x1: x + w - W / 2, z0: D / 2 - y - h, z1: D / 2 - y, high: (f.floor ? f.floor * drawing.floor_height : GROUND) + high }); }
  return { shapes, blocks, treads, lamps };
}
