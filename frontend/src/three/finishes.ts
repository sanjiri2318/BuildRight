import type { Room, Side, View } from "../api/types";
import { type Box, SLAB, type Surface } from "./buildScene";
import { DESIGNS, FLOORS, surface, WALL_TILES } from "./materials";

/** The style that is chosen for a part of a room, or nothing where the room has no such part. */
export const picked = (view: View, room: string, part: string): string | undefined => view.interior?.choices[room]?.find((c) => c.part === part)?.value;

export function floorLook(view: View, room: Room): Surface {
  return surface(...(FLOORS[picked(view, room.id, "floor") ?? ""] ?? FLOORS.vitrified));
}

const BATH = 2.1, COUNTER = 0.85, SPLASH = 0.6, THIN = 0.004, SKIRTING = surface("none", "#d8cdb9", 0.45), SIDES: Side[] = ["N", "S", "E", "W"];

const TURN: Record<Side, number> = { N: 0, S: Math.PI, W: Math.PI / 2, E: -Math.PI / 2 };

/** The inside of every wall: its paint, its design or its tiles, as a thin layer in front of the wall. */
export function wallFaces(view: View): Box[] {
  const { plan, drawing, interior: fit } = view, FH = drawing.floor_height, H = FH - SLAB, ox = plan.plot.width_m / 2, oz = plan.plot.depth_m / 2, out: Box[] = [], base = fit?.finish;
  if (!base) return out;
  for (const r of plan.rooms) {
    const open = ["balcony", "sitout"].includes(r.style?.use ?? ""), paint = open && !r.style?.colour ? surface("plaster", base.outer, 0.88) : surface("room", r.style?.colour ?? base.inside, 0.88), chosen = picked(view, r.id, "feature"), design = DESIGNS[chosen ?? ""], tiles = WALL_TILES[picked(view, r.id, "walltiles") ?? ""];
    for (const s of SIDES) {
      const flat = s === "N" || s === "S", at = { N: r.y + r.h, S: r.y, E: r.x + r.w, W: r.x }[s], [from, to] = flat ? [r.x, r.x + r.w] : [r.y, r.y + r.h], inwards = s === "N" || s === "E" ? -1 : 1;
      /** From the room, the near side of a wall or an opening lies on the edge of the room. */
      const beside = ([x, y, w, h]: number[]) => Math.abs((s === "N" ? y : s === "S" ? y + h : s === "E" ? x : x + w) - at) < 0.02;
      const holes = drawing.openings.filter((o) => o.floor === r.floor && beside(o.rect)).map((o) => ({ a: flat ? o.rect[0] : o.rect[1], b: flat ? o.rect[0] + o.rect[2] : o.rect[1] + o.rect[3], low: o.sill, high: o.sill + o.height }));
      const put = (a: number, b: number, low: number, high: number, kind: Box["kind"], thick: number) => {
        if (b - a < 0.004 || high - low < 0.004) return;
        a -= 0.0015; b += 0.0015; low -= 0.001; high += 0.001;                                                     // a little overlap, so that no line shows between two pieces
        const mid = at + (inwards * thick) / 2, [x, y] = flat ? [(a + b) / 2, mid] : [mid, (a + b) / 2];
        out.push({ at: [x - ox, r.floor * FH + (low + high) / 2, oz - y], size: flat ? [b - a, high - low, thick] : [thick, high - low, b - a], kind, floor: r.floor, ...(thick === THIN && { face: TURN[s] }) });
      };
      /** One band of a wall, cut round its doors and windows. */
      const band = (a: number, b: number, low: number, high: number, kind: Box["kind"], thick: number) => {
        let left = a;
        for (const h of holes.filter((q) => q.b > a && q.a < b && q.low < high && q.high > low).sort((p, q) => p.a - q.a)) {
          put(left, h.a, low, high, kind, thick);
          const p = Math.max(a, h.a), q = Math.min(b, h.b);
          put(p, q, low, Math.max(low, h.low), kind, thick); put(p, q, Math.min(high, h.high), high, kind, thick);
          left = Math.max(left, h.b);
        }
        put(left, b, low, high, kind, thick);
      };
      const bare = plan.walls.filter((w) => !w.rail && w.floor === r.floor && (w.along === "x") === flat && beside([w.x, w.y, w.w, w.h])).map((w) => (flat ? [w.x, w.x + w.w] : [w.y, w.y + w.h])).map(([a, b]) => [Math.max(a, from), Math.min(b, to)]).filter(([a, b]) => b - a > 0.004).sort((p, q) => p[0] - q[0]);
      const spans: number[][] = [];                                                                               // a wall may be made of parts that overlap at a corner
      for (const [a, b] of bare) { const last = spans[spans.length - 1]; if (last && a < last[1] + 0.002) last[1] = Math.max(last[1], b); else spans.push([a, b]); }
      const main = design && fit.features[r.id] === s ? surface(design[0], r.style?.feature_colour ?? design[1] ?? base.accent, design[2]) : paint;
      for (const [a, b] of spans) {
        if (r.type === "bathroom" && tiles) { band(a, b, 0, BATH, surface(...tiles), THIN); band(a, b, BATH, H, paint, THIN); } else band(a, b, 0, H, main, THIN);
        if (!["bathroom", "parking", "stair", "kitchen"].includes(r.type)) band(a, b, 0, 0.09, SKIRTING, 0.012);
      }
      if (r.type === "kitchen" && tiles) for (const i of fit.items) if (i.kind === "counter" && i.room === r.id) for (const [x0, y0, x1, y1, , high, kind] of i.parts) {
        if (kind !== "stone" || Math.abs(high - COUNTER) > 0.002) continue;
        const gap = { N: at - y1, S: y0 - at, E: at - x1, W: x0 - at }[s], [a, b] = flat ? [x0, x1] : [y0, y1];
        if (Math.abs(gap) < 0.02 && b - a > 0.7) band(a, b, COUNTER, COUNTER + SPLASH, surface(...tiles), THIN * 2);
      }
      // a pillar that stands out of the wall is painted with it
      if (s === "N") for (const c of plan.columns) {
        const x0 = Math.max(c.x, r.x), x1 = Math.min(c.x + c.w, r.x + r.w), y0 = Math.max(c.y, r.y), y1 = Math.min(c.y + c.h, r.y + r.h), e = THIN * 1.5;
        if (c.top_floor < r.floor || x1 - x0 < 0.006 || y1 - y0 < 0.006) continue;
        for (const [low, high, kind] of (r.type === "bathroom" && tiles ? [[0, BATH, surface(...tiles)], [BATH, H, paint]] : [[0, H, paint]]) as [number, number, Surface][])
          out.push({ at: [(x0 + x1) / 2 - ox, r.floor * FH + (low + high) / 2, oz - (y0 + y1) / 2], size: [x1 - x0 + 2 * e, high - low, y1 - y0 + 2 * e], kind, floor: r.floor });
      }
    }
  }
  return out;
}
