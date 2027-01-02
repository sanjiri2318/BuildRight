import { Canvas, useFrame, useThree } from "@react-three/fiber";
import { memo, type RefObject, useCallback, useEffect, useMemo, useRef, useState } from "react";
import { type DirectionalLight, DoubleSide, type Group, type InstancedMesh, Matrix4, type Mesh, MeshStandardMaterial, NeutralToneMapping, Object3D, type PerspectiveCamera, type PointLight, Quaternion, Ray, Vector2, Vector3 } from "three";
import type { View } from "../api/types";
import { roomName, useT } from "../i18n";
import { useStore } from "../store/planStore";
import { buildScene, type Box } from "../three/buildScene";
import { buildExterior } from "../three/exterior";
import { wallFaces } from "../three/finishes";
import { setStorey } from "../three/materials";
import { decorate } from "../three/decor";
import { buildReal, hang, type Move, type Piece, type Screen, type Water } from "../three/real";
import { CHANNELS, television } from "../three/tv";
import { OwnNames } from "./ModelView3D";
import { buildWorld, EYE, fits, floorAt, home, MOVABLE, moving, type Place, placing, REACH, roomAt, route, standing, landing, start, step, type Target, lookDown, touch, type World } from "../three/walk";
import { LIGHTS, Switches, worked } from "./Switches";
import { Boxes, Car, chosen, Contact, Door, FRONT, floorOf, Ground, Guard, Joined, lens, Outside, Shadows, Sky, type Style, Pieces, Tiles, Town, USUAL, usePaints } from "./scene";
import { GROUND } from "../three/exterior";

interface Me { x: number; y: number; z: number; eye: number; yaw: number; pitch: number; goal: Vector2 | null; stuck: number; climb: { way: Vector3[]; on: boolean } | null }
type On = Record<string, boolean>;
const tick = { ctx: null as AudioContext | null };
/** A short click or bell, made here. */
function sound(notes: number[], long = 0.04, loud = 0.05) {
  try {
    const a = (tick.ctx ??= new AudioContext());
    notes.forEach((f, i) => {
      const o = a.createOscillator(), g = a.createGain(), at = a.currentTime + i * long * 1.4;
      o.frequency.value = f; o.type = long > 0.1 ? "sine" : "triangle"; g.gain.setValueAtTime(loud, at); g.gain.exponentialRampToValueAtTime(0.0001, at + long); o.connect(g).connect(a.destination); o.start(at); o.stop(at + long);
    });
  } catch { /* no sound on this device */ }
}

/** Things made of several shapes that move or light up together. */
interface Part { key: string; list: Piece[]; use?: string; move?: Move; item?: string }
function split(pieces: Piece[], carried: (item?: string) => boolean): { still: Piece[]; parts: Part[] } {
  const still: Piece[] = [], parts = new Map<string, Part>();
  for (const p of pieces) {
    const item = carried(p.item) ? p.item : undefined, lit = (p.kind === "glow" || p.kind === "shade") && p.use;
    if (!item && !p.move && !lit) { still.push(p); continue; }
    const key = `${item ?? ""}|${lit ? p.use : ""}|${p.move ? `${p.move.id}@${p.move.at}` : ""}`, old = parts.get(key);
    if (old) old.list.push(p); else parts.set(key, { key, list: [p], use: lit ? p.use : undefined, move: p.move, item });
  }
  return { still, parts: [...parts.values()] };
}

const BRIGHT = new MeshStandardMaterial({ color: "#fffaf0", emissive: "#ffe6bd", emissiveIntensity: 2.4 }), DULL = new MeshStandardMaterial({ color: "#e4e2dc", roughness: 0.4 });
const WARM = new MeshStandardMaterial({ color: "#f6e3c0", emissive: "#ffb964", emissiveIntensity: 1.1, side: DoubleSide }), COOL = new MeshStandardMaterial({ color: "#e9dcc3", roughness: 0.9, side: DoubleSide });

/** One moving part. It goes smoothly to where it should be, and asks for new pictures only while it moves. */
function Moving({ part, go, speed, lit, paint }: { part: Part; go: boolean; speed: number; lit: boolean; paint: ReturnType<typeof usePaints> }) {
  const ref = useRef<Group>(null), now = useRef({ k: go ? 1 : 0, turn: 0, rate: 0 }), invalidate = useThree((s) => s.invalidate), gl = useThree((s) => s.gl), move = part.move;
  const own = useMemo(() => (kind: Box["kind"]) => (part.use && kind === "glow" ? (lit ? BRIGHT : DULL) : part.use && kind === "shade" ? (lit ? WARM : COOL) : paint(kind)), [part.use, lit, paint]);
  useEffect(() => { invalidate(); }, [go, speed, lit, invalidate]);
  useFrame((_, passed) => {
    const g = ref.current, n = now.current, dt = Math.min(0.05, passed);
    if (!g || !move) return;
    if (move.how === "spin") {
      n.rate += (speed - n.rate) * Math.min(1, dt * 1.1);
      if (speed === 0 && n.rate < 0.05) { n.rate = 0; return; }
      n.turn = (n.turn + n.rate * dt) % (Math.PI * 2);
      g.matrix.copy(moving(move, n.turn / move.by));
    } else {
      const to = go ? 1 : 0, gap = to - n.k;
      if (gap === 0 && g.userData.set) return;
      // a curtain is drawn at a steady pace; other things slow down towards the end
      n.k = Math.abs(gap) < 0.004 ? to : move.how === "stretch" ? n.k + Math.sign(gap) * Math.min(Math.abs(gap), dt * 1.1) : n.k + gap * Math.min(1, dt * (move.how === "tip" ? 22 : 5));
      g.matrix.copy(moving(move, n.k)); g.userData.set = true;
      if (n.k === to && move.how !== "tip") gl.shadowMap.needsUpdate = true;                        // a switch is too small to matter
    }
    g.matrixWorldNeedsUpdate = true; invalidate();
  });
  return <group ref={ref} matrixAutoUpdate={false}><Joined list={part.list} paint={own} still={move?.how !== "spin"} /></group>;
}

function Leaf({ open, d, style }: { open: boolean; d: ReturnType<typeof buildScene>["leaves"][number]; style: Style }) {
  const ref = useRef<Group>(null), invalidate = useThree((s) => s.invalidate), gl = useThree((s) => s.gl), by = Math.atan2(Math.sin(d.open - d.closed), Math.cos(d.open - d.closed));
  useEffect(() => { invalidate(); }, [open, invalidate]);
  useFrame((_, dt) => {
    const g = ref.current!, to = d.closed + (open ? by : 0), gap = to - g.rotation.y;
    if (gap === 0) return;
    g.rotation.y = Math.abs(gap) < 0.004 ? to : g.rotation.y + gap * Math.min(1, Math.min(0.05, dt) * 5);
    if (g.rotation.y === to) gl.shadowMap.needsUpdate = true;
    invalidate();
  });
  return <group ref={ref} position={d.hinge} rotation-y={d.closed}><Door width={d.width} height={d.height} style={style} /></group>;
}

function Tv({ s, channel }: { s: Screen; channel: number }) {
  const tv = useMemo(television, []), invalidate = useThree((x) => x.invalidate), last = useRef(-1);
  useEffect(() => { last.current = -1; invalidate(); }, [channel, invalidate]);
  useEffect(() => () => tv.map.dispose(), [tv]);
  useFrame(({ clock, camera }) => {
    if (Math.hypot(camera.position.x - s.at[0], camera.position.z - s.at[2]) > 11) return;
    if (clock.elapsedTime - last.current > 0.07) { last.current = clock.elapsedTime; tv.draw(channel, clock.elapsedTime); }
    invalidate();
  });
  return <mesh position={s.at} rotation-y={s.turn}><planeGeometry args={[s.w, s.h]} /><meshBasicMaterial map={tv.map} toneMapped={false} /></mesh>;
}

