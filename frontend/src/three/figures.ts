import { BufferGeometry, Float32BufferAttribute } from "three";
import type { Box } from "./buildScene";
import { surface } from "./materials";
import { block, plate, rod, soft, turned } from "./shapes";

// Statues. They are modelled like clay: round lumps and limbs that melt into each other. Everyone faces +z and stands on y = 0.

type Kind = Box["kind"];
type V = [number, number, number];
/** A lump. With b it is a limb from a to b that goes from thickness r to s. With three sizes in r it is an egg. cut takes it away. */
interface Lump { a: V; b?: V; r: number | V; s?: number; cut?: boolean }
export interface Made { kind: Kind; shape: BufferGeometry }

const limb = (a: V, b: V, r: number, s = r): Lump => ({ a, b, r, s });
const egg = (a: V, r: V): Lump => ({ a, r });
const both = (f: (k: 1 | -1) => Lump[]): Lump[] => [...f(1), ...f(-1)];

function away(l: Lump, x: number, y: number, z: number): number {
  const px = x - l.a[0], py = y - l.a[1], pz = z - l.a[2];
  if (typeof l.r !== "number") {
    const [a, b, c] = l.r, p = Math.sqrt((px / a) ** 2 + (py / b) ** 2 + (pz / c) ** 2), q = Math.sqrt((px / (a * a)) ** 2 + (py / (b * b)) ** 2 + (pz / (c * c)) ** 2);
    return q > 1e-6 ? (p * (p - 1)) / q : -Math.min(a, b, c);
  }
  if (!l.b) return Math.sqrt(px * px + py * py + pz * pz) - l.r;
  const bx = l.b[0] - l.a[0], by = l.b[1] - l.a[1], bz = l.b[2] - l.a[2], t = Math.max(0, Math.min(1, (px * bx + py * by + pz * bz) / (bx * bx + by * by + bz * bz)));
  return Math.sqrt((px - bx * t) ** 2 + (py - by * t) ** 2 + (pz - bz * t) ** 2) - (l.r + ((l.s ?? l.r) - l.r) * t);
}

/** Turns lumps into one smooth skin. blend is how far they melt together, cell how fine the skin is. */
export function sculpt(lumps: Lump[], blend = 0.03, cell = 0.016): BufferGeometry {
  const low: V = [1e9, 1e9, 1e9], high: V = [-1e9, -1e9, -1e9];
  for (const l of lumps) if (!l.cut) for (const [p, r] of [[l.a, l.r], [l.b ?? l.a, l.s ?? l.r]] as [V, number | V][]) for (let k = 0; k < 3; k++) { const e = typeof r === "number" ? r : r[k]; low[k] = Math.min(low[k], p[k] - e); high[k] = Math.max(high[k], p[k] + e); }
  const e = 2 * cell + blend * 0.3, [nx, ny, nz] = [0, 1, 2].map((k) => Math.ceil((high[k] - low[k] + 2 * e) / cell) + 1), at = (i: number, j: number, k: number) => i + nx * (j + ny * k), field = new Float32Array(nx * ny * nz);
  const ox = low[0] - e, oy = low[1] - e, oz = low[2] - e;
  for (let k = 0; k < nz; k++) for (let j = 0; j < ny; j++) for (let i = 0; i < nx; i++) {
    const x = ox + i * cell, y = oy + j * cell, z = oz + k * cell;
    let d = 1e3;
    for (const l of lumps) {
      const n = away(l, x, y, z);
      if (l.cut) { d = Math.max(d, -n); continue; }
      const h = Math.max(0, blend - Math.abs(d - n)) / (blend || 1);
      d = Math.min(d, n) - h * h * blend * 0.25;
    }
    field[at(i, j, k)] = d;
  }
  const spot = new Int32Array(field.length).fill(-1), pos: number[] = [], nor: number[] = [], index: number[] = [], c = new Float32Array(8);
  for (let k = 0; k < nz - 1; k++) for (let j = 0; j < ny - 1; j++) for (let i = 0; i < nx - 1; i++) {
    let inside = 0;
    for (let q = 0; q < 8; q++) { c[q] = field[at(i + (q & 1), j + ((q >> 1) & 1), k + (q >> 2))]; if (c[q] < 0) inside++; }
    if (inside === 0 || inside === 8) continue;
    let x = 0, y = 0, z = 0, n = 0;
    for (let q = 0; q < 8; q++) for (const bit of [1, 2, 4]) {                                     // the middle of all places where the skin crosses the cell
      const o = q | bit;
      if (o === q || c[q] < 0 === c[o] < 0) continue;
      const t = c[q] / (c[q] - c[o]);
      x += (q & 1) + (bit === 1 ? t : 0); y += ((q >> 1) & 1) + (bit === 2 ? t : 0); z += (q >> 2) + (bit === 4 ? t : 0); n++;
    }
    x /= n; y /= n; z /= n;
    spot[at(i, j, k)] = pos.length / 3;
    pos.push(ox + (i + x) * cell, oy + (j + y) * cell, oz + (k + z) * cell);
    const mix = (a: number, b: number, t: number) => a + (b - a) * t;
    const gx = mix(mix(c[1] - c[0], c[3] - c[2], y), mix(c[5] - c[4], c[7] - c[6], y), z), gy = mix(mix(c[2] - c[0], c[3] - c[1], x), mix(c[6] - c[4], c[7] - c[5], x), z), gz = mix(mix(c[4] - c[0], c[5] - c[1], x), mix(c[6] - c[2], c[7] - c[3], x), y), m = Math.hypot(gx, gy, gz) || 1;
    nor.push(gx / m, gy / m, gz / m);
  }
  const quad = (a: number, b: number, d: number, f: number, flip: boolean) => { if (flip) index.push(a, d, b, a, f, d); else index.push(a, b, d, a, d, f); };
  for (let k = 1; k < nz - 1; k++) for (let j = 1; j < ny - 1; j++) for (let i = 1; i < nx - 1; i++) {
    const v = field[at(i, j, k)] < 0;
    if (v !== field[at(i + 1, j, k)] < 0) quad(spot[at(i, j - 1, k - 1)], spot[at(i, j, k - 1)], spot[at(i, j, k)], spot[at(i, j - 1, k)], !v);
    if (v !== field[at(i, j + 1, k)] < 0) quad(spot[at(i - 1, j, k - 1)], spot[at(i - 1, j, k)], spot[at(i, j, k)], spot[at(i, j, k - 1)], !v);
    if (v !== field[at(i, j, k + 1)] < 0) quad(spot[at(i - 1, j - 1, k)], spot[at(i, j - 1, k)], spot[at(i, j, k)], spot[at(i - 1, j, k)], !v);
  }
  const g = new BufferGeometry();
  g.setAttribute("position", new Float32BufferAttribute(pos, 3)); g.setAttribute("normal", new Float32BufferAttribute(nor, 3)); g.setIndex(index);
  return g;
}

