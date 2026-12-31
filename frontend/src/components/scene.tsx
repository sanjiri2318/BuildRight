import { useThree } from "@react-three/fiber";
import { Component, useEffect, useLayoutEffect, useMemo, useRef, type ReactNode } from "react";
import { BufferGeometry, type Camera, CanvasTexture, DoubleSide, type InstancedMesh, MeshStandardMaterial, Object3D, PerspectiveCamera, SRGBColorSpace } from "three";
import { mergeGeometries } from "three/addons/utils/BufferGeometryUtils.js";
import type { Finish, Item, Room, Side, View } from "../api/types";
import { farFoot, stairwell, type Box } from "../three/buildScene";
import { type Exterior, GROUND } from "../three/exterior";
import { floorLook } from "../three/finishes";
import { HAZE, material, patterned, type Pattern, sky } from "../three/materials";
import { bush, palm } from "../three/plants";
import { car, doorLeaf, type Piece } from "../three/real";
import { pipe, soft, turned } from "../three/shapes";

// Parts of the 3D view that the model view and the walk share.

export const FRONT: Record<Side, [number, number]> = { N: [0, -1], S: [0, 1], E: [1, 0], W: [-1, 0] };

export function lens(camera: Camera, fov: number, near: number) {
  if (!(camera instanceof PerspectiveCamera)) return;
  camera.fov = fov; camera.near = near; camera.updateProjectionMatrix();
}
export function Shadows({ of }: { of: unknown[] }) {
  const { gl, invalidate } = useThree();
  useEffect(() => { gl.shadowMap.autoUpdate = false; gl.shadowMap.needsUpdate = true; invalidate(); }, [gl, invalidate, ...of]);
  return null;
}

/** Used until a house has its own finish. */
export const USUAL: Finish = { paint: "ivory", outer: "#f4f1ea", second: "#8a5a34", trim: "#454b4e", inside: "#fbf7ee", accent: "#d9c3a5", cladding: "wood", railing: "glass", terrace: "cool", drive: "paver" };

/** seen: from inside, so that the windows are clear in the evening too and do not glow. */
export interface Style { finish: Finish; evening: boolean; plastered: boolean; seen?: boolean }

const globe = soft(1, 1, 1, 0.8, 0.8, 20).translate(0, -0.5, 0);

/** All boxes of one material, drawn together. */
export function Same({ kind, list, style: { finish, evening: dark, plastered, seen } }: { kind: Box["kind"]; list: Box[]; style: Style }) {
  const ref = useRef<InstancedMesh>(null), invalidate = useThree((s) => s.invalidate);
  const evening = dark && !(seen && kind === "glass"), paint = useMemo(() => material(kind, finish, evening, plastered), [kind, finish, evening, plastered]);
  useEffect(() => () => paint.dispose(), [paint]);
  useLayoutEffect(() => {
    const o = new Object3D();
    list.forEach((b, i) => {
      o.position.set(...b.at); o.scale.set(...b.size);
      if (b.face !== undefined) { const [w, h, d] = b.size, thick = Math.min(w, d); o.rotation.y = b.face; o.translateZ(thick / 2); o.scale.set(Math.max(w, d), h, 1); }
      o.updateMatrix(); o.rotation.y = 0; ref.current!.setMatrixAt(i, o.matrix);
    });
    ref.current!.instanceMatrix.needsUpdate = true;
    ref.current!.computeBoundingSphere();
    invalidate();
  }, [list, invalidate]);
  const clear = kind === "glass" || kind === "rail" || kind === "lamp";
  return <instancedMesh key={list.length} ref={ref} args={[undefined, undefined, list.length]} material={paint} castShadow={!clear} receiveShadow={!clear}>{kind === "lamp" ? <primitive object={globe} attach="geometry" /> : list[0]?.face !== undefined ? <planeGeometry /> : <boxGeometry />}</instancedMesh>;
}

export function Boxes({ list, style }: { list: Box[]; style: Style }) {
  const groups = useMemo(() => {
    const m = new Map<string, Box[]>();
    for (const b of list) { const k = `${b.look ?? b.kind} ${b.face !== undefined}`; m.set(k, [...(m.get(k) ?? []), b]); }
    return [...m];
  }, [list]);
  return groups.map(([key, some]) => <Same key={key} kind={some[0].look ?? some[0].kind} list={some} style={style} />);
}

