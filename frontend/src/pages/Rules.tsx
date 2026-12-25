import { useEffect, useState } from "react";
import { api } from "../api/client";
import type { RuleInfo } from "../api/types";
import { Disclaimer, Header } from "../components/Header";
import { useT } from "../i18n";
import { useStore } from "../store/planStore";

/** Shows the values file as it is, in plain words. */
function words(v: unknown): string {
  if (v === null || v === undefined) return "";
  if (Array.isArray(v)) return v.map(words).join("; ");
  if (typeof v === "object") {
    const o = v as Record<string, unknown>;
    return Object.entries(o).map(([k, x]) => k === "upto" ? (x === null ? "above that:" : `up to ${x}:`) : k === "value" ? String(x ?? "") : k === "one_side" ? (x ? "(one side)" : "(both sides)")
      : `${k.replace(/_sqm/g, " (sq m)").replace(/_m\b/g, " (m)").replace(/_/g, " ")} ${words(x)}`).join(" ");
  }
  return String(v);
}

export default function Rules() {
  const t = useT();
  const { lang, fail } = useStore();
  const [rules, setRules] = useState<RuleInfo[]>([]);
  useEffect(() => { api.rules(lang).then(setRules).catch(fail); }, [lang, fail]);
  return (
    <div className="page"><Header />
      <main className="rules">
        <button className="link" onClick={() => history.back()}>← {t("back")}</button>
        <h1>{t("rulesPage")}</h1><p className="lead">{t("rulesIntro")}</p>
        <dl>{rules.map((r) => <div key={r.rule_id}><dt>{r.title}</dt><dd>
          {r.values && <p lang="en">{Object.entries(r.values).map(([k, v]) => <span key={k}>{k === "value" ? (v === null ? t("notSet") : String(v)) : words({ [k]: v })}<br /></span>)}</p>}
          <small>{r.source ?? t("planning")}{r.basis && `. ${t(r.basis === "gazette" ? "gazette" : "secondary")}.`}</small></dd></div>)}</dl>
      </main><Disclaimer />
    </div>
  );
}
