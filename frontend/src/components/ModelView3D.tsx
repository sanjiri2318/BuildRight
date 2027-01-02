import { Canvas, useThree } from "@react-three/fiber";
import { useEffect, useMemo, useRef, useState } from "react";
import { CanvasTexture, NeutralToneMapping, SRGBColorSpace } from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import type { Room, Side, View } from "../api/types";
import { roomName, useT } from "../i18n";
import { useStore } from "../store/planStore";
import { buildScene, isCourtyard, stairwell, type Box } from "../three/buildScene";
import { buildExterior, GROUND } from "../three/exterior";
import { wallFaces } from "../three/finishes";
import { setStorey } from "../three/materials";
import { decorate } from "../three/decor";
import { buildReal, hang } from "../three/real";
import { Boxes, Car, chosen, Contact, Door, floorOf, FRONT, Ground, Guard, lens, Outside, Pieces, Shadows, Sky, Tiles, Town, USUAL } from "./scene";
import { PaintSets } from "./Paints";

const LOW = 1.05;
/** Everything is cut at waist height and wall cupboards are left out, so the furniture can be seen. */
function lowered(boxes: Box[], floor: number, floorHeight: number): Box[] {
  const top = floor * floorHeight + LOW;
  return boxes.flatMap((b) => {
    const from = b.at[1] - b.size[1] / 2;
    if (from > top - 0.06) return [];                                                                      // nothing left hanging in the air
    const to = Math.min(b.kind === "pillar" ? top + 0.006 : top, b.at[1] + b.size[1] / 2);
    return to - from < 0.001 ? [] : [{ ...b, at: [b.at[0], (from + to) / 2, b.at[2]], size: [b.size[0], to - from, b.size[2]] }];
  });
}

const WELL = 0.36;
/** The last steps coming up from the floor below, seen through the open stairs. */
function arriving(boxes: Box[], floor: number, floorHeight: number): Box[] {
  const base = floor * floorHeight;
  return boxes.flatMap((b) => {
    const top = b.at[1] + b.size[1] / 2, n = top - base + WELL;
    return b.kind !== "step" || b.floor !== floor - 1 || n < 0.01 ? [] : [{ ...b, at: [b.at[0], top - n / 2, b.at[2]], size: [b.size[0], n, b.size[2]] }];
  });
}

/** While the view turns it is drawn with fewer dots, and shadows are worked out only when the house changes, so a small laptop keeps up. */
function useLighter() {
  const setDpr = useThree((s) => s.setDpr);
  return useMemo(() => (c: OrbitControls) => {
    const full = Math.min(devicePixelRatio, 1.75);
    c.addEventListener("start", () => setDpr(Math.min(full, 0.9)));
    c.addEventListener("end", () => setDpr(full));
  }, [setDpr]);
}
/** Starts by looking at the road side of the house: from the street, or from above when one floor is open. */
function Controls({ reach, road, height, floor, x, z }: { reach: number; road: Side; height: number; floor: number | null; x: number; z: number }) {
  const { camera, gl, invalidate, size } = useThree(), lighter = useLighter();
  const narrow = Math.max(1, 1.3 / (size.width / size.height));
  useEffect(() => {
    const [fx, fz] = FRONT[road], far = reach * Math.min(narrow, 2.2), [f, s, y] = floor === null ? [1.08, 0.66, 0.29] : [0.62, 0.38, 0.95];
    const mid = floor === null ? height * 0.5 : floor * (height / (floor + 1));
    camera.position.set(x + far * (fx * f - fz * s), mid + far * y, z + far * (fz * f + fx * s));
    lens(camera, 40, 0.2);
    const c = new OrbitControls(camera, gl.domElement);
    lighter(c);
    c.target.set(x, mid, z);
    c.maxPolarAngle = Math.PI / 2.05;
    c.minDistance = 3;
    c.maxDistance = reach * 5;
    c.addEventListener("change", () => invalidate());
    c.update();
    invalidate();
    return () => c.dispose();
  }, [camera, gl, invalidate, lighter, reach, road, height, floor, narrow, x, z]);
  return null;
}

