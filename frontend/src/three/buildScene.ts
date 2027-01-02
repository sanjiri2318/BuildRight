import type { Opening, Room, View, Wall } from "../api/types";

export type Material = "wood" | "dark" | "cloth" | "pale" | "white" | "stone" | "steel" | "screen" | "brass" | "car";

/** Materials that only the real shapes use. */
export type Finish = "linen" | "accent" | "shade" | "shade2" | "pale2" | "chrome" | "ceramic" | "ceramic2" | "mirror" | "black" | "glow" | "fan" | "paint" | "tyre" | "tail" | "curtain" | "sink" | "tilewet" | "door" | "doorin" | "water" | "spray";

/** A pattern, a colour and how rough it is. materials.ts writes and reads it. */
export type Surface = `~${string}`;

/** A box in metres. x east, y up, z south, all measured from the centre of the plot. */
export interface Box { /** Part of an open terrace beside an upper floor. */ deck?: boolean; at: [number, number, number]; size: [number, number, number]; kind: "outer" | "inner" | "glass" | "pillar" | "slab" | "step" | "frame" | "trim" | "terrace" | "paver" | "iron" | "clad" | "rail" | "lamp" | "second" | "leaf" | "clay" | "soil" | Finish | Material | Surface; floor: number;
  /** A thin layer on a wall: only its front is drawn, turned this much. */
  face?: number;
  /** What it is drawn with, when that is not its kind: wooden steps are still steps. */
  look?: Finish | Material | Surface }
export interface Leaf { hinge: [number, number, number]; closed: number; open: number; width: number; height: number; floor: number; id: string }

/** The slab of a floor, and the height of a balcony rail: at least 1.2 m by rule 52(13). */
export const SLAB = 0.12, RAIL = 1.2;
const STEPS: Record<string, Surface | Material> = { wood: "~planks|#9a6236|0.42", stone: "~granite|#6a6662|0.2", steel: "steel", glass: "~none|#bfe0e6|0.08" };

export function wallPieces(w: Wall, openings: Opening[], height: number): { from: number; to: number; low: number; high: number; glass?: boolean }[] {
  const along = w.along === "x", start = along ? w.x : w.y, end = start + (along ? w.w : w.h), out = [];
  const here = openings.filter((o) => {
    const [x, y, ow, oh] = o.rect, e = 1e-4;
    return o.floor === w.floor && x < w.x + w.w - e && x + ow > w.x + e && y < w.y + w.h - e && y + oh > w.y + e;
  }).map((o) => ({ from: along ? o.rect[0] : o.rect[1], to: along ? o.rect[0] + o.rect[2] : o.rect[1] + o.rect[3], sill: o.sill, head: o.sill + o.height, glass: o.kind === "window" }))
    .sort((a, b) => a.from - b.from);
  let at = start;
  for (const o of here) {
    if (o.from > at) out.push({ from: at, to: o.from, low: 0, high: height });
    if (o.sill > 0) out.push({ from: o.from, to: o.to, low: 0, high: o.sill });
    if (o.head < height) out.push({ from: o.from, to: o.to, low: o.head, high: height });
    if (o.glass) out.push({ from: o.from, to: o.to, low: o.sill, high: o.head, glass: true });
    at = o.to;
  }
  if (end > at) out.push({ from: at, to: end, low: 0, high: height });
  return out;
}

/** Whether the steps start at the north or east end of the stairs, and not at the south or west. */
export const farFoot = (r: Room) => r.foot === "N" || r.foot === "E";

/** The part of an upper stair room that is open to the floor below: everything past the arrival landing. */
export function stairwell(r: Room): [number, number, number, number] {
  const long = r.h >= r.w, first = (long ? r.h : r.w) - 0.9 - 8 * 0.25, near = farFoot(r) ? 0 : first;
  return long ? [r.x, r.y + near, r.w, r.h - first] : [r.x + near, r.y, r.w - first, r.h];
}

