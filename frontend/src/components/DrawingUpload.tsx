import { useEffect, useRef, useState, type CSSProperties, type KeyboardEvent, type PointerEvent } from "react";
import type { RoomType, View } from "../api/types";
import { guess, joinable, joinRooms, KINDS, moveSide, onWall, room as blankRoom, split, type DrawnKind, type DrawnRoom } from "../drawing/edit";
import { inside, open, pulled, turn, type Picture, type Source } from "../drawing/open";
import { corners as findCorners, grey, read, shape, straighten, type Point } from "../drawing/read";
import { printed } from "../drawing/print";
import { length, name } from "../drawing/words";
import { kindName, len, roomName, useT, type Key } from "../i18n";
import { useStore } from "../store/planStore";

/** One floor of the drawing. k is the height of the straightened picture for a width of 1. */
interface Sheet { step: "pick" | "corners" | "rooms"; source: Source | null; page: number; pic: Picture | null; url: string; corners: Point[]; image: string; k: number; rooms: DrawnRoom[]; doors: Point[] }
type Road = "top" | "right" | "bottom" | "left";
const EMPTY: Sheet = { step: "pick", source: null, page: 1, pic: null, url: "", corners: [], image: "", k: 1, rooms: [], doors: [] };
const ROADS: Road[] = ["top", "right", "bottom", "left"], WIDE = 1000, WALLS = 0.345;            // from the middle of the outside walls to their outer faces, as the server counts it
const OWN = ["store", "utility", "sitout", "balcony", "study"];
const typeOf = (k: DrawnKind): RoomType => (k === "study" ? "bedroom" : OWN.includes(k) ? "passage" : (k as RoomType));

