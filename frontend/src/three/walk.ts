import { Box3, Matrix4, Ray, Vector3 } from "three";
import type { Room, View } from "../api/types";
import { type Box, farFoot, type Leaf } from "./buildScene";
import { type Exterior, GROUND } from "./exterior";
import type { Move, Piece } from "./real";

// Walking and touching, worked out from plain boxes so that it stays quick and can be checked without a screen.

export interface Solid { x0: number; x1: number; z0: number; z1: number; low: number; high: number; door?: string; item?: string; corners?: [number, number][] }
export interface Place { x: number; z: number; turn: number }
/** The middle of the way up some stairs, from the floor in front of the first step to the floor at the top. */
export interface Climb { id: string; way: Vector3[]; low: number; high: number }
export interface World { solids: Solid[]; floors: Solid[]; targets: Target[]; climbs: Climb[]; view: View }
export interface Target { use: string; box: Box3; parts: Box3[]; move?: Move; item?: string }
export interface Opened { has: (id: string) => boolean }

export const EYE = 1.55, BODY = 0.15, STEP = 0.42, REACH = 5;
export const MOVABLE = new Set(["sofa", "coffee", "table", "bed", "bedside", "study", "dresser", "shoes"]);

const solid = ({ at, size }: Box, more: Partial<Solid> = {}): Solid => ({ x0: at[0] - size[0] / 2, x1: at[0] + size[0] / 2, z0: at[2] - size[2] / 2, z1: at[2] + size[2] / 2, low: at[1] - size[1] / 2, high: at[1] + size[1] / 2, ...more });

