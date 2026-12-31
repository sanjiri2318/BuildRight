import { type CSSProperties, useEffect, useRef, useState } from "react";
import type { Choice, PaintSet, View } from "../api/types";
import { type Key, roomName, useT } from "../i18n";
import { useStore } from "../store/planStore";

const PARTS = ["outer", "second", "trim", "inside", "accent"] as const;
type Colours = Pick<PaintSet, (typeof PARTS)[number]>;

/** A small house front in one colour set. */
function Swatch({ set }: { set: Colours }) {
  return (
    <svg viewBox="0 0 60 40" preserveAspectRatio="xMidYMid slice" className="swatch" aria-hidden="true">
      <rect width="60" height="40" fill="#cfe3ee" /><rect y="35" width="60" height="5" fill="#9db07c" />
      <rect x="6" y="8" width="48" height="28" fill={set.outer} /><rect x="4" y="6" width="52" height="3" fill={set.trim} /><rect x="24" y="9" width="13" height="27" fill={set.second} /><rect x="27" y="20" width="7" height="16" fill="#5d3a20" />
      <rect x="10" y="17" width="10" height="10" fill={set.inside} stroke={set.trim} strokeWidth="1.4" /><rect x="41" y="17" width="10" height="10" fill={set.accent} stroke={set.trim} strokeWidth="1.4" />
    </svg>
  );
}

/** Colour sets to try with one click. */
export function PaintSets({ view, row }: { view: View; row?: boolean }) {
  const { operate, busy } = useStore(), t = useT(), fit = view.interior;
  if (!fit) return null;
  return (
    <div className={row ? "paints row" : "paints"} role="group" aria-label={t("colourSets")}>
      {fit.paints.map((p) => (
        <button key={p.id} aria-pressed={fit.finish.paint === p.id} disabled={busy} title={p.why} onClick={() => fit.finish.paint !== p.id && operate({ op: "set_finish", params: { paint: p.id } })}><Swatch set={p} /><span>{p.name}</span></button>
      ))}
    </div>
  );
}

function Colour({ label, value, own, commit, clear }: { label: string; value: string; own?: boolean; commit: (c: string) => void; clear?: () => void }) {
  const t = useT(), ref = useRef<HTMLInputElement>(null), done = useRef(commit);
  done.current = commit;
  // the browser sends "change" once, when the colour box is closed
  useEffect(() => { const el = ref.current!, f = () => done.current(el.value); el.addEventListener("change", f); return () => el.removeEventListener("change", f); }, []);
  useEffect(() => { ref.current!.value = value; }, [value]);
  return <span className="colour"><label><input ref={ref} type="color" defaultValue={value} /><span>{label}</span></label>{own && clear && <button className="link" onClick={clear}>{t("asHouse")}</button>}</span>;
}

type Hsl = [number, number, number];
function toHsl(hex: string): Hsl {
  const [r, g, b] = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255), max = Math.max(r, g, b), min = Math.min(r, g, b), l = (max + min) / 2, d = max - min;
  if (!d) return [0, 0, l];
  return [(max === r ? ((g - b) / d + 6) % 6 : max === g ? (b - r) / d + 2 : (r - g) / d + 4) * 60, d / (1 - Math.abs(2 * l - 1)), l];
}
function toHex([h, s, l]: Hsl): string {
  const f = (n: number) => { const k = (n + h / 30) % 12, a = s * Math.min(l, 1 - l); return Math.round(255 * (l - a * Math.max(-1, Math.min(k - 3, 9 - k, 1)))).toString(16).padStart(2, "0"); };
  return `#${f(0)}${f(8)}${f(4)}`;
}
/** Three sets round one colour, by the usual rules of the colour wheel: shades of it, the colour across from it, and its neighbours with wood brown. */
function matching(hex: string): { key: Key; set: Colours }[] {
  const [h, s0, l0] = toHsl(hex), s = Math.min(0.6, Math.max(0.12, s0)), strong: Hsl = [h, s, Math.min(0.5, Math.max(0.26, l0))], across = (h + 180) % 360, side = (h + 32) % 360;
  return [
    { key: "matchShades", set: { outer: toHex([h, s * 0.5, 0.92]), second: toHex(strong), trim: toHex([h, s * 0.6, 0.2]), inside: toHex([h, s * 0.35, 0.965]), accent: toHex([h, s * 0.6, 0.76]) } },
    { key: "matchAcross", set: { outer: "#f5f3ec", second: toHex(strong), trim: toHex([across, s * 0.75, 0.42]), inside: toHex([across, 0.2, 0.965]), accent: toHex([across, s * 0.7, 0.78]) } },
    { key: "matchWarm", set: { outer: toHex([side, 0.42, 0.9]), second: toHex(strong), trim: "#6b4a32", inside: toHex([side, 0.35, 0.96]), accent: toHex([side, 0.45, 0.72]) } },
  ];
}