/** Joins shapes of the same material into one, so that a whole house takes only a few draws. */
export function joined(list: { kind: Box["kind"]; shape: BufferGeometry }[]): [Box["kind"], BufferGeometry][] {
  const m = new Map<Box["kind"], BufferGeometry[]>();
  for (const { kind, shape } of list) {
    const g = new BufferGeometry(), from = shape.index ? shape.toNonIndexed() : shape;
    g.setAttribute("position", from.getAttribute("position")); g.setAttribute("normal", from.getAttribute("normal"));
    m.set(kind, [...(m.get(kind) ?? []), g]);
  }
  return [...m].map(([kind, some]) => [kind, mergeGeometries(some)]);
}

/** Materials are made once for each look and shared by all shapes. */
export function usePaints(style: Style) {
  const paints = useMemo(() => {
    const made = new Map<string, ReturnType<typeof material>>();
    return { made, of: (kind: Box["kind"]) => { if (!made.has(kind)) made.set(kind, material(kind, style.finish, style.evening, style.plastered)); return made.get(kind)!; } };
  }, [style]);
  useEffect(() => () => paints.made.forEach((m) => m.dispose()), [paints]);
  return paints.of;
}

const LIT = new Set<Box["kind"]>(["glow", "rail", "shade", "water", "spray", "lamp"]);
export function Joined({ list, paint, still = true }: { still?: boolean; list: { kind: Box["kind"]; shape: BufferGeometry }[]; paint: (kind: Box["kind"]) => ReturnType<typeof material> }) {
  const shapes = useMemo(() => joined(list), [list]), invalidate = useThree((s) => s.invalidate);
  useEffect(() => { invalidate(); return () => shapes.forEach(([, g]) => g.dispose()); }, [shapes, invalidate]);
  return shapes.map(([kind, g]) => <mesh key={kind} geometry={g} material={paint(kind)} castShadow={still && !LIT.has(kind)} receiveShadow={!LIT.has(kind)} />);
}

export function Pieces({ list, style }: { list: Pick<Piece, "kind" | "shape">[]; style: Style }) {
  return <Joined list={list} paint={usePaints(style)} />;
}

let smudge: CanvasTexture | null = null;
/** The soft dark patch under a thing that stands on the floor. */
export function Contact({ at, size }: { at: [number, number, number]; size: [number, number] }) {
  if (!smudge) {
    const c = document.createElement("canvas"), g = c.getContext("2d")!;
    c.width = c.height = 64;
    g.filter = "blur(6px)"; g.fillStyle = "#000"; g.fillRect(13, 13, 38, 38);
    smudge = new CanvasTexture(c);
  }
  return <mesh position={at} rotation-x={-Math.PI / 2} renderOrder={1}><planeGeometry args={[size[0] * 1.45 + 0.08, size[1] * 1.45 + 0.08]} /><meshBasicMaterial map={smudge} transparent opacity={0.42} depthWrite={false} /></mesh>;
}

/** The sky lights the house and is what the glass reflects. */
export function Sky({ evening, seen }: { evening: boolean; seen: boolean }) {
  const { scene, invalidate } = useThree();
  const [map, soft] = useMemo(() => [sky(evening), sky(evening, true)], [evening]);
  useEffect(() => {
    scene.environment = soft; scene.environmentIntensity = evening ? 0.62 : 0.8; scene.background = seen ? map : null;
    invalidate();
    return () => { scene.environment = null; scene.background = null; map.dispose(); soft.dispose(); };
  }, [scene, map, soft, evening, seen, invalidate]);
  return null;
}

/** An upper stair room has a floor only up to the open stairs. */
export function floorOf(r: Room): Room {
  if (r.type !== "stair" || r.floor === 0) return r;
  const [a, b, c, d] = stairwell(r);
  if (farFoot(r)) return r.h >= r.w ? { ...r, y: b + d, h: r.h - d } : { ...r, x: a + c, w: r.w - c };
  return r.h >= r.w ? { ...r, h: b - r.y } : { ...r, w: a - r.x };
}