/** Lets a button outside the canvas save what is on the screen. */
function Camera({ take }: { take: { current: (() => string) | null } }) {
  const { gl, scene, camera } = useThree();
  useEffect(() => {
    take.current = () => { gl.render(scene, camera); return gl.domElement.toDataURL("image/jpeg", 0.92); };
    return () => { take.current = null; };
  }, [gl, scene, camera, take]);
  return null;
}

/** Eye height in a free corner of a room, looking across it. Drag to look around. */
function Standing({ room, view, floorHeight }: { room: Room; view: View; floorHeight: number }) {
  const { camera, gl, invalidate } = useThree(), lighter = useLighter(), { width_m: W, depth_m: D } = view.plan.plot;
  useEffect(() => {
    const things = (view.interior?.items ?? []).filter((i) => i.room === room.id && i.floor === room.floor), e = Math.min(0.4, room.w / 4, room.h / 4), size = things.reduce((s, i) => s + i.rect[2] * i.rect[3], 0), middle = (k: 0 | 1) => (size ? things.reduce((s, i) => s + (i.rect[k] + i.rect[k + 2] / 2) * i.rect[2] * i.rect[3], 0) / size : room[k ? "y" : "x"] + room[k ? "h" : "w"] / 2), mx = middle(0), my = middle(1);     // looks at the furniture
    const solid = [...things, ...(view.drawing.lift ? [{ rect: view.drawing.lift.rect, h: 2.4 }] : [])];
    const away = (x: number, y: number) => Math.min(9, ...solid.map((i) => Math.hypot(Math.max(i.rect[0] - x, 0, x - i.rect[0] - i.rect[2]), Math.max(i.rect[1] - y, 0, y - i.rect[1] - i.rect[3])) + (i.h < 0.9 ? 0.25 : 0)));
    // tall things close by in the way of the view
    const hidden = (x: number, y: number) => solid.filter((i) => { const a = i.rect[0] + i.rect[2] / 2 - x, b = i.rect[1] + i.rect[3] / 2 - y, n = Math.hypot(a, b), m = Math.hypot(mx - x, my - y) || 1; return i.h > 1.4 && n < 1.7 && (a * (mx - x) + b * (my - y)) / (n * m) > 0.75; }).length;
    const spots = [0, 0.5, 1].flatMap((a) => [0, 0.5, 1].map((b) => [room.x + e + a * (room.w - 2 * e), room.y + e + b * (room.h - 2 * e)]))
      .map(([x, y]) => ({ x, y, good: Math.min(0.75, away(x, y)) * 12 + Math.min(4, Math.hypot(x - mx, y - my)) - hidden(x, y) * 5 })).sort((a, b) => b.good - a.good);
    const { x, y } = spots[0], [dx, dy] = Math.hypot(mx - x, my - y) < 0.1 ? [0, 1] : [mx - x, my - y], n = Math.hypot(dx, dy) * 20, eye = room.floor * floorHeight + 1.55;
    camera.position.set(x - W / 2, eye, D / 2 - y);
    lens(camera, 70, 0.05);
    const c = new OrbitControls(camera, gl.domElement);
    lighter(c);
    c.target.set(x - W / 2 + dx / n, eye - 0.009, D / 2 - y - dy / n);
    c.enableZoom = c.enablePan = false;
    c.rotateSpeed = -0.35;
    c.addEventListener("change", () => invalidate());
    c.update();
    invalidate();
    return () => c.dispose();
  }, [camera, gl, invalidate, lighter, room, view, floorHeight, W, D]);
  return null;
}

