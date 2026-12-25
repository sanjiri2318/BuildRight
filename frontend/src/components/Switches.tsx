import type { Item, View } from "../api/types";
import { roomName, useT } from "../i18n";
import { useStore } from "../store/planStore";

/** Points that give light. */
export const LIGHTS = new Set(["light", "downlight", "cove", "wall_light", "porch"]);

/** The light, fan or lamp that a key on a switchboard works. A key by the bed without one works the lamp beside it. */
export function worked(view: View, board: string, key: number): string {
  const b = view.interior!.boards.find((x) => x.id === board)!, point = b.keys[key]?.[1];
  if (point) return point;
  if (b.kind === "bedside" && b.keys[key]?.[0] === "switch") {
    const away = (i: Item) => Math.hypot(i.rect[0] + i.rect[2] / 2 - b.x, i.rect[1] + i.rect[3] / 2 - b.y);
    const lamp = view.interior!.items.filter((i) => i.kind === "bedside" && i.room === b.room).sort((x, y) => away(x) - away(y))[0];
    if (lamp && away(lamp) < 0.8) return `lamp:${lamp.id}`;
  }
  return `key:${board}:${key}`;
}

/** The switches of one board, with their names and a fan speed knob. */
export function Switches({ view, id, on, power, close, left, numbers }: { numbers?: boolean; view: View; id: string; on: Record<string, boolean>; power: (id: string, state?: boolean) => void; close: () => void; left?: boolean }) {
  const t = useT(), { fanSpeed, setFanSpeed, lang } = useStore(), b = view.interior?.boards.find((x) => x.id === id), room = view.plan.rooms.find((r) => r.id === b?.room);
  if (!b) return null;
  // two fans on one board are Ceiling fan 1 and 2
  const names = b.keys.map(([kind, point], k) => { const to = worked(view, id, k), p = view.interior!.points.find((x) => x.id === (point ?? to)); return kind === "socket" || kind === "regulator" ? "" : `${p?.name ?? t(to.startsWith("lamp:") ? "lamp" : "boardSocket")}${p?.use ? `, ${p.use}` : ""}`; });
  const called = (k: number) => (names.filter((n) => n === names[k]).length > 1 ? `${names[k]} ${names.slice(0, k + 1).filter((n) => n === names[k]).length}` : names[k]);
  return (
    <div className={`walk-panel${left ? " left" : ""}`}><header><h3>{room && roomName(view.plan, room, lang)}: {b.name}</h3><button className="icon" aria-label={t("close")} onClick={close}>×</button></header>
      {b.keys.map(([kind], k) => {
        const to = worked(view, id, k);
        if (kind === "socket") return null;
        if (kind === "regulator") return <label key={k} className="walk-speed">{t("fanSpeed")}<input type="range" min={1} max={5} value={fanSpeed[to] ?? 3} onChange={(e) => setFanSpeed(to, Number(e.target.value))} /><b>{fanSpeed[to] ?? 3}</b></label>;
        return <button key={k} role="switch" aria-checked={!!on[to]} className="walk-switch" onClick={() => power(to)}><span>{numbers && <kbd>{b.keys.slice(0, k + 1).filter(([q]) => q !== "socket" && q !== "regulator").length}</kbd>}{called(k)}</span><i /></button>;
      })}
      {numbers && b.keys.length > 0 && <p>{t("numbersPanel")} {t("escPanel")}</p>}
      {!b.keys.length && <p>{t("panelNote")}</p>}
    </div>
  );
}