/** Floor tiles in their real size. */
export function Tiles({ room, view, at }: { room: Room; view: View; at: [number, number, number] }) {
  const kind = floorLook(view, room), paint = useMemo(() => material(kind, USUAL, false, false), [kind]);
  useEffect(() => () => paint.dispose(), [paint]);
  // darker along the walls
  const edge = useMemo(() => {
    const c = document.createElement("canvas"), g = c.getContext("2d")!, k = 32;
    c.width = Math.max(8, Math.round(room.w * k)); c.height = Math.max(8, Math.round(room.h * k));
    for (const [x0, y0, x1, y1] of [[0, 0, 13, 0], [c.width, 0, c.width - 13, 0], [0, 0, 0, 13], [0, c.height, 0, c.height - 13]]) {
      const f = g.createLinearGradient(x0, y0, x1, y1);
      f.addColorStop(0, "#00000052"); f.addColorStop(0.35, "#0000001c"); f.addColorStop(1, "#00000000"); g.fillStyle = f; g.fillRect(0, 0, c.width, c.height);
    }
    return new CanvasTexture(c);
  }, [room.w, room.h]);
  useEffect(() => () => edge.dispose(), [edge]);
  return <group position={at} rotation-x={-Math.PI / 2}>
    <mesh receiveShadow material={paint}><planeGeometry args={[room.w, room.h]} /></mesh>
    <mesh position-z={0.002}><planeGeometry args={[room.w, room.h]} /><meshBasicMaterial map={edge} transparent depthWrite={false} /></mesh>
  </group>;
}

/** The car in the size drawn on the plan, with its nose towards the road. */
export function Car({ item, view, floorHeight, style }: { item: Item; view: View; floorHeight: number; style: Style }) {
  const [x, y, w, h] = item.rect, { width_m: W, depth_m: D, road_sides } = view.plan.plot, road = road_sides[0], list = useMemo(() => car(Math.max(w, h), Math.min(w, h), item.h, item.style), [w, h, item.h, item.style]);
  const turn = h > w ? (road === "S" ? -Math.PI / 2 : Math.PI / 2) : road === "W" ? Math.PI : 0;
  return <group position={[x + w / 2 - W / 2, item.floor * floorHeight + 0.01, D / 2 - y - h / 2]} rotation-y={turn}><Joined list={list} paint={usePaints(style)} /></group>;
}

/** A ribbed plastic tank with a domed top and a lid. */
function tankShape(r: number, h: number) {
  const body = h * 0.8, n = 24, side = Array.from({ length: n + 1 }, (_, i): [number, number] => [r * (0.975 + 0.025 * Math.cos((i / n) * Math.PI * 12)), (body * i) / n]);
  return turned([[0, 0], ...side, [r * 0.9, body + h * 0.05], [r * 0.6, body + h * 0.1], [r * 0.36, body + h * 0.12], [r * 0.36, body + h * 0.18], [r * 0.32, body + h * 0.2], [0, body + h * 0.2]], 40);
}

/** The trunk of a round tree with a few branches. */
const branches = () => mergeGeometries([pipe([[0, 0, 0], [0.04, 0.8, 0.02], [0, 1.5, 0], [0.05, 2.4, 0]], 0.085, 9), pipe([[0.02, 1.2, 0], [0.3, 1.75, 0.12], [0.45, 2.2, 0.2]], 0.045, 7), pipe([[0, 1.35, 0], [-0.25, 1.9, -0.15], [-0.4, 2.3, -0.25]], 0.045, 7)])!;
const GREENS = ["#3f6f2c", "#4f8436", "#659a45", "#7aac55"];

/** Many copies of one plant. */
function Plants({ shape, at }: { shape: ReturnType<typeof bush>; at: [number, number, number, number][] }) {
  const ref = useRef<InstancedMesh>(null), invalidate = useThree((s) => s.invalidate);
  useLayoutEffect(() => {
    const o = new Object3D();
    at.forEach(([x, y, z, r], i) => { o.position.set(x, y, z); o.rotation.y = i * 2.1; o.scale.setScalar(r); o.updateMatrix(); ref.current!.setMatrixAt(i, o.matrix); });
    ref.current!.instanceMatrix.needsUpdate = true;
    ref.current!.computeBoundingSphere();
    invalidate();
  }, [at, invalidate]);
  return <instancedMesh key={at.length} ref={ref} args={[shape, undefined, at.length]} castShadow receiveShadow><meshStandardMaterial vertexColors side={DoubleSide} roughness={0.75} /></instancedMesh>;
}