/** Something that only the user has a name for is a plain shape, so its name stands over it. */
export function OwnNames({ view, only, real }: { view: View; only?: number | null; real?: boolean }) {
  const { plan, drawing } = view, W = plan.plot.width_m, D = plan.plot.depth_m, FH = drawing.floor_height;
  const all = [...drawing.yard.map((f) => ({ ...f, floor: f.floor ?? 0, y: (f.floor ? f.floor * FH : GROUND) + f.tall })), ...(view.interior?.items ?? []).map((i) => ({ ...i, y: i.floor * FH + i.h }))].filter((x) => x.kind === "custom" && (only === undefined || only === null || x.floor === only));
  return <>{all.map((x) => <Name key={x.id} text={x.name} real={real} wide={2.2} at={[x.rect[0] + x.rect[2] / 2 - W / 2, x.y + 0.3, D / 2 - x.rect[1] - x.rect[3] / 2]} />)}</>;
}

function Name({ text, at, wide, real }: { /** Hidden behind walls, as in the walk. */ real?: boolean; text: string; at: [number, number, number]; wide: number }) {
  const [map, ratio] = useMemo(() => {
    const c = document.createElement("canvas"), g = c.getContext("2d")!, font = '600 44px "Segoe UI", "Nirmala UI", "Noto Sans Tamil", sans-serif';
    g.font = font;
    c.width = Math.ceil(g.measureText(text).width) + 44; c.height = 72;
    g.font = font; g.fillStyle = "#ffffffe0"; g.beginPath(); g.roundRect(0, 0, c.width, c.height, 18); g.fill();
    g.fillStyle = "#1f3338"; g.textAlign = "center"; g.textBaseline = "middle"; g.fillText(text, c.width / 2, 38);
    const map = new CanvasTexture(c);
    map.colorSpace = SRGBColorSpace;
    return [map, c.width / c.height] as const;
  }, [text]);
  useEffect(() => () => map.dispose(), [map]);
  const h = Math.min(0.42, wide / ratio);
  return <sprite position={at} scale={[h * ratio, h, 1]} renderOrder={5}><spriteMaterial map={map} depthTest={!!real} /></sprite>;
}