/** The user's own plan drawing: choose it, mark the house, check the rooms, build. */
export default function DrawingUpload({ view }: { view: View }) {
  const { lang, unit, busy, operate } = useStore(), t = useT();
  const [sheets, setSheets] = useState<Sheet[]>([EMPTY]), [now, setNow] = useState(0), [road, setRoad] = useState<Road | null>(null);
  const [whole, setWhole] = useState(""), [shrink, setShrink] = useState(false), [problem, setProblem] = useState<string | null>(null), [working, setWorking] = useState(false), [reading, setReading] = useState(false);
  const [picked, setPicked] = useState<number | null>(null), [tool, setTool] = useState<"rooms" | "doors">("rooms"), box = useRef<HTMLDivElement>(null);
  const sheet = sheets[now], change = (s: Partial<Sheet>) => setSheets((all) => all.map((x, i) => (i === now ? { ...x, ...s } : x)));
  const close = () => useStore.setState({ drawing: false });
  useEffect(() => { box.current?.focus(); }, []);

  const show = (pic: Picture, more: Partial<Sheet> = {}) => {
    const g = grey(pic.canvas.getContext("2d")!.getImageData(0, 0, pic.canvas.width, pic.canvas.height));
    change({ ...more, pic, url: pic.canvas.toDataURL("image/jpeg", 0.85), corners: findCorners(g), step: "corners", rooms: [], doors: [] });
    setPicked(null);
  };
  const job = async (f: () => Promise<void> | void, wrong: Key) => {
    setProblem(null); setWorking(true);
    await new Promise((r) => setTimeout(r, 30));                          // lets the screen say what is happening first
    try { await f(); } catch (e) { console.error(e); setProblem(t(wrong)); } finally { setWorking(false); }
  };
  const take = (file: File | undefined) => file && job(async () => { const source = await open(file); show(await source.page(1), { source, page: 1 }); }, "upNotRead");
  const find = () => job(() => {
    const { pic, corners } = sheet, c = pic!.canvas, g = grey(c.getContext("2d")!.getImageData(0, 0, c.width, c.height)), [w, h] = shape(corners, c.width, c.height), m = straighten(corners), k = h / w, got = read(g, corners);
    const rooms = guess(got.rooms, got.doors, k), image = pulled(c, m, k > 1 ? 1000 / k : 1000, k > 1 ? 1000 : 1000 * k), words = pic!.words.map((x) => ({ ...x, at: inside(m, x.at) }));
    const street = words.find((x) => /\b(road|street)\b|சாலை|தெரு/i.test(x.text) && (x.at[0] < 0 || x.at[0] > 1 || x.at[1] < 0 || x.at[1] > 1));
    if (street && !now) { const [x, y] = street.at, out: [Road, number][] = [["left", -x], ["right", x - 1], ["top", -y * k], ["bottom", (y - 1) * k]]; setRoad(out.sort((a, b) => b[1] - a[1])[0][0]); }
    change({ step: "rooms", image, k, rooms: name(rooms, words, k), doors: got.doors });
    if (!words.length && rooms.length > 1) {                             // a photo has no words of its own, so they are read from the picture
      const at = now;
      setReading(true);
      printed(c, m, got.rooms, w, h).then((found) => name(rooms, found, k)).then((named) => setSheets((all) => all.map((s, i) => (i === at && s.image === image ? { ...s, rooms: s.rooms.map((r) => named[rooms.indexOf(r)] ?? r) } : s))), (e) => console.warn(e)).finally(() => setReading(false));
    }
    setPicked(null); setTool("rooms");
    if (got.rooms.length < 2) setProblem(t("upNone"));
  }, "upNone");
  const byHand = () => { change({ ...EMPTY, step: "rooms", k: now ? sheets[0].k : view.zone.h / view.zone.w, rooms: now ? sheets[0].rooms.map((r) => ({ ...r, kind: r.kind === "stair" ? "stair" : r.kind === "parking" ? "balcony" : r.kind === "kitchen" ? "bedroom" : r.kind, label: "" })) : [blankRoom([0, 0, 1, 1], "hall")] }); setPicked(0); };

  const build = async () => {
    const total = whole.trim() ? length(whole, unit) : null;
    if (whole.trim() && (!total || total < 3)) return setProblem(t("upBadSize"));
    if (!road) return setProblem(t("upNeedRoad"));
    if (sheets.length > 1 && sheets.some((s) => !s.rooms.some((r) => r.kind === "stair"))) return setProblem(t("upNeedStair"));
    setProblem(null);
    const floors = sheets.map((s) => ({
      rooms: s.rooms.map((r) => ({ kind: r.kind, label: r.label.trim() || null, x: r.box[0] * WIDE, y: r.box[1] * WIDE * s.k, w: (r.box[2] - r.box[0]) * WIDE, h: (r.box[3] - r.box[1]) * WIDE * s.k, want_w: r.across && +r.across.toFixed(3), want_h: r.down && +r.down.toFixed(3), spaces: r.spaces })),
      doors: s.doors.map(([x, y]) => ({ x: x * WIDE, y: y * WIDE * s.k })),
    }));
    await operate({ op: "use_drawing", params: { floors, road, scale: total ? (total - WALLS) / WIDE : null, shrink, lang } });
    const { error, view: next } = useStore.getState();
    if (error) { setProblem(error); useStore.setState({ error: null }); return; }
    const count: Record<string, number> = {}, flat = (road === "top" || road === "bottom") === "NS".includes(next!.plan.plot.road_sides[0]), other: string[] = [];
    for (const r of sheets.flatMap((s) => s.rooms)) {
      const kind = typeOf(r.kind), q = next!.plan.rooms.find((x) => x.id === `${kind}_${(count[kind] = (count[kind] ?? 0) + 1)}`);
      if (!q) continue;
      const [w, d] = flat ? [q.w, q.h] : [q.h, q.w], off = (a: number | null, b: number) => a !== null && kind !== "stair" && Math.abs(a - b) > 0.006;
      if (off(r.across, w) || off(r.down, d)) other.push(`${roomName(next!.plan, q, lang)} ${len(w, unit)} x ${len(d, unit)}`);
    }
    useStore.setState((s) => ({ floor: 0, messages: [...s.messages, { role: "ai", text: t("upDone") + (other.length ? ` ${t("upChanged")} ${other.join(", ")}.` : "") }] }));
    close();
  };

  const step = sheet.step, ready = sheets.every((s) => s.step === "rooms");
  return (
    <div className="draw" role="dialog" aria-modal="true" aria-label={t("upTitle")} ref={box} tabIndex={-1} onKeyDown={(e) => { if (e.key === "Escape") close(); }}>
      <header><h2>{t("upTitle")}</h2>
        {(sheets.length > 1 || step === "rooms") && <div className="seg">{sheets.map((_, i) => <button key={i} aria-pressed={i === now} onClick={() => { setNow(i); setPicked(null); }}>{i ? `${t("floor")} ${i}` : t("ground")}</button>)}{ready && sheets.length < 3 && <button onClick={() => { setSheets([...sheets, EMPTY]); setNow(sheets.length); setPicked(null); }}>+ {t("upAddFloor")}</button>}</div>}
        <span className="grow" /><button className="quiet" onClick={close}>{t("close")}</button></header>
      {step === "pick" ? <div className="draw-pick" onDragOver={(e) => e.preventDefault()} onDrop={(e) => { e.preventDefault(); take(e.dataTransfer.files[0]); }}>
        <p>{t("upStartText")}</p>
        <label className="primary draw-file"><input type="file" accept="image/*,application/pdf,.pdf" onChange={(e) => { take(e.target.files?.[0]); e.target.value = ""; }} />{t(working ? "upTall" : "upPick")}</label><span className="note">{t("upDrop")}</span>
        <p className="note">{t("upTips")}</p><p className="note">{t("upPrivate")}</p>
        <button onClick={byHand}>{t("upBlank")}</button>
        {now > 0 && <button className="danger" onClick={() => { setSheets(sheets.slice(0, -1)); setNow(now - 1); }}>{t("upDropFloor")}</button>}
        {problem && <p className="draw-bad" role="alert">{problem}</p>}
      </div> : <>
        <div className="draw-main">{step === "corners" ? <Corners sheet={sheet} set={(corners) => change({ corners })} /> : <Rooms sheet={sheet} road={road} setRoad={(r) => { setRoad(r); setProblem(null); }} tool={tool} picked={picked} pick={setPicked} change={change} />}</div>
        <div className="draw-side">
          {step === "corners" ? <>
            <p>{t("upCornersHelp")}</p>
            {sheet.source!.pages > 1 && <label className="field"><span>{t("upPage")}</span><select value={sheet.page} onChange={(e) => { const page = Number(e.target.value); job(async () => show(await sheet.source!.page(page), { page }), "upNotRead"); }}>{Array.from({ length: sheet.source!.pages }, (_, i) => <option key={i} value={i + 1}>{i + 1}</option>)}</select></label>}
            <button className="primary" disabled={working} onClick={find}>{t(working ? "upTall" : "upFind")}</button>
            <button disabled={working} onClick={() => job(() => show(turn(sheet.pic!)), "upNotRead")}>{t("upTurn")}</button><button onClick={() => change(EMPTY)}>{t("upAnother")}</button>
          </> : <>
            <div className="seg"><button aria-pressed={tool === "rooms"} onClick={() => setTool("rooms")}>{t("upRooms")}</button><button aria-pressed={tool === "doors"} onClick={() => { setTool("doors"); setPicked(null); }}>{t("upDoors")}</button>{sheet.pic ? <button onClick={() => { change({ step: "corners" }); setPicked(null); }}>{t("upCorners")}</button> : <button onClick={() => change(EMPTY)}>{t("upAnother")}</button>}</div>
            {picked !== null && sheet.rooms[picked] ? <RoomForm key={`${now}-${picked}-${sheet.rooms.length}`} sheet={sheet} at={picked} change={change} pick={setPicked} ground={!now} /> : <>
              {reading && <p className="working" role="status">{t("upReading")}<i /><i /><i /></p>}
              <p>{t(tool === "doors" ? "upDoorsHelp" : "upRoomsHelp")}</p>
              <p className={road ? "note" : "draw-ask"}>{t("upRoad")}</p>
              {!now && <label className="field"><span>{t("upWhole")}</span><input value={whole} inputMode="text" placeholder={unit === "ft" ? "28'6\"" : "8.7"} onChange={(e) => setWhole(e.target.value)} /><small>{t("upWholeHint")}</small></label>}
              <p className="note">{t("upNoSizes")}</p>
              <label className="draw-check"><input type="checkbox" checked={shrink} onChange={(e) => setShrink(e.target.checked)} />{t("upShrink")}</label>
              {now > 0 && now === sheets.length - 1 && <button className="danger" onClick={() => { setSheets(sheets.slice(0, -1)); setNow(now - 1); }}>{t("upDropFloor")}</button>}
            </>}
            <span className="grow" />
            {view.plan.rooms.length > 0 && <p className="note">{t("upReplace")}</p>}
          </>}
          {problem && <p className="draw-bad" role="alert">{problem}</p>}
          {step === "rooms" && <button className="primary draw-go" disabled={busy || !ready} onClick={build}>{t(busy ? "thinking" : "upBuild")}</button>}
        </div>
      </>}
    </div>
  );
}