const STONE = surface("none", "#cfc6b2", 0.72), GREY = surface("none", "#9b9d9b", 0.7), MARBLE = surface("none", "#f3efe7", 0.32), BRONZE = surface("none", "#6b4a2b", 0.35), SAND = surface("none", "#c9a877", 0.75);
const MARIGOLD = surface("none", "#ec9a22", 0.9), ROSE = surface("none", "#c9333c", 0.9), HAIR = surface("none", "#2b2420", 0.6), SILVER = "steel" as const, GOLD = "brass" as const;
const cloth = (c: string) => surface("none", c, 0.7);

/** A calm face on a head of about 22 cm. y is its middle. */
function head(y: number, o: { ears?: "long" | "short"; hair?: "curls" | "none"; x?: number; z?: number } = {}): Lump[] {
  const x = o.x ?? 0, z = o.z ?? 0, at = (a: number, b: number, c: number): V => [x + a, y + b, z + c];
  return [egg(at(0, 0.02, 0), [0.083, 0.098, 0.09]), egg(at(0, -0.045, 0.018), [0.06, 0.062, 0.068]), limb(at(0, 0.03, 0.087), at(0, -0.018, 0.103), 0.0085, 0.014), egg(at(0, -0.05, 0.081), [0.024, 0.0075, 0.012]), egg(at(0, -0.064, 0.077), [0.018, 0.0075, 0.011]), egg(at(0, -0.088, 0.062), [0.02, 0.016, 0.018]),
    ...both((k) => [egg(at(k * 0.034, 0.008, 0.077), [0.018, 0.0075, 0.0095]), limb(at(k * 0.016, 0.036, 0.086), at(k * 0.056, 0.034, 0.068), 0.0045), limb(at(k * 0.086, 0.025, -0.005), at(k * 0.083, o.ears === "long" ? -0.075 : -0.025, 0), 0.015, 0.011)]),
    ...(o.hair === "curls" ? [egg(at(0, 0.125, -0.012), [0.045, 0.04, 0.045]), ...Array.from({ length: 74 }, (_, i): Lump => { const up = 1 - (i / 74) * 0.92, turn = i * 2.39996, r = Math.sqrt(1 - up * up); return { a: at(Math.cos(turn) * r * 0.085, 0.03 + up * 0.092, Math.sin(turn) * r * 0.09 - 0.012), r: 0.0125 }; }).filter((l) => l.a[2] - z < 0.03 || l.a[1] - y > 0.07)] : [])];
}
type Arm = [elbow: V, hand: V];
/** Chest and arms. y is the hip. Places are for the arm on +x; the other one is given as it is. */
function trunk(y: number, right: Arm[], left: Arm[], o: { belly?: number; slim?: number } = {}): Lump[] {
  const b = o.belly ?? 0, s = o.slim ?? 1;
  return [egg([0, y + 0.02, 0], [0.165 * s + b * 0.4, 0.1, 0.13 + b * 0.5]), limb([0, y + 0.08, b * 0.35], [0, y + 0.3, -0.005], 0.118 * s + b, 0.125 * s), egg([0, y + 0.31, 0.005], [0.17 * s, 0.11, 0.105]), limb([-0.155 * s, y + 0.385, -0.01], [0.155 * s, y + 0.385, -0.01], 0.056), limb([0, y + 0.38, 0], [0, y + 0.5, 0.004], 0.052, 0.045),
    ...[...left.map((a) => [1, a] as const), ...right.map((a) => [-1, a] as const)].flatMap(([k, [elbow, hand]]) => [limb([k * 0.185 * s, y + 0.385, -0.01], elbow, 0.05, 0.039), limb(elbow, hand, 0.039, 0.027), egg(hand, [0.034, 0.03, 0.034])])];
}
/** Legs crossed on the ground. */
const lotus = (): Lump[] => both((k) => [limb([k * 0.1, 0.1, 0], [k * 0.34, 0.075, 0.13], 0.09, 0.07), limb([k * 0.34, 0.075, 0.13], [-k * 0.08, 0.08 + (k > 0 ? 0.035 : 0), 0.27], 0.066, 0.042), egg([-k * 0.15, 0.085 + (k > 0 ? 0.045 : 0), 0.25], [0.075, 0.026, 0.038])]);
const standing = (): Lump[] => both((k) => [limb([k * 0.08, 0.88, 0], [k * 0.09, 0.48, 0.015], 0.085, 0.058), limb([k * 0.09, 0.48, 0.015], [k * 0.085, 0.07, -0.01], 0.056, 0.038), egg([k * 0.095, 0.035, 0.05], [0.042, 0.034, 0.1])]);

