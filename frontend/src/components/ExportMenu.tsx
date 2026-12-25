import { useEffect, useRef, useState } from "react";
import { api, type Format } from "../api/client";
import type { View } from "../api/types";
import { useT } from "../i18n";
import { useStore } from "../store/planStore";

export function ExportMenu({ view }: { view: View }) {
  const t = useT();
  const { fail, lang } = useStore();
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!open) return;
    const off = (e: Event) => { if (e instanceof KeyboardEvent ? e.key === "Escape" : !box.current?.contains(e.target as Node)) setOpen(false); };
    addEventListener("pointerdown", off); addEventListener("keydown", off);
    return () => { removeEventListener("pointerdown", off); removeEventListener("keydown", off); };
  }, [open]);
  const get = async (f: Format) => {
    setBusy(true); setOpen(false);
    try { await api.download(view.project_id, f, view.name, lang); } catch (e) { fail(e); } finally { setBusy(false); }
  };
  return (
    <div className="menu" ref={box}>
      <button className="on-dark" disabled={busy} aria-expanded={open} onClick={() => setOpen(!open)}>{t("download")}</button>
      {open && <div className="menu-list">{(["pdf", "csv", "dxf", "png"] as const).map((f) => <button key={f} onClick={() => get(f)}>{t(f)}</button>)}</div>}
    </div>
  );
}