export function Outside({ out, reach, front, evening, name, lamps = 6 }: { name: string; out: Exterior; reach: number; front: [number, number]; evening: boolean; lamps?: number }) {
  const trees = useMemo(() => out.plants.filter((p) => p.tree), [out]), palms = trees.filter((p) => !p.round), rounds = trees.filter((p) => p.round), height = 4.9;
  const shapes = useMemo(() => ({ green: bush(760, 0.36, 11, GREENS), red: bush(760, 0.36, 23, GREENS, "#e0457b", 0.22), far: bush(620, 0.46, 5, ["#48713a", "#5a8446", "#6c9553"]), palm: palm(height, 9), stem: branches(), tank: tankShape(out.tank?.r ?? 0.5, out.tank?.h ?? 1) }), [height, out.tank?.r, out.tank?.h]);
  useEffect(() => () => { for (const g of [shapes.green, shapes.red, shapes.far, shapes.stem, shapes.palm.trunk, shapes.palm.crown, shapes.tank]) g.dispose(); }, [shapes]);
  const [green, red] = useMemo(() => [0, 1].map((k) => out.plants.filter((p, i) => !p.tree && (p.flower ?? i % 3 === 0) === (k === 1)).map((p): [number, number, number, number] => [p.x, GROUND + p.size * 0.75, p.z, p.size])), [out]);
  const crowns = useMemo(() => rounds.flatMap((p): [number, number, number, number][] => [[p.x, GROUND + 2.75, p.z, 0.95], [p.x + 0.45, GROUND + 2.3, p.z + 0.2, 0.62], [p.x - 0.4, GROUND + 2.4, p.z - 0.25, 0.66]]), [out]);      // eslint-disable-line react-hooks/exhaustive-deps
  // trees far behind the plot, so that the house does not stand in an empty field
  const far = useMemo(() => Array.from({ length: 46 }, (_, i): [number, number, number, number] => {
    const turn = Math.atan2(-front[1], -front[0]) + (i / 45 - 0.5) * 3.6, away = reach * (3.4 + 2.2 * Math.abs(Math.sin(i * 12.9))), r = 2 + 1.3 * Math.abs(Math.sin(i * 7.7));
    return [Math.cos(turn) * away, r * 1.35, Math.sin(turn) * away, r];
  }), [reach, front]);
  return <>
    {out.plate && <NamePlate name={name} {...out.plate} />}
    <Plants shape={shapes.far} at={far} />
    {far.map(([x, y, z, r], i) => <mesh key={i} position={[x, y * 0.35, z]}><cylinderGeometry args={[r * 0.07, r * 0.11, y * 1.1, 7]} /><meshStandardMaterial color="#6d5a45" roughness={1} /></mesh>)}
    {green.length > 0 && <Plants shape={shapes.green} at={green} />}
    {red.length > 0 && <Plants shape={shapes.red} at={red} />}
    {crowns.length > 0 && <Plants shape={shapes.far} at={crowns} />}
    {rounds.map((p, i) => <mesh key={i} geometry={shapes.stem} position={[p.x, GROUND, p.z]} rotation-y={i * 1.7} castShadow receiveShadow><meshStandardMaterial color="#7a634b" roughness={0.95} /></mesh>)}
    {palms.map((tree, i) => <group key={i} position={[tree.x, GROUND, tree.z]} rotation-y={i * 2.2} scale={1 - 0.07 * (i % 3)}>
      <mesh geometry={shapes.palm.trunk} castShadow receiveShadow><meshStandardMaterial color="#8d7a63" roughness={0.95} /></mesh>
      <mesh geometry={shapes.palm.crown} castShadow receiveShadow><meshStandardMaterial vertexColors side={DoubleSide} roughness={0.6} /></mesh>
    </group>)}
    {evening && out.lamps.slice(0, lamps).map((l, i) => <pointLight key={i} position={[l[0] + front[0] * 0.25, l[1], l[2] + front[1] * 0.25]} color="#ffb866" intensity={5} distance={7} decay={2} />)}
    {out.tank && <mesh position={[out.tank.at[0], out.tank.at[1] - out.tank.h / 2, out.tank.at[2]]} geometry={shapes.tank} castShadow receiveShadow><meshStandardMaterial color="#202426" roughness={0.42} side={DoubleSide} /></mesh>}
  </>;
}