const TILE = "linear-gradient(90deg,#0003 1px,#0000 1px) 0 0/50% 100%,linear-gradient(#0003 1px,#0000 1px) 0 0/100% 50%,";
/** What a choice looks like, drawn small. */
const LOOK: Record<string, string> = {
  "floor:vitrified": `${TILE}#ebe3d5`, "floor:marble": `linear-gradient(115deg,#0000 38%,#b9b5ae 41%,#0000 46%,#0000 66%,#cfcbc4 69%,#0000 73%),#f4f2ed`, "floor:granite": "radial-gradient(#111 22%,#0000 26%) 0 0/5px 5px,radial-gradient(#aaa 18%,#0000 22%) 3px 2px/7px 7px,#5b5a5c",
  "floor:wood": "linear-gradient(#0004 1px,#0000 1px) 0 0/100% 33%,linear-gradient(90deg,#8d6038,#b98a58,#9b6d42)", "floor:terracotta": `${TILE}#b9674a`, "floor:athangudi": "radial-gradient(#7a2417 28%,#0000 32%),radial-gradient(circle at 0 0,#21433f 24%,#0000 27%),radial-gradient(circle at 100% 0,#21433f 24%,#0000 27%),radial-gradient(circle at 0 100%,#21433f 24%,#0000 27%),radial-gradient(circle at 100% 100%,#21433f 24%,#0000 27%),radial-gradient(#c98f3a 42%,#0000 46%),#ecdfc4",
  "floor:checks": "repeating-conic-gradient(#26282a 0 25%,#f3f1eb 0 50%) 0 0/50% 50%", "floor:stone": `${TILE}#7f8c80`, "floor:antiskid": `radial-gradient(#8d999b 20%,#0000 24%) 0 0/6px 6px,#d2d9da`, "floor:paver": "linear-gradient(90deg,#0004 1px,#0000 1px) 0 0/33% 50%,linear-gradient(#0004 1px,#0000 1px) 0 0/100% 50%,#bdb4a6",
  "feature:none": "#fbf7ee", "feature:paint": "#d9c3a5", "feature:panels": "repeating-linear-gradient(90deg,#8a5c30 0 2px,#b5824c 2px 5px)", "feature:brick": "linear-gradient(90deg,#d8cbbb 1px,#0000 1px) 0 0/40% 34%,linear-gradient(#d8cbbb 1px,#0000 1px) 0 0/100% 17%,#b4603f", "feature:stone": "linear-gradient(90deg,#6d665d 1px,#0000 1px) 0 0/45% 50%,linear-gradient(#6d665d 1px,#0000 1px) 0 0/100% 25%,#aaa195",
  "feature:leaves": "radial-gradient(ellipse 22% 46% at 30% 50%,#6f8f6f 95%,#0000),radial-gradient(ellipse 22% 46% at 75% 50%,#86a684 95%,#0000),#dfe3cf", "feature:stripes": "repeating-linear-gradient(90deg,#d9c3a5 0 6px,#c2a988 6px 12px)", "feature:geometry": "linear-gradient(60deg,#0000 47%,#c9a35a 48% 52%,#0000 53%),linear-gradient(-60deg,#0000 47%,#c9a35a 48% 52%,#0000 53%),#d9c3a5",
  "walltiles:white": `${TILE}#f6f7f6`, "walltiles:marble": "linear-gradient(115deg,#0000 38%,#b9b5ae 41%,#0000 46%),#f1efea", "walltiles:subway": "linear-gradient(90deg,#0004 1px,#0000 1px) 0 0/50% 50%,linear-gradient(#0004 1px,#0000 1px) 0 0/100% 25%,#f5f5f1", "walltiles:mosaic": "linear-gradient(90deg,#fff9 1px,#0000 1px) 0 0/6px 6px,linear-gradient(#fff9 1px,#0000 1px) 0 0/6px 6px,linear-gradient(120deg,#4d8793,#9cc3c9,#5f97a3)", "walltiles:slate": `${TILE}#59626a`,
  "ceiling:plain": "#fdfcf8", "ceiling:border": "linear-gradient(#f3ead6,#f3ead6) center/56% 50% no-repeat,#cfc8b8", "ceiling:full": "radial-gradient(#ffd98a 14%,#0000 20%) 0 0/50% 50%,#eee9dd",
  "lights:full": "radial-gradient(#ffe9a8 20%,#ffcf5f55 50%,#0000 70%) 0 0/50% 100%,#4a4640", "lights:simple": "linear-gradient(#fff,#fff) center/70% 14% no-repeat,#77736a",
  "cladding:wood": "repeating-linear-gradient(90deg,#7d4d28 0 2px,#a56c3c 2px 6px)", "cladding:tiles": `${TILE}#8a7a68`, "cladding:ribs": "repeating-linear-gradient(90deg,#5d5347 0 2px,#93836f 2px 5px)", "cladding:none": "#f4f1ea",
  "railing:glass": "linear-gradient(#cfd6d8 12%,#0000 12% 82%,#e6e1d6 82%),linear-gradient(120deg,#bfe0e8,#e4f3f6)", "railing:steel": "repeating-linear-gradient(#8d999e 0 2px,#0000 2px 6px),#e8f0f2", "railing:jali": "linear-gradient(90deg,#8a5a34 2px,#0000 2px) 0 0/8px 8px,linear-gradient(#8a5a34 2px,#0000 2px) 0 0/8px 8px,#e8f0f2", "railing:wall": "linear-gradient(#454b4e 14%,#f4f1ea 14%)",
  "terrace:cool": `${TILE}#eceeeb`, "drive:paver": `${TILE}#c9c0ae`, "drive:concrete": "#b9b8b2",
};
const same: Record<string, string> = { "walltiles:athangudi": "floor:athangudi", "cladding:brick": "feature:brick", "cladding:stone": "feature:stone", "terrace:terracotta": "floor:terracotta", "terrace:athangudi": "floor:athangudi", "terrace:stone": "floor:stone", "drive:stone": "floor:stone", "drive:checks": "floor:checks" };

