import { useState } from "react";
import type { PlotInput, Side } from "../api/types";
import { useT, type Key } from "../i18n";
import { useStore } from "../store/planStore";

const SIDES: [Side, Key][] = [["N", "north"], ["E", "east"], ["S", "south"], ["W", "west"]];

export function PlotForm({ onSubmit, onCancel, busy }: { onSubmit: (name: string, p: PlotInput) => void; onCancel?: () => void; busy: boolean }) {
  const t = useT();
  const { unit, setUnit } = useStore();
  const [name, setName] = useState("");
  const [v, setV] = useState({ width: "30", depth: "40", road: "30" });
  const [side, setSide] = useState<Side>("N");
  const w = Number(v.width) || 0, d = Number(v.depth) || 0;
  const change = (u: "ft" | "m") => {
    if (u === unit) return;
    const k = u === "m" ? 0.3048 : 1 / 0.3048;
    setV(Object.fromEntries(Object.entries(v).map(([a, b]) => [a, String(Math.round(Number(b) * k * 100) / 100)])) as typeof v);
    setUnit(u);
  };
  const field = (k: keyof typeof v, label: Key) => (
    <label className="field"><span>{t(label)}</span>
      <span className="with-unit"><input type="number" inputMode="decimal" min="1" step="any" required value={v[k]} onChange={(e) => setV({ ...v, [k]: e.target.value })} /><i>{t(unit === "ft" ? "feet" : "metres")}</i></span>
    </label>
  );
  const scale = 92 / Math.max(w, d, 1);
  return (
    <form className="plot-form" onSubmit={(e) => { e.preventDefault(); onSubmit(name.trim() || t("defaultName"), { width: w, depth: d, road_width: Number(v.road), road_sides: [side], unit }); }}>
      <div className="plot-fields">
        <label className="field wide"><span>{t("projectName")}</span><input maxLength={80} placeholder={t("defaultName")} value={name} onChange={(e) => setName(e.target.value)} /></label>
        <div className="seg" role="group"><button type="button" aria-pressed={unit === "ft"} onClick={() => change("ft")}>{t("feet")}</button><button type="button" aria-pressed={unit === "m"} onClick={() => change("m")}>{t("metres")}</button></div>
        <div className="pair">{field("width", "eastWest")}{field("depth", "northSouth")}</div>
        <div className="pair">
          <label className="field"><span>{t("roadSide")}</span><select value={side} onChange={(e) => setSide(e.target.value as Side)}>{SIDES.map(([s, k]) => <option key={s} value={s}>{t(k)}</option>)}</select></label>
          {field("road", "roadWidth")}
        </div>
        <div className="actions"><button className="primary" disabled={busy}>{t("showZone")}</button>{onCancel && <button type="button" className="quiet" onClick={onCancel}>{t("cancel")}</button>}</div>
      </div>
      <svg className="plot-mini" viewBox="-70 -70 140 140" aria-hidden="true">
        <rect x={(-w * scale) / 2} y={(-d * scale) / 2} width={w * scale} height={d * scale} className="mini-plot" />
        <g transform={`rotate(${{ N: 0, E: 90, S: 180, W: 270 }[side]})`}>
          <rect x={-60} y={-(side === "N" || side === "S" ? d : w) * scale / 2 - 17} width={120} height={13} className="mini-road" />
          <text y={-(side === "N" || side === "S" ? d : w) * scale / 2 - 8} className="mini-text">{t("road")}</text>
        </g>
      </svg>
    </form>
  );
}
