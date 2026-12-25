/** Room names and sizes written in a drawing. */
import type { Point } from "./read";
import type { DrawnKind, DrawnRoom } from "./edit";

/** sure is false when the reader was not certain of every letter. */
export interface Word { text: string; at: Point; sure?: boolean }

const NAMES: [DrawnKind, RegExp][] = [
  ["bathroom", /bath|toilet|w\.?\s?c\b|wash|குளியல்|கழிவறை|கழிப்ப/i], ["study", /study|office|படிப்ப/i], ["dining", /din+ing|உணவ/i], ["kitchen", /kit(ch|h)|சமையல்/i],
  ["bedroom", /bed|m\.?\s?b\.?\s?r\b|படுக்கை/i], ["pooja", /pooja|puja|prayer|பூஜை/i], ["parking", /park|garage|car\b|port[iy]?co|கார்/i], ["stair", /stair|steps|\bup\b|படி/i],
  ["sitout", /sit\s?-?\s?out|verand|thinnai|திண்ணை/i], ["balcony", /balcon|பால்கனி/i], ["utility", /utility|\bwork area/i], ["store", /store|சேமிப்பு/i], ["passage", /passage|corridor|lobby|foyer|நடை/i], ["hall", /hall|living|drawing|லிவிங்|ஹால்|கூடம்/i],
];

const Q = "['’′`]", QQ = "(?:[\"”″]|''|’’)", FEET = `(\\d{1,2})\\s*${Q}\\s*-?\\s*(?:(\\d{1,2}(?:\\.\\d+)?)\\s*(½|1/2)?\\s*${QQ}?)?`, PLAIN = "(\\d{1,5}(?:\\.\\d+)?)\\s*(ft|feet|mm|cm|m)?";
const pair = new RegExp(`(?:${FEET}|${PLAIN})\\s*(?:x|×|\\*|by)\\s*(?:${FEET}|${PLAIN})`, "i");

/** One written length in metres. Feet and inches such as 10'6", 10' or 10.5, or metres when the unit says so. */
export function length(s: string, unit: "ft" | "m"): number | null {
  const t = s.trim(), f = t.match(new RegExp(`^${FEET}$`)) ?? (unit === "ft" ? t.match(/^(\d{1,3})\s*[- ]\s*(\d{1,2}(?:\.\d+)?)\s*(½)?$/) : null);
  if (f) return (Number(f[1]) + (Number(f[2] ?? 0) + (f[3] ? 0.5 : 0)) / 12) * 0.3048;
  const n = t.match(/^(\d+(?:[.,]\d+)?)\s*(ft|feet|m)?$/i);
  return n ? Number(n[1].replace(",", ".")) * ((n[2] ? n[2].toLowerCase() === "m" : unit === "m") ? 1 : 0.3048) : null;
}

type Pair = [number, number];
const fits = (v: number) => v >= 0.9 && v <= 20;