function Stream({ w }: { w: Water }) {
  const ref = useRef<InstancedMesh>(null), invalidate = useThree((s) => s.invalidate), n = w.wide > 0.05 ? 90 : 14;
  useEffect(() => { invalidate(); }, [invalidate]);
  useFrame(({ clock }) => {
    const o = new Object3D(), t = clock.elapsedTime;
    for (let i = 0; i < n; i++) {
      const a = i * 2.4, r = w.wide * Math.sqrt((i + 0.5) / n) * (w.wide > 0.05 ? 1 : 0.3), k = (i * 0.618 + t * (w.wide > 0.05 ? 1.9 : 3)) % 1;
      o.position.set(w.at[0] + Math.cos(a) * r * (1 + k * 0.3), w.at[1] + w.h * (1 - k), w.at[2] + Math.sin(a) * r * (1 + k * 0.3));
      o.scale.set(1, w.wide > 0.05 ? 1 : 0.9, 1); o.updateMatrix(); ref.current!.setMatrixAt(i, o.matrix);
    }
    ref.current!.instanceMatrix.needsUpdate = true; invalidate();
  });
  return <instancedMesh ref={ref} args={[undefined, undefined, n]} frustumCulled={false}><cylinderGeometry args={[w.wide > 0.05 ? 0.002 : 0.006, w.wide > 0.05 ? 0.002 : 0.006, w.wide > 0.05 ? 0.09 : 0.06, 6]} /><meshStandardMaterial color="#cfeaf4" transparent opacity={0.75} roughness={0.05} /></instancedMesh>;
}

const LAMPS = 5, OUTSIDE = "outside:";
/**
 * The nearest lamps that are on give real light, and walls and closed doors stop it. Their number stays the same, so nothing has to be
 * prepared again. A lamp keeps its place in the list while it is near, because each change means drawing its shadows again. Only one lamp's
 * shadows are drawn in each picture, so that walking stays smooth.
 */
function Light({ view, on, me, evening, outside, sun }: { sun: RefObject<DirectionalLight | null>; view: View; on: On; me: RefObject<Me>; evening: boolean; outside: [number, number, number][] }) {
  const refs = useRef<(PointLight | null)[]>([]), slots = useRef<{ id?: string; ready: boolean }[]>([]), { gl, scene, invalidate } = useThree(), { width_m: W, depth_m: D } = view.plan.plot, FH = view.drawing.floor_height;
  const all = useMemo(() => {
    const out: { id: string; room?: string; at: Vector3; power: number }[] = [], turn = { N: [0, 1], S: [0, -1], E: [-1, 0], W: [1, 0] } as const;
    for (const p of view.interior?.points ?? []) if (LIGHTS.has(p.kind)) {
      const [ox, oz] = p.wall ? turn[p.wall] : [0, 0];
      out.push({ id: p.id, room: p.room, at: new Vector3(p.x - W / 2 + ox * 0.35, p.floor * FH + p.z - (p.wall ? 0 : 0.3), D / 2 - p.y + oz * 0.35), power: { light: 7, downlight: 6, cove: 2.4, porch: 3.4 }[p.kind] ?? 2.6 });
    }
    for (const i of view.interior?.items ?? []) if (i.kind === "bedside" || i.kind === "study") out.push({ id: `lamp:${i.id}`, room: i.room, at: new Vector3(i.rect[0] + i.rect[2] / 2 - W / 2, i.floor * FH + 1.05, D / 2 - i.rect[1] - i.rect[3] / 2), power: 2 });
    if (evening) outside.forEach((l, i) => out.push({ id: `${OUTSIDE}${i}`, at: new Vector3(...l), power: 5 }));
    return out;
  }, [view, W, D, FH, evening, outside]);
  useEffect(() => { invalidate(); }, [on, evening, invalidate]);
  useFrame(({ camera }, dt) => {
    const m = me.current!, room = roomAt(view, m.x, m.z, m.y), first = !slots.current.length, again = gl.shadowMap.needsUpdate;
    if (first) slots.current = Array.from({ length: LAMPS }, () => ({ ready: false }));
    if (again) { slots.current.forEach((s) => { s.ready = false; }); if (sun.current) { sun.current.shadow.autoUpdate = false; sun.current.shadow.needsUpdate = true; } }
    const near = all.filter((l) => on[l.id] || l.id.startsWith(OUTSIDE)).map((l) => ({ l, d: l.at.distanceTo(camera.position) + (l.room === room?.id ? 0 : 100) })).sort((a, b) => a.d - b.d).slice(0, LAMPS).map(({ l }) => l);
    const waiting = near.filter((l) => !slots.current.some((s) => s.id === l.id));
    let free = 1;
    refs.current.forEach((r, i) => {
      if (!r) return;
      const s = slots.current[i], got = near.find((l) => l.id === s.id) ?? waiting.shift(), other = got?.id !== s.id;
      if (other) { s.id = got?.id; s.ready = false; r.intensity = 0; }
      if (got && other) { r.position.copy(got.at); r.color.set(got.room ? "#ffe9cc" : "#ffb866"); }
      if (first) r.shadow.needsUpdate = gl.shadowMap.needsUpdate = true;                                                         // makes room for the shadows of every lamp at the start
      else if (got && !s.ready) {
        if (free-- > 0) { r.shadow.needsUpdate = gl.shadowMap.needsUpdate = s.ready = true; r.intensity = got.power; }
        invalidate();
      } else if (got) r.intensity = got.power;
    });
    const to = room ? (evening ? 0.34 : 0.85) : evening ? 0.5 : 0.8, gap = to - scene.environmentIntensity;
    if (Math.abs(gap) > 0.004) { scene.environmentIntensity += gap * Math.min(1, dt * 3); invalidate(); }
  });
  return Array.from({ length: LAMPS }, (_, i) => <pointLight key={i} ref={(r) => { refs.current[i] = r; }} intensity={0} distance={10} decay={1.5} castShadow shadow-autoUpdate={false} shadow-mapSize={[512, 512]} shadow-camera-near={0.32} shadow-bias={-0.002} shadow-normalBias={0.02} />);
}