export function buildWorld(view: View, boxes: Box[], leaves: Leaf[], out: Exterior, pieces: Piece[]): World {
  const FH = view.drawing.floor_height, W = view.plan.plot.width_m, D = view.plan.plot.depth_m;
  const solids: Solid[] = [], floors: Solid[] = [], targets = new Map<string, Target>();
  for (const b of boxes) {
    if (b.kind === "slab" || b.kind === "step") floors.push(solid(b));
    if (b.kind !== "slab" && b.kind !== "frame") solids.push(solid(b));
  }
  for (const b of out.boxes) {
    if (b.kind === "paver" || b.kind === "step") floors.push(solid(b));
    if (["outer", "rail", "clad", "second", "step", "wood"].includes(b.kind) && (b.kind !== "second" || b.size[1] > 0.4)) solids.push(solid(b));
  }
  for (const b of out.blocks) solids.push(solid(b));
  for (const o of view.drawing.openings) if (o.kind === "glass") {                                               // a sliding pane, and one that stays
    const [x, y, w, h] = o.rect, along = w > h, low = o.floor * FH, half = (a: 0 | 1): Partial<Solid> => (along ? { x0: x + (w / 2) * a - W / 2, x1: x + (w / 2) * (a + 1) - W / 2, z0: D / 2 - y - h * 0.8, z1: D / 2 - y - h * 0.2 } : { x0: x + w * 0.2 - W / 2, x1: x + w * 0.8 - W / 2, z0: D / 2 - y - (h / 2) * (a + 1), z1: D / 2 - y - (h / 2) * a });
    solids.push({ ...half(1), low, high: low + o.height } as Solid, { ...half(0), low, high: low + o.height, door: `door:${o.id}` } as Solid);
  }
  for (const t of out.treads) { floors.push({ ...t, low: t.high }); if (t.corners) solids.push({ ...t, low: t.high - 0.05 }); }
  for (const p of out.plants) if (p.tree) solids.push({ x0: p.x - 0.12, x1: p.x + 0.12, z0: p.z - 0.12, z1: p.z + 0.12, low: GROUND, high: 4 });
  const reach = (use: string, box: Box3, more: Partial<Target> = {}) => {
    const key = `${use}|${more.item ?? ""}`, old = targets.get(key);
    if (old) { old.box.union(box); old.parts.push(box.clone()); } else targets.set(key, { use, box: box.clone(), parts: [box.clone()], ...more });
  };
  for (const d of leaves) {
    const end = [d.hinge[0] + Math.cos(d.closed) * d.width, d.hinge[2] - Math.sin(d.closed) * d.width], t = 0.03;
    const s = { x0: Math.min(d.hinge[0], end[0]) - t, x1: Math.max(d.hinge[0], end[0]) + t, z0: Math.min(d.hinge[2], end[1]) - t, z1: Math.max(d.hinge[2], end[1]) + t, low: d.hinge[1], high: d.hinge[1] + d.height, door: `door:${d.id}` };
    solids.push(s);
    reach(`door:${d.id}`, new Box3(new Vector3(s.x0, s.low, s.z0), new Vector3(s.x1, s.high, s.z1)), { move: { id: `door:${d.id}`, how: "hinge", at: d.hinge, by: Math.atan2(Math.sin(d.open - d.closed), Math.cos(d.open - d.closed)) } });
  }
  for (const g of out.gates) for (const b of g.boxes) {
    const s = solid(b);
    solids.push({ ...s, low: GROUND, door: g.move.id });
    reach(g.move.id, new Box3(new Vector3(s.x0, s.low, s.z0), new Vector3(s.x1, s.high, s.z1)), { move: g.move });
  }
  if (view.drawing.lift) for (let f = 0; f < view.plan.floors; f++) { const [x, y, w, h] = view.drawing.lift.rect; solids.push({ x0: x - W / 2, x1: x + w - W / 2, z0: D / 2 - y - h, z1: D / 2 - y, low: f * FH, high: (f + 1) * FH - 0.13, item: "lift" }); }
  const climbs = stairs(view);
  for (const c of climbs) for (const b of c.steps) reach(`climb:${c.id}`, b);
  const kinds = new Map((view.interior?.items ?? []).map((i) => [i.id, i])), around = new Map<string, Box3>();
  for (const p of pieces) {
    if (!p.shape.boundingBox) p.shape.computeBoundingBox();
    const item = p.item ? kinds.get(p.item) : undefined, box = p.shape.boundingBox!.clone(), carried = item && MOVABLE.has(item.kind) ? item.id : undefined;
    box.min.y = p.floor * FH + p.low; box.max.y = p.floor * FH + p.high;                                       // the shape was lifted after it was measured
    if (p.use) reach(p.use, box.clone().expandByScalar(p.use.startsWith("switch") ? 0.004 : 0.02), { move: p.move && p.move.how !== "spin" && p.move.how !== "tip" && p.move.how !== "stretch" ? p.move : undefined, item: carried });
    else if (carried) reach(`carry:${carried}`, box, { item: carried });
    if (item && item.kind !== "shower" && item.kind !== "counter" && !p.move) { const a = around.get(item.id); if (a) a.union(box); else around.set(item.id, box.clone()); }
  }
  for (const [id, b] of around) solids.push({ x0: b.min.x, x1: b.max.x, z0: b.min.z, z1: b.max.z, low: b.min.y, high: b.max.y, item: id });
  // an L or U shaped counter leaves the middle of the kitchen free, so each of its parts stands on its own
  for (const i of view.interior?.items ?? []) if (i.kind === "counter") for (const [x0, y0, x1, y1, low, high] of i.parts) if (low < 1.2) solids.push({ x0: x0 - W / 2, x1: x1 - W / 2, z0: D / 2 - y1, z1: D / 2 - y0, low: i.floor * FH + low, high: i.floor * FH + high, item: i.id });
  for (const i of view.interior?.items ?? []) if (i.kind === "car") solids.push({ x0: i.rect[0] - W / 2, x1: i.rect[0] + i.rect[2] - W / 2, z0: D / 2 - i.rect[1] - i.rect[3], z1: D / 2 - i.rect[1], low: i.floor * FH, high: i.floor * FH + i.h, item: i.id });
  return { solids, floors, targets: [...targets.values()], climbs, view };
}

