import { useEffect, useRef, useState } from "react";
import type { Mark, View } from "../api/types";
import { len, roomName, useT } from "../i18n";
import { useStore } from "../store/planStore";
import { LIGHTS, Switches, worked } from "./Switches";

const PAD = 2.7;
export type Sheet = "plan" | "wiring" | "pipes";
const LAYERS: Record<Sheet, string[]> = { plan: ["CEILING"], wiring: ["WIRE_LIGHT", "WIRE_POWER", "ELECTRICAL"], pipes: ["SOIL", "WASTE", "DRAIN", "COLD", "HOT", "PLUMBING"] };

function Marks({ list, top }: { list: Mark[]; top: number }) {
  return <>{list.map((m, i) => {
    if (m[0] === "text") return <text key={i} x={m[1]} y={top - m[2] + m[3] * 0.36} fontSize={m[3]}>{m[4]}</text>;
    const [kind, a, b, c, d] = m;
    if (kind === "line") return <line key={i} x1={a} y1={top - b} x2={c} y2={top - d} />;
    if (kind === "ellipse") return <ellipse key={i} cx={a} cy={top - b} rx={c} ry={d} />;
    return <rect key={i} x={a} y={top - d} width={c - a} height={d - b} className={kind} />;
  })}</>;
}

/** The plan as SVG. It draws exactly what the server returned: y grows north, so it is flipped once here. */
export function PlanCanvas({ view, sheet }: { view: View; sheet: Sheet }) {
  const { floor, selected, select, lang, unit, on, turnOn, fanSpeed } = useStore();
  const [board, setBoard] = useState<string | null>(null);
  useEffect(() => setBoard(null), [floor, sheet]);
  const t = useT();
  const { plan, zone, drawing, interior: fit } = view;
  const W = plan.plot.width_m, H = plan.plot.depth_m;
  const full = { x: -PAD, y: -PAD, w: W + 2 * PAD, h: H + 2 * PAD };
  const [box, setBox] = useState(full);
  const svg = useRef<SVGSVGElement>(null);
  const points = useRef(new Map<number, { x: number; y: number }>());
  const moved = useRef(0);
  useEffect(() => setBox({ x: -PAD, y: -PAD, w: W + 2 * PAD, h: H + 2 * PAD }), [W, H]);

  const zoom = (k: number, cx?: number, cy?: number) => setBox((b) => {
    const w = Math.min(full.w * 1.5, Math.max(2, b.w * k)), r = w / b.w;
    const px = cx ?? b.x + b.w / 2, py = cy ?? b.y + b.h / 2;
    return { x: px - (px - b.x) * r, y: py - (py - b.y) * r, w, h: b.h * r };
  });
  const at = (e: { clientX: number; clientY: number }) => {
    const m = svg.current!.getScreenCTM()!.inverse();
    return new DOMPoint(e.clientX, e.clientY).matrixTransform(m);
  };
  useEffect(() => {
    const el = svg.current!;
    const wheel = (e: WheelEvent) => { e.preventDefault(); const p = at(e); zoom(e.deltaY > 0 ? 1.12 : 0.89, p.x, p.y); };
    el.addEventListener("wheel", wheel, { passive: false });
    return () => el.removeEventListener("wheel", wheel);
  });

  const down = (e: React.PointerEvent) => { points.current.set(e.pointerId, { x: e.clientX, y: e.clientY }); moved.current = 0; };
  const move = (e: React.PointerEvent) => {
    const p = points.current.get(e.pointerId);
    if (!p) return;
    const k = 1 / svg.current!.getScreenCTM()!.a;
    const others = [...points.current].filter(([id]) => id !== e.pointerId);
    if (others.length) {
      const o = others[0][1];
      const before = Math.hypot(p.x - o.x, p.y - o.y), now = Math.hypot(e.clientX - o.x, e.clientY - o.y);
      const c = at({ clientX: (e.clientX + o.x) / 2, clientY: (e.clientY + o.y) / 2 });
      if (now > 10) zoom(before / now, c.x, c.y);
    } else setBox((b) => ({ ...b, x: b.x - (e.clientX - p.x) * k, y: b.y - (e.clientY - p.y) * k }));
    moved.current += Math.abs(e.clientX - p.x) + Math.abs(e.clientY - p.y);
    if (moved.current > 5) svg.current!.setPointerCapture(e.pointerId);
    points.current.set(e.pointerId, { x: e.clientX, y: e.clientY });
  };
  const up = (e: React.PointerEvent) => points.current.delete(e.pointerId);
  const pick = (id: string) => { if (moved.current < 6) select(selected === id ? null : id); };

  const Y = (y: number) => H - y;
  const rect = (x: number, y: number, w: number, h: number) => ({ x, y: H - y - h, width: w, height: h });
  const rooms = plan.rooms.filter((r) => r.floor === floor);
  const top = floor === plan.floors ? plan.terrace : null, open = plan.terrace?.outside, foot = top ? ([top.x, top.y, top.w, top.h] as const) : drawing.footprints[floor];
  const decks = (plan.decks ?? []).filter((k) => k.floor === floor);
  const bad = new Set(view.checks.filter((c) => c.status === "FAIL" || c.status === "WARN").flatMap((c) => c.targets));
  const road = plan.plot.road_sides[0];
  const [rx, ry] = { N: [W / 2, -0.35], S: [W / 2, H + 0.75], E: [W + 0.55, H / 2], W: [-0.55, H / 2] }[road];

  const dim = (x1: number, y1: number, x2: number, y2: number, text: string) => {
    const flat = y1 === y2, mx = (x1 + x2) / 2, my = (y1 + y2) / 2;
    return (
      <g className="dim" key={`${x1},${y1},${x2},${y2}`}>
        <line x1={x1} y1={y1} x2={x2} y2={y2} />
        {[[x1, y1], [x2, y2]].map(([x, y], i) => <line key={i} x1={x - 0.1} y1={y + 0.1} x2={x + 0.1} y2={y - 0.1} />)}
        <text x={mx} y={my - 0.1} transform={flat ? undefined : `rotate(-90 ${mx} ${my})`}>{text}</text>
      </g>
    );
  };
  const off = (n: number) => (road === "S" ? -n : H + n);
  const offX = (n: number) => (road === "W" ? W + n : -n);

  return (
    <div className="canvas-wrap">
      <svg ref={svg} className="canvas" viewBox={`${box.x} ${box.y} ${box.w} ${box.h}`} role="group" aria-label={t("plan")}
        onPointerDown={down} onPointerMove={move} onPointerUp={up} onPointerCancel={up} onClick={(e) => { if (e.target === e.currentTarget && moved.current < 6) select(null); }}>
        <defs><pattern id="hatch" width=".35" height=".35" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><line y2=".35" className="hatch" /></pattern></defs>
        <rect {...rect(0, 0, W, H)} className="plot" />
        <rect {...rect(0, 0, W, H)} fill="url(#hatch)" />
        <rect {...rect(zone.x, zone.y, zone.w, zone.h)} className="zone" />
        <text x={rx} y={ry} className="road" transform={road === "E" ? `rotate(90 ${rx} ${ry})` : road === "W" ? `rotate(-90 ${rx} ${ry})` : undefined}>{t("road")} {len(plan.plot.road_width_m, unit)}</text>
        {!foot && <text x={zone.x + zone.w / 2} y={Y(zone.y + zone.h / 2)} className="zone-label">{len(zone.w, unit)} × {len(zone.h, unit)}</text>}
        {decks.map((k, i) => <rect key={i} {...rect(k.x, k.y, k.w, k.h)} className={k.door ? "roof deck" : "roof plain"} />)}
        {top && <rect {...rect(top.x, top.y, top.w, top.h)} className="roof" />}
        {top?.parapet.map(([x, y, w, h], i) => <rect key={i} {...rect(x, y, w, h)} className="parapet"><title>{`${Math.round(top.parapet_height * 1000)} mm`}</title></rect>)}
        {open && (
          <g className="steps open"><title>{`${t("stairsTo")}: ${open.risers} × ${Math.round(open.riser * 1000)} mm`}</title>
            {open.steps.map(([x, y, w, h], i) => <rect key={i} {...rect(x, y, w, h)} />)}{open.wedges.map(([c], i) => <path key={i} d={`M${c.map(([x, y]) => `${x} ${Y(y)}`).join("L")}Z`} />)}
            {open.rails.map(([x, y, , a, b], i) => <line key={i} className="rail" x1={x} y1={Y(y)} x2={a} y2={Y(b)} />)}{open.pole && <circle cx={open.pole[0]} cy={Y(open.pole[1])} r={0.05} />}
          </g>
        )}
        {floor === 0 && drawing.plants.map((p, i) => <g key={i} className={`plant ${p.kind}`}><circle cx={p.x} cy={Y(p.y)} r={p.r} />{p.kind === "tree" ? <circle cx={p.x} cy={Y(p.y)} r={p.r * 0.5} /> : <circle cx={p.x} cy={Y(p.y)} r={p.r * 0.35} />}</g>)}
        {drawing.yard.filter((f) => f.kind !== "lift" && (f.floor ?? 0) === floor).map((f) => <g key={f.id} className={`yard y-${f.kind}${selected === f.id ? " on" : ""}`} data-yard={f.id} onClick={() => pick(f.id)}><title>{`${f.name} ${Math.round(f.rect[2] * 1000)} × ${Math.round(f.rect[3] * 1000)} mm`}</title><Marks list={f.art} top={H} /></g>)}
        {rooms.map((r) => (
          <rect key={r.id} {...rect(r.x, r.y, r.w, r.h)} className={`room t-${r.type}${r.style?.use ? ` u-${r.style.use}` : ""}${selected === r.id ? " on" : ""}${bad.has(r.id) ? " bad" : ""}`} data-room={r.id}
            role="button" tabIndex={0} aria-label={`${roomName(plan, r, lang)} ${len(r.w, unit)} × ${len(r.h, unit)}`} aria-pressed={selected === r.id}
            onClick={() => pick(r.id)} onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); select(selected === r.id ? null : r.id); } }} />
        ))}
        {floor < plan.floors && drawing.yard.filter((f) => f.kind === "lift").map((f) => {                          // the shaft goes through every floor
          const [x, y, w, h] = f.rect;
          return (
            <g key={f.id} className={`item${selected === f.id ? " on" : ""}`} data-yard={f.id} onClick={() => pick(f.id)}><title>{`${f.name} ${Math.round(w * 1000)} × ${Math.round(h * 1000)} mm`}</title>
              <rect {...rect(x, y, w, h)} /><line x1={x} y1={Y(y)} x2={x + w} y2={Y(y + h)} /><line x1={x} y1={Y(y + h)} x2={x + w} y2={Y(y)} /><text className="yard-name" x={x + w / 2} y={Y(y) - 0.12} fontSize={0.2}>{f.name}</text>
            </g>
          );
        })}
        {rooms.map((r) => fit?.steps[r.id] && <g key={r.id} className="steps">{fit.steps[r.id].map(([x1, y1, x2, y2], i) => <line key={i} x1={x1} y1={Y(y1)} x2={x2} y2={Y(y2)} />)}</g>)}
        {sheet === "plan" && fit?.items.filter((i) => i.floor === floor).map((i) => (
          <g key={i.id} className={`item${selected === i.id ? " on" : ""}`} data-item={i.id} onClick={() => pick(i.id)}><title>{`${i.name} ${Math.round(i.w * 1000)} × ${Math.round(i.d * 1000)} mm`}</title><Marks list={i.art} top={H} /></g>
        ))}
        {plan.walls.filter((w) => w.floor === floor).map((w, i) => <rect key={i} {...rect(w.x, w.y, w.w, w.h)} className={w.rail ? "wall rail" : "wall"} />)}
        {drawing.openings.filter((o) => o.floor === floor).map((o) => {
          const [x, y, w, h] = o.rect, along = w > h;
          return (
            <g key={o.id} className={`opening ${o.kind}${selected === o.id ? " on" : ""}`} data-opening={o.id} onClick={() => pick(o.id)}>
              <rect {...rect(x, y, w, h)} className="gap" />
              {o.kind === "window" && [0.02, 0.5, 0.98].map((k) => along ? <line key={k} x1={x} x2={x + w} y1={Y(y + h * k)} y2={Y(y + h * k)} /> : <line key={k} y1={Y(y)} y2={Y(y + h)} x1={x + w * k} x2={x + w * k} />)}
              {o.kind === "glass" && [0, 1].map((k) => along ? <line key={k} x1={x + (w * k) / 2 - (k ? 0.04 : 0)} x2={x + (w * (k + 1)) / 2 + (k ? 0 : 0.04)} y1={Y(y + h * (0.36 + 0.28 * k))} y2={Y(y + h * (0.36 + 0.28 * k))} />
                : <line key={k} y1={Y(y + (h * k) / 2 - (k ? 0.04 : 0))} y2={Y(y + (h * (k + 1)) / 2 + (k ? 0 : 0.04))} x1={x + w * (0.36 + 0.28 * k)} x2={x + w * (0.36 + 0.28 * k)} />)}
            </g>
          );
        })}
        {drawing.swings.filter((s) => s.floor === floor).map((s) => {
          const [hx, hy] = s.hinge, [cx, cy] = s.closed, [ox, oy] = s.open, r = Math.hypot(ox - hx, oy - hy);
          const cross = (ox - hx) * (cy - hy) - (oy - hy) * (cx - hx);
          return (
            <g key={s.id} className={`door${selected === s.id ? " on" : ""}`} onClick={() => pick(s.id)}>
              <path d={`M${hx} ${Y(hy)}L${ox} ${Y(oy)}A${r} ${r} 0 0 ${cross > 0 ? 0 : 1} ${cx} ${Y(cy)}Z`} className="hit" />
              <path d={`M${ox} ${Y(oy)}A${r} ${r} 0 0 ${cross > 0 ? 0 : 1} ${cx} ${Y(cy)}`} className="arc" />
              <line x1={hx} y1={Y(hy)} x2={ox} y2={Y(oy)} className="leaf" />
            </g>
          );
        })}
        {plan.columns.filter((c) => c.top_floor >= floor).map((c) => <rect key={c.id} {...rect(c.x, c.y, c.w, c.h)} className="pillar"><title>{`${c.id} ${Math.round(c.w * 1000)} × ${Math.round(c.h * 1000)} mm`}</title></rect>)}
        {fit && LAYERS[sheet].map((k) => <g key={k} className={`marks m-${k.toLowerCase()}`}><Marks list={fit.sheets[floor]?.[k] ?? []} top={H} /></g>)}
        <defs>
          <radialGradient id="glow"><stop offset="0" stopColor="#ffc83d" stopOpacity={0.75} /><stop offset="0.5" stopColor="#ffd96b" stopOpacity={0.32} /><stop offset="1" stopColor="#ffe08a" stopOpacity={0} /></radialGradient>
          {rooms.map((r) => <clipPath key={r.id} id={`in-${r.id}`}><rect x={r.x} y={Y(r.y + r.h)} width={r.w} height={r.h} /></clipPath>)}
        </defs>
        {sheet !== "pipes" && fit?.points.filter((p) => p.floor === floor && on[p.id]).map((p) => (p.kind === "downlight" ? <g key={p.id}>{p.spots.map(([x, y], i) => <circle key={i} cx={x} cy={Y(y)} r={0.8} fill="url(#glow)" clipPath={`url(#in-${p.room})`} className="glow" />)}</g>
          : LIGHTS.has(p.kind) ? <circle key={p.id} cx={p.x} cy={Y(p.y)} r={p.kind === "light" || p.kind === "cove" ? 2.6 : 1.3} fill="url(#glow)" clipPath={p.kind === "porch" ? undefined : `url(#in-${p.room})`} className="glow" />
          : p.kind === "fan" ? <g key={p.id} transform={`translate(${p.x} ${Y(p.y)})`}><g className="fan-on" style={{ animationDuration: `${2.6 / (fanSpeed[p.id] ?? 3)}s` }}>{[0, 120, 240].map((a) => <ellipse key={a} cx={0.32} rx={0.28} ry={0.07} transform={`rotate(${a})`} />)}</g></g> : null))}
        {sheet === "wiring" && fit && <g className="keys">
          {fit.boards.filter((b) => b.id === board).flatMap((b) => b.keys.map((_, k) => fit.points.find((p) => p.id === worked(view, b.id, k) && p.floor === floor)).filter((p) => !!p).map((p, k) => <line key={k} x1={b.x} y1={Y(b.y)} x2={p.x} y2={Y(p.y)} />))}
          {fit.points.filter((p) => p.floor === floor && (LIGHTS.has(p.kind) || p.kind === "fan" || p.kind === "exhaust")).map((p) => <circle key={p.id} cx={p.x} cy={Y(p.y)} r={0.2} className="key" role="switch" tabIndex={0} aria-checked={!!on[p.id]} aria-label={`${p.name} ${roomName(plan, plan.rooms.find((r) => r.id === p.room)!, lang)}`}
            onClick={() => { if (moved.current < 6) turnOn(p.id, !on[p.id]); }} onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); turnOn(p.id, !on[p.id]); } }}><title>{`${p.name}: ${t(on[p.id] ? "turnOff" : "turnOn")}`}</title></circle>)}
          {fit.boards.filter((b) => b.floor === floor && b.kind !== "panel").map((b) => <circle key={b.id} cx={b.x} cy={Y(b.y)} r={0.24} className={`key board${board === b.id ? " on" : ""}`} role="button" tabIndex={0} aria-label={`${b.name} ${roomName(plan, plan.rooms.find((r) => r.id === b.room)!, lang)}`}
            onClick={() => { if (moved.current < 6) setBoard(board === b.id ? null : b.id); }} onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); setBoard(b.id); } }}><title>{b.name}</title></circle>)}
        </g>}
        {rooms.map((r) => {
          const name = roomName(plan, r, lang), full = sheet === "plan";
          const [cx, y] = (full ? fit?.labels : fit?.labels2)?.[r.id] ?? [r.x + r.w / 2, r.y + r.h / 2], cy = Y(y);
          const size = Math.min(full ? 0.27 : 0.2, (r.w * 0.92) / Math.max(name.length * 0.62, full ? 8.5 : 0));
          return (
            <g key={r.id} className="label">
              <text x={cx} y={full ? cy - size * 0.15 : cy + size * 0.35} fontSize={size}>{name}</text>
              {full && <text x={cx} y={cy + size * 0.95} fontSize={size * 0.8} className="num">{len(r.w, unit)} × {len(r.h, unit)}</text>}
            </g>
          );
        })}
        {drawing.yard.filter((f) => f.kind !== "lift" && (f.floor ?? 0) === floor).map((f) => {                                                   // what stands in the middle of something else is named above it
          const [x, y, w, h] = f.rect, holds = drawing.yard.some((q) => q.within === f.id), size = Math.min(0.2, Math.max(0.13, (w * 1.6) / (f.name.length * 0.6)));
          return <text key={f.id} className="yard-name" x={x + w / 2} y={f.within ? Y(y + h) - 0.06 : holds || ["statue", "swing", "bench", "tulsi", "lamp", "well"].includes(f.kind) ? Y(y) + size * 1.05 : Y(y + h / 2) + size * 0.35} fontSize={size}>{f.name}</text>;
        })}
        {sheet === "plan" && fit?.items.filter((i) => i.floor === floor && i.named).map((i) => {                 // a block says nothing without its name
          const [x, y, w, h] = i.rect;
          return <text key={i.id} className="yard-name" x={x + w / 2} y={Y(y + h / 2) + 0.05} fontSize={Math.min(0.16, Math.max(0.1, (w * 1.5) / i.name.length))}>{i.name}</text>;
        })}
        {decks.filter((k) => Math.min(k.w, k.h) >= 1).map((k, i) => {
          const cx = k.x + k.w / 2, cy = Y(k.y + k.h / 2), turn = k.h > 1.6 * k.w, size = Math.min(0.26, Math.max(k.w, k.h) / 9);
          return <g key={i} className="label" transform={turn ? `rotate(-90 ${cx} ${cy})` : undefined}><text x={cx} y={cy - size * 0.15} fontSize={size}>{t(k.door ? "deck" : "plainRoof")}</text><text x={cx} y={cy + size * 0.95} fontSize={size * 0.8} className="num">{len(k.w, unit)} × {len(k.h, unit)}</text></g>;
        })}
        {top && drawing.terrace_label && <g className="label"><text x={drawing.terrace_label[0]} y={Y(drawing.terrace_label[1])} fontSize={0.3}>{t("terrace")}</text><text x={drawing.terrace_label[0]} y={Y(drawing.terrace_label[1]) + 0.34} fontSize={0.22} className="num">{len(top.w, unit)} × {len(top.h, unit)}</text></g>}
        {foot && dim(foot[0], off(0.75), foot[0] + foot[2], off(0.75), len(foot[2], unit))}
        {foot && dim(offX(0.75), Y(foot[1]), offX(0.75), Y(foot[1] + foot[3]), len(foot[3], unit))}
        {dim(0, off(1.6), W, off(1.6), len(W, unit))}
        {dim(offX(1.6), Y(0), offX(1.6), 0, len(H, unit))}
        <g className="north" transform={`translate(${W + 1.7} ${-1.6})`}><path d="M0 -.6L.28 .35L0 .15L-.28 .35Z" /><text y=".85">N</text></g>
      </svg>
      {board && <Switches left={(fit?.boards.find((b) => b.id === board)?.x ?? 0) > plan.plot.width_m / 2} view={view} id={board} on={on} power={(id, state) => turnOn(id, state ?? !on[id])} close={() => setBoard(null)} />}
      <div className="zoom">
        <button onClick={() => zoom(0.8)} aria-label={t("zoomIn")}>+</button><button onClick={() => zoom(1.25)} aria-label={t("zoomOut")}>−</button><button onClick={() => setBox(full)}>{t("fit")}</button>
      </div>
    </div>
  );
}