interface Hands { held: string | null; ghost: RefObject<Mesh | null>; aim: (ray: Ray) => { target?: Target; floor?: Vector3 } }
type Lock = "off" | "on" | "no";
/** How the head turns and what the crosshair is on. With the mouse held by the walk, moving it turns the head, as in a game. */
interface Head { lock: RefObject<Lock>; centre: boolean; speed: RefObject<number>; stick: RefObject<{ x: number; y: number }>; grab: () => void; fire: RefObject<() => void>; wheel: (by: number) => void }
const TURN = 0.0023, UP = 1.45, spot = new Vector3();
/** Moves the person: keys, the stick on a phone, looking around, and going to a place that was tapped. */
function Legs({ world, me, keys, solids, hands, head, use, hover, moved, begin }: { head: Head; world: World; me: RefObject<Me>; keys: RefObject<Set<string>>; solids: RefObject<ReturnType<typeof standing>>; hands: Hands; use: (t: Target | undefined, floor?: Vector3) => void; hover: (t: Target | undefined, floor?: Vector3) => void; moved: () => void; begin: number }) {
  const { camera, gl, invalidate, setDpr } = useThree(), slow = useRef({ sum: 0, n: 0, dpr: 0 });
  const act = useRef({ use, hover, aim: hands.aim, head }); act.current = { use, hover, aim: hands.aim, head };
  const eyes = useRef({ ray: new Ray(), zoom: false }), look = useCallback(() => {
    const { ray } = eyes.current;
    camera.updateMatrixWorld(); ray.origin.setFromMatrixPosition(camera.matrixWorld); camera.getWorldDirection(ray.direction);
    return act.current.aim(ray);
  }, [camera]);
  useEffect(() => { lens(camera, 66, 0.06); invalidate(); }, [camera, invalidate, begin]);
  useEffect(() => {
    const el = gl.domElement, ray = new Ray(), at = new Vector3();
    let drag: { id: number; x: number; y: number; far: number } | null = null;
    const aim = (e: PointerEvent) => {
      const r = el.getBoundingClientRect();
      camera.updateMatrixWorld();
      ray.origin.setFromMatrixPosition(camera.matrixWorld);
      ray.direction.copy(at.set(((e.clientX - r.left) / r.width) * 2 - 1, 1 - ((e.clientY - r.top) / r.height) * 2, 0.5).unproject(camera)).sub(ray.origin).normalize();
      return act.current.aim(ray);
    };
    const turn = (dx: number, dy: number, by: number) => { const m = me.current!, k = by * act.current.head.speed.current!; m.yaw -= dx * k; m.pitch = Math.max(-UP, Math.min(UP, m.pitch - dy * k)); invalidate(); moved(); };
    const fire = () => { const { target, floor } = look(); act.current.use(target, floor); };
    head.fire.current = fire;
    const zoom = (z: boolean) => { eyes.current.zoom = z; invalidate(); };
    const down = (e: PointerEvent) => {
      const { lock } = act.current.head;
      if (e.pointerType === "mouse" && lock.current !== "no") { if (lock.current === "off") act.current.head.grab(); else if (e.button === 2) zoom(true); else if (e.button === 0) fire(); return; }
      drag = { id: e.pointerId, x: e.clientX, y: e.clientY, far: 0 }; el.setPointerCapture(e.pointerId);
    };
    const move = (e: PointerEvent) => {
      if (act.current.head.lock.current === "on") return;
      if (drag?.id === e.pointerId) {
        const dx = e.clientX - drag.x, dy = e.clientY - drag.y;
        drag.far += Math.abs(dx) + Math.abs(dy); drag.x = e.clientX; drag.y = e.clientY;
        if (drag.far > 6) turn(dx, dy, e.pointerType === "mouse" ? 0.0042 : 0.0055);
      } else if (e.pointerType === "mouse" && act.current.head.lock.current === "no") { const { target, floor } = aim(e); act.current.hover(target, floor); }
    };
    // a mouse that is held sends how far it went. A sudden huge number is a fault of the browser, not a turn of the head.
    const held = (e: MouseEvent) => { if (act.current.head.lock.current === "on" && Math.abs(e.movementX) < 350 && Math.abs(e.movementY) < 350) turn(e.movementX, e.movementY, eyes.current.zoom ? TURN * 0.45 : TURN); };
    const wheel = (e: WheelEvent) => { e.preventDefault(); if (e.deltaY) act.current.head.wheel(e.deltaY > 0 ? -1 : 1); };
    const menu = (e: Event) => e.preventDefault();
    const up = (e: PointerEvent) => { zoom(false); if (drag?.id === e.pointerId && drag.far <= 6) { const { target, floor } = aim(e); act.current.use(target, floor); } drag = null; };
    const stop = () => { drag = null; };
    el.style.touchAction = "none";
    document.addEventListener("mousemove", held); el.addEventListener("wheel", wheel, { passive: false }); el.addEventListener("contextmenu", menu);
    el.addEventListener("pointerdown", down); el.addEventListener("pointermove", move); el.addEventListener("pointerup", up); el.addEventListener("pointercancel", stop);
    return () => { document.removeEventListener("mousemove", held); el.removeEventListener("wheel", wheel); el.removeEventListener("contextmenu", menu); el.removeEventListener("pointerdown", down); el.removeEventListener("pointermove", move); el.removeEventListener("pointerup", up); el.removeEventListener("pointercancel", stop); };
  }, [gl, camera, me, invalidate, moved, look, head.fire]);
  useFrame((_, passed) => {
    const m = me.current!, k = keys.current!, dt = Math.min(0.06, passed), has = (...c: string[]) => c.some((x) => k.has(x));
    const turn = (has("ArrowRight") ? 1 : 0) - (has("ArrowLeft") ? 1 : 0), stick = head.stick.current!, ahead = (has("KeyW", "ArrowUp") ? 1 : 0) - (has("KeyS", "ArrowDown") ? 1 : 0) - stick.y, side = (has("KeyD") ? 1 : 0) - (has("KeyA") ? 1 : 0) + stick.x, pace = Math.min(1, Math.hypot(ahead, side)) || 1;
    let busy = false;
    if (turn) { m.yaw -= turn * dt * 1.9; busy = true; moved(); }
    let vx = -Math.sin(m.yaw) * ahead + Math.cos(m.yaw) * side, vz = -Math.cos(m.yaw) * ahead - Math.sin(m.yaw) * side;
    if (side || ahead < 0 || (ahead > 0 && !m.climb)) { m.goal = null; m.climb = null; }
    if (m.climb) {
      // along the middle of the steps. The first stretch is an ordinary walk, so that nobody goes through a wall.
      const c = m.climb, to = c.way[0], dx = to.x - m.x, dz = to.z - m.z, far = Math.hypot(dx, dz), go = Math.min(far, dt * (has("ShiftLeft", "ShiftRight") ? 2.6 : 1.7));
      if (far < 0.03) { c.way.shift(); c.on = true; if (!c.way.length) m.climb = null; }
      else if (c.on) {
        const k = go / far; m.x += dx * k; m.z += dz * k; const y = floorAt(world.floors, m.x, m.z, m.y); if (m.y - y < 0.75) m.y = y; m.stuck = 0;      // over the small gap between the last step and the roof
        const want = Math.atan2(-dx, -dz), off = Math.atan2(Math.sin(want - m.yaw), Math.cos(want - m.yaw));
        if (far > 0.12) m.yaw += Math.sign(off) * Math.min(Math.abs(off), dt * 2.4); m.pitch += (0.06 - m.pitch) * Math.min(1, dt * 1.5);
      } else {
        const x = m.x, z = m.z; step(solids.current!, world.floors, m, (dx / far) * go, (dz / far) * go);
        m.stuck = Math.hypot(m.x - x, m.z - z) < go * 0.25 ? m.stuck + dt : 0; if (m.stuck > 0.5) { m.climb = null; m.stuck = 0; }
      }
      busy = true; moved(); vx = vz = 0;
    } else if (ahead || side) m.goal = null;
    else if (m.goal) { vx = m.goal.x - m.x; vz = m.goal.y - m.z; if (Math.hypot(vx, vz) < 0.08) { m.goal = null; vx = vz = 0; } }
    const v = Math.hypot(vx, vz);
    if (v > 0) {
      const go = Math.min(m.goal ? v : 9, dt * pace * (has("ShiftLeft", "ShiftRight") ? 3.8 : 2.2)), x = m.x, z = m.z;
      step(solids.current!, world.floors, m, (vx / v) * go, (vz / v) * go);
      m.stuck = Math.hypot(m.x - x, m.z - z) < go * 0.25 ? m.stuck + dt : 0;
      if (m.stuck > 0.25) { m.goal = null; m.stuck = 0; }
      busy = true; moved();
    }
    const eye = m.y + EYE;
    if (Math.abs(eye - m.eye) > 0.002) { m.eye += (eye - m.eye) * Math.min(1, dt * 9); busy = true; } else m.eye = eye;
    camera.position.set(m.x, m.eye, m.z); camera.rotation.set(m.pitch, m.yaw, 0, "YXZ");
    const cam = camera as PerspectiveCamera, fov = eyes.current.zoom ? 30 : 66, wide = fov - cam.fov;
    if (Math.abs(wide) > 0.1) { cam.fov += wide * Math.min(1, dt * 14); cam.updateProjectionMatrix(); busy = true; }
    if (head.centre) { const { target, floor } = look(); act.current.hover(target, floor); }
    if (busy) invalidate();
    // on a slow laptop, draw with fewer dots instead of jerking
    const s = slow.current;
    if (passed < 0.4) { s.sum += passed; s.n++; }                                                             // a longer gap means that nothing moved
    if (s.n >= 24) { if (s.sum / s.n > 0.042) { s.dpr = Math.max(0.55, (s.dpr || Math.min(devicePixelRatio, 1.5)) * 0.8); setDpr(s.dpr); } s.sum = s.n = 0; }
  });
  return <mesh ref={hands.ghost} visible={false} rotation-x={-Math.PI / 2}><planeGeometry /><meshBasicMaterial color="#1f9e78" transparent opacity={0.4} depthWrite={false} /></mesh>;
}