/** Every flight of stairs in and beside the house, with the line people walk on it. */
function stairs(view: View): (Climb & { steps: Box3[] })[] {
  const { plan, drawing } = view, FH = drawing.floor_height, W = plan.plot.width_m, D = plan.plot.depth_m, all: (Climb & { steps: Box3[] })[] = [];
  for (const r of plan.rooms) if (r.type === "stair" && plan.rooms.some((o) => o.type === "stair" && o.floor === r.floor + 1)) {
    const long = r.h >= r.w, run = long ? r.h : r.w, wide = long ? r.w : r.h, first = run - 0.9 - 8 * 0.25, far = farFoot(r), low = r.floor * FH;
    const at = (s: number, a: number, y: number) => { const v = far ? run - s : s; return long ? new Vector3(r.x + a - W / 2, y, D / 2 - r.y - v) : new Vector3(r.x + v - W / 2, y, D / 2 - r.y - a); };
    const box = (s: number, t: number, a: number, b: number, y: number, z: number) => new Box3().setFromPoints([at(s, a, y), at(t, b, z)]), half = wide / 2, mid = low + FH / 2;
    const steps = [];
    for (let i = 0; i < 8; i++) { const s = first + i * 0.25, a = low + (FH / 18) * i, b = low + (FH / 18) * (17 - i); steps.push(box(s, s + 0.25, 0, half, a, a + FH / 18), box(s, s + 0.25, half, wide, b - FH / 18, b)); }
    all.push({ id: r.id, low, high: low + FH, steps: [...steps, box(run - 0.9, run, 0, wide, mid - 0.15, mid)],
      way: [at(first - 0.4, half / 2, low), at(run - 0.45, half / 2, mid), at(run - 0.45, half * 1.5, mid), at(first - 0.4, half * 1.5, low + FH)] });
  }
  const up = plan.terrace?.outside;
  if (up) {
    const treads = [...up.steps.map(([x, y, w, h, top]) => ({ x: x + w / 2, y: y + h / 2, top, box: [x, y, x + w, y + h] })), ...up.wedges.map(([c, top]) => ({ x: c.reduce((s, p) => s + p[0], 0) / c.length, y: c.reduce((s, p) => s + p[1], 0) / c.length, top, box: [Math.min(...c.map((p) => p[0])), Math.min(...c.map((p) => p[1])), Math.max(...c.map((p) => p[0])), Math.max(...c.map((p) => p[1]))] }))].sort((a, b) => a.top - b.top);
    const [a, b] = treads, n = Math.hypot(b.x - a.x, b.y - a.y) || 1, end = treads[treads.length - 1], put = (x: number, y: number, z: number) => new Vector3(x - W / 2, z, D / 2 - y), t = plan.terrace!, flatWall = up.wall === "N" || up.wall === "S", mid = (up.arrive[0] + up.arrive[1]) / 2, high = plan.floors * FH, inside = 0.5, by = (v: number, size: number) => Math.min(size - 0.28, Math.max(0.28, v));     // not into the compound wall
    const top = flatWall ? [mid, up.wall === "N" ? t.y + t.h - inside : t.y + inside] : [up.wall === "E" ? t.x + t.w - inside : t.x + inside, mid];
    all.push({ id: "outside", low: GROUND, high, steps: treads.map((s) => new Box3().setFromPoints([put(s.box[0], s.box[1], s.top - 0.17), put(s.box[2], s.box[3], s.top)])),
      way: [put(by(a.x - ((b.x - a.x) / n) * 0.55, W), by(a.y - ((b.y - a.y) / n) * 0.55, D), GROUND), ...treads.map((s) => put(s.x, s.y, s.top)), ...(flatWall ? [put(mid, end.y, end.top)] : [put(end.x, mid, end.top)]), put(top[0], top[1], high)] });
  }
  return all;
}