/** What is left of a rectangle, x y w h, when others are taken out of it. */
export function carve(r: number[], holes: number[][]): [number, number, number, number][] {
  let left: [number, number, number, number][] = [[r[0], r[1], r[2], r[3]]];
  for (const [a, b, w, h] of holes) left = left.flatMap(([x, y, c, d]): typeof left => {
    if (a >= x + c || a + w <= x || b >= y + d || b + h <= y) return [[x, y, c, d]];
    const low = Math.max(y, b), high = Math.min(y + d, b + h);
    return [[x, y, c, low - y], [x, high, c, y + d - high], [x, low, a - x, high - low], [a + w, low, x + c - a - w, high - low]];
  }).filter(([, , c, d]) => c > 0.002 && d > 0.002);
  return left;
}
export const isCourtyard = (r: Room) => r.style?.use === "courtyard";
/** The glass over a skylight, a little inside its frame. */
export const skylights = (view: View): [number, number, number, number][] => view.drawing.yard.filter((f) => f.kind === "skylight").map(({ rect: [x, y, w, h] }) => [x + 0.08, y + 0.08, w - 0.16, h - 0.16]);

export function buildScene(view: View): { boxes: Box[]; overhead: Box[]; tall: Box[]; leaves: Leaf[] } {
  const { plan, drawing } = view, FH = drawing.floor_height, H = FH - SLAB;
  const ox = plan.plot.width_m / 2, oz = plan.plot.depth_m / 2;
  const boxes: Box[] = [];
  const put = (x: number, y: number, w: number, h: number, low: number, high: number, floor: number, kind: Box["kind"]) =>
    boxes.push({ at: [x + w / 2 - ox, floor * FH + (low + high) / 2, oz - y - h / 2], size: [w, high - low, h], kind, floor });
  /** The open side of a balcony or a sit-out: a beam above, posts where the pillars are, and a rail that nobody falls over. */
  const railing = (w: Wall) => {
    const along = w.along === "x", kind = view.interior?.finish.railing ?? "glass", mid = along ? w.y + w.h / 2 : w.x + w.w / 2, thick = along ? w.h : w.w;
    const bar = (a: number, b: number, low: number, high: number, wide: number, k: Box["kind"]) => { if (b - a > 0.004) { if (along) put(a, mid - wide / 2, b - a, wide, low, high, w.floor, k); else put(mid - wide / 2, a, wide, b - a, low, high, w.floor, k); } };
    const [a, b] = along ? [w.x, w.x + w.w] : [w.y, w.y + w.h];
    bar(a - 0.003, b + 0.003, H - 0.28, H, thick, "outer");
    for (const c of plan.columns) if (c.top_floor >= w.floor && c.x < w.x + w.w && c.x + c.w > w.x && c.y < w.y + w.h && c.y + c.h > w.y) put(c.x, c.y, c.w, c.h, 0, H - 0.28, w.floor, "outer");
    for (const p of wallPieces(w, drawing.openings, H)) {
      if (p.low > 0 || p.high < H) continue;
      const { from, to } = p, n = Math.max(1, Math.round((to - from) / 1.1)), foot = kind === "wall" ? RAIL - 0.06 : 0.1;
      bar(from, to, 0, foot, thick * 0.6, "outer");
      if (kind === "wall") { bar(from, to, foot, RAIL, thick * 0.75, "trim"); continue; }
      for (let i = 0; i <= n; i++) { const at = from + ((to - from - 0.04) * i) / n; bar(at, at + 0.04, foot, RAIL - 0.04, 0.04, kind === "jali" ? "outer" : "steel"); }
      bar(from, to, RAIL - 0.04, RAIL, 0.06, kind === "jali" ? "trim" : "steel");
      if (kind === "glass") bar(from, to, foot + 0.03, RAIL - 0.05, 0.016, "rail");
      if (kind === "steel") for (let i = 1; i <= 9; i++) { const y = foot + ((RAIL - 0.04 - foot) * i) / 10; bar(from, to, y - 0.006, y + 0.006, 0.014, "steel"); }
      if (kind === "jali") { const m = Math.round((to - from) / 0.15), rows = Math.round((RAIL - foot) / 0.15); for (let i = 1; i < m; i++) { const at = from + ((to - from) * i) / m; bar(at - 0.018, at + 0.018, foot, RAIL - 0.04, 0.045, "second"); } for (let i = 1; i < rows; i++) { const y = foot + ((RAIL - 0.04 - foot) * i) / rows; bar(from, to, y - 0.018, y + 0.018, 0.04, "second"); } }
    }
  };
  for (const w of plan.walls) if (w.rail) railing(w); else
    for (const p of wallPieces(w, drawing.openings, H)) {
      const thin = p.glass ? 0.02 : null, along = w.along === "x", e = p.glass ? 0 : 0.003, from = p.from - e, long = p.to - p.from + 2 * e;    // a little overlap, so that no line of light shows between two pieces
      if (along) put(from, thin ? w.y + w.h / 2 - thin / 2 : w.y, long, thin ?? w.h, p.low, p.high, w.floor, p.glass ? "glass" : w.outer ? "outer" : "inner");
      else put(thin ? w.x + w.w / 2 - thin / 2 : w.x, from, thin ?? w.w, long, p.low, p.high, w.floor, p.glass ? "glass" : w.outer ? "outer" : "inner");
    }
  // window frames, with a bar in the middle of a wide window
  for (const o of drawing.openings) {
    if (o.kind !== "window") continue;
    const [x, y, w, h] = o.rect, along = w > h, from = along ? x : y, len = along ? w : h, mid = along ? y + h / 2 : x + w / 2, e = 0.05, top = o.sill + o.height;
    const bar = (a: number, n: number, low: number, high: number) => (along ? put(a, mid - 0.035, n, 0.07, low, high, o.floor, "frame") : put(mid - 0.035, a, 0.07, n, low, high, o.floor, "frame"));
    bar(from, e, o.sill, top); bar(from + len - e, e, o.sill, top); bar(from + e, len - 2 * e, o.sill, o.sill + e); bar(from + e, len - 2 * e, top - e, top);
    if (len > 0.9) bar(from + len / 2 - e / 2, e, o.sill + e, top - e);
  }
  // door frames stand a little proud of the wall
  for (const o of drawing.openings) {
    if (!plan.doors.some((d) => d.id === o.id && d.kind === "door")) continue;
    const [x, y, w, h] = o.rect, along = w > h, e = 0.045, out = 0.012;
    const bar = (a: number, n: number, low: number, high: number) => (along ? put(a, y - out, n, h + 2 * out, low, high, o.floor, "frame") : put(x - out, a, w + 2 * out, n, low, high, o.floor, "frame"));
    const from = along ? x : y, len = along ? w : h;
    bar(from - e, e + 0.004, 0, o.height + e); bar(from + len - 0.004, e + 0.004, 0, o.height + e); bar(from, len, o.height - 0.004, o.height + e);
  }
  for (const c of plan.columns) for (let f = 0; f <= c.top_floor; f++) put(c.x - 0.008, c.y - 0.008, c.w + 0.016, c.h + 0.016, 0, H + 0.004, f, "pillar")      /* in front of the paint on the walls */;
  for (const [f, [x, y, w, h]] of Object.entries(drawing.footprints)) {
    // the slab goes round the stairs coming up, and round the lift
    const n = Number(f), holes = n ? [...plan.rooms.filter((r) => r.type === "stair" && r.floor === n).map(stairwell), ...(drawing.lift && n < plan.floors ? [drawing.lift.rect] : [])] : [];
    for (const [a, b, c, d] of carve([x, y, w, h], holes)) put(a, b, c, d, -SLAB, 0, n, "slab");
  }
  // a rail where the floor stops beside the stairs. Where they go on up, the next flight starts there.
  const goesOn = (q: Room) => plan.rooms.some((o) => o.type === "stair" && o.floor === q.floor + 1);
  for (const r of plan.rooms.filter((q) => q.type === "stair" && q.floor > 0 && !goesOn(q))) {
    const [a, b, c, d] = stairwell(r), long = r.h >= r.w, half = (long ? r.w : r.h) / 2, edge = farFoot(r) ? (long ? b + d : a + c) + 0.02 : (long ? b : a) - 0.06;
    const rail = (at: number, n: number, low: number, high: number) => (long ? put(r.x + at, edge, n, 0.04, low, high, r.floor, "iron") : put(edge, r.y + at, 0.04, n, low, high, r.floor, "iron"));
    rail(0, half, 0.86, 0.9);
    for (let i = 0; i <= 7; i++) rail(((half - 0.025) * i) / 7, 0.025, 0, 0.86);
  }
  // two flights of nine risers in each stair that has a floor above it
  for (const r of plan.rooms.filter((q) => q.type === "stair" && goesOn(q))) {
    const light = ["wood", "steel", "glass"].includes(r.style?.look ?? ""), long = r.h >= r.w, run = long ? r.h : r.w, rise = FH / 18, tread = 0.25, first = run - 0.9 - 8 * tread;
    for (let i = 0; i < 17; i++) {
      const back = i > 8, k = back ? 16 - i : i;
      const from = i === 8 ? first + 8 * tread : first + k * tread, d = i === 8 ? 0.9 : tread, s = farFoot(r) ? run - from - d : from, half = (long ? r.w : r.h) / 2;
      const a = i === 8 ? 0 : back ? half : 0, b = i === 8 ? half * 2 : half - 0.03;
      const top = rise * (i + 1), low = light ? top - (i === 8 ? 0.1 : 0.05) : Math.max(0, top - rise - 0.14);                       // a sloping slab with the steps on it, so that people can walk up below the next flight
      if (long) put(r.x + a, r.y + s, b, d, low, top, r.floor, "step"); else put(r.x + s, r.y + a, d, b, low, top, r.floor, "step");
      boxes[boxes.length - 1].look = STEPS[r.style?.look ?? ""];
    }
  }
  const fit = view.interior;
  // Things taller than the low view are also kept as boxes, which it can cut through. Everything else is in real.ts.
  const tall: Box[] = [], at = boxes.length;
  for (const i of fit?.items ?? []) if (["wardrobe", "fridge", "altar"].includes(i.kind)) for (const [x0, y0, x1, y1, low, high, material] of i.parts) put(x0, y0, x1 - x0, y1 - y0, low, high, i.floor, material as Material);
  tall.push(...boxes.splice(at));
  // false ceilings hide the rooms from above, so the view shows them only when asked
  const from = boxes.length;
  const clear = new Map((fit?.ceilings ?? []).filter((c) => c.style !== "plain").map((c) => [c.room, c]));
  for (const r of plan.rooms) {
    const c = clear.get(r.id), e = 0.6;
    if (!c) continue;
    const top = c.clear + 0.012, light = r.floor === plan.floors - 1 ? skylights(view) : [];
    if (c.style === "full") for (const [a, b, w, h] of carve([r.x, r.y, r.w, r.h], light)) put(a, b, w, h, c.clear, top, r.floor, "white");
    else {
      put(r.x, r.y, r.w, e, c.clear, top, r.floor, "white"); put(r.x, r.y + r.h - e, r.w, e, c.clear, top, r.floor, "white");
      put(r.x, r.y + e, e, r.h - 2 * e, c.clear, top, r.floor, "white"); put(r.x + r.w - e, r.y + e, e, r.h - 2 * e, c.clear, top, r.floor, "white");
    }
  }
  const overhead = boxes.splice(from);
  const leaves = drawing.swings.map((s) => {
    const angle = ([x, y]: [number, number]) => Math.atan2(y - s.hinge[1], x - s.hinge[0]);
    return { id: s.id, floor: s.floor, hinge: [s.hinge[0] - ox, s.floor * FH, oz - s.hinge[1]] as [number, number, number], closed: angle(s.closed), open: angle(s.open),
      width: Math.hypot(s.closed[0] - s.hinge[0], s.closed[1] - s.hinge[1]), height: plan.doors.find((d) => d.id === s.id)!.height };
  });
  return { boxes, overhead, tall, leaves };
}
