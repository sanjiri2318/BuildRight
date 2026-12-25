/** Finds the rooms and doors in a picture of a house plan. Everything happens on this computer: the picture is not sent anywhere.
 *  Points and rooms are shares of the picture or of the house, 0 to 1, with y going down. */
export type Point = [number, number];
/** x0 y0 x1 y1, from the middle of the walls. */
export type Box = [number, number, number, number];
export interface Grey { w: number; h: number; px: Uint8Array | Uint8ClampedArray }
export interface Found { rooms: Box[]; doors: Point[] }

export function grey(img: { width: number; height: number; data: Uint8ClampedArray }): Grey {
  const px = new Uint8Array(img.width * img.height), d = img.data;
  for (let i = 0; i < px.length; i++) { const a = d[4 * i + 3] / 255; px[i] = (0.3 * d[4 * i] + 0.59 * d[4 * i + 1] + 0.11 * d[4 * i + 2]) * a + 255 * (1 - a); }
  return { w: img.width, h: img.height, px };
}

/** A smaller copy: every pixel is the mean of the ones it covers, so thin lines stay visible. */
function shrink(g: Grey, most: number): Grey {
  const k = Math.max(g.w, g.h) / most;
  if (k <= 1) return g;
  const w = Math.round(g.w / k), h = Math.round(g.h / k), px = new Uint8Array(w * h);
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
    let sum = 0, n = 0;
    for (let b = Math.floor(y * k); b < Math.min(g.h, Math.ceil((y + 1) * k)); b++) for (let a = Math.floor(x * k); a < Math.min(g.w, Math.ceil((x + 1) * k)); a++) { sum += g.px[b * g.w + a]; n++; }
    px[y * w + x] = sum / n;
  }
  return { w, h, px };
}

/** How much darker each pixel is than the paper round it, so shadows on a photo do not matter. 0 where there is no ink. */
function ink(g: Grey): Uint8Array {
  const { w, h } = g, S = new Float64Array((w + 1) * (h + 1)), out = new Uint8Array(w * h);
  let total = 0;
  for (const v of g.px) total += v;
  const flip = total / g.px.length < 100, at = (i: number) => (flip ? 255 - g.px[i] : g.px[i]);            // white lines on dark paper
  for (let y = 0; y < h; y++) for (let x = 0, line = 0; x < w; x++) { line += at(y * w + x); S[(y + 1) * (w + 1) + x + 1] = S[y * (w + 1) + x + 1] + line; }
  const r = Math.max(8, Math.round(Math.max(w, h) / 22));
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
    const a = Math.max(0, x - r), b = Math.max(0, y - r), c = Math.min(w, x + r + 1), d = Math.min(h, y + r + 1);
    const mean = (S[d * (w + 1) + c] - S[b * (w + 1) + c] - S[d * (w + 1) + a] + S[b * (w + 1) + a]) / ((c - a) * (d - b)), less = mean - at(y * w + x);
    if (less > Math.max(9, mean * 0.09)) out[y * w + x] = Math.min(255, less);
  }
  return out;
}

/** Marks everything within rx and ry of a marked pixel. */
function grow(m: Uint8Array, w: number, h: number, rx: number, ry: number): Uint8Array {
  const pass = (src: Uint8Array, n: number, step: number, lines: number, next: number, r: number) => {
    if (!r) return src;
    const out = new Uint8Array(src.length);
    for (let l = 0; l < lines; l++) for (let i = 0, last = -1e9; i < n + r; i++) {
      if (i < n && src[l * next + i * step]) last = i;
      if (i >= r && i - r < n && last >= i - 2 * r) out[l * next + (i - r) * step] = 1;
    }
    return out;
  };
  return pass(pass(m, w, 1, h, w, rx), h, w, w, 1, ry);
}

interface Part { x0: number; y0: number; x1: number; y1: number; n: number; px: number[] }
function parts(m: Uint8Array, w: number, h: number): Part[] {
  const seen = new Uint8Array(m.length), out: Part[] = [];
  for (let s = 0; s < m.length; s++) {
    if (!m[s] || seen[s]) continue;
    const px = [s], p: Part = { x0: w, y0: h, x1: 0, y1: 0, n: 0, px };
    seen[s] = 1;
    for (let i = 0; i < px.length; i++) {
      const x = px[i] % w, y = (px[i] - x) / w;
      p.x0 = Math.min(p.x0, x); p.x1 = Math.max(p.x1, x); p.y0 = Math.min(p.y0, y); p.y1 = Math.max(p.y1, y);
      for (let b = Math.max(0, y - 1); b <= Math.min(h - 1, y + 1); b++) for (let a = Math.max(0, x - 1); a <= Math.min(w - 1, x + 1); a++) { const q = b * w + a; if (m[q] && !seen[q]) { seen[q] = 1; px.push(q); } }
    }
    p.n = px.length;
    out.push(p);
  }
  return out;
}

