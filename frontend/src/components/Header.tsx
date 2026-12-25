import type { ReactNode } from "react";
import { session } from "../api/client";
import { useT } from "../i18n";
import { useStore } from "../store/planStore";

export function Header({ children }: { children?: ReactNode }) {
  const { go, page, lang, setLang } = useStore();
  const t = useT();
  return (
    <header className="top">
      <button className="brand" onClick={() => go(session.active ? { name: "projects" } : { name: "login" })}>BuildRight</button>
      <div className="top-mid">{children}</div>
      <div className="seg" role="group" aria-label="Language / மொழி">
        <button aria-pressed={lang === "en"} onClick={() => setLang("en")}>English</button>
        <button aria-pressed={lang === "ta"} onClick={() => setLang("ta")} lang="ta">தமிழ்</button>
      </div>
      {session.active && page.name !== "editor" && (
        <button className="quiet" onClick={() => { session.set(""); useStore.setState({ view: null }); go({ name: "login" }); }}>{t("logout")}</button>
      )}
    </header>
  );
}

export const UploadIcon = () => <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M12 15V4M7.5 8.5 12 4l4.5 4.5M4 15v4a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-4" /></svg>;

export function Disclaimer() {
  const t = useT();
  const { go, page } = useStore();
  return (
    <footer className="disclaimer">
      <span>{t("disclaimer")}</span>
      {page.name !== "rules" && <button className="link" onClick={() => go({ name: "rules" })}>{t("rulesPage")}</button>}
    </footer>
  );
}

export function Banner() {
  const { error, clearError } = useStore();
  const t = useT();
  return <div role="alert" className="banner-slot">{error && <div className="banner"><span>{error}</span><button onClick={clearError}>{t("close")}</button></div>}</div>;
}