const clamp = (v: number) => Math.min(1, Math.max(0, v));
/** Where a finger or the mouse is on a drawing, as shares of it. */
const spot = (svg: SVGSVGElement, e: { clientX: number; clientY: number }): Point => { const p = new DOMPoint(e.clientX, e.clientY).matrixTransform(svg.getScreenCTM()!.inverse()), v = svg.viewBox.baseVal; return [p.x / v.width, p.y / v.height]; };
const ARROWS: Record<string, Point> = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] };
/** Handlers that let one handle be dragged, or moved with the arrow keys. */
function handle(svg: { current: SVGSVGElement | null }, at: Point, to: (p: Point) => void) {
  return {
    tabIndex: 0,
    onPointerDown: (e: PointerEvent<SVGElement>) => { e.stopPropagation(); e.currentTarget.setPointerCapture(e.pointerId); },
    onPointerMove: (e: PointerEvent<SVGElement>) => { if (e.currentTarget.hasPointerCapture(e.pointerId)) { const [x, y] = spot(svg.current!, e); to([clamp(x), clamp(y)]); } },
    onKeyDown: (e: KeyboardEvent) => { const d = ARROWS[e.key]; if (d) { e.preventDefault(); to([clamp(at[0] + d[0] * 0.004), clamp(at[1] + d[1] * 0.004)]); } },
  };
}