/** The four corners of the outside walls: top left, top right, bottom right, bottom left. Only a first guess, which the user can drag. */
export function corners(full: Grey): Point[] {
  const g = shrink(full, 700), { w, h } = g, m = ink(g), r = Math.max(2, Math.round(Math.max(w, h) * 0.007));
  const all = parts(grow(m, w, h, r, r), w, h).sort((a, b) => size(b) - size(a));
  if (!all.length || size(all[0]) < 0.04 * w * h) return [[0.05, 0.05], [0.95, 0.05], [0.95, 0.95], [0.05, 0.95]];
  let house = all[0];
  for (const p of all.slice(1)) {                                        // the edge of the paper, or a frame round the drawing, is not the house
    if (size(p) < 0.12 * size(house)) break;
    const ex = (house.x1 - house.x0) * 0.06, ey = (house.y1 - house.y0) * 0.06;
    if (p.x0 < house.x0 || p.x1 > house.x1 || p.y0 < house.y0 || p.y1 > house.y1) continue;
    const inside = house.px.filter((q) => { const x = q % w, y = (q - x) / w; return x > house.x0 + ex && x < house.x1 - ex && y > house.y0 + ey && y < house.y1 - ey; }).length;
    if (inside < 0.12 * house.n) house = p;
  }
  // only long straight strokes count, so a door that opens outwards does not move a corner
  const long = 0.12 * Math.max(house.x1 - house.x0, house.y1 - house.y0), mine = new Uint8Array(m.length), straight: number[] = [];
  for (const q of house.px) mine[q] = m[q];
  for (const [across, n, step, count, next] of [[grow(mine, w, h, 0, r), w, 1, h, w], [grow(mine, w, h, r, 0), h, w, w, 1]] as const) for (let l = 0; l < count; l++) for (let i = 0, s = 0; i <= n; i++) if (i === n || !across[l * next + i * step]) { if (i - s > long) for (let k = s; k < i; k++) straight.push(l * next + k * step); s = i + 1; }
  if (straight.length) {
    const xs = straight.map((q) => q % w).sort((p, q) => p - q), ys = straight.map((q) => Math.floor(q / w)).sort((p, q) => p - q);
    house = { ...house, px: straight, x0: xs[0], x1: xs[xs.length - 1], y0: ys[0], y1: ys[ys.length - 1] };
  }
  const far = (f: (x: number, y: number) => number): Point => { let best = -Infinity, at = 0; for (const q of house.px) { const x = q % w, v = f(x, (q - x) / w); if (v > best) { best = v; at = q; } } const x = at % w; return [x, (at - x) / w]; };
  const [a, b, c, d] = [far((x, y) => -x - y), far((x, y) => x - y), far((x, y) => x + y), far((x, y) => y - x)];
  const area = Math.abs((c[0] - a[0]) * (d[1] - b[1]) - (d[0] - b[0]) * (c[1] - a[1])) / 2;
  const box: Point[] = area > 0.86 * size(house) ? [[a[0] + r, a[1] + r], [b[0] - r, b[1] + r], [c[0] - r, c[1] - r], [d[0] + r, d[1] - r]] : [[house.x0 + r, house.y0 + r], [house.x1 - r, house.y0 + r], [house.x1 - r, house.y1 - r], [house.x0 + r, house.y1 - r]];
  return box.map(([x, y]) => [x / w, y / h]);
}
const size = (p: { x0: number; y0: number; x1: number; y1: number }) => (p.x1 - p.x0) * (p.y1 - p.y0);