/** Beads or flowers along a string that hangs on the chest from the shoulders. */
function garland(y: number, long: number, wide: number, deep: number, kinds: Kind[], r = 0.022): Made[] {
  const place = (t: number): V => { const drop = 1 - Math.abs(t) ** 2.6; return [t * wide, y - drop * long - r, deep * (0.55 + 0.45 * Math.sin(Math.min(1, drop * 1.4) * 1.57)) + (Math.abs(t) > 0.97 ? -0.03 : 0)]; };
  const out: Made[] = [];
  let last: V | null = null;
  for (let t = -1; t <= 1; t += 0.004) {
    const p = place(t);
    if (last && Math.hypot(p[0] - last[0], p[1] - last[1], p[2] - last[2]) < r * 1.7) continue;
    last = p; out.push({ kind: kinds[out.length % kinds.length], shape: soft(r * 2, r * 2, r * 2, 1, 1, 8).translate(...p) });
  }
  return out;
}
/** The tall crown of the gods, with a round shine behind the head. */
function crown(y: number, high = 0.2, shine = true): Made[] {
  const list: Made[] = [{ kind: GOLD, shape: turned([[0.092, 0], [0.1, 0.012], [0.094, 0.03], [0.1, 0.05], [0.078, 0.07], [0.082, high * 0.5], [0.056, high * 0.58], [0.06, high * 0.72], [0.034, high * 0.8], [0.036, high * 0.9], [0.012, high], [0, high * 1.12]], 20).translate(0, y, -0.006) }];
  if (shine) list.push({ kind: GOLD, shape: turned([[0.105, 0], [0.165, 0.004], [0.165, 0.014], [0.105, 0.012]], 32).rotateX(Math.PI / 2).translate(0, y - 0.03, -0.09) }, ...Array.from({ length: 16 }, (_, k): Made => ({ kind: GOLD, shape: soft(0.022, 0.07, 0.01, 0.8, 1, 8).translate(0, 0.16, 0).rotateZ((k / 16) * Math.PI * 2).translate(0, y - 0.03, -0.083) })));
  return list;
}
/** A lotus flower to sit or stand on. */
export function lotusSeat(r: number, h: number, kind: Kind): Made[] {
  const petals = (n: number, at: number, lean: number, size: number, y: number): Made[] => Array.from({ length: n }, (_, k) => ({ kind, shape: soft(size * 0.8, size * 1.25, size * 0.24, 0.8, 0.9, 10).rotateX(lean).translate(0, y, at).rotateY((k / n) * Math.PI * 2 + lean) }));
  return [{ kind, shape: turned([[0, 0], [r * 0.9, 0], [r * 0.92, h * 0.12], [r * 0.7, h * 0.4], [r * 0.95, h * 0.9], [r * 0.93, h], [0, h]], 32) }, ...petals(16, r * 0.8, 0.5, h * 0.78, h * 0.12), ...petals(16, r * 0.74, 2.5, h * 0.5, h * 0.42)];
}

