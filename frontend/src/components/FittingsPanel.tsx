import { type ReactNode, useState } from "react";
import { api } from "../api/client";
import type { Choice, View } from "../api/types";
import { mm, roomName, useT } from "../i18n";
import { useStore } from "../store/planStore";
import { Table } from "./SizesPanel";

/** One choice, such as the toilet type. room: one room, or null for every room that has it. */
export function Pick({ choice, room }: { choice: Choice; room: string | null }) {
  const { operate, busy } = useStore();
  const t = useT();
  return (
    <label className="pick"><span>{choice.name}</span>
      <select disabled={busy} value={choice.value} onChange={(e) => operate({ op: "set_style", params: { part: choice.part, choice: e.target.value, ...(room && { room }) } })}>
        {!choice.value && <option value="" disabled>{t("mixed")}</option>}
        {choice.options.map((o) => <option key={o.value} value={o.value}>{o.name}</option>)}
      </select>
    </label>
  );
}

function Part({ title, open, children }: { title: string; open?: boolean; children: ReactNode }) {
  return <details className="part" open={open}><summary>{title}</summary>{children}</details>;
}

/** Furniture, switches, wiring, pipes, quantities and the list for the engineer. */
export function FittingsPanel({ view }: { view: View }) {
  const { lang, floor, selected, select, setFloor, operate, busy, fail } = useStore();
  const t = useT();
  const [saving, setSaving] = useState(false);
  const { plan, interior: fit } = view;
  if (!fit) return <p className="note">{t("noFittings")}</p>;
  const roomOf = (id: string | null) => plan.rooms.find((r) => r.id === id) ?? plan.rooms.find((r) => r.id === fit.items.find((i) => i.id === id)?.room);
  const name = (id: string) => { const r = plan.rooms.find((q) => q.id === id); return r ? roomName(plan, r, lang) : id; };
  const room = roomOf(selected), rooms = plan.rooms.filter((r) => fit.choices[r.id]?.length);
  const here = new Set(plan.rooms.filter((r) => r.floor === floor).map((r) => r.id));
  const whole = [...new Map(Object.values(fit.choices).flat().map((c) => [c.part, c])).values()].map((c) => {
    const values = new Set(Object.values(fit.choices).flat().filter((x) => x.part === c.part).map((x) => x.value));
    return { ...c, value: values.size === 1 ? c.value : "" };
  });
  const items = fit.items.filter((i) => (room ? i.room === room.id : here.has(i.room)));
  const go = (id: string) => { const r = plan.rooms.find((q) => q.id === id); if (r && r.floor !== floor) setFloor(r.floor); select(id || null); };
  const excel = async () => { setSaving(true); try { await api.download(view.project_id, "csv", view.name, lang); } catch (e) { fail(e); } finally { setSaving(false); } };
  const groups = [...new Set(fit.amounts.map((a) => a.group))];
  return (
    <div className="fittings">
      <label className="pick"><span>{t("chooseFor")}</span>
        <select value={room?.id ?? ""} onChange={(e) => go(e.target.value)}><option value="">{t("wholeHouse")}</option>{rooms.map((r) => <option key={r.id} value={r.id}>{roomName(plan, r, lang)}</option>)}</select>
      </label>
      {(room ? fit.choices[room.id] ?? [] : whole).map((c) => <Pick key={c.part} choice={c} room={room?.id ?? null} />)}
      {room && (fit.addable[room.id]?.length ?? 0) > 0 && <label className="pick"><span>{t("addItem")}</span>
        <select disabled={busy} value="" onChange={(e) => operate({ op: "add_item", params: { kind: e.target.value, room: room.id } })}><option value="" disabled>{t("chooseItem")}</option>{fit.addable[room.id].map((a) => <option key={a.kind} value={a.kind}>{a.name}</option>)}</select>
      </label>}
      {fit.notes.filter((n) => !room || n.room === room.id).map((n) => <p key={n.text} className="hint">{n.text}</p>)}
      <Part title={t("itemsTitle")} open>
        <Table head={[t("item"), t("sizeWDH")]} rows={items.map((i) => [
          <><button className="link" onClick={() => select(i.id)}>{i.name}</button>{!room && ` (${name(i.room)})`}{i.detail && <small>{i.detail}</small>}</>, `${mm(i.w)} × ${mm(i.d)} × ${mm(i.h)}`])} />
      </Part>
      <Part title={t("boardsTitle")}>
        <Table head={[t("room"), t("onIt")]} rows={fit.boards.filter((b) => (room ? b.at === room.id || b.room === room.id : here.has(b.at))).map((b) => [
          <>{name(b.room)}<small>{b.name}{b.at !== b.room && `, ${t("fixedIn")} ${name(b.at)}`}</small></>, b.holds.length ? <ul>{b.holds.map((h) => <li key={h.name}>{h.n} × {h.name}</li>)}</ul> : `${fit.circuits.filter((c) => c.floor === b.floor).length} × ${t("breaker")}`])} />
        <p className="note">{t("boardNote")}</p>
      </Part>
      <Part title={t("circuitsTitle")}>
        <Table head={[t("no"), t("forWhat"), t("points"), "W", t("wire")]} rows={fit.circuits.filter((c) => (room ? c.rooms.includes(room.id) : c.floor === floor)).map((c) => [c.id, <>{c.name}<small>{c.rooms.map(name).join(", ")}</small></>, c.points, c.watts, `${c.wire} mm²`])} />
        <dl className="facts"><dt>{t("load")}</dt><dd>{fit.load_kw.toFixed(1)} kW</dd></dl>
      </Part>
      <Part title={t("ceilingsTitle")}>
        <Table head={[t("room"), t("ceilingKind"), `${t("clearHeight")} (mm)`]} rows={fit.ceilings.filter((c) => (room ? c.room === room.id : here.has(c.room))).map((c) => [name(c.room), c.name, mm(c.clear)])} />
      </Part>
      <Part title={t("amountsTitle")}>
        <p className="note">{t("amountsNote")}</p>
        <button className="primary" disabled={saving} onClick={excel}>{t("csv")}</button>
        {groups.map((g) => <div key={g}><h2>{fit.groups[g]}</h2><Table head={[t("item"), t("amount")]} rows={fit.amounts.filter((a) => a.group === g).map((a) => [a.name, `${a.amount} ${a.unit}`])} /></div>)}
        <dl className="facts"><dt>{t("tank")}</dt><dd>{fit.tank_litres} L</dd><dt>{t("people")}</dt><dd>{fit.people}</dd></dl>
      </Part>
      <Part title={t("askTitle")}>
        <p className="note">{t("askNote")}</p>
        <ul className="ask">{fit.ask.map((a) => <li key={a.text}><b>{a.who}</b>{a.text}</li>)}</ul>
      </Part>
    </div>
  );
}