const EVERY = ["gate", "door", "light", "fan", "tv", "cupboard", "water", "stairs", "furniture", "rooms"] as const;
type Task = (typeof EVERY)[number];
const words = (use: string): [string, string] => { const i = use.indexOf(":"); return [use.slice(0, i), use.slice(i + 1)]; };

export default function Walk3D({ view, leave }: { view: View; leave: () => void }) {
  const t = useT(), { on: set, turnOn, fanSpeed, setFanSpeed } = useStore(), { plan } = view, FH = view.drawing.floor_height, { width_m: W, depth_m: D, road_sides } = plan.plot, front = FRONT[road_sides[0]], reach = Math.max(W, D);
  const [open, setOpen] = useState<ReadonlySet<string>>(new Set()), [taps, setTaps] = useState<ReadonlySet<string>>(new Set()), [tv, setTv] = useState<Record<string, number>>({});
  const [placed, setPlaced] = useState<Record<string, Place>>({}), [held, setHeld] = useState<{ id: string; from?: Place } | null>(null), [panel, setPanel] = useState<string | null>(null);
  const [label, setLabel] = useState(""), [evening, setEvening] = useState(chosen.evening), [done, setDone] = useState<ReadonlySet<Task>>(new Set()), [seen, setSeen] = useState<ReadonlySet<string>>(new Set()), [where, setWhere] = useState<{ x: number; z: number; yaw: number; floor: number; room?: string }>();
  const [begin, setBegin] = useState(0), touching = useMemo(() => matchMedia("(pointer: coarse)").matches, []), [list, setList] = useState(() => innerWidth > 900);
  const scene = useMemo(() => buildScene(view), [view]), out = useMemo(() => buildExterior(view), [view]);
  const real = useMemo(() => { setStorey(FH); const r = buildReal(view); return { ...r, pieces: [...r.pieces, ...decorate(view), ...hang(out.curtains, FH)] }; }, [view, out, FH]);
  const kinds = useMemo(() => new Map((view.interior?.items ?? []).map((i) => [i.id, i])), [view]);
  const world = useMemo(() => buildWorld(view, scene.boxes, scene.leaves, out, real.pieces), [view, scene, out, real]);
  const TASKS = useMemo(() => EVERY.filter((k) => k !== "stairs" || world.climbs.length), [world]);
  const { still, parts } = useMemo(() => split(real.pieces, (id) => !!id && MOVABLE.has(kinds.get(id)?.kind ?? "")), [real, kinds]);
  const boxes = useMemo(() => [...scene.boxes.filter((b) => b.kind !== "pillar"), ...scene.overhead, ...out.boxes, ...wallFaces(view)], [scene, out, view]);
  const colours = view.interior?.finish ?? USUAL, style = useMemo<Style>(() => ({ finish: colours, evening, plastered: true, seen: true }), [colours, evening]);
  // the lamps outside the doors come on in the evening, until somebody uses their switch
  const on = useMemo(() => ({ ...Object.fromEntries((view.interior?.points ?? []).filter((p) => p.kind === "porch").map((p) => [p.id, evening])), ...set }), [view, evening, set]);
  const me = useRef<Me>({ ...start(view), eye: start(view).y + EYE, pitch: 0.03, goal: null, stuck: 0, climb: null }), keys = useRef(new Set<string>()), solids = useRef(standing(world, open, placed)), ghost = useRef<Mesh>(null), last = useRef(0), later = useRef(0), holding = useRef<Place | null>(null);
  solids.current = useMemo(() => standing(world, open, placed), [world, open, placed]);
  useEffect(() => { chosen.evening = evening; }, [evening]);

  const lock = useRef<Lock>(touching ? "no" : "off"), [locked, setLocked] = useState(lock.current), frame = useRef<HTMLDivElement>(null), freed = useRef(0), fire = useRef(() => {}), stick = useRef({ x: 0, y: 0 });
  const [speed, setSpeed] = useState(() => { const v = Number(localStorage.getItem("look")); return v >= 0.3 && v <= 2.5 ? v : 1; }), pace = useRef(speed), [aimed, setAimed] = useState<string | null>(null);
  pace.current = speed;
  const centre = locked === "on" || touching;
  /** Asks the browser for the mouse. For a second after Escape it says no, so that is asked once more; a browser that never gives it lets people drag to look. */
  const grab = useCallback((again = true) => {
    const el = frame.current?.querySelector("canvas"), no = () => { if (document.pointerLockElement) return; if (again && performance.now() - freed.current < 1600) setTimeout(() => grab(false), 1300); else { lock.current = "no"; setLocked("no"); } };
    if (!el?.requestPointerLock) { no(); return; }
    try { (el.requestPointerLock() as unknown as Promise<void> | undefined)?.catch?.(no); } catch { no(); }
  }, []);
  useEffect(() => {
    const change = () => { const on = !!document.pointerLockElement; if (!on) { freed.current = performance.now(); keys.current.clear(); setAimed(null); setLabel(""); } lock.current = on ? "on" : "off"; setLocked(lock.current); setBegin((n) => n + 1); };
    document.addEventListener("pointerlockchange", change);
    return () => { document.removeEventListener("pointerlockchange", change); if (document.pointerLockElement) document.exitPointerLock(); };
  }, []);

  const finish = useCallback((k: Task) => setDone((s) => (s.has(k) ? s : new Set(s).add(k))), []);
  const moved = useCallback(() => {
    const now = performance.now();
    clearTimeout(later.current);
    if (now - last.current < 120) { later.current = window.setTimeout(() => { last.current = 0; moved(); }, 130); return; }
    last.current = now;
    const m = me.current, r = roomAt(view, m.x, m.z, m.y);
    setWhere({ x: m.x, z: m.z, yaw: m.yaw, floor: Math.max(0, Math.floor((m.y + 0.6) / FH)), room: r?.id });
    if (r) setSeen((s) => (s.has(r.id) ? s : new Set(s).add(r.id)));
  }, [view, FH]);
  useEffect(() => { moved(); return () => clearTimeout(later.current); }, [moved]);
  useEffect(() => { if (seen.size >= plan.rooms.length) finish("rooms"); }, [seen, plan.rooms.length, finish]);
  useEffect(() => {
    const typing = (e: KeyboardEvent) => ["INPUT", "TEXTAREA", "SELECT"].includes((e.target as HTMLElement).tagName);
    const down = (e: KeyboardEvent) => {
      if (typing(e) || e.ctrlKey || e.metaKey || e.altKey) return;
      if (/^(Key[WASD]|Arrow|Shift)/.test(e.code)) { if (e.code.startsWith("Arrow")) e.preventDefault(); if (!keys.current.has(e.code)) { keys.current.add(e.code); setBegin((n) => n + 1); } }
    };
    const up = (e: KeyboardEvent) => keys.current.delete(e.code), clear = () => keys.current.clear();
    addEventListener("keydown", down); addEventListener("keyup", up); addEventListener("blur", clear);
    return () => { removeEventListener("keydown", down); removeEventListener("keyup", up); removeEventListener("blur", clear); };
  }, []);

  const flip = (set: ReadonlySet<string>, id: string) => { const n = new Set(set); if (!n.delete(id)) n.add(id); return n; };
  const power = (id: string, state = !on[id]) => {
    const p = view.interior?.points.find((x) => x.id === id);
    turnOn(id, state); sound([state ? 1500 : 1050]);
    if (state && (LIGHTS.has(p?.kind ?? "") || id.startsWith("lamp:"))) finish("light");
    if (state && p?.kind === "fan") finish("fan");
  };
  const watch = (id: string, channel: number | null) => { setTv((s) => { const n = { ...s }; if (channel === null) delete n[id]; else n[id] = (channel + CHANNELS) % CHANNELS; return n; }); sound([1800], 0.03); if (channel !== null) finish("tv"); };
  const knob = (id: string) => { const i = id.lastIndexOf(":"); return view.interior?.boards.find((b) => b.id === id.slice(0, i))?.keys[Number(id.slice(i + 1))]?.[0] === "regulator"; };
  const name = (use: string): string => {
    const [kind, id] = words(use);
    if (kind === "door") return t(open.has(use) ? "closeDoor" : "openDoor");
    if (kind === "gate") return t(open.has(use) ? "closeGate" : "openGate");
    if (kind === "open") return `${kinds.get(words(id)[0])?.name ?? ""}: ${t(open.has(id) ? "closeIt" : "openIt")}`;
    if (kind === "curtain") return t(open.has(use) ? "openCurtain" : "drawCurtain");
    if (kind === "climb") return t(route(world.climbs.find((c) => c.id === id)!, me.current).up ? "goUp" : "goDown");
    if (kind === "lift") { const [from, to] = id.split(":").map(Number); return t(to > from ? "liftUp" : "liftDown"); }
    if (kind === "tap") return t(taps.has(id) ? "tapOff" : "tapOn");
    if (kind === "tv") return t("useRemote");
    if (kind === "lamp") return `${t("lamp")}: ${t(on[use] ? "turnOff" : "turnOn")}`;
    if (kind === "board") return view.interior?.boards.find((b) => b.id === id)?.name ?? "";
    if (kind === "carry") return `${kinds.get(id)?.name}: ${t("moveIt")}`;
    if (kind === "point") { const p = view.interior?.points.find((x) => x.id === id); return p ? `${p.name}: ${t(on[id] ? "turnOff" : "turnOn")}` : ""; }
    if (kind === "switch") { const i = id.lastIndexOf(":"), to = worked(view, id.slice(0, i), Number(id.slice(i + 1))), p = view.interior?.points.find((x) => x.id === to); if (knob(id)) return `${t("fanSpeed")}: ${fanSpeed[to] ?? 3}`; return `${p?.name ?? (to.startsWith("lamp:") ? t("lamp") : t("boardSocket"))}: ${t(on[to] ? "turnOff" : "turnOn")}`; }
    return "";
  };
  const drop = (keep: boolean) => {
    if (!held) return;
    if (keep && holding.current) { finish("furniture"); sound([320, 240], 0.05); }
    if (!keep) setPlaced((s) => { const n = { ...s }; if (held.from) n[held.id] = held.from; else delete n[held.id]; return n; });
    if (ghost.current) ghost.current.visible = false;
    setHeld(null); setLabel("");
  };
  const put = (id: string, floor: Vector3, turn: number) => {
    const at = holding.current;
    if (at && ghost.current?.visible && at.turn === turn && Math.abs(at.x - floor.x) < 0.026 && Math.abs(at.z - floor.z) < 0.026) return true;
    const p = { x: Math.round(floor.x * 20) / 20, z: Math.round(floor.z * 20) / 20, turn }, ok = fits(world, solids.current, id, p), g = ghost.current, r = kinds.get(id)!.rect;
    if (g) { const flat = turn % 2 === 0; g.visible = true; g.position.set(p.x, floor.y + 0.03, p.z); g.scale.set(flat ? r[2] : r[3], flat ? r[3] : r[2], 1); (g.material as unknown as { color: { set: (c: string) => void } }).color.set(ok ? "#1f9e78" : "#d0452f"); }
    if (ok) { holding.current = p; setPlaced((s) => ({ ...s, [id]: p })); }
    return ok;
  };
  const rotate = () => {
    if (!held) return;
    const [x, z] = home(world, held.id), p = placed[held.id] ?? { x, z, turn: 0 };
    for (const n of [1, 2, 3]) for (const [a, b] of [[0, 0], [0.3, 0], [-0.3, 0], [0, 0.3], [0, -0.3], [0.6, 0], [-0.6, 0], [0, 0.6], [0, -0.6]]) {
      const q = { x: p.x + a, z: p.z + b, turn: (p.turn + n) % 4 };
      if (fits(world, solids.current, held.id, q)) { holding.current = q; setPlaced((s) => ({ ...s, [held.id]: q })); return; }
    }
    setLabel(t("noSpace"));
  };
  const aim = (ray: Ray) => {
    const m = me.current, { target, at } = touch(world, ray, solids.current, open, placed, held?.id), down = ray.direction.y < -0.02 ? (m.y + 0.01 - ray.origin.y) / ray.direction.y : Infinity;
    if (held) return down < at + 3 && down < 9 ? { floor: ray.at(down, new Vector3()) } : {};
    if (target && at < lookDown(world.floors, ray, m.y)) return { target: at < 14 ? target : undefined, floor: at > REACH ? ray.at(at - 0.7, new Vector3()) : undefined };
    return down < at ? { floor: ray.at(down, new Vector3()) } : {};
  };
  /** Small things are hard to point at, so the crosshair takes the nearest switch beside it. */
  const steady = (ray: Ray) => {
    const first = aim(ray), kind = first.target && words(first.target.use)[0];
    if (held || first.floor && kind === "board" || (first.target && kind !== "board" && kind !== "carry")) return first;
    const to = new Vector3(), mid = new Vector3(), side = new Ray(ray.origin.clone());
    let best: ReturnType<typeof aim> = first, off = kind === "board" && !first.floor ? 0.5 : 0.045;
    for (const x of world.targets) {
      if (!/^(switch|tap|open|lamp|point)/.test(x.use)) continue;
      const [a, b] = [words(x.use)[1], first.target ? words(first.target.use)[1] : ""], own = kind === "board" && a.slice(0, a.lastIndexOf(":")) === b;
      if (kind === "board" ? !own : !x.use.startsWith("switch") && !x.use.startsWith("tap")) continue;
      const far = to.copy(x.box.getCenter(mid)).sub(ray.origin).length(), angle = to.angleTo(ray.direction);
      if (far > REACH || angle >= off) continue;
      if (own) { best = { target: x, floor: undefined }; off = angle; continue; }                                                 // the board itself is in sight, so its switches are too
      side.direction.copy(to).normalize();
      const got = aim(side);
      if (got.target === x) { best = got; off = angle; }
    }
    return best;
  };
  const away = (use: string) => { const g = world.targets.find((x) => x.use === use)?.box; return !g || Math.hypot(g.getCenter(spot).x - me.current.x, spot.z - me.current.z) > 4.5; };
  useEffect(() => { if (panel && away(panel)) setPanel(null); }, [where]);                                       // eslint-disable-line react-hooks/exhaustive-deps
  const hover = (target?: Target, floor?: Vector3) => {
    if (centre) {
      const [kind, id] = target && !floor ? words(target.use) : ["", ""];
      const now = held ? null : kind === "switch" ? `board:${id.slice(0, id.lastIndexOf(":"))}` : kind === "board" || (kind === "tv" && tv[id] !== undefined) ? target!.use : null;
      setAimed(now);
      // the switches stay on the right while the head turns to the light, until the person walks away
      if (now) setPanel(now); else if (held || (panel && away(panel))) setPanel(null);
    }
    if (held) { if (floor) put(held.id, floor, placed[held.id]?.turn ?? 0); return; }
    setLabel(target ? (floor ? t(locked === "on" ? "walkCloser" : "comeCloser") : name(target.use)) : "");
    document.body.style.cursor = target && !floor && locked !== "on" ? "pointer" : "";
  };
  useEffect(() => () => { document.body.style.cursor = ""; }, []);
  const use = (target?: Target, floor?: Vector3) => {
    if (held) { if (floor && put(held.id, floor, placed[held.id]?.turn ?? 0)) drop(true); else setLabel(t("noSpace")); return; }
    if (floor && locked === "on") return;
    if (floor) { me.current.goal = new Vector2(floor.x, floor.z); setBegin((n) => n + 1); if (!target) setPanel(null); return; }
    if (!target) return;
    const [kind, id] = words(target.use);
    if (kind === "door" || kind === "gate" || kind === "curtain") { setOpen(flip(open, target.use)); sound([kind === "gate" ? 180 : 230, 150], 0.09); if (kind !== "curtain") finish(kind); }
    else if (kind === "open") { setOpen(flip(open, id)); sound([260, 190], 0.06); finish("cupboard"); }
    else if (kind === "climb") { const m = me.current; m.goal = null; m.stuck = 0; m.climb = { way: [...route(world.climbs.find((c) => c.id === id)!, m).way], on: false }; setPanel(null); setBegin((n) => n + 1); finish("stairs"); }
    else if (kind === "lift") {
      const to = Number(id.split(":")[1]), spot = landing(view);
      if (spot) { Object.assign(me.current, { ...spot, y: to * FH, eye: to * FH + EYE, goal: null, climb: null, pitch: 0 }); last.current = 0; setPanel(null); sound([880, 660], 0.35, 0.08); moved(); setBegin((n) => n + 1); }
    }
    else if (kind === "tap") { setTaps(flip(taps, id)); sound([900], 0.05); finish("water"); }
    else if (kind === "tv") { if (locked === "on") watch(id, tv[id] === undefined ? 0 : null); else { setPanel(target.use); if (tv[id] === undefined) watch(id, 0); } }
    else if (kind === "lamp") power(target.use);
    else if (kind === "board") { if (locked !== "on") setPanel(target.use); sound([1200]); }
    else if (kind === "point") { if (view.interior?.points.find((p) => p.id === id)?.kind === "bell") sound([880, 660], 0.5, 0.08); else power(id); }
    else if (kind === "switch") {
      const i = id.lastIndexOf(":"), board = id.slice(0, i), key = Number(id.slice(i + 1));
      if (locked !== "on") setPanel(`board:${board}`);
      const to = worked(view, board, key);
      if (knob(id)) { setFanSpeed(to, ((fanSpeed[to] ?? 3) % 5) + 1); sound([1200]); } else power(to);
    } else if (kind === "carry") { holding.current = null; setHeld({ id, from: placed[id] }); setPanel(null); setLabel(t("whereTo")); }
    setLabel("");
  };
  const jump = (x: number, z: number, floor: number) => {
    const m = me.current;
    // the nearest free spot, so that nobody lands inside a cupboard
    const blocked = (a: number, b: number) => solids.current.some((s) => s.high > floor * FH + 0.45 && s.low < floor * FH + EYE && a > s.x0 - 0.22 && a < s.x1 + 0.22 && b > s.z0 - 0.22 && b < s.z1 + 0.22) || roomAt(view, a, b, floor * FH)?.id !== roomAt(view, x, z, floor * FH)?.id;
    const room = roomAt(view, x, z, floor * FH) ?? (floor === plan.floors ? plan.terrace : plan.decks?.find((k) => k.door && k.floor === floor && Math.abs(x + W / 2 - k.x - k.w / 2) < 0.01 && Math.abs(D / 2 - z - k.y - k.h / 2) < 0.01));
    if (!room) return;
    // as far from the middle as possible, looking across the room
    const spots = Array.from({ length: 81 }, (_, i) => [x + ((i % 9) / 8 - 0.5) * (room.w - 0.7), z + (Math.floor(i / 9) / 8 - 0.5) * (room.h - 0.7)]).sort((p, q) => Math.hypot(q[0] - x, q[1] - z) - Math.hypot(p[0] - x, p[1] - z));
    for (const [a, b] of spots) {
      if (blocked(a, b) || Math.abs(floorAt(world.floors, a, b, floor * FH) - floor * FH) > 0.05) continue;                    // not over the open stairs
      Object.assign(m, { x: a, z: b, y: floor * FH, eye: floor * FH + EYE, goal: null, climb: null, pitch: -0.12, yaw: Math.hypot(x - a, z - b) > 0.2 ? Math.atan2(a - x, b - z) : m.yaw }); last.current = 0; moved(); setBegin((n) => n + 1);
      return;
    }
  };

  const spots = useMemo(() => { const m = new Map<string, Part[]>(); for (const p of parts) m.set(p.item ?? "", [...(m.get(p.item ?? "") ?? []), p]); return [...m]; }, [parts]);
  const escape = useRef(() => {}), shown = centre && aimed ? aimed : panel;
  /** The wheel and the number keys work what the crosshair is on. */
  const wheel = (by: number) => {
    if (held) { rotate(); return; }
    const [kind, id] = shown ? words(shown) : ["", ""];
    if (kind === "tv" && tv[id] !== undefined) watch(id, tv[id] + by);
    else if (kind === "board") for (const [k, [what]] of (view.interior?.boards.find((b) => b.id === id)?.keys ?? []).entries()) if (what === "regulator") { const to = worked(view, id, k); setFanSpeed(to, Math.max(1, Math.min(5, (fanSpeed[to] ?? 3) + by))); }
  };
  const command = useRef((_: string) => {});
  command.current = (code) => {
    if (code === "KeyN") setEvening(!evening);
    else if (code === "KeyE" || code === "KeyF") { if (centre) fire.current(); }
    else if (code === "KeyR") rotate();
    else if (code === "KeyX") drop(false);
    else if (code.startsWith("Digit")) {
      const n = Number(code.slice(5)) - 1, [kind, id] = shown ? words(shown) : ["", ""];
      if (kind === "board") { const k = (view.interior?.boards.find((b) => b.id === id)?.keys ?? []).flatMap(([what], i) => (what === "socket" || what === "regulator" ? [] : [i]))[n]; if (k !== undefined) power(worked(view, id, k)); }
    }
  };
  useEffect(() => { const k = (e: KeyboardEvent) => { if (!e.repeat && !e.ctrlKey && !e.metaKey && !e.altKey && !["INPUT", "TEXTAREA", "SELECT"].includes((e.target as HTMLElement).tagName)) command.current(e.code); }; addEventListener("keydown", k); return () => removeEventListener("keydown", k); }, []);
  escape.current = () => { if (lock.current === "on") document.exitPointerLock(); else if (performance.now() - freed.current < 400) return; else if (held) drop(false); else if (panel) setPanel(null); else leave(); };
  useEffect(() => { const k = (e: KeyboardEvent) => { if (e.key === "Escape") escape.current(); }; addEventListener("keydown", k); return () => removeEventListener("keydown", k); }, []);
  const inhand = held && kinds.get(held.id);
  const board = shown?.startsWith("board:") ? view.interior?.boards.find((b) => b.id === shown.slice(6)) : undefined, screen = shown?.startsWith("tv:") ? shown.slice(3) : undefined;
  const doorLamps = useMemo(() => out.lamps.slice(-2).map((l): [number, number, number] => [l[0] + front[0] * 0.25, l[1], l[2] + front[1] * 0.25]), [out, front]);
  const sun = useRef<DirectionalLight>(null);
  const fixed = useMemo(() => <>
    <Sky evening={evening} seen />
    <directionalLight ref={sun} color={evening ? "#ffab7a" : "#fff1da"} position={[(front[0] * 1.2 - front[1] * 0.75) * reach, reach * (evening ? 0.55 : 1.35), (front[1] * 1.2 + front[0] * 0.75) * reach]} intensity={evening ? 0.75 : 2.7} castShadow shadow-mapSize={[2048, 2048]} shadow-normalBias={0.04} shadow-bias={-0.0003}>
      <orthographicCamera attach="shadow-camera" args={[-(reach * 0.8 + 4), reach * 0.8 + 4, reach * 0.8 + 4, -(reach * 0.8 + 4), 0.5, reach * 5 + 20]} />
    </directionalLight>
    <Town view={view} evening={evening} />
    <Ground at={[0, GROUND, 0]} size={[W, D]} colour="#7fa650" pattern="grass" />
    <Boxes list={boxes} style={style} />
    <Pieces list={out.shapes} style={style} /><OwnNames view={view} real />
    <Outside name={view.name} out={out} reach={reach} front={front} evening={evening} lamps={0} />
    {plan.rooms.map(floorOf).map((r) => <Tiles key={r.id} room={r} view={view} at={[r.x + r.w / 2 - W / 2, r.floor * FH + 0.005, D / 2 - r.y - r.h / 2]} />)}
  </>, [view, plan, out, boxes, style, evening, front, reach, W, D, FH]);
  if (!plan.rooms.length) return <p className="empty">{t("noRooms")}</p>;
  return (
    <Guard fallback={<p className="empty">{t("no3d")}</p>}>
      <div className={`model walk${locked === "on" ? " held" : ""}`} ref={frame}>
        <Canvas shadows frameloop="demand" camera={{ fov: 66, near: 0.06, far: 600, position: [me.current.x, me.current.eye, me.current.z] }} dpr={[1, 1.5]} gl={{ powerPreference: "high-performance", toneMapping: NeutralToneMapping, toneMappingExposure: 1.05 }}>
          {fixed}
          <Shadows of={[boxes, evening, placed]} />
          <House view={view} still={still} spots={spots} style={style} open={open} on={on} speed={fanSpeed} placed={placed} world={world} />
          {out.gates.map((g) => <Gate key={g.move.id} boxes={g.boxes} move={g.move} open={open.has(g.move.id)} style={style} />)}
          {scene.leaves.map((d) => <Leaf key={d.id} d={d} open={open.has(`door:${d.id}`)} style={style} />)}
          {real.screens.filter((s) => tv[s.item] !== undefined).map((s) => <Tv key={s.item} s={s} channel={tv[s.item]} />)}
          {real.water.filter((w) => taps.has(w.item)).map((w) => <Stream key={w.item} w={w} />)}
          <Light view={view} on={on} me={me} evening={evening} outside={doorLamps} sun={sun} />
          <Legs world={world} me={me} keys={keys} solids={solids} hands={{ held: held?.id ?? null, ghost, aim: centre ? steady : aim }} head={{ lock, centre, speed: pace, stick, grab, fire, wheel }} use={use} hover={hover} moved={moved} begin={begin} />
        </Canvas>

        {centre && <i className={`walk-cross${aimed || (label && label !== t("walkCloser") && label !== t("comeCloser")) ? " hit" : ""}`} aria-hidden />}
        {locked === "off" && !touching && !inhand && !panel && <button className="walk-start" onClick={() => grab()}><strong>{t("walkStart")}</strong>
          <span className="walk-how">{(["look", "walk", "use", "zoom", "keys", "free"] as const).map((k) => <span key={k}><b>{t(`how_${k}`)}</b>{t(`does_${k}`)}</span>)}</span></button>}
        <div className="walk-top">
          <button className="walk-leave" onClick={leave}>← {t("leaveWalk")}</button>
          <div className="seg"><button aria-pressed={!evening} onClick={() => setEvening(false)}>{t("day")}</button><button aria-pressed={evening} onClick={() => setEvening(true)}>{t("evening")}</button></div>
          <label className="walk-look">{t("lookSpeed")}<input type="range" min={0.4} max={2.2} step={0.1} value={speed} onChange={(e) => { setSpeed(Number(e.target.value)); localStorage.setItem("look", e.target.value); }} /></label>
          <button className="walk-list" aria-expanded={list} onClick={() => setList(!list)}>{t("toTry")} <b>{done.size}/{TASKS.length}</b></button>
          {list && <ul className="walk-tasks">{(done.size === TASKS.length ? TASKS : TASKS.filter((k) => !done.has(k)).slice(0, 4)).map((k) => <li key={k} className={done.has(k) ? "done" : ""}>{t(`try_${k}`)}{k === "rooms" && ` (${seen.size}/${plan.rooms.length})`}</li>)}</ul>}
        </div>
        <SmallPlan view={view} where={where} on={on} jump={jump} />
        {(label || inhand) && <p className="walk-label" role="status">{label || t("whereTo")}</p>}
        {inhand && <div className="walk-panel"><h3>{inhand.name}</h3><p>{locked === "on" ? t("moveKeys") : t("moveNote")}</p><div className="walk-row"><button onClick={rotate}>{t("rotate")}</button><button className="primary" onClick={() => { if (!holding.current) holding.current = placed[inhand.id] ?? null; drop(true); }}>{t("putDown")}</button><button onClick={() => drop(false)}>{t("cancel")}</button></div></div>}
        {board && !inhand && <Switches view={view} id={board.id} on={on} power={power} close={() => setPanel(null)} numbers={locked === "on"} />}
        {screen && !inhand && <div className="walk-panel remote"><header><h3>{t("remote")}</h3><button className="icon" aria-label={t("close")} onClick={() => setPanel(null)}>×</button></header>
          <button className={tv[screen] !== undefined ? "on" : ""} onClick={() => watch(screen, tv[screen] === undefined ? 0 : null)}>{t(tv[screen] === undefined ? "turnOn" : "turnOff")}</button>
          {locked === "on" && <p>{t("wheelChannel")} {t("escPanel")}</p>}
          <div className="walk-row"><button disabled={tv[screen] === undefined} onClick={() => watch(screen, tv[screen] - 1)}>{t("channelDown")}</button><button disabled={tv[screen] === undefined} onClick={() => watch(screen, tv[screen] + 1)}>{t("channelUp")}</button></div></div>}
        {touching && <><Stick stick={stick} go={() => setBegin((n) => n + 1)} /><button className="walk-use" onPointerDown={(e) => { e.preventDefault(); fire.current(); }}>{t("useIt")}</button></>}
        {(touching || locked === "no") && done.size < 3 && <p className="model-hint">{t(touching ? "walkTouch" : "walkKeys")}</p>}
      </div>
    </Guard>
  );
}