/** One statue at about its own size: people sit about 0.9 m high and stand about 1.7 m. */
function model(style: string): Made[] {
  const one = (kind: Kind, lumps: Lump[], blend?: number, cell?: number): Made => ({ kind, shape: sculpt(lumps, blend, cell) }), face = (kind: Kind, y: number, o: Parameters<typeof head>[1] = {}): Made => one(kind, head(y, o), 0.014, 0.0068);
  if (style === "buddha") {
    const folds: Lump[] = [0, 1, 2, 3].map((k) => limb([0.15 - k * 0.012, 0.545 - k * 0.055, 0.075 + k * 0.012], [-0.13 + k * 0.02, 0.27 - k * 0.035, 0.125 + k * 0.006], 0.011));
    return [...lotusSeat(0.43, 0.2, STONE), one(STONE, [...lotus(), ...trunk(0.12, [[[-0.27, 0.34, 0.03], [-0.07, 0.175, 0.2]]], [[[0.27, 0.34, 0.03], [0.07, 0.165, 0.2]]]), egg([0, 0.165, 0.205], [0.11, 0.026, 0.055]), ...folds], 0.028, 0.0125), face(STONE, 0.7, { ears: "long", hair: "curls" })].map((m, i, all) => (i < all.length - 2 ? m : { ...m, shape: m.shape.translate(0, 0.19, 0) }));
  }
  if (style === "saibaba") {
    const robe = surface("none", "#f6f1e6", 0.6), skin = surface("none", "#d8a982", 0.6), shawl = cloth("#e0852d"), seat: Made[] = [{ kind: SILVER, shape: block(0.66, 0.4, 0.5, 0.02, 2).translate(0, 0, -0.1) }, { kind: ROSE, shape: soft(0.62, 0.12, 0.5, 0.3, 0.2, 20).translate(0, 0.37, -0.1) }, { kind: SILVER, shape: plate([[-0.36, 0], [0.36, 0], [0.36, 0.62], [0.28, 0.82], [0.14, 0.93], [0, 1.02], [-0.14, 0.93], [-0.28, 0.82], [-0.36, 0.62]], 0.05, 0.006).translate(0, 0.36, -0.42) }, { kind: ROSE, shape: plate([[-0.27, 0.05], [0.27, 0.05], [0.27, 0.58], [0.2, 0.75], [0, 0.86], [-0.2, 0.75], [-0.27, 0.58]], 0.02, 0.004).translate(0, 0.38, -0.365) }];
    for (const k of [1, -1]) seat.push({ kind: SILVER, shape: soft(0.1, 0.1, 0.52, 0.6, 0.6, 14).translate(k * 0.34, 0.6, -0.1) }, { kind: SILVER, shape: turned([[0.03, 0], [0.022, 0.03], [0.034, 0.1], [0.02, 0.18]], 14).translate(k * 0.34, 0.42, 0.1) });
    const hip = 0.52, crossed: Lump[] = [limb([0.1, hip, -0.02], [0.15, 0.5, 0.36], 0.1, 0.085), limb([0.15, 0.5, 0.36], [0.13, 0.16, 0.36], 0.08, 0.065), limb([-0.1, hip, -0.02], [-0.2, 0.6, 0.3], 0.1, 0.082), limb([-0.2, 0.6, 0.3], [0.1, 0.585, 0.4], 0.075, 0.055)];
    return [...seat, one(robe, [...crossed, ...trunk(hip, [[[-0.29, hip + 0.2, 0.06], [-0.23, hip + 0.38, 0.2]]], [[[0.28, hip + 0.18, 0.08], [0.12, hip + 0.13, 0.3]]]), limb([0, 0.5, 0.1], [0, 0.2, 0.3], 0.12, 0.13)], 0.05, 0.0135),
      one(skin, [egg([-0.23, hip + 0.42, 0.215], [0.036, 0.05, 0.02]), ...[-0.024, -0.008, 0.008, 0.024].map((x) => limb([-0.23 + x, hip + 0.45, 0.215], [-0.23 + x * 1.1, hip + 0.51, 0.215], 0.0085)), limb([-0.262, hip + 0.415, 0.22], [-0.278, hip + 0.455, 0.225], 0.009), egg([0.11, hip + 0.11, 0.33], [0.045, 0.022, 0.035]), egg([0.17, 0.59, 0.43], [0.035, 0.03, 0.075]), egg([0.13, 0.07, 0.42], [0.042, 0.032, 0.09])], 0.012, 0.008),
      face(skin, hip + 0.58), one(MARBLE, [egg([0, hip + 0.51, 0.055], [0.066, 0.055, 0.04]), egg([0, hip + 0.465, 0.055], [0.04, 0.045, 0.03]), ...both((k) => [limb([k * 0.066, hip + 0.57, 0.03], [k * 0.04, hip + 0.505, 0.065], 0.017, 0.022), limb([k * 0.004, hip + 0.55, 0.098], [k * 0.036, hip + 0.538, 0.083], 0.0085, 0.006)])], 0.02, 0.0075),
      one(shawl, [egg([0, hip + 0.645, -0.012], [0.099, 0.075, 0.1]), limb([0.085, hip + 0.63, -0.02], [0.13, hip + 0.45, 0], 0.035, 0.03), limb([0.13, hip + 0.45, 0], [0.12, hip + 0.22, 0.115], 0.03, 0.036), egg([0.09, hip + 0.61, 0.01], [0.03, 0.035, 0.035]), limb([-0.17, hip + 0.41, -0.05], [0.17, hip + 0.41, -0.05], 0.045)], 0.03, 0.0105),
      ...garland(hip + 0.41, 0.3, 0.13, 0.15, [MARIGOLD, MARIGOLD, ROSE])];
  }
  if (style === "ganesha") {
    const y = 0.12, silk = cloth("#b3212c"), trunkOf: Lump[] = [limb([0, y + 0.55, 0.12], [0, y + 0.4, 0.21], 0.058, 0.048), limb([0, y + 0.4, 0.21], [0.02, y + 0.25, 0.235], 0.048, 0.038), limb([0.02, y + 0.25, 0.235], [0.1, y + 0.2, 0.255], 0.038, 0.03), limb([0.1, y + 0.2, 0.255], [0.13, y + 0.255, 0.27], 0.03, 0.024)];
    return [...lotusSeat(0.42, 0.16, GOLD), ...[one(silk, lotus(), 0.03, 0.013),
      one(GOLD, [...trunk(y, [[[-0.29, y + 0.24, 0.06], [-0.24, y + 0.22, 0.24]], [[-0.31, y + 0.42, -0.06], [-0.32, y + 0.6, 0]]], [[[0.29, y + 0.22, 0.06], [0.2, y + 0.17, 0.25]], [[0.31, y + 0.42, -0.06], [0.32, y + 0.6, 0]]], { belly: 0.055 }), egg([0, y + 0.6, 0.03], [0.125, 0.125, 0.115]), ...trunkOf, ...both((k) => [egg([k * 0.2, y + 0.58, -0.005], [0.105, 0.125, 0.018]), egg([k * 0.05, y + 0.66, 0.07], [0.05, 0.05, 0.045])])], 0.03, 0.0125),
      one(MARBLE, both((k) => [limb([k * 0.055, y + 0.5, 0.13], [k * 0.075, y + 0.45, 0.2], 0.014, k > 0 ? 0.012 : 0.007)]), 0.01, 0.007), one(HAIR, both((k) => [egg([k * 0.062, y + 0.605, 0.128], [0.013, 0.008, 0.009])]), 0, 0.005),
      ...crown(y + 0.7), { kind: SILVER, shape: soft(0.085, 0.07, 0.085, 0.9, 0.9, 12).translate(0.2, y + 0.18, 0.26) }, { kind: MARIGOLD, shape: soft(0.07, 0.07, 0.07, 1, 1, 10).translate(0.2, y + 0.22, 0.26) }, { kind: GOLD, shape: plate([[-0.012, 0], [0.012, 0], [0.012, 0.1], [0.06, 0.13], [0.05, 0.18], [-0.012, 0.16]], 0.012).translate(-0.33, y + 0.58, 0) }, { kind: ROSE, shape: soft(0.09, 0.1, 0.06, 0.8, 0.9, 12).translate(0.32, y + 0.6, 0) },
      ...garland(y + 0.4, 0.26, 0.14, 0.18, [MARIGOLD, ROSE])].map((m) => ({ ...m, shape: m.shape.translate(0, 0.15, 0) }))];
  }
  const seated = (skin: Kind, silk: Kind, right: Arm[], left: Arm[], o: { crown?: boolean; hair?: Kind; more?: Made[]; seat?: Kind; flowers?: Kind[] } = {}): Made[] => {
    const y = 0.12;
    return [...lotusSeat(0.42, 0.18, o.seat ?? surface("none", "#e08aa0", 0.6)), ...[one(silk, [...lotus(), egg([0, y + 0.02, 0.01], [0.18, 0.1, 0.15]), limb([0.15, y + 0.42, 0], [-0.1, y + 0.12, 0.1], 0.04, 0.05), ...(o.crown === false ? [] : [egg([0, y + 0.29, 0.012], [0.168, 0.1, 0.112]), limb([0, y + 0.1, 0], [0, y + 0.28, 0], 0.125, 0.12)])], 0.035, 0.0125), one(skin, trunk(y, right, left, { slim: 0.88 }), 0.026, 0.0115), face(skin, y + 0.575),
      one(o.hair ?? HAIR, [egg([0, y + 0.62, -0.024], [0.092, 0.083, 0.088]), ...both((k) => [limb([k * 0.075, y + 0.6, -0.04], [k * 0.12, y + 0.3, -0.05], 0.035, 0.028)])], 0.025, 0.0105), ...(o.crown === false ? [] : crown(y + 0.655, 0.18)), ...garland(y + 0.4, 0.2, 0.11, 0.135, o.flowers ?? [MARIGOLD, ROSE], 0.018), ...(o.more ?? [])].map((m) => ({ ...m, shape: m.shape.translate(0, 0.17, 0) }))];
  };
  const y4: [Arm, Arm] = [[[-0.28, 0.44, -0.07], [-0.3, 0.63, 0.01]], [[0.28, 0.44, -0.07], [0.3, 0.63, 0.01]]], bless: Arm = [[-0.25, 0.33, 0.05], [-0.2, 0.4, 0.2]], give: Arm = [[0.25, 0.31, 0.05], [0.22, 0.2, 0.22]], flower = (x: number, y: number): Made[] => lotusSeat(0.055, 0.05, surface("none", "#e4738f", 0.6)).map((m) => ({ ...m, shape: m.shape.translate(x, y, 0.01) }));
  const spear = (x: number, top: number, kind: "vel" | "trident", low = 0): Made[] => [{ kind: GOLD, shape: rod(0.012, top - low, 0.012, 10).translate(x, low, 0.02) }, ...(kind === "vel" ? [{ kind: GOLD, shape: plate([[0, 0], [0.055, 0.07], [0.05, 0.13], [0, 0.26], [-0.05, 0.13], [-0.055, 0.07]], 0.012, 0.004).translate(x, top, 0.014) }] : [-1, 0, 1].map((k): Made => ({ kind: GOLD, shape: soft(0.022, k ? 0.17 : 0.22, 0.016, 0.7, 1, 10).translate(x + k * 0.055, top + (k ? 0.03 : 0), 0.02) }))), ...(kind === "trident" ? [{ kind: GOLD, shape: block(0.13, 0.02, 0.018, 0.006).translate(x, top + 0.02, 0.02) }] : [])];
  if (style === "lakshmi") return seated(GOLD, cloth("#c2275a"), [bless, y4[0]], [give, y4[1]], { more: [...flower(-0.3, 0.64), ...flower(0.3, 0.64)] });
  if (style === "amman") return seated(GOLD, cloth("#c0341d"), [bless, y4[0]], [give, y4[1]], { more: spear(-0.3, 0.8, "trident", 0.3), flowers: [cloth("#3f7a33"), MARIGOLD] });
  if (style === "saraswati") return seated(MARBLE, surface("none", "#faf6ea", 0.5), [[[-0.25, 0.32, 0.06], [-0.12, 0.27, 0.2]], y4[0]], [[[0.26, 0.36, 0.06], [0.23, 0.4, 0.2]], y4[1]], { seat: MARBLE, flowers: [MARBLE, MARIGOLD], more: [{ kind: BRONZE, shape: soft(0.2, 0.2, 0.13, 0.9, 0.9, 16).translate(-0.24, 0.08, 0.24) }, { kind: BRONZE, shape: rod(0.018, 0.72, 0.018, 10).rotateZ(-0.98).translate(-0.22, 0.16, 0.25) }, { kind: BRONZE, shape: soft(0.12, 0.13, 0.1, 0.9, 0.9, 14).translate(0.33, 0.45, 0.24) }] });
  if (style === "shiva") return seated(surface("none", "#8f9ea8", 0.55), cloth("#c98a3c"), [[[-0.27, 0.32, 0.05], [-0.28, 0.17, 0.2]]], [[[0.27, 0.32, 0.05], [0.28, 0.17, 0.2]]], { crown: false, seat: GREY, flowers: [BRONZE], more: [one(HAIR, [egg([0, 0.86, -0.02], [0.05, 0.065, 0.05]), limb([0.05, 0.84, 0], [-0.04, 0.88, 0.02], 0.018)], 0.02, 0.009), { kind: SILVER, shape: plate(Array.from({ length: 15 }, (_, i): [number, number] => { const a = -0.3 + (i % 8) * 0.53; return i < 8 ? [Math.cos(a) * 0.04, Math.sin(a) * 0.04] : [Math.cos(3.4 - (i - 8) * 0.53) * 0.03, 0.014 + Math.sin(3.4 - (i - 8) * 0.53) * 0.028]; }), 0.008).translate(0.05, 0.86, 0.04) }, ...spear(-0.4, 0.95, "trident")] });
  /** Somebody who stands, in a long dhoti or robe. */
  const upright = (skin: Kind, robe: Lump[], silk: Kind, right: Arm[], left: Arm[], more: Made[], o: { crown?: number; hair?: Kind | null; bare?: boolean; seat?: Kind } = {}): Made[] => {
    const y = 0.86;
    return [...lotusSeat(0.27, 0.12, o.seat ?? GOLD), ...[one(silk, robe, 0.05, 0.016), one(skin, [...standing(), ...trunk(y, right, left)], 0.028, 0.0145), face(skin, y + 0.575), ...(o.hair === null ? [] : [one(o.hair ?? HAIR, [egg([0, y + 0.62, -0.024], [0.092, 0.083, 0.088]), ...both((k) => [limb([k * 0.075, y + 0.6, -0.04], [k * 0.1, y + 0.38, -0.05], 0.035, 0.028)])], 0.025, 0.0105)]), ...(o.crown ? crown(y + 0.655, o.crown) : []), ...more].map((m) => ({ ...m, shape: m.shape.translate(0, 0.115, 0) }))];
  };
  const dhoti: Lump[] = [egg([0, 0.86, 0], [0.18, 0.09, 0.145]), ...both((k) => [limb([k * 0.075, 0.84, 0], [k * 0.095, 0.3, 0.015], 0.105, 0.09)]), limb([0, 0.82, 0.09], [0, 0.32, 0.09], 0.05, 0.075)], Y = 0.86, up4: [Arm, Arm] = [[[-0.3, Y + 0.28, -0.05], [-0.34, Y + 0.5, 0]], [[0.3, Y + 0.28, -0.05], [0.34, Y + 0.5, 0]]];
  if (style === "krishna") return upright(surface("none", "#4f79a8", 0.45), dhoti, cloth("#e9b431"), [[[-0.32, Y + 0.24, 0.08], [-0.17, Y + 0.44, 0.17]]], [[[0.24, Y + 0.22, 0.12], [0.03, Y + 0.44, 0.19]]], [{ kind: GOLD, shape: rod(0.012, 0.58, 0.012, 10).rotateZ(Math.PI / 2 + 0.06).translate(0.1, Y + 0.47, 0.175) }, { kind: surface("none", "#2f7f6d", 0.5), shape: soft(0.055, 0.14, 0.012, 0.8, 1, 12).translate(0.03, Y + 0.76, 0.02) }, { kind: surface("none", "#23459a", 0.4), shape: soft(0.03, 0.035, 0.016, 1, 1, 10).translate(0.03, Y + 0.83, 0.022) }, ...garland(Y + 0.4, 0.42, 0.14, 0.16, [MARIGOLD, cloth("#3f7a33"), ROSE])], { crown: 0.12, seat: GREY });
  if (style === "murugan") return upright(GOLD, dhoti, cloth("#2f7d4a"), [[[-0.29, Y + 0.2, 0.06], [-0.22, Y + 0.33, 0.21]]], [[[0.3, Y + 0.2, 0.02], [0.3, Y + 0.26, 0.05]]], [...spear(0.31, Y + 0.62, "vel"), ...garland(Y + 0.4, 0.4, 0.14, 0.16, [ROSE, MARIGOLD])], { crown: 0.2 });
  if (style === "perumal") return upright(surface("none", "#23282c", 0.3), dhoti, cloth("#e5b43c"), [[[-0.27, Y + 0.2, 0.05], [-0.22, Y + 0.02, 0.17]], up4[0]], [[[0.27, Y + 0.2, 0.05], [0.2, Y + 0.06, 0.15]], up4[1]], [{ kind: GOLD, shape: turned([[0, 0], [0.075, 0], [0.08, 0.008], [0.075, 0.016], [0, 0.016]], 24).rotateX(Math.PI / 2).translate(-0.34, Y + 0.6, 0) }, { kind: MARBLE, shape: soft(0.09, 0.14, 0.08, 0.7, 1, 14).translate(0.34, Y + 0.52, 0) }, ...garland(Y + 0.4, 0.62, 0.15, 0.17, [ROSE, MARIGOLD, cloth("#3f7a33")], 0.026), { kind: MARBLE, shape: block(0.012, 0.05, 0.006, 0.002).translate(-0.014, Y + 0.62, 0.088) }, { kind: MARBLE, shape: block(0.012, 0.05, 0.006, 0.002).translate(0.014, Y + 0.62, 0.088) }], { crown: 0.3 });
  const gown: Lump[] = [limb([0, 0.13, 0], [0, 0.84, 0], 0.17, 0.13), egg([0, 0.05, 0.01], [0.21, 0.07, 0.19]), limb([0, 0.86, 0], [0, Y + 0.33, 0], 0.13, 0.13), ...[-0.12, -0.05, 0.03, 0.1].map((x) => limb([x, 0.1, 0.16 - Math.abs(x) * 0.5], [x * 0.7, 0.8, 0.125 - Math.abs(x) * 0.3], 0.024, 0.014))];
  if (style === "jesus") return upright(MARBLE, [...gown, limb([0.16, Y + 0.38, 0], [-0.13, Y - 0.05, 0.11], 0.05, 0.07)], MARBLE, [[[-0.34, Y + 0.2, 0.08], [-0.42, Y + 0.13, 0.26]]], [[[0.34, Y + 0.2, 0.08], [0.42, Y + 0.13, 0.26]]], [one(MARBLE, [egg([0, Y + 0.5, 0.05], [0.052, 0.045, 0.04])], 0.01, 0.009), ...both((k) => [limb([k * 0.2, Y + 0.34, 0], [k * 0.36, Y + 0.16, 0.12], 0.075, 0.09)]).map((l) => one(MARBLE, [l], 0, 0.016))], { hair: MARBLE, seat: MARBLE });
  if (style === "mary") return upright(MARBLE, [...gown, ...both((k) => [limb([k * 0.13, Y + 0.38, -0.05], [k * 0.2, 0.2, -0.05], 0.06, 0.1)])], surface("none", "#dfe9f3", 0.45), [[[-0.22, Y + 0.2, 0.08], [-0.02, Y + 0.32, 0.19]]], [[[0.22, Y + 0.2, 0.08], [0.02, Y + 0.32, 0.19]]], [one(surface("none", "#6f9bc9", 0.55), [egg([0, Y + 0.615, -0.03], [0.105, 0.105, 0.1]), ...both((k) => [limb([k * 0.09, Y + 0.58, -0.02], [k * 0.17, Y + 0.3, 0], 0.045, 0.06), limb([k * 0.17, Y + 0.3, 0], [k * 0.19, 0.3, -0.03], 0.06, 0.08)])], 0.04, 0.014)], { hair: null, seat: MARBLE });
  if (style === "angel") return upright(MARBLE, gown, MARBLE, [[[-0.23, Y + 0.2, 0.08], [-0.02, Y + 0.32, 0.19]]], [[[0.23, Y + 0.2, 0.08], [0.02, Y + 0.32, 0.19]]], ([1, -1] as const).flatMap((k) => Array.from({ length: 9 }, (_, i): Made => ({ kind: MARBLE, shape: soft(0.085, 0.42 + 0.035 * i, 0.03, 0.7, 1, 12).translate(0, -0.42 - 0.035 * i, 0).rotateZ(k * (0.25 + i * 0.16)).translate(k * 0.1, Y + 0.42 + i * 0.022, -0.11 - i * 0.003) }))), { hair: MARBLE, seat: MARBLE });
  if (style === "elephant") return [one(GREY, [egg([0, 0.86, -0.12], [0.3, 0.32, 0.46]), egg([0, 1.05, 0.42], [0.21, 0.25, 0.22]), ...both((k) => [limb([k * 0.17, 0.7, 0.2], [k * 0.17, 0.08, 0.2], 0.12, 0.105), limb([k * 0.17, 0.7, -0.4], [k * 0.17, 0.08, -0.4], 0.13, 0.105), egg([k * 0.27, 1.05, 0.34], [0.15, 0.23, 0.03]), egg([k * 0.08, 1.25, 0.42], [0.09, 0.07, 0.1])]), limb([0, 1, 0.6], [0, 0.6, 0.72], 0.1, 0.07), limb([0, 0.6, 0.72], [0, 0.4, 0.86], 0.07, 0.05), limb([0, 0.4, 0.86], [0, 0.55, 0.98], 0.05, 0.04), limb([0, 0.95, -0.56], [0.03, 0.5, -0.62], 0.025, 0.02)], 0.06, 0.022), one(MARBLE, both((k) => [limb([k * 0.11, 0.9, 0.58], [k * 0.14, 0.72, 0.78], 0.028, 0.012)]), 0, 0.012), { kind: cloth("#a4262f"), shape: soft(0.66, 0.5, 0.5, 0.7, 0.6, 24).translate(0, 0.72, -0.12) }, { kind: GOLD, shape: turned([[0.05, 0], [0.09, 0.02], [0.05, 0.08], [0, 0.13]], 16).translate(0, 1.2, -0.12) }];
  if (style === "lion") return [one(SAND, [egg([0, 0.32, -0.1], [0.2, 0.22, 0.27]), limb([0, 0.4, -0.02], [0, 0.72, 0.12], 0.19, 0.17), egg([0, 0.92, 0.2], [0.13, 0.14, 0.14]), egg([0, 0.86, 0.32], [0.075, 0.06, 0.08]), egg([0, 0.89, 0.395], [0.03, 0.018, 0.018]), ...both((k) => [limb([k * 0.12, 0.55, 0.14], [k * 0.12, 0.08, 0.24], 0.075, 0.055), egg([k * 0.12, 0.05, 0.3], [0.065, 0.05, 0.09]), egg([k * 0.19, 0.2, -0.08], [0.1, 0.18, 0.19]), egg([k * 0.2, 0.05, 0.08], [0.06, 0.045, 0.12]), egg([k * 0.1, 1.03, 0.16], [0.035, 0.04, 0.02]), egg([k * 0.05, 0.955, 0.325], [0.018, 0.014, 0.012])]), limb([0, 0.1, -0.34], [0.25, 0.08, -0.25], 0.03, 0.025)], 0.045, 0.0165),
    one(surface("none", "#a9834f", 0.85), Array.from({ length: 34 }, (_, i): Lump => { const a = i * 2.4, r = 0.17 + 0.03 * (i % 3); return limb([Math.cos(a) * r * 0.8, 0.88 + Math.sin(a) * r * 0.85, 0.16 - (i % 4) * 0.045], [Math.cos(a) * r * 1.35, 0.82 + Math.sin(a) * r * 1.2, 0.1 - (i % 4) * 0.05], 0.05, 0.02); }), 0.02, 0.0165)];
  if (style === "horse") return [one(BRONZE, [egg([0, 1, -0.05], [0.2, 0.22, 0.42]), limb([0, 1.08, 0.26], [0, 1.48, 0.5], 0.15, 0.095), limb([0, 1.52, 0.5], [0, 1.32, 0.76], 0.095, 0.055), egg([0, 1.3, 0.78], [0.055, 0.05, 0.05]), ...both((k) => [limb([k * 0.11, 0.9, 0.26], [k * 0.11, 0.5, k > 0 ? 0.42 : 0.26], 0.085, 0.045), limb([k * 0.11, 0.5, k > 0 ? 0.42 : 0.26], [k * 0.11, 0.05, k > 0 ? 0.24 : 0.28], 0.042, 0.035), limb([k * 0.12, 0.92, -0.38], [k * 0.12, 0.5, -0.46], 0.11, 0.05), limb([k * 0.12, 0.5, -0.46], [k * 0.12, 0.05, -0.4], 0.045, 0.036), limb([k * 0.045, 1.58, 0.47], [k * 0.055, 1.68, 0.47], 0.024, 0.01)]), limb([0, 1.15, -0.44], [0, 0.55, -0.62], 0.055, 0.03)], 0.05, 0.02), one(HAIR, [limb([0, 1.62, 0.44], [0, 1.2, 0.18], 0.035, 0.03), limb([0, 1.6, 0.52], [0, 1.52, 0.6], 0.025, 0.015)], 0.02, 0.014)];
  return upright(MARBLE, gown, MARBLE, [[[-0.27, Y + 0.2, 0.04], [-0.24, Y + 0.02, 0.12]]], [[[0.27, Y + 0.24, 0.06], [0.16, Y + 0.44, 0.16]]], [{ kind: MARBLE, shape: turned([[0.05, 0], [0.09, 0.1], [0.1, 0.18], [0.05, 0.25], [0.055, 0.29], [0, 0.28]], 20).translate(0.23, Y + 0.44, 0.08) }], { hair: MARBLE, seat: MARBLE });
}

const made = new Map<string, { list: Made[]; w: number; h: number; d: number }>();
/** A statue that fits in a width, a height and a depth. It keeps its own shape. */
export function figure(style: string, w: number, h: number, d = 9): Made[] {
  if (!made.has(style)) {
    const list = model(style || "figure"), low: V = [9, 9, 9], high: V = [-9, -9, -9];
    for (const { shape } of list) { shape.computeBoundingBox(); const b = shape.boundingBox!; b.min.toArray().forEach((v, k) => { low[k] = Math.min(low[k], v); }); b.max.toArray().forEach((v, k) => { high[k] = Math.max(high[k], v); }); }
    for (const { shape } of list) shape.translate(0, -low[1], -(low[2] + high[2]) / 2);
    made.set(style, { list, w: 2 * Math.max(high[0], -low[0]), h: high[1] - low[1], d: high[2] - low[2] });
  }
  const m = made.get(style)!, k = Math.min(w / m.w, h / m.h, d / m.d);
  return m.list.map(({ kind, shape }) => ({ kind, shape: shape.clone().scale(k, k, k) }));
}