/** The way to go when somebody uses the stairs: up from below, down from above, and in the middle the way they look. */
export function route(c: Climb, me: { x: number; y: number; z: number; yaw: number }): { way: Vector3[]; up: boolean } {
  let at = 0, best = Infinity;
  const p = new Vector3(me.x, me.y, me.z);
  c.way.forEach((w, i) => { const d = Math.hypot(w.x - p.x, w.z - p.z) + 2 * Math.abs(w.y - p.y); if (d < best) { best = d; at = i; } });
  let up = me.y < (c.low + c.high) / 2;
  if (me.y > c.low + 0.4 && me.y < c.high - 0.4) { const a = c.way[Math.max(0, at - 1)], b = c.way[Math.min(c.way.length - 1, at + 1)]; up = -Math.sin(me.yaw) * (b.x - a.x) - Math.cos(me.yaw) * (b.z - a.z) >= 0; }
  if (me.y <= c.low + 0.4) at = 0; else if (me.y >= c.high - 0.4) at = c.way.length - 1;
  return { way: up ? c.way.slice(at) : c.way.slice(0, at + 1).reverse(), up };
}

/** Where a piece of furniture stands now. Without a place it is where the plan has it. */
export function placing(world: World, item: string, place?: Place): Matrix4 {
  const m = new Matrix4();
  if (!place) return m;
  const [x, z] = home(world, item);
  return m.makeTranslation(place.x, 0, place.z).multiply(new Matrix4().makeRotationY((place.turn * Math.PI) / 2)).multiply(new Matrix4().makeTranslation(-x, 0, -z));
}
export function home(world: World, item: string): [number, number] {
  const { width_m: W, depth_m: D } = world.view.plan.plot, [x, y, w, h] = world.view.interior!.items.find((i) => i.id === item)!.rect;
  return [x + w / 2 - W / 2, D / 2 - y - h / 2];
}
const shifted = (s: Solid, m: Matrix4): Solid => { const b = new Box3(new Vector3(s.x0, s.low, s.z0), new Vector3(s.x1, s.high, s.z1)).applyMatrix4(m); return { ...s, x0: b.min.x, x1: b.max.x, z0: b.min.z, z1: b.max.z }; };

/** The boxes in the way now: open doors are not, and moved furniture is where it was put. */
export function standing(world: World, open: Opened, placed: Record<string, Place>): Solid[] {
  return world.solids.filter((s) => !s.door || !open.has(s.door)).map((s) => (s.item && placed[s.item] ? shifted(s, placing(world, s.item, placed[s.item])) : s));
}

const near = (s: Solid, x: number, z: number, r: number) => s.corners ? within(s.corners, x, z) : (x - Math.max(s.x0, Math.min(x, s.x1))) ** 2 + (z - Math.max(s.z0, Math.min(z, s.z1))) ** 2 < r * r;

/** One small step. A person slides along what is in the way, and can always step out of what they are already in. */
export function step(solids: Solid[], floors: Solid[], me: { x: number; y: number; z: number }, dx: number, dz: number): boolean {
  const tall = solids.filter((s) => s.high > me.y + STEP && s.low < me.y + EYE + 0.1), n = Math.max(1, Math.ceil(Math.hypot(dx, dz) / 0.06));
  let moved = false;
  for (let i = 0; i < n; i++) for (const [ax, az] of [[dx / n, 0], [0, dz / n]]) {
    if (!ax && !az) continue;
    const x = me.x + ax, z = me.z + az;
    if (tall.some((s) => near(s, x, z, BODY) && !near(s, me.x, me.z, BODY))) continue;
    const y = floorAt(floors, x, z, me.y);
    if (me.y - y > 0.75) continue;                                                                             // not off the edge of the stairs
    me.x = x; me.z = z; me.y = y; moved = true;
  }
  return moved;
}

