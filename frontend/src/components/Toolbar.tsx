import { useState } from "react";
import type { RoomType, Side, View } from "../api/types";
import { kindName, len, roomName, useT } from "../i18n";
import { useStore } from "../store/planStore";
import { Pick } from "./FittingsPanel";

const KINDS: RoomType[] = ["hall", "bedroom", "kitchen", "dining", "bathroom", "pooja", "parking"];

const SIDES: [Side, "north" | "east" | "south" | "west"][] = [["N", "north"], ["E", "east"], ["S", "south"], ["W", "west"]];

/** Direct editing. It works without the chat. */
export function Toolbar({ view, openFittings }: { view: View; openFittings: () => void }) {
  const { selected, operate, busy, floor, lang, unit, select } = useStore();
  const t = useT();
  const [size, setSize] = useState<{ id: string; w: string; h: string } | null>(null);
  const { plan } = view;
  const room = plan.rooms.find((r) => r.id === selected);
  const door = plan.doors.find((d) => d.id === selected);
  const win = plan.windows.find((w) => w.id === selected);
  const k = unit === "ft" ? 0.3048 : 1;
  const item = view.interior?.items.find((i) => i.id === selected);
  const thing = view.drawing.yard.find((f) => f.id === selected);
  if (thing) return (
    <div className="tools">
      <strong>{thing.name}</strong><span className="num">{Math.round(thing.rect[2] * 1000)} × {Math.round(thing.rect[3] * 1000)} mm</span>
      <button className="danger" disabled={busy} onClick={() => operate({ op: "remove_feature", params: { target: thing.id } })}>{t("remove")}</button>
      <button className="quiet" onClick={() => select(null)}>{t("close")}</button>
    </div>
  );
  if (item) {
    const r = plan.rooms.find((q) => q.id === item.room)!;
    const choices = view.interior!.choices[item.room].filter((c) => c.part === item.kind || (item.kind === "counter" && c.part === "cabinets"));
    return (
      <div className="tools">
        <strong>{item.name}: {roomName(plan, r, lang)}</strong><span className="num">{Math.round(item.w * 1000)} × {Math.round(item.d * 1000)} mm</span>
        {choices.map((c) => <Pick key={c.part} choice={c} room={item.room} />)}
        {item.movable && <span className="walls"><span>{t("moveTo")}</span>{SIDES.map(([s, k]) => <button key={s} disabled={busy} aria-pressed={item.wall === s} onClick={() => operate({ op: "place_item", params: { item: item.id, wall: s } })}>{t(k)}</button>)}</span>}
        <button className="danger" disabled={busy} onClick={() => operate({ op: "remove_item", params: { item: item.id } })}>{t("remove")}</button>
        <button className="quiet" onClick={() => select(null)}>{t("close")}</button>
      </div>
    );
  }
  if (door || win) {
    const o = (door ?? win)!, r = plan.rooms.find((q) => q.id === o.room)!;
    return (
      <div className="tools">
        <strong>{t(door ? (door.kind === "gate" ? "carOpening" : door.kind === "open" ? "openWay" : door.kind === "glass" ? "glassDoor" : "doorsTitle") : "windowsTitle")}: {roomName(plan, r, lang)}</strong><span className="num">{Math.round(o.width * 1000)} × {Math.round(o.height * 1000)} mm</span>
        {door?.kind === "door" && <>
          <button disabled={busy} onClick={() => operate({ op: "set_door_swing", params: { door: door.id, hinge: door.hinge === "left" ? "right" : "left" } })}>{t("flipHinge")}</button>
          <span className="walls"><span>{t("opens")}</span>{(["in", "out"] as const).map((s) => <button key={s} disabled={busy} aria-pressed={door.swing === s} onClick={() => door.swing !== s && operate({ op: "set_door_swing", params: { door: door.id, swing: s } })}>{t(s === "in" ? "inside" : "outside")}</button>)}</span>
        </>}
        <button className="quiet" onClick={() => select(null)}>{t("close")}</button>
      </div>
    );
  }
  if (room) {
    const grow = (d: number) => operate({ op: "resize_room", params: { target: room.id, delta: d, unit: "ft" } });
    const open = size?.id === room.id;
    return (
      <div className="tools">
        <strong>{roomName(plan, room, lang)}</strong><span className="num">{len(room.w, unit)} × {len(room.h, unit)}</span>
        {!room.auto && room.type !== "stair" && <>
          <button disabled={busy} onClick={() => grow(1)}>{t("bigger")}</button><button disabled={busy} onClick={() => grow(-1)}>{t("smaller")}</button>
          {open ? (
            <form className="size" onSubmit={(e) => { e.preventDefault(); operate({ op: "resize_room", params: { target: room.id, w: Number(size.w), h: Number(size.h), unit } }); setSize(null); }}>
              <input type="number" step="any" min="1" required aria-label={t("eastWest")} value={size.w} onChange={(e) => setSize({ ...size, w: e.target.value })} />×
              <input type="number" step="any" min="1" required aria-label={t("northSouth")} value={size.h} onChange={(e) => setSize({ ...size, h: e.target.value })} />{t(unit === "ft" ? "feet" : "metres")}
              <button className="primary" disabled={busy}>{t("apply")}</button>
            </form>
          ) : <button disabled={busy} onClick={() => setSize({ id: room.id, w: (room.w / k).toFixed(2), h: (room.h / k).toFixed(2) })}>{t("setSize")}</button>}
        </>}
        {view.interior && <button onClick={openFittings}>{t("roomFittings")}</button>}
        {!room.auto && <button disabled={busy} className="danger" onClick={() => operate({ op: "remove_room", params: { target: room.id } })}>{t("remove")}</button>}
        <button className="quiet" onClick={() => select(null)}>{t("close")}</button>
      </div>
    );
  }
  if (floor === plan.floors && plan.terrace) return (
    <div className="tools">
      <span className="tools-label">{t(plan.terrace.stairs === "none" ? "stairsNone" : "stairsTo")}</span>
      <span className="walls">{(["inside", "outside"] as const).map((k) => <button key={k} disabled={busy} aria-pressed={plan.terrace!.stairs === k} onClick={() => operate({ op: "set_terrace_stairs", params: { place: k } })}>{t(k === "inside" ? "stairsIn" : "stairsOut")}</button>)}</span>
    </div>
  );
  return (
    <div className="tools">
      <span className="tools-label">{t("addRoom")}</span>
      {KINDS.filter((x) => floor === 0 || x !== "parking").map((x) => <button key={x} disabled={busy} onClick={() => operate({ op: "add_room", params: { type: x, floor } })}>{kindName(x, lang)}</button>)}
      {plan.floors < 3 && floor === plan.floors - 1 && <button disabled={busy} onClick={async () => { await operate({ op: "set_floors", params: { floors: plan.floors + 1 } }); }}>+ {t("floor")} {plan.floors}</button>}
      {plan.rooms.length > 0 && <button className="another" disabled={busy} title={t("anotherWhy")} onClick={() => operate({ op: "new_design", params: {} })}>{t("another")}</button>}
    </div>
  );
}
