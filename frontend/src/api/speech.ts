import { useEffect, useRef, useState } from "react";
import type { Lang } from "./types";

/** The parts of the browser's speech recognition that are used here. TypeScript has no types for it. */
interface Recognition {
  lang: string; interimResults: boolean; continuous: boolean;
  start: () => void; stop: () => void; abort: () => void;
  onresult: ((e: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void) | null;
  onerror: ((e: { error: string }) => void) | null;
  onend: (() => void) | null;
}
declare global {
  interface Window { SpeechRecognition?: new () => Recognition; webkitSpeechRecognition?: new () => Recognition }
}

const LOCALE: Record<Lang, string> = { en: "en-IN", ta: "ta-IN" };
const PROBLEM: Record<string, "micBlocked" | "micNone" | "micOffline" | "micLang" | "micUnheard"> = {
  "not-allowed": "micBlocked", "service-not-allowed": "micBlocked", "audio-capture": "micNone", network: "micOffline",
  "language-not-supported": "micLang", "no-speech": "micUnheard",
};
export type SpeechProblem = (typeof PROBLEM)[string] | "micUnsupported" | "micFailed";

/** Turns speech into text. onText gets everything heard since start, and is called again as the words firm up. */
export function useSpeech(lang: Lang, onText: (text: string) => void) {
  const [listening, setListening] = useState(false);
  const [problem, setProblem] = useState<SpeechProblem | null>(null);
  const current = useRef<Recognition | null>(null);

  const cancel = () => {
    const r = current.current;
    current.current = null;
    setListening(false);
    r?.abort();
  };
  useEffect(() => cancel, [lang]);

  const start = () => {
    setProblem(null);
    const Engine = window.SpeechRecognition ?? window.webkitSpeechRecognition;
    if (!Engine) return setProblem("micUnsupported");
    const r = new Engine();
    r.lang = LOCALE[lang];
    r.interimResults = true;
    r.continuous = false;
    // A cancelled recognition can still send events, so each handler checks that it is the current one.
    r.onresult = (e) => { if (current.current === r) onText(Array.from(e.results, (x) => x[0].transcript.trim()).join(" ")); };
    r.onerror = (e) => { if (current.current === r && e.error !== "aborted") setProblem(PROBLEM[e.error] ?? "micFailed"); };
    r.onend = () => { if (current.current === r) { current.current = null; setListening(false); } };
    current.current = r;
    try { r.start(); setListening(true); } catch { current.current = null; setProblem("micFailed"); }
  };
  const stop = () => current.current?.stop();
  return { listening, problem, start, stop, cancel };
}