export function floorAt(floors: Solid[], x: number, z: number, y: number): number {
  let top = GROUND;
  for (const f of floors) if (x >= f.x0 && x <= f.x1 && z >= f.z0 && z <= f.z1 && f.high <= y + STEP && f.high > top && (!f.corners || within(f.corners, x, z))) top = f.high;
  return top;
}
/** How far a look goes before it meets a floor. Past the edge of the floor somebody stands on, it goes on to the steps or floor below. */
export function lookDown(floors: Solid[], ray: Ray, y: number): number {
  if (ray.direction.y > -0.02) return Infinity;
  let level = y, at = Infinity;
  for (let i = 0; i < 24; i++) {
    at = (level - 0.03 - ray.origin.y) / ray.direction.y;                                                    // just under the top, so that a step can be touched on its face
    const next = floorAt(floors, ray.origin.x + ray.direction.x * at, ray.origin.z + ray.direction.z * at, level);
    if (next > level - 0.04) break;
    level = next;
  }
  return at;
}
/** Inside a tread that is not a rectangle. Its corners go round one way, whichever way that is. */
function within(corners: [number, number][], x: number, z: number): boolean {
  const side = corners.map(([a, b], i) => { const [c, d] = corners[(i + 1) % corners.length]; return (c - a) * (z - b) - (d - b) * (x - a); });
  return side.every((v) => v >= -1e-6) || side.every((v) => v <= 1e-6);
}

export function roomAt(view: View, x: number, z: number, y: number): Room | undefined {
  const px = x + view.plan.plot.width_m / 2, py = view.plan.plot.depth_m / 2 - z, f = Math.max(0, Math.floor((y + 0.6) / view.drawing.floor_height));
  return view.plan.rooms.find((r) => r.floor === f && px >= r.x - 0.12 && px <= r.x + r.w + 0.12 && py >= r.y - 0.12 && py <= r.y + r.h + 0.12);
}

/** How a part has moved: k goes from 0, closed, to 1, open. */
export function moving(m: Move, k: number): Matrix4 {
  const [x, y, z] = m.at, go = new Matrix4().makeTranslation(x, y, z), back = new Matrix4().makeTranslation(-x, -y, -z);
  if (m.how === "slide") return new Matrix4().makeTranslation(m.along![0] * k, 0, m.along![1] * k);
  if (m.how === "stretch") { const s = 1 + (m.by - 1) * k; return go.multiply(new Matrix4().makeScale(m.along![0] ? s : 1, 1, m.along![1] ? s : 1)).multiply(back); }
  // pressed at the bottom is on, as on every switch in India
  if (m.how === "tip") return go.multiply(new Matrix4().makeRotationY(m.by)).multiply(new Matrix4().makeRotationX(0.26 * k - 0.13)).multiply(new Matrix4().makeRotationY(-m.by)).multiply(back);
  const axis = m.along ? new Vector3(m.along[0], 0, m.along[1]) : new Vector3(0, 1, 0);
  return go.multiply(new Matrix4().makeRotationAxis(axis, m.by * k)).multiply(back);
}

/** What a ray touches first: something to use, a wall, or nothing. */
export function touch(world: World, ray: Ray, solids: Solid[], open: Opened, placed: Record<string, Place>, skip?: string): { target?: Target; at: number } {
  const hit = new Vector3(), b = new Box3();
  let wall = Infinity;
  for (const s of solids) {
    if (s.door || s.item) continue;
    b.min.set(s.x0, s.low, s.z0); b.max.set(s.x1, s.high, s.z1);
    if (b.containsPoint(ray.origin)) continue;
    if (ray.intersectBox(b, hit)) wall = Math.min(wall, hit.distanceTo(ray.origin));
  }
  let best: Target | undefined, at = Infinity;
  for (const t of world.targets) {
    if (skip && t.item === skip) continue;
    const turned = t.move && open.has(t.move.id) ? moving(t.move, 1) : null, put = t.item && placed[t.item] ? placing(world, t.item, placed[t.item]) : null;
    const place = (from: Box3) => { b.copy(from); if (turned) b.applyMatrix4(turned); if (put) b.applyMatrix4(put); return b; };
    if (!place(t.box).containsPoint(ray.origin) && !ray.intersectBox(b, hit)) continue;
    // only furniture and stairs are made of parts: a lamp or a switch behind the open side of a bed can still be reached
    for (const part of /^(carry|climb|lift)/.test(t.use) ? t.parts : [t.box]) {
      if (place(part).containsPoint(ray.origin) || !ray.intersectBox(b, hit)) continue;
      const d = hit.distanceTo(ray.origin) - (t.use.startsWith("switch") ? 0.03 : 0);
      if (d < at) { at = d; best = t; }
    }
  }
  return at < wall + 0.06 ? { target: best, at } : { at: wall };
}