const FACING: Record<Side, number> = { N: Math.PI, S: 0, E: Math.PI / 2, W: -Math.PI / 2 };

/** A brass plate with the name of the house beside the front door. */
function NamePlate({ name, at, side }: { name: string; at: [number, number, number]; side: Side }) {
  const map = useMemo(() => {
    const c = document.createElement("canvas"), g = c.getContext("2d")!;
    c.width = 512; c.height = 256;
    g.fillStyle = "#1f2624"; g.fillRect(0, 0, 512, 256); g.strokeStyle = g.fillStyle = "#d9b36a"; g.lineWidth = 5; g.strokeRect(16, 16, 480, 224);
    let size = 84;
    do g.font = `600 ${size}px Georgia, "Nirmala UI", serif`; while (g.measureText(name).width > 430 && (size -= 4) > 28);
    g.textAlign = "center"; g.textBaseline = "middle"; g.fillText(name, 256, 134, 430);
    const t = new CanvasTexture(c); t.colorSpace = SRGBColorSpace; t.anisotropy = 8;
    return t;
  }, [name]);
  useEffect(() => () => map.dispose(), [map]);
  return <group position={at} rotation-y={FACING[side]}>
    <mesh castShadow><boxGeometry args={[0.4, 0.2, 0.02]} /><meshStandardMaterial color="#8c6d3a" metalness={0.7} roughness={0.35} /></mesh>
    <mesh position-z={0.0115}><planeGeometry args={[0.38, 0.19]} /><meshStandardMaterial map={map} roughness={0.5} /></mesh>
  </group>;
}

/** Ground, road and grass with a fine pattern in metres. */
export function Ground({ at, size, colour, pattern, round }: { at: [number, number, number]; size: [number, number]; colour: string; pattern: Pattern; round?: boolean }) {
  const paint = useMemo(() => patterned(new MeshStandardMaterial({ color: colour, roughness: 1, envMapIntensity: 0.7 }), pattern), [colour, pattern]);
  useEffect(() => () => paint.dispose(), [paint]);
  return <mesh rotation-x={-Math.PI / 2} position={at} material={paint} receiveShadow>{round ? <circleGeometry args={[size[0], 64]} /> : <planeGeometry args={size} />}</mesh>;
}

/** One door leaf. Its hinge is at the start, and it closes along x. */
export function Door({ width, height, style }: { width: number; height: number; style: Style }) {
  const list = useMemo(() => doorLeaf(width, height), [width, height]);
  return <Joined list={list} paint={usePaints(style)} />;
}

/** The ground, the plot and the road at its real width. */
export function Town({ view, evening }: { view: View; evening: boolean }) {
  const { width_m: W, depth_m: D, road_sides, road_width_m: lane } = view.plan.plot, reach = Math.max(W, D), [fx, fz] = FRONT[road_sides[0]], across = fx === 0;
  const at = (across ? D : W) / 2 + 0.8 + lane / 2;
  const strip = (wide: number, y: number, colour: string, length: number, along = 0, key?: number) =>
    <Ground key={key} at={across ? [along, y, fz * at] : [fx * at, y, along]} size={across ? [length, wide] : [wide, length]} colour={colour} pattern={key === undefined ? "road" : "none"} />;
  return <>
    <fog attach="fog" args={[evening ? HAZE.evening : HAZE.day, reach * 2.6, reach * 13]} />
    <Ground at={[0, GROUND - 0.03, 0]} size={[Math.min(560, reach * 26), 0]} colour="#8fa468" pattern="grass" round />
    {strip(lane, GROUND - 0.02, "#62676a", reach * 22)}
    {Array.from({ length: 41 }, (_, i) => strip(0.12, GROUND - 0.012, "#f2f2ec", 1.6, (i - 20) * 3.4, i))}
  </>;
}

export class Guard extends Component<{ children: ReactNode; fallback: ReactNode }, { failed: boolean }> {
  state = { failed: false };
  static getDerivedStateFromError() { return { failed: true }; }
  render() { return this.state.failed ? this.props.fallback : this.props.children; }
}

/** Day or evening stays while the person moves between 2D and 3D. */
export const chosen = { evening: false };