const HOUSES = ["modern", "traditional", "classic", "minimal", "tropical"] as const;
/** The character of the outside, drawn as a small house front in the colours of this house. */
function Front({ look, c }: { look: (typeof HOUSES)[number]; c: Colours }) {
  const box = (x: number, y: number, w: number, h: number, fill: string) => <rect x={x} y={y} width={w} height={h} fill={fill} />;
  return <svg viewBox="0 0 60 40" preserveAspectRatio="xMidYMid slice" className="swatch" aria-hidden="true">
    {box(0, 0, 60, 40, "#cfe3ee")}{box(0, 35, 60, 5, "#9db07c")}{box(8, 11, 44, 25, c.outer)}
    {look === "modern" && <>{box(24, 4, 12, 32, c.second)}{box(6, 9, 48, 2.4, c.trim)}</>}
    {look === "traditional" && <><path d="M3 14L12 4H48L57 14Z" fill="#a9502f" /><path d="M4 25H56L53 21H7Z" fill="#a9502f" />{[12, 21, 38, 47].map((x) => <rect key={x} x={x} y="25" width="1.8" height="11" fill="#6b4a32" />)}</>}
    {look === "classic" && <><path d="M18 11L30 3L42 11Z" fill={c.trim} />{box(6, 9.5, 48, 3, c.trim)}{[19, 25, 34, 40].map((x) => <rect key={x} x={x} y="12" width="2" height="24" fill="#fff" />)}</>}
    {look === "minimal" && box(3, 9, 54, 1.6, c.trim)}
    {look === "tropical" && <>{box(2, 8, 56, 3, "#8a5a30")}{[40, 42.5, 45, 47.5, 50].map((x) => <rect key={x} x={x} y="11" width="1.2" height="25" fill="#8a5a30" />)}<circle cx="6" cy="31" r="5" fill="#4f8436" /><circle cx="24" cy="12" r="2.4" fill="#5f9440" /><circle cx="29" cy="12.6" r="2.8" fill="#4f8436" /></>}
    {box(27, 25, 6, 11, "#5d3a20")}{box(12, 17, 8, 8, "#5f8fa3")}{look !== "tropical" && box(41, 17, 8, 8, "#5f8fa3")}
  </svg>;
}

/** The choices for one part as small pictures. */
function Tray({ choice, pick }: { choice: Choice; pick: (value: string) => void }) {
  const busy = useStore((s) => s.busy);
  return (
    <fieldset className="tray"><legend>{choice.name}</legend>
      {choice.options.map((o) => { const k = `${choice.part}:${o.value}`; return (
        <button key={o.value} disabled={busy} aria-pressed={choice.value === o.value} onClick={() => choice.value !== o.value && pick(o.value)}><i style={{ background: LOOK[same[k] ?? k] } as CSSProperties} /><span>{o.name}</span></button>); })}
    </fieldset>
  );
}

