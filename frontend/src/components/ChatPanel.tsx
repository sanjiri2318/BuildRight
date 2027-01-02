import { useEffect, useRef, useState } from "react";
import { useSpeech } from "../api/speech";
import { roomName, useT } from "../i18n";
import { useStore } from "../store/planStore";
import { UploadIcon } from "./Header";

export function ChatPanel() {
  const { messages, busy, chat, view, selected, lang, select, operate } = useStore();
  const t = useT();
  const [text, setText] = useState("");
  const end = useRef<HTMLDivElement>(null);
  const typed = useRef("");
  const speech = useSpeech(lang, (heard) => setText(`${typed.current} ${heard}`.trim().slice(0, 4000)));
  const talk = () => {
    if (speech.listening) return speech.stop();
    typed.current = text;
    speech.start();
  };
  useEffect(() => { end.current?.scrollIntoView({ block: "nearest" }); }, [messages, busy]);
  const parking = view?.plan.rooms.find((r) => r.type === "parking"), cars = parking && view!.interior?.choices[parking.id]?.find((c) => c.part === "car");
  const room = view?.plan.rooms.find((r) => r.id === selected);
  const send = async (s: string) => {
    if (!s.trim() || busy) return;
    speech.cancel();
    const had = messages.length;
    setText("");
    await chat(s.trim());
    if (useStore.getState().messages.length === had) setText(s);
  };
  return (
    <section className="chat" aria-label={t("chat")}>
      <div className="log" aria-live="polite">
        {!messages.length && (
          <div className="starter"><p>{t("chatStart")}</p>{(["ex1", "ex2", "ex3", "ex4"] as const).map((k) => <button key={k} disabled={busy} onClick={() => send(t(k))}>{t(k)}</button>)}
            <p>{t("upStart")}</p><button className="up-open" onClick={() => useStore.setState({ drawing: true })}><UploadIcon />{t("upDraw")}</button></div>
        )}
        {messages.map((m, i) => <p key={i} className={`msg ${m.role}`}>{m.text}</p>)}
        {!busy && view && view.plan.rooms.length > 0 && !view.plan.stairs && messages.filter((m) => m.role === "user").length < 2 && <div className="ask-stairs"><p>{t("stairsAsk")}</p>{(["inside", "outside"] as const).map((k) => <button key={k} onClick={() => operate({ op: "set_terrace_stairs", params: { place: k } })}>{t(k === "inside" ? "stairsIn" : "stairsOut")}</button>)}</div>}
        {!busy && cars && !parking?.style?.car && <div className="ask-stairs"><p>{t("carAsk")}</p>{cars.options.map((o) => <button key={o.value} onClick={() => operate({ op: "set_style", params: { part: "car", choice: o.value, room: parking!.id } })}>{o.name}</button>)}</div>}
        {!busy && view && view.plan.rooms.length > 0 && !view.plan.garden && view.plan.stairs && (!cars || parking?.style?.car) && <div className="ask-stairs"><p>{t("moreAsk")}</p><button onClick={() => operate({ op: "new_design", params: {} })}>{t("another")}</button><button onClick={() => operate({ op: "set_garden", params: { on: true } })}>{t("addGarden")}</button></div>}
        {busy && <p className="msg ai working">{t("thinking")}<i /><i /><i /></p>}
        <div ref={end} />
      </div>
      <form onSubmit={(e) => { e.preventDefault(); send(text); }}>
        {room && view && <button type="button" className="chip" onClick={() => select(null)} aria-label={`${roomName(view.plan, room, lang)}: ${t("close")}`}>{roomName(view.plan, room, lang)} ×</button>}
        <div className="compose"><textarea rows={2} value={text} onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) { e.preventDefault(); send(text); } }} maxLength={4000} onChange={(e) => { speech.cancel(); setText(e.target.value); }} placeholder={t("chatHint")} aria-label={t("chatHint")} />
          <button type="button" className={`mic${speech.listening ? " on" : ""}`} disabled={busy} onClick={talk} aria-label={t(speech.listening ? "micStop" : "micStart")} title={t(speech.listening ? "micStop" : "micStart")}>
            <svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true">{speech.listening ? <rect x="6" y="6" width="12" height="12" rx="2" fill="currentColor" /> : <path d="M12 3a3 3 0 0 0-3 3v5a3 3 0 0 0 6 0V6a3 3 0 0 0-3-3ZM5.5 11a6.5 6.5 0 0 0 13 0M12 17.5V21" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />}</svg>
          </button>
          <button className="primary" disabled={busy || !text.trim()}>{t("send")}</button></div>
        {(speech.listening || speech.problem) && <p className="mic-note" role="status">{t(speech.listening ? "micListening" : speech.problem!)}</p>}
      </form>
    </section>
  );
}