const House = memo(function House({ view, still, spots, style, open, on, speed, placed, world }: { view: View; still: Piece[]; spots: [string, Part[]][]; style: Style; open: ReadonlySet<string>; on: On; speed: Record<string, number>; placed: Record<string, Place>; world: World }) {
  const paint = usePaints(style), { width_m: W, depth_m: D } = view.plan.plot, FH = view.drawing.floor_height;
  const part = (p: Part) => {
    const [kind, id] = p.use ? words(p.use) : ["", ""], move = p.move, lit = kind === "lamp" ? !!on[p.use!] : !!on[id];
    let go = move ? open.has(move.id) : false;
    if (move?.how === "tip") { const i = move.id.lastIndexOf(":"); go = !!on[worked(view, move.id.slice(0, i), Number(move.id.slice(i + 1)))]; }
    return <Moving key={p.key} part={p} go={go} lit={lit} speed={move?.how === "spin" && on[move.id] ? 3 + (speed[move.id] ?? 3) * 3.4 : 0} paint={paint} />;
  };
  return <>
    <Joined list={still} paint={paint} />
    {spots.map(([item, list]) => <Spot key={item} m={item ? placing(world, item, placed[item]) : null}>{list.map(part)}</Spot>)}
    {view.interior?.items.filter((i) => i.kind !== "counter" && i.kind !== "shower").map((i) => <Spot key={i.id} m={placed[i.id] ? placing(world, i.id, placed[i.id]) : null}><Contact at={[i.rect[0] + i.rect[2] / 2 - W / 2, i.floor * FH + 0.012, D / 2 - i.rect[1] - i.rect[3] / 2]} size={[i.rect[2], i.rect[3]]} /></Spot>)}
    {view.interior?.items.filter((i) => i.kind === "car").map((i) => <Car key={i.id} item={i} view={view} floorHeight={FH} style={style} />)}
  </>;
});
function Spot({ m, children }: { m: Matrix4 | null; children: React.ReactNode }) {
  const at = useMemo(() => { const p = new Vector3(), q = new Quaternion(), s = new Vector3(); (m ?? new Matrix4()).decompose(p, q, s); return { p, q }; }, [m]);
  return <group position={at.p} quaternion={at.q}>{children}</group>;
}