/** only: one open floor, or null for the finished house from outside. */
export default function ModelView3D({ view, only }: { view: View; only: number | null }) {
  const t = useT(), lang = useStore((s) => s.lang);
  const scene = useMemo(() => { const s = buildScene(view); return { ...s, boxes: [...s.boxes, ...wallFaces(view)] }; }, [view]);
  const out = useMemo(() => buildExterior(view), [view]);
  const real = useMemo(() => { setStorey(view.drawing.floor_height); return [...buildReal(view).pieces, ...decorate(view), ...hang(out.curtains, view.drawing.floor_height)]; }, [view, out]);
  const [above, setAbove] = useState(false);
  const [low, setLow] = useState(true);
  const [evening, setEvening] = useState(chosen.evening);
  const [spot, setSpot] = useState("");
  const [pillars, setPillars] = useState(false);
  const take = useRef<(() => string) | null>(null);
  useEffect(() => { chosen.evening = evening; }, [evening]);
  const { plan } = view, FH = view.drawing.floor_height;
  const room = only === null ? undefined : plan.rooms.find((r) => r.id === spot && r.floor === only);
  const top = only === plan.floors, outside = only === null || top, cut = low && !outside && !room;          // the terrace is the whole house, seen from above
  const finish = view.interior?.finish ?? USUAL, style = useMemo(() => ({ finish, evening, plastered: outside || !!room, seen: !!room }), [finish, evening, outside, room]);
  const list = useMemo(() => {
    if (outside) return [...scene.boxes.filter((b) => b.kind !== "pillar"), ...scene.overhead, ...out.boxes, ...out.gates.flatMap((g) => g.boxes)];      // pillars are plastered over
    const all = [...out.boxes.filter((b) => b.deck), ...(only === 0 ? out.boxes.filter((b) => b.kind === "second" && b.size[1] > 0.4 && b.at[1] < 0) : []), ...(cut ? lowered([...scene.boxes, ...scene.tall], only, FH) : scene.boxes), ...(above || room ? scene.overhead : [])].filter((b) => b.floor === only).concat(arriving(scene.boxes, only, FH));
    return all.filter((b) => b.kind !== "pillar" || (!room && pillars)).map((b): Box => (b.kind === "outer" ? { ...b, kind: "inner" } : b));
  }, [scene, out, only, outside, cut, above, room, pillars, FH]);
  const pieces = useMemo(() => real.filter((p) => outside || (p.floor === only && (!p.over || above || !!room) && (!cut || p.over || (!p.tall && p.low < 0.95)))), [real, only, outside, above, room, cut]);
  const dressing = useMemo(() => (outside ? out.shapes : only === 0 || room ? out.garden.filter((g) => !g.floor) : out.shapes.filter((g) => g.deck && g.floor === only)), [out, outside, only, room]);
  if (!plan.rooms.length) return <p className="empty">{t("noRooms")}</p>;
  const { width_m: W, depth_m: D, road_sides } = plan.plot, road = road_sides[0], reach = Math.max(W, D), front = FRONT[road], [fx, fz] = front;
  const shown = <T extends { floor: number }>(x: T) => outside || x.floor === only;
  const base = (outside ? 0 : only!) * FH, light = reach * 0.8 + 4, foot = room && view.drawing.footprints[only ?? 0];
  // one open floor fills the picture; the garden around the ground floor stays in it
  const decks = (plan.decks ?? []).filter((k) => !outside && k.door && k.floor === only), f = outside ? undefined : view.drawing.footprints[decks.length ? only! - 1 : only!], mid = f ? [f[0] + f[2] / 2 - W / 2, D / 2 - f[1] - f[3] / 2] : [0, 0], span = f ? Math.min(reach, Math.max(f[2], f[3]) * (only ? 1.25 : 1.45)) : reach;
  const save = () => {
    const url = take.current?.();
    if (url) Object.assign(document.createElement("a"), { href: url, download: `${view.name || "BuildRight"} 3D.jpg` }).click();
  };
  return (
    <Guard fallback={<p className="empty">{t("no3d")}</p>}>
      <div className="model">
        <Canvas shadows frameloop="demand" camera={{ fov: 40, near: 0.2, far: 600 }} dpr={[1, 1.75]} gl={{ alpha: true, powerPreference: "high-performance", toneMapping: NeutralToneMapping, toneMappingExposure: 1.05 }}>
          <Sky evening={evening} seen={outside || !!room} />
          <Camera take={take} />
          <Shadows of={[list, evening, room]} />
          <directionalLight color={evening ? "#ffab7a" : "#fff1da"} position={[(fx * 1.2 - fz * 0.75) * reach, reach * (evening ? 0.55 : 1.35) + base, (fz * 1.2 + fx * 0.75) * reach]} intensity={evening ? 0.75 : 2.7} castShadow shadow-mapSize={[2048, 2048]} shadow-normalBias={0.04} shadow-bias={-0.0003}>
            <orthographicCamera attach="shadow-camera" args={[-light, light, light, -light, 0.5, reach * 5 + 20]} />
          </directionalLight>
          {room ? <Standing room={room} view={view} floorHeight={FH} /> : <Controls reach={span} road={road} height={(only ?? plan.floors - 1) * FH + FH} floor={only} x={mid[0]} z={mid[1]} />}
          {(outside || room) && <Town view={view} evening={evening} />}
          {(outside || room || only === 0) && <Ground at={[0, GROUND, 0]} size={[W, D]} colour="#7fa650" pattern="grass" />}
          <Boxes list={list} style={style} />
          <Pieces list={pieces} style={style} />
          <Pieces list={dressing} style={style} />
          {outside && <Outside name={view.name} out={out} reach={reach} front={front} evening={evening} />}
          {room && foot && !isCourtyard(room) && <mesh position={[foot[0] + foot[2] / 2 - W / 2, base + FH - 0.06, D / 2 - foot[1] - foot[3] / 2]} castShadow><boxGeometry args={[foot[2], 0.115, foot[3]]} /><meshStandardMaterial color="#fdfbf5" roughness={0.9} /></mesh>}
          {room && <pointLight position={[room.x + room.w / 2 - W / 2, base + FH - 0.75, D / 2 - room.y - room.h / 2]} color={evening ? "#ffcf94" : "#fff4e2"} intensity={evening ? 9 : 5} distance={12} decay={1.6} />}
          {!outside && only! > 0 && plan.rooms.filter((r) => r.type === "stair" && r.floor === only).map((r) => {
            const [a, b, c, d] = stairwell(r);
            return <mesh key={r.id} rotation-x={-Math.PI / 2} position={[a + c / 2 - W / 2, base - WELL, D / 2 - b - d / 2]}><planeGeometry args={[c, d]} /><meshStandardMaterial color="#5d5a54" /></mesh>;
          })}
          {plan.rooms.filter(shown).map(floorOf).map((r) => <Tiles key={r.id} room={r} view={view} at={[r.x + r.w / 2 - W / 2, r.floor * FH + 0.005, D / 2 - r.y - r.h / 2]} />)}
          <OwnNames view={view} only={outside ? null : only} real={outside} />
          {cut && plan.rooms.filter(shown).map((r) => <Name key={r.id} text={roomName(plan, r, lang)} wide={Math.max(r.w, r.h) * 0.8} at={[r.x + r.w / 2 - W / 2, base + LOW + 0.45, D / 2 - r.y - r.h / 2]} />)}
          {cut && decks.map((k, i) => <Name key={`deck${i}`} text={t("deck")} wide={Math.max(k.w, k.h) * 0.8} at={[k.x + k.w / 2 - W / 2, base + LOW + 0.45, D / 2 - k.y - k.h / 2]} />)}
          {view.interior?.items.filter((i) => shown(i) && i.kind !== "counter" && i.kind !== "shower").map((i) => <Contact key={i.id} at={[i.rect[0] + i.rect[2] / 2 - W / 2, i.floor * FH + 0.012, D / 2 - i.rect[1] - i.rect[3] / 2]} size={[i.rect[2], i.rect[3]]} />)}
          {view.interior?.items.filter((i) => i.kind === "car" && shown(i)).map((i) => <Car key={i.id} item={i} view={view} floorHeight={FH} style={style} />)}
          {scene.leaves.filter(shown).map((d) => <group key={d.id} position={d.hinge} rotation-y={outside || room ? d.closed : d.open}><Door width={d.width} height={cut ? LOW : d.height} style={style} /></group>)}
        </Canvas>
        <div className="model-opts">
          {!outside && <label className="model-above">{t("standIn")}
            <select value={room?.id ?? ""} onChange={(e) => setSpot(e.target.value)}><option value="">{t("fromAbove")}</option>{plan.rooms.filter((r) => shown(r) && r.type !== "stair").map((r) => <option key={r.id} value={r.id}>{roomName(plan, r, lang)}</option>)}</select></label>}
          <div className="seg"><button aria-pressed={!evening} onClick={() => setEvening(false)}>{t("day")}</button><button aria-pressed={evening} onClick={() => setEvening(true)}>{t("evening")}</button></div>
          {!outside && !room && <><label className="model-above"><input type="checkbox" checked={low} onChange={(e) => setLow(e.target.checked)} />{t("lowWalls")}</label>
            <label className="model-above"><input type="checkbox" checked={above} onChange={(e) => setAbove(e.target.checked)} />{t("showAbove")}</label>
            <label className="model-above"><input type="checkbox" checked={pillars} onChange={(e) => setPillars(e.target.checked)} />{t("showPillars")}</label></>}
          <button className="model-save" onClick={save}>{t("savePicture")}</button>
        </div>
        <p className="model-hint">{t(room ? "lookAround" : "drag")}{outside && <><br />{t("looksNote")}</>}</p>
      </div>
      {outside && <PaintSets view={view} row />}
    </Guard>
  );
}