/** The map from the straightened house (0 to 1) to the picture, as eight numbers. */
export function straighten(q: Point[]): number[] {
  const A: number[][] = [];
  ([[0, 0], [1, 0], [1, 1], [0, 1]] as Point[]).forEach(([u, v], i) => { const [x, y] = q[i]; A.push([u, v, 1, 0, 0, 0, -x * u, -x * v, x], [0, 0, 0, u, v, 1, -y * u, -y * v, y]); });
  for (let i = 0; i < 8; i++) {
    let p = i;
    for (let j = i; j < 8; j++) if (Math.abs(A[j][i]) > Math.abs(A[p][i])) p = j;
    [A[i], A[p]] = [A[p], A[i]];
    for (let j = 0; j < 8; j++) if (j !== i) { const k = A[j][i] / A[i][i]; for (let c = i; c < 9; c++) A[j][c] -= k * A[i][c]; }
  }
  return A.map((r, i) => r[8] / r[i]);
}
export const project = (m: number[], u: number, v: number): Point => { const k = m[6] * u + m[7] * v + 1; return [(m[0] * u + m[1] * v + m[2]) / k, (m[3] * u + m[4] * v + m[5]) / k]; };

/** Width and height of the straightened house, in pixels of the picture. */
export function shape(q: Point[], w: number, h: number): [number, number] {
  const d = (a: Point, b: Point) => Math.hypot((a[0] - b[0]) * w, (a[1] - b[1]) * h);
  return [(d(q[0], q[1]) + d(q[3], q[2])) / 2, (d(q[0], q[3]) + d(q[1], q[2])) / 2];
}

const PAD = 0.04;                                                        // some of the picture round the house, so the outside walls are complete
function flat(g: Grey, q: Point[]): Grey {
  const [a, b] = shape(q, g.w, g.h), k = 760 / Math.max(a, b), w = Math.round(a * k * (1 + 2 * PAD)), h = Math.round(b * k * (1 + 2 * PAD)), m = straighten(q), px = new Uint8Array(w * h);
  const n = Math.max(1, Math.min(4, Math.round(1 / k)));                  // more looks at a large picture, so that thin lines are not missed
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
    let sum = 0;
    for (let i = 0; i < n * n; i++) {
      const [u, v] = project(m, ((x + (i % n + 0.5) / n) / w) * (1 + 2 * PAD) - PAD, ((y + (Math.floor(i / n) + 0.5) / n) / h) * (1 + 2 * PAD) - PAD);
      const X = Math.min(g.w - 1.001, Math.max(0, u * g.w - 0.5)), Y = Math.min(g.h - 1.001, Math.max(0, v * g.h - 0.5)), i0 = Math.floor(X), j0 = Math.floor(Y), s = X - i0, t = Y - j0, o = j0 * g.w + i0;
      sum += (g.px[o] * (1 - s) + g.px[o + 1] * s) * (1 - t) + (g.px[o + g.w] * (1 - s) + g.px[o + g.w + 1] * s) * t;
    }
    px[y * w + x] = sum / (n * n);
  }
  return { w, h, px };
}

/** A straight piece of ink. at is across it, a and b along it. */
interface Line { at: number; a: number; b: number; heavy: number }

/** Long straight pieces along x, or along y when the picture is given turned over. */
function lines(m: Uint8Array, w: number, h: number, unit: number): Line[] {
  const r = Math.max(2, Math.round(unit * 0.005)), least = unit * 0.055, wide = grow(m, w, h, 1, r), keep = new Uint8Array(m.length);
  for (let y = 0; y < h; y++) for (let x = 0, s = 0; x <= w; x++) if (x === w || !wide[y * w + x]) { if (x - s >= least) keep.fill(1, y * w + s, y * w + x); s = x + 1; }
  const out: Line[] = [];
  for (const p of parts(keep, w, h)) {
    // solid blocks and thick words are split into the rows they are made of; a wall is much longer than it is thick
    if (p.y1 - p.y0 > 0.7 * (p.x1 - p.x0) + 4 * r) continue;
    let dark = 0, mid = 0, n = 0;
    for (const q of p.px) if (m[q]) { dark += m[q]; mid += (q - (q % w)) / w; n++; }
    if (n) out.push({ at: mid / n, a: p.x0, b: p.x1, heavy: dark / (p.x1 - p.x0 + 1) });
  }
  return out;
}

