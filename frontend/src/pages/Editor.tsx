import { lazy, Suspense, useEffect, useState } from "react";
import { ChatPanel } from "../components/ChatPanel";
import { ExportMenu } from "../components/ExportMenu";
import { Disclaimer, Header, UploadIcon } from "../components/Header";
import { FittingsPanel } from "../components/FittingsPanel";
import { HistoryPanel } from "../components/HistoryPanel";
import { ColoursPanel } from "../components/Paints";
import { PlanCanvas, type Sheet } from "../components/PlanCanvas";
import { RulePanel } from "../components/RulePanel";
import { SizesPanel } from "../components/SizesPanel";
import { Toolbar } from "../components/Toolbar";
import { useT } from "../i18n";
import { useStore } from "../store/planStore";

const ModelView3D = lazy(() => import("../components/ModelView3D")), Walk3D = lazy(() => import("../components/Walk3D")), DrawingUpload = lazy(() => import("../components/DrawingUpload"));

export default function Editor({ id }: { id: string }) {
  const { view, drawing, load, floor, setFloor, step, busy, unit, setUnit } = useStore();
  const t = useT();
  const [mode, setMode] = useState<"2d" | "3d">("2d");
  const [whole, setWhole] = useState(true);
  const [walk, setWalk] = useState(false);
  const [tab, setTab] = useState<"checks" | "colours" | "fittings" | "sizes" | "history">("checks");
  const [sheet, setSheet] = useState<Sheet>("plan");
  const [pane, setPane] = useState<"chat" | "plan" | "details">("plan");
  useEffect(() => { load(id); }, [id, load]);
  useEffect(() => {
    const key = (e: KeyboardEvent) => {
      if (!(e.ctrlKey || e.metaKey) || (e.target as HTMLElement).tagName === "INPUT") return;
      const k = e.key.toLowerCase();
      if (k === "z" || k === "y") { e.preventDefault(); step(k === "y" || e.shiftKey ? "redo" : "undo"); }
    };
    addEventListener("keydown", key);
    return () => removeEventListener("keydown", key);
  }, [step]);
  if (!view) return <div className="page"><Header /><main><p className="note">{t("loading")}</p></main></div>;
  const floors = Array.from({ length: view.plan.floors + (view.plan.terrace ? 1 : 0) }, (_, i) => i), top = view.plan.floors;
  const issues = view.checks.filter((c) => c.status === "FAIL" || c.status === "WARN").length;
  return (
    <div className="editor" data-pane={pane}>
      <Header><h1>{view.name}</h1><ExportMenu view={view} /></Header>
      <nav className="panes seg">{(["chat", "plan", "details"] as const).map((p) => <button key={p} aria-pressed={pane === p} onClick={() => setPane(p)}>{t(p)}{p === "details" && issues > 0 && <b>{issues}</b>}</button>)}</nav>
      <ChatPanel />
      <section className="stage" aria-label={t("plan")}>
        <div className="stage-bar">
          <div className="seg"><button aria-pressed={mode === "2d"} onClick={() => setMode("2d")}>{t("view2d")}</button><button aria-pressed={mode === "3d"} onClick={() => setMode("3d")}>{t("view3d")}</button></div>
          {(floors.length > 1 || mode === "3d") && <div className="seg">
            {mode === "3d" && <button aria-pressed={whole && !walk} onClick={() => { setWhole(true); setWalk(false); }}>{t("outside")}</button>}
            {floors.map((f) => <button key={f} aria-pressed={floor === f && !(mode === "3d" && (whole || walk))} onClick={() => { setFloor(f); setWhole(false); setWalk(false); }}>{f === top ? t("terrace") : top === 1 ? t("inside") : f === 0 ? t("ground") : `${t("floor")} ${f}`}</button>)}
            {mode === "3d" && <button className="go-walk" aria-pressed={walk} onClick={() => setWalk(true)}>{t("walk")}</button>}
          </div>}
          {mode === "2d" && view.interior && <div className="seg" role="group" aria-label={t("sheet")}>{(["plan", "wiring", "pipes"] as const).map((s) => <button key={s} aria-pressed={sheet === s} onClick={() => setSheet(s)}>{t(`sheet_${s}`)}</button>)}</div>}
          <span className="grow" />
          <button className="up-open icon" aria-label={t("upDraw")} title={t("upDraw")} onClick={() => useStore.setState({ drawing: true })}><UploadIcon /></button>
          <div className="seg"><button aria-pressed={unit === "ft"} aria-label={t("feet")} title={t("feet")} onClick={() => setUnit("ft")}>{t("ftShort")}</button><button aria-pressed={unit === "m"} aria-label={t("metres")} title={t("metres")} onClick={() => setUnit("m")}>{t("mShort")}</button></div>
          <button className="icon" aria-label={t("undo")} title={t("undo")} disabled={!view.can_undo || busy} onClick={() => step("undo")}><Turn /></button><button className="icon flip" aria-label={t("redo")} title={t("redo")} disabled={!view.can_redo || busy} onClick={() => step("redo")}><Turn /></button>
        </div>
        {mode === "2d" ? <><PlanCanvas view={view} sheet={sheet} />{sheet !== "plan" && <Legend sheet={sheet} />}</> : <Suspense fallback={<p className="empty">{t("loading")}</p>}>{walk ? <Walk3D key={view.project_id} view={view} leave={() => setWalk(false)} /> : <ModelView3D view={view} only={whole ? null : floor} />}</Suspense>}
        <Toolbar view={view} openFittings={() => { setTab("fittings"); setPane("details"); }} />
      </section>
      <aside className="side">
        <div className="tabs" role="tablist">{(["checks", "colours", "fittings", "sizes", "history"] as const).map((x) => <button key={x} role="tab" aria-selected={tab === x} onClick={() => setTab(x)}>{t(x)}{x === "checks" && issues > 0 && <b>{issues}</b>}</button>)}</div>
        <div className="side-body" role="tabpanel">{tab === "checks" ? <RulePanel view={view} /> : tab === "colours" ? <ColoursPanel view={view} /> : tab === "fittings" ? <FittingsPanel view={view} /> : tab === "sizes" ? <SizesPanel view={view} /> : <HistoryPanel view={view} />}</div>
      </aside>
      <Disclaimer />
      {drawing && <Suspense fallback={null}><DrawingUpload view={view} /></Suspense>}
    </div>
  );
}

const Turn = () => <svg viewBox="0 0 24 24" width="21" height="21" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M8 5 4 9l4 4M4 9h10a5 5 0 0 1 0 10H9" /></svg>;

const KEYS = { wiring: ["wire_light", "wire_power"], pipes: ["soil", "waste", "cold", "hot"] } as const;
function Legend({ sheet }: { sheet: "wiring" | "pipes" }) {
  const t = useT();
  return <p className="legend">{KEYS[sheet].map((k) => <span key={k} className={`k-${k}`}>{t(k)}</span>)}{sheet === "wiring" && <span className="k-note">{t("wiringNote")}</span>}</p>;
}
