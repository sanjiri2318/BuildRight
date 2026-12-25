import { useCallback, useEffect, useState } from "react";
import { api, session } from "../api/client";
import type { PlotInput, ProjectRow } from "../api/types";
import { Disclaimer, Header } from "../components/Header";
import { PlotForm } from "../components/PlotForm";
import { len, useT } from "../i18n";
import { useStore } from "../store/planStore";

export default function Projects() {
  const t = useT();
  const { lang, unit, go, fail } = useStore();
  const [rows, setRows] = useState<ProjectRow[] | null>(null);
  const [making, setMaking] = useState(false);
  const [busy, setBusy] = useState(false);
  const [edit, setEdit] = useState<{ id: string; kind: "rename" | "delete"; name: string } | null>(null);
  const load = useCallback(() => api.projects().then(setRows).catch(fail), [fail]);
  useEffect(() => { load(); }, [load]);
  const act = async (job: () => Promise<unknown>) => { setBusy(true); try { await job(); setEdit(null); await load(); } catch (e) { fail(e); } finally { setBusy(false); } };
  const create = (name: string, plot: PlotInput) => act(async () => { const v = await api.create(name, plot, lang); go({ name: "editor", id: v.project_id }); });
  const [leaving, setLeaving] = useState(false);
  const leave = async (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const password = String(new FormData(e.currentTarget).get("password"));
    setBusy(true);
    try { await api.leave(password); session.set(""); useStore.setState({ view: null }); go({ name: "login" }); } catch (x) { fail(x); } finally { setBusy(false); }
  };
  const first = rows?.length === 0;
  return (
    <div className="page"><Header />
      <main className="projects">
        <div className="title"><h1>{t("projects")}</h1>{!first && !making && <button className="primary" onClick={() => setMaking(true)}>{t("newProject")}</button>}</div>
        {!rows && <p className="note">{t("loading")}</p>}
        {first && <p className="lead">{t("noProjects")}</p>}
        {(making || first) && <section className="sheet"><h2>{t("plotTitle")}</h2><PlotForm busy={busy} onSubmit={create} onCancel={first ? undefined : () => setMaking(false)} /></section>}
        {!first && <ul className="project-list">
          {rows?.map((p) => (
            <li key={p.id}>
              <svg viewBox={`0 0 ${p.plot.width_m} ${p.plot.depth_m}`} aria-hidden="true"><rect width={p.plot.width_m} height={p.plot.depth_m} /></svg>
              <div className="project-text">
                {edit?.id === p.id && edit.kind === "rename" ? (
                  <form className="row" onSubmit={(e) => { e.preventDefault(); act(() => api.rename(p.id, edit.name)); }}>
                    <input autoFocus required maxLength={80} aria-label={t("projectName")} value={edit.name} onChange={(e) => setEdit({ ...edit, name: e.target.value })} /><button className="primary" disabled={busy}>{t("save")}</button><button type="button" className="quiet" onClick={() => setEdit(null)}>{t("cancel")}</button>
                  </form>
                ) : <button className="project-name" onClick={() => go({ name: "editor", id: p.id })}>{p.name}</button>}
                <p>{len(p.plot.width_m, unit)} × {len(p.plot.depth_m, unit)}, {p.rooms} {t("roomsWord")}, {p.floors} {t("floorsWord")}. {p.rooms > 0 && <span className={p.problems ? "bad-text" : ""}>{p.problems ? `${p.problems} ${t("problems")}` : t("noProblems")}</span>}</p>
              </div>
              {edit?.id === p.id && edit.kind === "delete" ? (
                <div className="project-acts" role="alertdialog" aria-label={t("confirmDelete")}><span>{t("confirmDelete")}</span><button className="danger" disabled={busy} onClick={() => act(() => api.remove(p.id))}>{t("delete")}</button><button className="quiet" onClick={() => setEdit(null)}>{t("keep")}</button></div>
              ) : (
                <div className="project-acts"><button onClick={() => go({ name: "editor", id: p.id })}>{t("open")}</button><button className="quiet" onClick={() => setEdit({ id: p.id, kind: "rename", name: p.name })}>{t("rename")}</button><button className="quiet" disabled={busy} onClick={() => act(() => api.duplicate(p.id))}>{t("duplicate")}</button><button className="quiet danger" onClick={() => setEdit({ id: p.id, kind: "delete", name: p.name })}>{t("delete")}</button></div>
              )}
            </li>
          ))}
        </ul>}
        {rows && (leaving ? (
          <form className="leave" onSubmit={leave}>
            <label className="field"><span>{t("leaveSure")}</span><input autoFocus name="password" type="password" required autoComplete="current-password" aria-label={t("password")} /></label>
            <div className="row"><button className="danger" disabled={busy}>{t("leave")}</button><button type="button" className="quiet" onClick={() => setLeaving(false)}>{t("cancel")}</button></div>
          </form>
        ) : <button className="link leave" onClick={() => setLeaving(true)}>{t("leave")}</button>)}
      </main><Disclaimer />
    </div>
  );
}