/** A size that can be read in one way only. */
function sizes(text: string): Pair | null {
  const m = text.match(pair);
  if (!m) return null;
  const feet = [1, 6].map((i) => m[i] !== undefined), after = text.slice((m.index ?? 0) + m[0].length);
  const one = (i: number) => {
    if (m[i]) return Number(m[i + 1] ?? 0) >= 12 ? NaN : (Number(m[i]) + (Number(m[i + 1] ?? 0) + (m[i + 2] ? 0.5 : 0)) / 12) * 0.3048;
    const v = Number(m[i + 3]), u = m[i + 4]?.toLowerCase() ?? m[(i === 1 ? 6 : 1) + 4]?.toLowerCase();
    // 166 beside 11'7" has lost its foot mark, and 350 may be centimetres: these need the rest of the drawing
    if (!u && ((v > 30 && (feet[0] || feet[1] || /^\s*["”″°]/.test(after))) || (v > 30 && v < 700))) return NaN;
    return u === "mm" || (!u && v >= 700) ? v / 1000 : u === "cm" ? v / 100 : u === "m" || (!u && /\.\d\d/.test(m[i + 3]) && v < 9) ? v : v * 0.3048;
  };
  const out: Pair = [one(1), one(6)];
  return out.every(fits) ? out : null;
}

/** Every length that a badly read number may stand for: 166" is 16'6". With seven, also 1072" as 10'2" with its foot mark taken for a 7. */
function readings(side: string, seven: boolean): number[] {
  const t = side.replace(/[SsＳ]/g, "5").replace(/[Oo]/g, "0").replace(/[Il|]/g, "1"), d = t.replace(/\D/g, ""), out = new Set<number>();
  const add = (f: string, i: string) => { if (f && Number(f) > 0 && (i || !/["”″]/.test(side)) && i.length < 3 && Number(i) < 12 && !/^0./.test(i)) out.add((Number(f) + Number(i) / 12) * 0.3048); };
  const marked = t.match(/^\D*(\d{1,2})\D+(\d{1,2})\D*$/);
  if (marked && Number(marked[2]) < 12) { add(marked[1], marked[2]); return [...out].filter(fits); }
  for (const s of seven && d.length > 2 && d.endsWith("7") ? [d.slice(0, -1)] : [d]) for (const n of [1, 2]) {
    if (s.length >= n) add(s.slice(0, n), s.slice(n));
    if (seven && s[n] === "7" && s.length > n + 1) add(s.slice(0, n), s.slice(n + 1));
  }
  if (!/["”″'’°]/.test(side) && d.length > 2) out.add(Number(d) / (Number(d) >= 700 ? 1000 : 100));
  return [...out].filter(fits);
}

const LOOSE = /([\dSsOoIl|][\dSsOoIl|'’′`°"”″.\s]{0,8}?)\s*[xX×*]\s*([\dSsOoIl|][\dSsOoIl|'’′`°"”″.]{0,8})/;
/** Every size that badly read lines may stand for. */
function guesses(lines: string[], seven: boolean): Pair[] {
  const m = [...lines, lines.join(" ")].map((x) => x.match(LOOSE)).find(Boolean);
  return m ? readings(m[1], seven).flatMap((a) => readings(m[2], seven).map((b): Pair => [a, b])) : [];
}

const near = (v: number, want: number, share: number) => Math.abs(v - want) < Math.max(0.2, want * share);

/** Puts the written names and sizes on the rooms they stand in. k is the height of the house for a width of 1. */
export function name(rooms: DrawnRoom[], words: Word[], k: number): DrawnRoom[] {
  const read = rooms.map((r) => {
    const [a, b, c, d] = r.box, here = words.filter(({ at: [x, y] }) => x > a && x < c && y > b && y < d).sort((p, q) => (Math.abs(p.at[1] - q.at[1]) * k < 0.012 ? p.at[0] - q.at[0] : p.at[1] - q.at[1]));
    const text = here.map((w) => w.text).join(" "), wide = c - a, tall = (d - b) * k;
    const turn = ([p, q]: Pair): Pair => (Math.abs(Math.log(q / p / (wide / tall))) < Math.abs(Math.log(p / q / (wide / tall))) - 0.1 ? [q, p] : [p, q]);      // written the other way round
    const sure = here.every((w) => w.sure !== false) ? sizes(text) : null;
    return { r, text, wide, tall, sure: sure && turn(sure), maybe: guesses(here.map((w) => w.text), false).map(turn), last: guesses(here.map((w) => w.text), true).map(turn) };
  });
  // metres for a width of 1 that the most sizes agree with, and among equals the one with rooms of a usual size
  const agree = (m: number, share: number) => read.reduce((n, q) => n + ([...(q.sure ? [q.sure] : []), ...q.maybe].some(([p, s]) => near(p, q.wide * m, share) && near(s, q.tall * m, share)) ? (q.sure ? 1.5 : 1) : 0), 0);
  const usual = (m: number) => { const s = read.map((q) => Math.sqrt(q.wide * q.tall) * m).sort((x, y) => x - y); return Math.abs(Math.log(s[s.length >> 1] / 3.5)); };
  const scales = read.flatMap((q) => [...(q.sure ? [q.sure] : []), ...q.maybe].map(([p, s]) => (p + s) / (q.wide + q.tall))).map((m) => ({ m, votes: agree(m, 0.08) })).sort((x, y) => y.votes - x.votes || usual(x.m) - usual(y.m));
  const scale = scales[0]?.votes >= 2 ? scales[0].m : null, firm = !!scale && scales[0].votes >= 3;
  return read.map(({ r, text, wide, tall, sure, maybe, last }) => {
    if (!text) return r;
    const kind = NAMES.find(([, x]) => x.test(text))?.[0], spaces = /(\b2|two)\s*(car|wheeler)/i.test(text) && kind === "parking" ? 2 : r.spaces;
    const off = ([p, s]: Pair) => Math.max(Math.abs(Math.log(p / (wide * scale!))), Math.abs(Math.log(s / (tall * scale!))));
    let got = sure;
    // a size far from what the other rooms say was read wrongly, and an empty box is better than a wrong size
    const best = (list: Pair[]) => list.filter(([p, s]) => near(p, wide * scale!, 0.1) && near(s, tall * scale!, 0.1)).sort((x, y) => off(x) - off(y))[0];
    if (scale && (!got || (firm && off(got) > 0.25))) got = best(maybe) ?? best(last) ?? null;
    return { ...r, kind: kind ?? r.kind, spaces, ...(got && kind !== "stair" ? { across: got[0], down: got[1] } : {}) };
  });
}
