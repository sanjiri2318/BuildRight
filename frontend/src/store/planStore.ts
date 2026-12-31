import { create } from "zustand";
import { api, ApiError, session } from "../api/client";
import type { Lang, Message, Operation, View } from "../api/types";
import { say } from "../i18n";

type Page = { name: "login" } | { name: "projects" } | { name: "editor"; id: string } | { name: "rules" };
interface State {
  page: Page; lang: Lang; unit: "ft" | "m"; view: View | null; messages: Message[]; selected: string | null; floor: number;
  busy: boolean; error: string | null; drawing: boolean; on: Record<string, boolean>; fanSpeed: Record<string, number>;
  turnOn: (id: string, state: boolean) => void; setFanSpeed: (id: string, n: number) => void;
  go: (p: Page) => void; setLang: (l: Lang) => void; setUnit: (u: "ft" | "m") => void; select: (id: string | null) => void; setFloor: (f: number) => void;
  fail: (e: unknown) => void; clearError: () => void; load: (id: string) => Promise<void>; show: (v: View) => void;
  chat: (text: string) => Promise<void>; operate: (...ops: Operation[]) => Promise<void>; step: (d: "undo" | "redo") => Promise<void>;
}

function fromHash(): Page {
  if (location.hash === "#/rules") return { name: "rules" };
  if (!session.active) return { name: "login" };
  const m = location.hash.match(/^#\/project\/([\w-]+)$/);
  return m ? { name: "editor", id: m[1] } : { name: "projects" };
}
const toHash = (p: Page) => (p.name === "editor" ? `#/project/${p.id}` : p.name === "rules" ? "#/rules" : "#/");
const start = (localStorage.getItem("br_lang") as Lang | null) ?? (navigator.language.startsWith("ta") ? "ta" : "en");
document.documentElement.lang = start;

export const useStore = create<State>((set, get) => {
  const run = async (job: (id: string) => Promise<void>) => {
    const id = get().view?.project_id;
    if (!id || get().busy) return;
    set({ busy: true, error: null });
    try { await job(id); } catch (e) { get().fail(e); } finally { set({ busy: false }); }
  };
  return {
    page: fromHash(), lang: start, unit: localStorage.getItem("br_unit") === "m" ? "m" : "ft", view: null, messages: [], selected: null, floor: 0, busy: false, error: null, drawing: false, on: {}, fanSpeed: {},
    turnOn: (id, state) => set((s) => ({ on: { ...s.on, [id]: state } })),
    setFanSpeed: (id, n) => set((s) => ({ fanSpeed: { ...s.fanSpeed, [id]: n } })),
    go: (page) => { if (location.hash !== toHash(page)) location.hash = toHash(page); set({ page, error: null }); },
    setLang: (lang) => {
      localStorage.setItem("br_lang", lang);
      document.documentElement.lang = lang;
      set({ lang });
      if (session.active) api.language(lang).catch(() => {});
      const v = get().view;
      if (v && get().page.name === "editor") api.open(v.project_id, lang).then((x) => get().show(x)).catch(get().fail);
    },
    setUnit: (unit) => { localStorage.setItem("br_unit", unit); set({ unit }); },
    select: (selected) => set({ selected }),
    setFloor: (floor) => set({ floor, selected: null }),
    fail: (e) => {
      const m = e instanceof ApiError ? e.message : "server";
      set({ error: say(get().lang, m) });
      if (!(e instanceof ApiError)) console.error(e);
    },
    clearError: () => set({ error: null }),
    show: (view) => set((s) => {
      const ids = new Set([...view.plan.rooms, ...view.plan.doors, ...view.plan.windows, ...(view.interior?.items ?? []), ...view.drawing.yard].map((x) => x.id));
      return { view, selected: s.selected && ids.has(s.selected) ? s.selected : null, floor: Math.min(s.floor, view.plan.floors - (view.plan.terrace ? 0 : 1)) };
    }),
    load: async (id) => {
      set({ view: null, messages: [], selected: null, floor: 0, drawing: false, on: {}, fanSpeed: {} });
      try { const v = await api.open(id, get().lang); set({ messages: v.messages }); get().show(v); } catch (e) { get().fail(e); }
    },
    chat: (text) => run(async (id) => {
      set((s) => ({ messages: [...s.messages, { role: "user", text }] }));
      try {
        const v = await api.chat(id, text, get().selected, get().lang);
        set((s) => ({ messages: [...s.messages, { role: "ai", text: v.reply }] }));
        const before = get().view?.plan;
        get().show(v);
        if (before?.rooms.length && v.plan.floors > before.floors) set({ floor: v.plan.floors - 1 });
      } catch (e) {
        set((s) => ({ messages: s.messages.slice(0, -1) }));
        throw e;
      }
    }),
    operate: (...ops) => run(async (id) => get().show(await api.operate(id, ops, get().lang))),
    step: (d) => run(async (id) => get().show(await api.step(id, d, get().lang))),
  };
});

window.addEventListener("hashchange", () => useStore.setState({ page: fromHash(), error: null }));
session.onLogout(() => useStore.setState({ page: { name: "login" }, view: null }));