function Corners({ sheet, set }: { sheet: Sheet; set: (c: Point[]) => void }) {
  const svg = useRef<SVGSVGElement>(null), { width: w, height: h } = sheet.pic!.canvas, r = Math.max(w, h) / 45;
  return (
    <svg ref={svg} viewBox={`0 0 ${w} ${h}`} className="draw-svg"><image href={sheet.url} width={w} height={h} />
      <polygon points={sheet.corners.map(([x, y]) => `${x * w},${y * h}`).join(" ")} className="draw-edge" strokeWidth={r / 5} />
      {sheet.corners.map((c, i) => <g key={i} className="draw-corner" role="slider" aria-label={`${i + 1}`} aria-valuenow={Math.round(c[0] * 100)} {...handle(svg, c, (p) => set(sheet.corners.map((q, k) => (k === i ? p : q))))}><circle cx={c[0] * w} cy={c[1] * h} r={r * 1.8} className="draw-grab" /><circle cx={c[0] * w} cy={c[1] * h} r={r * 0.75} strokeWidth={r / 5} /></g>)}
    </svg>
  );
}

function Rooms({ sheet, road, setRoad, tool, picked, pick, change }: { sheet: Sheet; road: Road | null; setRoad: (r: Road) => void; tool: "rooms" | "doors"; picked: number | null; pick: (i: number | null) => void; change: (s: Partial<Sheet>) => void }) {
  const svg = useRef<SVGSVGElement>(null), { unit, lang } = useStore(), t = useT(), { rooms, doors, k } = sheet, H = WIDE * k, one = picked !== null && tool === "rooms" ? rooms[picked] : null;
  const press = (e: PointerEvent<SVGSVGElement>) => {
    const p = spot(svg.current!, e);
    if (tool === "rooms") { const i = rooms.findIndex(({ box: [a, b, c, d] }) => p[0] >= a && p[0] <= c && p[1] >= b && p[1] <= d); return pick(i < 0 ? null : i); }
    const near = doors.findIndex(([x, y]) => Math.hypot(x - p[0], (y - p[1]) * k) < 0.035);
    if (near >= 0) return change({ doors: doors.filter((_, i) => i !== near) });
    const at = onWall(rooms, p, k);
    if (at) change({ doors: [...doors, at] });
  };
  // doors stay on a wall that is moved
  const drag = (side: number) => ([x, y]: Point) => {
    const p = side % 2, from = one!.box[side], next = moveSide(rooms, picked!, side, p ? y : x), to = next[picked!].box[side];
    change({ rooms: next, doors: doors.map((d) => (Math.abs(d[p] - from) < 1e-4 ? (p ? [d[0], to] : [to, d[1]]) : d) as Point) });
  };
  const size = (v: number | null) => (v ? len(v, unit) : "?");
  return (
    <div className="draw-roads" style={{ aspectRatio: 1 / k, "--r": 1 / k } as CSSProperties}>
      {ROADS.map((r) => <button key={r} className={`draw-road at-${r}`} aria-pressed={road === r} onClick={() => setRoad(r)}>{t("upRoadHere")}</button>)}
      <svg ref={svg} viewBox={`0 0 ${WIDE} ${H}`} className={`draw-svg on-${tool}`} onPointerDown={press}>
        {sheet.image ? <image href={sheet.image} width={WIDE} height={H} preserveAspectRatio="none" /> : <rect width={WIDE} height={H} fill="#fff" />}
        {rooms.map((r, i) => {
          const [a, b, c, d] = r.box, w = (c - a) * WIDE, h = (d - b) * H, text = r.label || (OWN.includes(r.kind) ? t(`k_${r.kind}` as Key) : kindName(r.kind as RoomType, lang)), fs = Math.min(34, Math.max(17, w / Math.max(5, text.length * 0.66)));
          return <g key={i} className={`draw-room${i === picked ? " on" : ""}`}><rect x={a * WIDE} y={b * H} width={w} height={h} className={`k-${typeOf(r.kind)}`} />
            <rect className="draw-tag" x={a * WIDE + w / 2 - Math.max(text.length * fs * 0.33, r.across || r.down ? fs * 3.1 : 0)} y={b * H + h / 2 - fs * 1.05} width={2 * Math.max(text.length * fs * 0.33, r.across || r.down ? fs * 3.1 : 0)} height={fs * (r.across || r.down ? 2.5 : 1.5)} rx={6} />
            <text x={a * WIDE + w / 2} y={b * H + h / 2} fontSize={fs}>{text}</text>{(r.across || r.down) && <text x={a * WIDE + w / 2} y={b * H + h / 2 + fs * 1.1} fontSize={fs * 0.8} className="num">{size(r.across)} × {size(r.down)}</text>}</g>;
        })}
        {doors.map(([x, y], i) => <circle key={i} cx={x * WIDE} cy={y * H} r={tool === "doors" ? 15 : 9} className="draw-door" />)}
        {one && [0, 1, 2, 3].map((s) => {
          const [a, b, c, d] = one.box, at = one.box[s], up = s % 2 === 0;
          if (at < 1e-4 || at > 1 - 1e-4) return null;
          const line = up ? { x1: at * WIDE, x2: at * WIDE, y1: b * H, y2: d * H } : { x1: a * WIDE, x2: c * WIDE, y1: at * H, y2: at * H };
          return <g key={s} className={`draw-wall${up ? " up" : ""}`} role="slider" aria-label={`${s + 1}`} aria-valuenow={Math.round(at * 100)} {...handle(svg, up ? [at, b] : [a, at], drag(s))}><line {...line} className="draw-grab" /><line {...line} /></g>;
        })}
      </svg>
    </div>
  );
}