const alike = (a: Line, b: Line) => Math.min(a.heavy, b.heavy) > 0.5 * Math.max(a.heavy, b.heavy);
/** Pieces in one line become one wall, across openings the size of a door. */
function walls(list: Line[], near: number, door: number): Line[] {
  const out: Line[] = [];
  for (const l of [...list].sort((p, q) => q.b - q.a - (p.b - p.a))) {
    const w = out.find((o) => Math.abs(o.at - l.at) < near && l.a < o.b + door && l.b > o.a - door && (l.a < o.b && l.b > o.a || alike(o, l)));
    if (!w) { out.push({ ...l }); continue; }
    const over = Math.min(w.b, l.b) - Math.max(w.a, l.a), long = w.b - w.a, len = l.b - l.a;
    w.heavy = over > 0.6 * len ? w.heavy + (l.heavy * len) / long : (w.heavy * long + l.heavy * len) / (long + len);
    w.at = (w.at * long + l.at * len) / (long + len);
    w.a = Math.min(w.a, l.a); w.b = Math.max(w.b, l.b);
  }
  return out.length < list.length ? walls(out, near, door) : out;
}

export function read(picture: Grey, q: Point[]): Found {
  const g = flat(picture, q), m = ink(g), { w, h } = g, X0 = (w * PAD) / (1 + 2 * PAD), Y0 = (h * PAD) / (1 + 2 * PAD), X1 = w - X0, Y1 = h - Y0, unit = Math.max(X1 - X0, Y1 - Y0);
  const turned = new Uint8Array(m.length);
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) turned[x * h + y] = m[y * w + x];
  const flatOnes = lines(m, w, h, unit), upright = lines(turned, h, w, unit), edge = 0.03 * unit, near = 0.024 * unit, door = 0.15 * unit;
  const sides = { top: flatOnes.filter((l) => Math.abs(l.at - Y0) < edge), bottom: flatOnes.filter((l) => Math.abs(l.at - Y1) < edge), left: upright.filter((l) => Math.abs(l.at - X0) < edge), right: upright.filter((l) => Math.abs(l.at - X1) < edge) };
  const middle = (list: Line[]) => list.filter((l) => l.b - l.a > 0.25 * unit).map((l) => l.heavy).sort((a, b) => a - b).at(-1 - Math.floor(list.filter((l) => l.b - l.a > 0.25 * unit).length / 2));
  const inside = (list: Line[], lo: number, hi: number, a: number, b: number) => list.filter((l) => l.at > lo + edge && l.at < hi - edge && l.b > a + edge && l.a < b - edge).map((l) => ({ ...l, a: Math.max(a, l.a), b: Math.min(b, l.b) }));
  let H = walls(inside(flatOnes, Y0, Y1, X0, X1), near, door), V = walls(inside(upright, X0, X1, Y0, Y1), near, door);
  // furniture and door leaves are drawn with thinner lines than walls, and inner walls are often half as thick as outer ones
  const usual = Math.min(middle([...H, ...V]) ?? 1e9, (middle(Object.values(sides).flatMap((l) => walls(l, near, door))) ?? 0) * 0.8), strong = (l: Line) => l.heavy > 0.52 * usual && l.b - l.a > 0.085 * unit;
  // the leaf of an open door stands at one end of an opening, and so does the end of its curve
  const bare = (list: Line[], at: number, a: number, b: number) => !list.some((l) => Math.abs(l.at - at) < near && l.b > a && l.a < b);
  const leaf = (l: Line, across: Line[], lo: number, hi: number) => l.b - l.a < 0.15 * unit && [l.a, l.b].some((end) => across.some((o) => Math.abs(o.at - end) < near && o.at > lo - edge && o.at < hi + edge && o.b - o.a > 0.03 * unit && o.b > l.at - near && o.a < l.at + near
    && bare(across, o.at, l.at + 0.014 * unit, l.at + 0.05 * unit) !== bare(across, o.at, l.at - 0.05 * unit, l.at - 0.014 * unit)));
  H = H.filter((l) => strong(l) && !leaf(l, upright, X0, X1)); V = V.filter((l) => strong(l) && !leaf(l, flatOnes, Y0, Y1));

  // a wall ends at another wall. One that stops in the open is cut back to the last wall it meets, or it is furniture
  const touch = 0.018 * unit;
  const meets = (l: Line, at: number, others: Line[], lo: number, hi: number, by: number) => Math.min(Math.abs(at - lo), Math.abs(at - hi)) < by ? (Math.abs(at - lo) < Math.abs(at - hi) ? lo : hi)
    : others.filter((o) => Math.abs(o.at - at) < by && l.at > o.a - touch && l.at < o.b + touch).sort((p, q) => Math.abs(p.at - at) - Math.abs(q.at - at))[0]?.at;
  const settle = (list: Line[], others: Line[], lo: number, hi: number) => list.flatMap((l) => {
    let a = meets(l, l.a, others, lo, hi, touch), b = meets(l, l.b, others, lo, hi, touch);
    const reach = Math.min(door, 0.9 * (l.b - l.a));
    if (a === undefined && b !== undefined) a = meets(l, l.a, others.filter((o) => o.at < l.a), lo, lo, reach);           // a door in the corner of a room
    if (b === undefined && a !== undefined) b = meets(l, l.b, others.filter((o) => o.at > l.b), hi, hi, reach);
    const cross = others.filter((o) => o.at > l.a && o.at < l.b && l.at > o.a - touch && l.at < o.b + touch).map((o) => o.at).sort((p, q) => p - q);
    a ??= cross[0]; b ??= cross[cross.length - 1];
    return a === undefined || b === undefined || b - a < 0.05 * unit ? [] : [{ ...l, a, b }];
  });
  for (let i = 0; i < 6; i++) {
    const n = H.length + V.length;
    H = settle(H, V, X0, X1); V = settle(V, H, Y0, Y1);
    // rooms hang together: drop loops that touch neither the outside walls nor anything joined to them
    const joined = new Set<Line>(), todo: Line[] = [];
    const at = (l: Line, flat: boolean) => (flat ? Math.min(l.a - X0, X1 - l.b) : Math.min(l.a - Y0, Y1 - l.b)) < touch;
    for (const [list, f] of [[H, true], [V, false]] as const) for (const l of list) if (at(l, f)) { joined.add(l); todo.push(l); }
    while (todo.length) { const l = todo.pop()!, others = H.includes(l) ? V : H; for (const o of others) if (!joined.has(o) && o.at > l.a - touch && o.at < l.b + touch && l.at > o.a - touch && l.at < o.b + touch) { joined.add(o); todo.push(o); } }
    H = H.filter((l) => joined.has(l)); V = V.filter((l) => joined.has(l));
    if (H.length + V.length === n && i > 0) break;
  }

  // the walls cut the house into cells, and cells without a wall between them are one room
  const cuts = (list: Line[], lo: number, hi: number) => { const out = [lo]; for (const l of [...list].sort((p, q) => p.at - q.at)) if (l.at - out[out.length - 1] > 0.012 * unit && hi - l.at > edge) out.push(l.at); return [...out, hi]; };
  const xs = cuts(V, X0, X1), ys = cuts(H, Y0, Y1), nx = xs.length - 1, ny = ys.length - 1, id = Array.from({ length: nx * ny }, (_, i) => i);
  const root = (i: number): number => (id[i] === i ? i : (id[i] = root(id[i])));
  const walled = (list: Line[], at: number, a: number, b: number) => list.filter((l) => Math.abs(l.at - at) < 0.013 * unit).reduce((s, l) => s + Math.max(0, Math.min(b, l.b) - Math.max(a, l.a)), 0) > 0.55 * (b - a);
  for (let j = 0; j < ny; j++) for (let i = 0; i < nx; i++) {
    if (i + 1 < nx && !walled(V, xs[i + 1], ys[j], ys[j + 1])) id[root(j * nx + i + 1)] = root(j * nx + i);
    if (j + 1 < ny && !walled(H, ys[j + 1], xs[i], xs[i + 1])) id[root((j + 1) * nx + i)] = root(j * nx + i);
  }
  const rooms = tidy(pieces(id.map((_, i) => root(i)), nx, ny, xs, ys), unit);

  // openings: stretches of a wall with no ink on it
  const doors: Point[] = [], ns = (x: number) => (x - X0) / (X1 - X0), nt = (y: number) => (y - Y0) / (Y1 - Y0);
  const holes = (list: Line[], at: number, a: number, b: number, band: number, put: (s: number) => Point) => {
    const on = list.filter((l) => Math.abs(l.at - at) < band && l.b > a && l.a < b).sort((p, q) => p.a - q.a);
    if (on.reduce((s, l) => s + Math.min(b, l.b) - Math.max(a, l.a), 0) < 0.25 * (b - a)) return;
    let end = a;
    for (const l of [...on, { a: b, b }]) { const gap = Math.min(l.a, b) - end; if (gap > 0.05 * unit && gap < 0.24 * unit) doors.push(put((end + Math.min(l.a, b)) / 2)); end = Math.max(end, l.b); }
  };
  rooms.forEach((r, i) => {
    if (r[0] <= X0) holes(sides.left, X0, r[1], r[3], edge, (s) => [0, nt(s)]);
    if (r[2] >= X1) holes(sides.right, X1, r[1], r[3], edge, (s) => [1, nt(s)]);
    if (r[1] <= Y0) holes(sides.top, Y0, r[0], r[2], edge, (s) => [ns(s), 0]);
    if (r[3] >= Y1) holes(sides.bottom, Y1, r[0], r[2], edge, (s) => [ns(s), 1]);
    for (const [j, o] of rooms.entries()) if (j !== i) {
      if (Math.abs(r[2] - o[0]) < 1) { const a = Math.max(r[1], o[1]), b = Math.min(r[3], o[3]); if (b - a > 0.07 * unit) holes(upright, r[2], a, b, near, (s) => [ns(r[2]), nt(s)]); }
      if (Math.abs(r[3] - o[1]) < 1) { const a = Math.max(r[0], o[0]), b = Math.min(r[2], o[2]); if (b - a > 0.07 * unit) holes(flatOnes, r[3], a, b, near, (s) => [ns(s), nt(r[3])]); }
    }
  });
  return { rooms: rooms.map(([a, b, c, d]) => [ns(a), nt(b), ns(c), nt(d)]), doors };
}

