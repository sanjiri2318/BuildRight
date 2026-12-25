import type { View } from "../api/types";
import { useT } from "../i18n";

export function HistoryPanel({ view }: { view: View }) {
  const t = useT();
  if (!view.history.length) return <p className="note">{t("noHistory")}</p>;
  return <ol className="history">{view.history.map((h) => <li key={h.version} className={h.undone ? "undone" : ""}>{h.text}{h.undone && <small> ({t("undone")})</small>}</li>)}</ol>;
}