/** Whether furniture can stand at a place: inside one room, clear of everything else and of the doorways. */
export function fits(world: World, solids: Solid[], item: string, place: Place): boolean {
  const own = world.solids.find((s) => s.item === item);
  if (!own) return false;
  const at = home(world, item);
  if (!place.turn && Math.abs(place.x - at[0]) < 0.02 && Math.abs(place.z - at[1]) < 0.02) return true;      // back where the plan has it
  const b = shifted(own, placing(world, item, place)), { plan, drawing } = world.view, W = plan.plot.width_m, D = plan.plot.depth_m, floor = Math.round(own.low / drawing.floor_height), e = 0.04;
  const inside = plan.rooms.some((r) => r.floor === floor && r.type !== "stair" && b.x0 >= r.x - W / 2 - e && b.x1 <= r.x + r.w - W / 2 + e && b.z0 >= D / 2 - r.y - r.h - e && b.z1 <= D / 2 - r.y + e);
  const over = (s: { x0: number; x1: number; z0: number; z1: number }, by = -0.01) => b.x0 < s.x1 + by && b.x1 > s.x0 - by && b.z0 < s.z1 + by && b.z1 > s.z0 - by;
  if (!inside || solids.some((s) => s.item !== item && !s.door && s.low < b.high && s.high > b.low + 0.05 && over(s))) return false;
  return !world.solids.some((s) => s.door?.startsWith("door:") && s.low < b.high && s.high > b.low && over(s, 0.45));
}

/** Where people stand when they step out of the lift, looking away from it. */
export function landing(view: View): { x: number; z: number; yaw: number } | null {
  const lift = view.drawing.lift;
  if (!lift) return null;
  const [x, y, w, h] = lift.rect, out = 0.55, [a, b, yaw] = { N: [x + w / 2, y - out, Math.PI], S: [x + w / 2, y + h + out, 0], E: [x - out, y + h / 2, Math.PI / 2], W: [x + w + out, y + h / 2, -Math.PI / 2] }[lift.wall];
  return { x: a - view.plan.plot.width_m / 2, z: view.plan.plot.depth_m / 2 - b, yaw };
}

/** On the road in front of the gate, looking at the front door. */
export function start(view: View): { x: number; y: number; z: number; yaw: number } {
  const { width_m: W, depth_m: D, road_sides } = view.plan.plot, road = road_sides[0], door = view.plan.doors.find((d) => !d.to && d.kind === "door" && d.wall === road && view.plan.rooms.find((r) => r.id === d.room)?.floor === 0) ?? view.plan.doors.find((d) => !d.to && d.kind === "open") ?? view.plan.doors.find((d) => !d.to);
  const o = view.drawing.openings.find((x) => x.id === door?.id), cx = o ? o.rect[0] + o.rect[2] / 2 - W / 2 : 0, cz = o ? D / 2 - o.rect[1] - o.rect[3] / 2 : 0, away = 1.9;
  if (road === "N") return { x: cx, y: GROUND, z: -D / 2 - away, yaw: Math.PI };
  if (road === "S") return { x: cx, y: GROUND, z: D / 2 + away, yaw: 0 };
  if (road === "E") return { x: W / 2 + away, y: GROUND, z: cz, yaw: Math.PI / 2 };
  return { x: -W / 2 - away, y: GROUND, z: cz, yaw: -Math.PI / 2 };
}