/** Rectangles that cover every group of cells. A room that is not a rectangle becomes two or more. */
function pieces(id: number[], nx: number, ny: number, xs: number[], ys: number[]): Box[] {
  const left = new Set(id.keys()), out: Box[] = [];
  while (left.size) {
    let best: { a: number; b: number; c: number; d: number; area: number } | null = null;
    for (const s of left) {
      const a = s % nx, b = (s - a) / nx;
      for (let c = a, most = ny; c < nx && left.has(b * nx + c) && id[b * nx + c] === id[s]; c++) {
        let d = b;
        while (d < most && left.has(d * nx + c) && id[d * nx + c] === id[s]) d++;
        most = d;
        const area = (xs[c + 1] - xs[a]) * (ys[d] - ys[b]);
        if (!best || area > best.area) best = { a, b, c, d, area };
      }
    }
    const { a, b, c, d } = best!;
    for (let j = b; j < d; j++) for (let i = a; i <= c; i++) left.delete(j * nx + i);
    out.push([xs[a], ys[b], xs[c + 1], ys[d]]);
  }
  return out;
}

/** The room that a neighbour becomes when it takes over a whole side of another, or null. */
export function join(a: Box, b: Box, e = 1e-6): Box | null {
  const same = (p: number, q: number) => Math.abs(p - q) <= e;
  if (same(a[1], b[1]) && same(a[3], b[3]) && (same(a[2], b[0]) || same(b[2], a[0])) || same(a[0], b[0]) && same(a[2], b[2]) && (same(a[3], b[1]) || same(b[3], a[1])))
    return [Math.min(a[0], b[0]), Math.min(a[1], b[1]), Math.max(a[2], b[2]), Math.max(a[3], b[3])];
  return null;
}

