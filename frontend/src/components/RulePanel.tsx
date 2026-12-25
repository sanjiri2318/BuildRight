import type { View } from "../api/types";
import { len, useT } from "../i18n";
import { useStore } from "../store/planStore";

const ORDER = { FAIL: 0, WARN: 1, UNKNOWN: 2, PASS: 3 };

export function RulePanel({ view }: { view: View }) {
  const { unit, select, setFloor, selected } = useStore();
  const t = useT();
  const l = view.limits, z = view.zone;
  const show = (id: string) => { const r = view.plan.rooms.find((q) => q.id === id); if (r) { setFloor(r.floor); select(id); } };
  return (
    <div>
      <h2>{t("allowed")}</h2>
      <dl className="facts">
        <dt>{t("zone")}</dt><dd>{len(z.w, unit)} × {len(z.h, unit)}</dd>
        <dt>{t("frontGap")}</dt><dd>{len(l.front_setback_m, unit)}</dd>
        <dt>{t("sideGap")}</dt><dd>{len(l.side_setback_m, unit)}</dd>
        <dt>{t("rearGap")}</dt><dd>{len(l.rear_setback_m, unit)}</dd>
        <dt>{t("maxArea")}</dt><dd>{unit === "ft" ? `${Math.floor(l.max_built_sqm * 10.7639)} sq ft` : `${l.max_built_sqm} sq m`}</dd>
        <dt>{t("maxFloors")}</dt><dd>{l.max_floors}</dd>
        {view.plan.rooms.length > 0 && <><dt>{t("carsNeeded")}</dt><dd>{l.parking_required}</dd></>}
      </dl>
      {l.side_one_only && <p className="note">{t("oneSide")}</p>}
      <h2>{t("checks")}</h2>
      <ul className="checks">
        {[...view.checks].sort((a, b) => ORDER[a.status] - ORDER[b.status]).map((c) => (
          <li key={c.rule_id} className={c.status}>
            <div>
              <strong>{c.title}</strong><span className="badge">{t(c.status)}</span><p>{c.message}</p>
              {c.targets.length > 0 && <button className="link" onClick={() => show(c.targets[(c.targets.indexOf(selected ?? "") + 1) % c.targets.length])}>{t("plan")} →</button>}
              <small>{c.basis ? c.source : t("planning")}{c.basis === "secondary" && `. ${t("secondary")}.`}</small>
            </div>
          </li>
        ))}
      </ul>
    </div>
  );
}
