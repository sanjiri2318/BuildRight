import { useState } from "react";
import { api, session } from "../api/client";
import { Disclaimer, Header } from "../components/Header";
import { useT } from "../i18n";
import { useStore } from "../store/planStore";

export default function Login() {
  const t = useT();
  const { lang, go, fail, clearError } = useStore();
  const [isNew, setNew] = useState(false);
  const [busy, setBusy] = useState(false);
  const submit = async (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const f = new FormData(e.currentTarget), email = String(f.get("email")), password = String(f.get("password"));
    setBusy(true); clearError();
    try {
      const a = isNew ? await api.signup(email, password, lang) : await api.login(email, password);
      session.set(a.token);
      go({ name: "projects" });
    } catch (x) { fail(x); } finally { setBusy(false); }
  };
  return (
    <div className="page"><Header />
      <main className="login">
        <h1>{t("tagline")}</h1>
        <form onSubmit={submit}>
          <label className="field"><span>{t("email")}</span><input name="email" type="email" required autoComplete="email" /></label>
          <label className="field"><span>{t("password")}</span><input name="password" type="password" required minLength={isNew ? 8 : 1} autoComplete={isNew ? "new-password" : "current-password"} />{isNew && <small>{t("passwordHint")}</small>}</label>
          <button className="primary" disabled={busy}>{t(isNew ? "signup" : "login")}</button>
          <button type="button" className="link" onClick={() => { setNew(!isNew); clearError(); }}>{t(isNew ? "toLogin" : "toSignup")}</button>
        </form>
        <p className="note privacy">{t("privacy")}</p>
      </main><Disclaimer />
    </div>
  );
}
