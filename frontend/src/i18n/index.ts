import type { Lang, Plan, Room, RoomType } from "../api/types";
import { useStore } from "../store/planStore";
import en from "./en.json";
import ta from "./ta.json";

export type Key = keyof typeof en;
const TEXT: Record<Lang, Record<Key, string>> = { en, ta };
const ROOMS: Record<Lang, Record<RoomType, string>> = {
  en: { hall: "Hall", bedroom: "Bedroom", kitchen: "Kitchen", dining: "Dining", bathroom: "Bathroom", parking: "Parking", pooja: "Pooja", stair: "Stairs", passage: "Passage" },
  ta: { hall: "ஹால்", bedroom: "படுக்கையறை", kitchen: "சமையலறை", dining: "உணவறை", bathroom: "குளியலறை", parking: "கார் நிறுத்தம்", pooja: "பூஜை அறை", stair: "மாடிப்படி", passage: "நடைபாதை" },
};

export const say = (lang: Lang, k: string) => TEXT[lang][k as Key] ?? k;
export function useT() {
  const lang = useStore((s) => s.lang);
  return (k: Key) => TEXT[lang][k];
}
export const kindName = (t: RoomType, lang: Lang) => ROOMS[lang][t];
export function roomName(plan: Plan, r: Room, lang: Lang): string {
  if (r.label) return r.label;
  if (r.id === "stair_roof") return lang === "en" ? "Stair room" : "படி அறை";
  const same = plan.rooms.filter((q) => q.type === r.type).length;
  return ROOMS[lang][r.type] + (same > 1 && !r.auto ? ` ${r.id.split("_")[1]}` : "");
}

/** Feet and inches to the nearest half inch, the same rounding the server uses. */
export function feet(m: number): string {
  const half = Math.round((m / 0.3048) * 24);
  const rest = half % 24;
  return `${Math.floor(half / 24)}'${Math.floor(rest / 2)}${rest % 2 ? "½" : ""}"`;
}
export const mm = (m: number) => Math.round(m * 1000).toString();
export const len = (m: number, unit: "ft" | "m") => (unit === "ft" ? feet(m) : `${m.toFixed(3)} m`);