const LOOKS_OF_ROOM = ["floor", "feature", "walltiles", "ceiling", "lights"];

/** Colours, tiles, wall designs and outside finishes, for the whole house and for each room. */
export function ColoursPanel({ view }: { view: View }) {
  const { operate, busy, lang, selected, select, floor, setFloor } = useStore(), t = useT(), { plan, interior: fit } = view, [mine, setMine] = useState("#3f7f74");
  if (!fit) return <p className="note">{t("noFittings")}</p>;
  const { finish } = fit, set = (params: Record<string, unknown>) => operate({ op: "set_finish", params });
  const room = plan.rooms.find((r) => r.id === selected) ?? plan.rooms.find((r) => r.id === fit.items.find((i) => i.id === selected)?.room), rooms = plan.rooms.filter((r) => fit.choices[r.id]?.some((c) => c.part === "floor"));
  const every = Object.values(fit.choices).flat(), looks = room ? (fit.choices[room.id] ?? []).filter((c) => LOOKS_OF_ROOM.includes(c.part))
    : LOOKS_OF_ROOM.flatMap((part) => { const all = every.filter((c) => c.part === part); return all.length ? [{ ...all[0], value: all.every((c) => c.value === all[0].value) ? all[0].value : "" }] : []; });
  const go = (id: string) => { const r = plan.rooms.find((q) => q.id === id); if (r && r.floor !== floor) setFloor(r.floor); select(id || null); };
  const design = room && fit.choices[room.id]?.find((c) => c.part === "feature")?.value;
  return (
    <div className="colours">
      <h2>{t("lookTitle")}</h2>
      <div className="paints three" role="group" aria-label={t("lookTitle")}>{HOUSES.map((k) => <button key={k} disabled={busy} aria-pressed={(finish.look ?? "modern") === k} onClick={() => finish.look !== k && set({ look: k, ...(finish.paint !== "own" && { paint: finish.paint }) })}><Front look={k} c={finish} /><span>{t(`look_${k}`)}</span></button>)}</div>
      <h2>{t("colourSets")}</h2><p className="note">{t("colourSetsNote")}</p>
      <PaintSets view={view} />
      <h2>{t("ownColours")}</h2>
      <div className="own">{PARTS.map((k) => <Colour key={k} label={t(`colour_${k}`)} value={finish[k]} commit={(c) => set({ [k]: c })} />)}</div>
      <h2>{t("matchTitle")}</h2>
      <label className="match"><input type="color" value={mine} onChange={(e) => setMine(e.target.value)} /><span>{t("matchNote")}</span></label>
      <div className="paints three">{matching(mine).map(({ key, set: c }) => <button key={key} onClick={() => set({ ...c })}><Swatch set={c} /><span>{t(key)}</span></button>)}</div>
      <h2>{t("outsideTitle")}</h2>
      {fit.house.map((h) => <Tray key={h.part} choice={{ ...h, value: finish[h.part] }} pick={(v) => set({ [h.part]: v })} />)}
      <h2>{t("insideTitle")}</h2>
      <label className="pick"><span>{t("chooseFor")}</span>
        <select value={room?.id ?? ""} onChange={(e) => go(e.target.value)}><option value="">{t("wholeHouse")}</option>{rooms.map((r) => <option key={r.id} value={r.id}>{roomName(plan, r, lang)}</option>)}</select></label>
      {room && fit.choices[room.id] && <div className="own">
        <Colour label={t("wallColour")} value={room.style?.colour ?? finish.inside} own={!!room.style?.colour} commit={(c) => operate({ op: "set_colour", params: { room: room.id, colour: c } })} clear={() => operate({ op: "set_colour", params: { room: room.id } })} />
        {design && design !== "none" && <Colour label={t("designColour")} value={room.style?.feature_colour ?? finish.accent} own={!!room.style?.feature_colour} commit={(c) => operate({ op: "set_colour", params: { room: room.id, colour: c, wall: "feature" } })} clear={() => operate({ op: "set_colour", params: { room: room.id, wall: "feature" } })} />}
      </div>}
      {looks.map((c) => <Tray key={c.part} choice={c} pick={(v) => operate({ op: "set_style", params: { part: c.part, choice: v, ...(room && { room: room.id }) } })} />)}
      <p className="note">{t("coloursNote")}</p>
    </div>
  );
}