function Gate({ boxes, move, open, style }: { boxes: Box[]; move: Move; open: boolean; style: Style }) {
  const ref = useRef<Group>(null), k = useRef(0), invalidate = useThree((s) => s.invalidate), gl = useThree((s) => s.gl);
  useEffect(() => { invalidate(); }, [open, invalidate]);
  useFrame((_, dt) => {
    const to = open ? 1 : 0;
    if (k.current === to) return;
    k.current = Math.abs(to - k.current) < 0.004 ? to : k.current + (to - k.current) * Math.min(1, Math.min(0.05, dt) * 4);
    ref.current!.matrix.copy(moving(move, k.current)); ref.current!.matrixWorldNeedsUpdate = true;
    if (k.current === to) gl.shadowMap.needsUpdate = true;
    invalidate();
  });
  return <group ref={ref} matrixAutoUpdate={false}><Boxes list={boxes} style={style} /></group>;
}

/** The 2D plan in the corner: where the person is, which lights are on, and a click on a room to go there. */
function SmallPlan({ view, where, on, jump }: { view: View; where?: { x: number; z: number; yaw: number; floor: number }; on: On; jump: (x: number, z: number, floor: number) => void }) {
  const t = useT(), lang = useStore((s) => s.lang), { plan } = view, { width_m: W, depth_m: D } = plan.plot, floor = Math.min(where?.floor ?? 0, plan.floors - (plan.terrace ? 0 : 1)), [see, setSee] = useState<number | null>(null), f = see ?? floor;
  const up = () => { const [x, y] = view.drawing.terrace_label ?? [0, 0]; setSee(null); jump(x - W / 2, D / 2 - y, plan.floors); };
  const lit = new Set((view.interior?.points ?? []).filter((p) => on[p.id] && p.kind !== "porch" && LIGHTS.has(p.kind)).map((p) => p.room));
  return (
    <div className="walk-map">
      <svg viewBox={`-0.6 -2.4 ${W + 1.2} ${D + 4.8}`} role="group" aria-label={t("plan")}>
        <rect x={0} y={0} width={W} height={D} className="plot" />
        {(plan.decks ?? []).filter((k) => k.door && k.floor === f).map((k, i) => {
          const go = () => { setSee(null); jump(k.x + k.w / 2 - W / 2, D / 2 - k.y - k.h / 2, f); };
          return <rect key={`deck${i}`} x={k.x} y={D - k.y - k.h} width={k.w} height={k.h} className="go" role="button" tabIndex={0} aria-label={`${t("goTo")} ${t("deck")}`} onClick={go} onKeyDown={(e) => { if (e.key === "Enter") go(); }}><title>{t("deck")}</title></rect>;
        })}
        {f === plan.floors && plan.terrace && <rect x={plan.terrace.x} y={D - plan.terrace.y - plan.terrace.h} width={plan.terrace.w} height={plan.terrace.h} className="go" role="button" tabIndex={0} aria-label={`${t("goTo")} ${t("terrace")}`} onClick={up} onKeyDown={(e) => { if (e.key === "Enter") up(); }}><title>{t("terrace")}</title></rect>}
        {f === plan.floors && plan.terrace?.parapet.map(([x, y, w, h], i) => <rect key={i} x={x} y={D - y - h} width={w} height={h} className="wall" />)}
        {plan.terrace?.outside && <g className="steps">{plan.terrace.outside.steps.map(([x, y, w, h], i) => <rect key={i} x={x} y={D - y - h} width={w} height={h} />)}{plan.terrace.outside.wedges.map(([c], i) => <path key={i} d={`M${c.map(([x, y]) => `${x} ${D - y}`).join("L")}Z`} />)}</g>}
        {plan.rooms.filter((r) => r.floor === f).map((r) => <rect key={r.id} x={r.x} y={D - r.y - r.h} width={r.w} height={r.h} className={`go${lit.has(r.id) ? " lit" : ""}`} role="button" tabIndex={0} aria-label={`${t("goTo")} ${roomName(plan, r, lang)}`}
          onClick={() => { setSee(null); jump(r.x + r.w / 2 - W / 2, D / 2 - r.y - r.h / 2, r.floor); }} onKeyDown={(e) => { if (e.key === "Enter") jump(r.x + r.w / 2 - W / 2, D / 2 - r.y - r.h / 2, r.floor); }}><title>{roomName(plan, r, lang)}</title></rect>)}
        {plan.walls.filter((w) => w.floor === f).map((w, i) => <rect key={i} x={w.x} y={D - w.y - w.h} width={w.w} height={w.h} className="wall" />)}
        {view.drawing.openings.filter((o) => o.floor === f).map((o) => <rect key={o.id} x={o.rect[0]} y={D - o.rect[1] - o.rect[3]} width={o.rect[2]} height={o.rect[3]} className={o.kind} />)}
        {where && f === floor && <path d="M0-.62L.42 .5L0 .26L-.42 .5Z" className="me" transform={`translate(${where.x + W / 2} ${where.z + D / 2}) rotate(${(-where.yaw * 180) / Math.PI})`} />}
      </svg>
      {<div className="seg">{Array.from({ length: plan.floors + (plan.terrace ? 1 : 0) }, (_, i) => <button key={i} aria-pressed={f === i} onClick={() => setSee(i)}>{i === plan.floors ? t("terrace") : i === 0 ? t("ground") : `${t("floor")} ${i}`}</button>)}</div>}
    </div>
  );
}