/** Strips too narrow to be a room go to a neighbour. */
function tidy(rooms: Box[], unit: number): Box[] {
  for (;;) {
    const i = rooms.findIndex((r) => Math.min(r[2] - r[0], r[3] - r[1]) < 0.055 * unit), r = rooms[i];
    if (i < 0) return rooms;
    const flat = r[2] - r[0] > r[3] - r[1], j = rooms.findIndex((o, k) => k !== i && join(r, o, 1));
    if (j >= 0) { rooms = rooms.map((o, k) => (k === j ? join(r, o, 1)! : o)).filter((_, k) => k !== i); continue; }
    // several rooms share the long side: they all move up to the other edge
    const [p, q] = flat ? [1, 3] : [0, 2], [lo, hi] = flat ? [0, 2] : [1, 3];
    const beside = rooms.filter((o) => o !== r && Math.abs(o[q] - r[p]) < 1 && o[lo] >= r[lo] - 1 && o[hi] <= r[hi] + 1), after = rooms.filter((o) => o !== r && Math.abs(o[p] - r[q]) < 1 && o[lo] >= r[lo] - 1 && o[hi] <= r[hi] + 1);
    const full = (l: Box[]) => l.reduce((s, o) => s + o[hi] - o[lo], 0) > r[hi] - r[lo] - 2;
    if (full(beside)) beside.forEach((o) => { o[q] = r[q]; }); else if (full(after)) after.forEach((o) => { o[p] = r[p]; }); else return rooms;
    rooms = rooms.filter((o) => o !== r);
  }
}
