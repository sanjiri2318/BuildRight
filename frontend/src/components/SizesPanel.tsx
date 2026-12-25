import type { ReactNode } from "react";
import type { View } from "../api/types";
import { feet, mm, roomName, useT } from "../i18n";
import { useStore } from "../store/planStore";

export function Table({ head, rows }: { head: string[]; rows: ReactNode[][] }) {
  return (
    <div className="scroll"><table>
      <thead><tr>{head.map((h) => <th key={h}>{h}</th>)}</tr></thead>
      <tbody>{rows.map((r, i) => <tr key={i}>{r.map((c, j) => <td key={j}>{c}</td>)}</tr>)}</tbody>
    </table></div>
  );
}

/** Every measurement in the drawing, to the millimetre. */
export function SizesPanel({ view }: { view: View }) {
  const { lang, floor, select } = useStore();
  const t = useT();
  const { plan, areas, drawing } = view;
  const rooms = plan.rooms.filter((r) => r.floor === floor), ids = new Set(rooms.map((r) => r.id));
  const name = (id: string) => roomName(plan, plan.rooms.find((r) => r.id === id)!, lang);
  const pick = (id: string, text: string) => <button className="link" onClick={() => select(id)}>{text}</button>;
  const level = (f: number) => (f === 0 ? t("ground") : `${t("floor")} ${f}`);
  return (
    <div>
      <p className="note">{t("plotArea")} {areas.plot.toFixed(2)} sq m ({Math.round(areas.plot * 10.7639)} sq ft). {t("builtArea")} {areas.built.toFixed(2)} sq m ({Math.round(areas.built * 10.7639)} sq ft).</p>
      <h2>{t("roomsTitle")}</h2>
      <Table head={[t("room"), t("size"), "mm", `${t("area")} (sq m)`]} rows={rooms.map((r) => [pick(r.id, roomName(plan, r, lang)), `${feet(r.w)} × ${feet(r.h)}`, `${mm(r.w)} × ${mm(r.h)}`, (r.w * r.h).toFixed(2)])} />
      <h2>{t("pillarsTitle")}</h2>
      <Table head={["", t("size") + " (mm)", t("centre") + " (mm)", t("runsTo")]} rows={plan.columns.filter((c) => c.top_floor >= floor).map((c) => [c.id, `${mm(c.w)} × ${mm(c.h)}`, `${mm(c.x + c.w / 2)}, ${mm(c.y + c.h / 2)}`, level(c.top_floor)])} />
      <p className="note">{t("pillarNote")}</p>
      <h2>{t("doorsTitle")}</h2>
      <Table head={[t("room"), `${t("width")} × ${t("height")} (mm)`, t("opens")]} rows={plan.doors.filter((d) => ids.has(d.room)).map((d) => [pick(d.id, name(d.room) + (d.kind === "gate" ? ` (${t("carOpening")})` : d.to ? ` / ${name(d.to)}` : "")), `${mm(d.width)} × ${mm(d.height)}`, d.kind === "gate" ? "" : t(d.swing === "in" ? "inside" : "outside")])} />
      <h2>{t("windowsTitle")}</h2>
      <Table head={[t("room"), `${t("width")} × ${t("height")} (mm)`, `${t("sill")} (mm)`]} rows={plan.windows.filter((w) => ids.has(w.room)).map((w) => [pick(w.id, name(w.room)), `${mm(w.width)} × ${mm(w.height)}`, mm(w.sill)])} />
      <h2>{t("wallsTitle")}</h2>
      <dl className="facts"><dt>{t("outerWall")}</dt><dd>230 mm</dd><dt>{t("innerWall")}</dt><dd>115 mm</dd><dt>{t("floorHeight")}</dt><dd>{mm(drawing.floor_height)} mm</dd></dl>
    </div>
  );
}