/** A stick for the left thumb: the further it is pushed, the faster the walk. */
function Stick({ stick, go }: { stick: RefObject<{ x: number; y: number }>; go: () => void }) {
  const t = useT(), [at, setAt] = useState([0, 0]);
  const set = (x: number, y: number) => { const far = Math.max(1, Math.hypot(x, y)); setAt([x / far, y / far]); stick.current = Math.hypot(x, y) < 0.15 ? { x: 0, y: 0 } : { x: x / far, y: y / far }; go(); };
  const push = (e: React.PointerEvent<HTMLDivElement>) => { const r = e.currentTarget.getBoundingClientRect(); set(((e.clientX - r.left) / r.width) * 2 - 1, ((e.clientY - r.top) / r.height) * 2 - 1); };
  return <div className="walk-stick" role="application" aria-label={t("walkStick")} onPointerDown={(e) => { e.preventDefault(); e.currentTarget.setPointerCapture(e.pointerId); push(e); }} onPointerMove={(e) => { if (e.currentTarget.hasPointerCapture(e.pointerId)) push(e); }} onPointerUp={() => set(0, 0)} onPointerCancel={() => set(0, 0)} onContextMenu={(e) => e.preventDefault()}><i style={{ translate: `${at[0] * 34}px ${at[1] * 34}px` }} /></div>;
}