function RoomForm({ sheet, at, change, pick, ground }: { sheet: Sheet; at: number; change: (s: Partial<Sheet>) => void; pick: (i: number | null) => void; ground: boolean }) {
  const { unit, lang } = useStore(), t = useT(), r = sheet.rooms[at], word = (v: number | null) => (v ? (unit === "ft" ? len(v, "ft") : v.toFixed(3)) : "");
  const [text, setText] = useState({ across: word(r.across), down: word(r.down) }), put = (x: Partial<DrawnRoom>) => change({ rooms: sheet.rooms.map((q, i) => (i === at ? { ...q, ...x } : q)) });
  const typed = (k: "across" | "down", v: string) => { setText({ ...text, [k]: v }); const n = v.trim() ? length(v.replace("½", " 1/2").replace(/(\d) 1\/2/, "$1½"), unit) : null; put({ [k]: n && n >= 0.9 && n <= 20 ? n : null }); };
  const bad = (k: "across" | "down") => text[k].trim() !== "" && !r[k], label = (k: DrawnKind) => (OWN.includes(k) ? t(`k_${k}` as Key) : kindName(k as RoomType, lang));
  return (
    <div className="draw-form">
      <label className="field"><span>{t("upKind")}</span><select value={r.kind} onChange={(e) => put({ kind: e.target.value as DrawnKind })}>{KINDS.filter((k) => ground || k !== "parking").map((k) => <option key={k} value={k}>{label(k)}</option>)}</select></label>
      {r.kind === "parking" && <label className="field"><span>{t("upSpaces")}</span><select value={r.spaces} onChange={(e) => put({ spaces: Number(e.target.value) })}>{[1, 2, 3].map((n) => <option key={n}>{n}</option>)}</select></label>}
      {r.kind !== "stair" && <div><div className="pair">{(["across", "down"] as const).map((k) => <label key={k} className="field"><span>{t(k === "across" ? "upAcross" : "upDown")}</span><input value={text[k]} aria-invalid={bad(k)} onChange={(e) => typed(k, e.target.value)} /></label>)}</div><p className={bad("across") || bad("down") ? "draw-bad" : "note"}>{t(bad("across") || bad("down") ? "upBadSize" : "upSizeHint")}</p></div>}
      <label className="field"><span>{t("upLabel")}</span><input maxLength={40} value={r.label} onChange={(e) => put({ label: e.target.value })} /></label>
      <div className="draw-row"><span>{t("upSplit")}</span><button onClick={() => change({ rooms: split(sheet.rooms, at, true) })}>{t("upSplitV")}</button><button onClick={() => change({ rooms: split(sheet.rooms, at, false) })}>{t("upSplitH")}</button></div>
      {joinable(sheet.rooms, at).length > 0 && <div className="draw-row"><span>{t("upJoin")}</span>{joinable(sheet.rooms, at).map((k) => <button key={k} onClick={() => { change({ rooms: joinRooms(sheet.rooms, at, k) }); pick(k < at ? at - 1 : at); }}>{sheet.rooms[k].label || label(sheet.rooms[k].kind)}</button>)}</div>}
      <button className="quiet" onClick={() => pick(null)}>{t("close")}</button>
    </div>
  );
}
