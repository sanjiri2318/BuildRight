import type { Account, Lang, Message, Operation, PlotInput, ProjectRow, RuleInfo, View } from "./types";

const BASE = `${import.meta.env.VITE_API_URL ?? ""}/api/v1`;
let token = localStorage.getItem("br_token") ?? "";
let onLogout = () => {};

export class ApiError extends Error {
  constructor(message: string, public status: number) { super(message); }
}

export const session = {
  get active() { return token !== ""; },
  set(t: string) { token = t; if (t) localStorage.setItem("br_token", t); else localStorage.removeItem("br_token"); },
  onLogout(f: () => void) { onLogout = f; },
};

/** After an update a page that was open before it, or that a browser kept, does not know the new things. It loads itself again, once for each version. */
export function stale(now: string | null, scripts: string[]): boolean {
  const mine = scripts.map((s) => /\/assets\/(index-[\w-]+\.js)/.exec(s)?.[1]).find((s) => s);
  return !!now && !!mine && now !== mine;
}
function renew(r: Response) {
  const now = r.headers.get("X-App-Version");
  if (!stale(now, [...document.scripts].map((s) => s.src)) || sessionStorage.getItem("br_version") === now) return;
  sessionStorage.setItem("br_version", now!);
  location.reload();
}

async function raw(method: string, path: string, body?: unknown): Promise<Response> {
  let r: Response;
  try {
    r = await fetch(BASE + path, {
      method,
      headers: { ...(token && { Authorization: `Bearer ${token}` }), ...(body !== undefined && { "Content-Type": "application/json" }) },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new ApiError("offline", 0);
  }
  if (path.startsWith("/projects") && !path.includes("/export")) renew(r);   // not in the middle of a login or a download
  if (r.ok) return r;
  if (r.status === 401 && token) { session.set(""); onLogout(); }
  const d = await r.json().catch(() => ({}));
  const detail = Array.isArray(d.detail) ? d.detail.map((x: { msg: string }) => x.msg).join(". ") : d.detail;
  throw new ApiError(d.message ?? detail ?? "server", r.status);
}

async function call<T>(method: string, path: string, body?: unknown): Promise<T> {
  const r = await raw(method, path, body);
  return (r.status === 204 ? undefined : await r.json()) as T;
}

export type Format = "dxf" | "pdf" | "png" | "csv";
type Full = View & { messages: Message[] };

export const api = {
  signup: (email: string, password: string, language: Lang) => call<Account>("POST", "/auth/signup", { email, password, language }),
  login: (email: string, password: string) => call<Account>("POST", "/auth/login", { email, password }),
  language: (language: Lang) => call("PUT", "/auth/language", { language }),
  leave: (password: string) => call("POST", "/auth/delete-account", { password }),
  projects: () => call<ProjectRow[]>("GET", "/projects"),
  create: (name: string, plot: PlotInput, lang: Lang) => call<Full>("POST", `/projects?lang=${lang}`, { name, plot }),
  open: (id: string, lang: Lang) => call<Full>("GET", `/projects/${id}?lang=${lang}`),
  rename: (id: string, name: string) => call("PATCH", `/projects/${id}`, { name }),
  duplicate: (id: string) => call<{ id: string }>("POST", `/projects/${id}/duplicate`),
  remove: (id: string) => call("DELETE", `/projects/${id}`),
  chat: (id: string, text: string, selected: string | null, lang: Lang) => call<View & { reply: string }>("POST", `/projects/${id}/chat`, { text, selected, lang }),
  operate: (id: string, operations: Operation[], lang: Lang) => call<View>("POST", `/projects/${id}/operations?lang=${lang}`, { operations }),
  step: (id: string, dir: "undo" | "redo", lang: Lang) => call<View>("POST", `/projects/${id}/${dir}?lang=${lang}`),
  rules: (lang: Lang) => call<RuleInfo[]>("GET", `/rules/tn_2019?lang=${lang}`),
  async download(id: string, format: Format, name: string, lang: Lang) {
    const blob = await (await raw("GET", `/projects/${id}/export?format=${format}&lang=${lang}`)).blob();
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = `${name.replace(/[\\/:*?"<>|]+/g, " ").trim() || "plan"}.${format}`;
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 10_000);
  },
};
