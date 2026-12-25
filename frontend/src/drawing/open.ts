/** Opens the file the user chose. Pictures and PDF pages are only read here, on this computer. */
import type { Point } from "./read";
import type { Word } from "./words";
import { project } from "./read";

/** words are shares of the picture. A PDF knows its own words; a photo has none. */
export interface Picture { canvas: HTMLCanvasElement; words: Word[] }
export interface Source { pages: number; page: (n: number) => Promise<Picture> }
const MOST = 1800;

function blank(w: number, h: number): [HTMLCanvasElement, CanvasRenderingContext2D] {
  const c = document.createElement("canvas");
  c.width = Math.max(1, Math.round(w)); c.height = Math.max(1, Math.round(h));
  const x = c.getContext("2d", { willReadFrequently: true })!;
  x.fillStyle = "#fff";
  x.fillRect(0, 0, c.width, c.height);
  return [c, x];
}

export async function open(file: File): Promise<Source> {
  if (file.type === "application/pdf" || /\.pdf$/i.test(file.name)) return pdf(file);
  const url = URL.createObjectURL(file), img = new Image();
  try {
    img.src = url;                                                       // an image element also turns phone photos the right way up
    await img.decode();
    const k = Math.min(1, MOST / Math.max(img.naturalWidth, img.naturalHeight)), [canvas, x] = blank((img.naturalWidth || 1200) * k, (img.naturalHeight || 1200) * k);
    x.imageSmoothingQuality = "high";
    x.drawImage(img, 0, 0, canvas.width, canvas.height);
    return { pages: 1, page: async () => ({ canvas, words: [] }) };
  } finally { URL.revokeObjectURL(url); }
}

async function pdf(file: File): Promise<Source> {
  const [lib, { default: Worker }] = await Promise.all([import("pdfjs-dist"), import("pdfjs-dist/build/pdf.worker.min.mjs?worker")]);
  lib.GlobalWorkerOptions.workerPort ??= new Worker();
  const doc = await lib.getDocument({ data: await file.arrayBuffer() }).promise;
  return {
    pages: doc.numPages,
    page: async (n) => {
      const page = await doc.getPage(n), one = page.getViewport({ scale: 1 }), view = page.getViewport({ scale: MOST / Math.max(one.width, one.height) }), [canvas, canvasContext] = blank(view.width, view.height);
      await page.render({ canvas, canvasContext, viewport: view }).promise;
      const text = await page.getTextContent(), words = text.items.flatMap((i): Word[] => {
        if (!("str" in i) || !i.str.trim()) return [];
        const [x, y] = view.convertToViewportPoint(i.transform[4] + (i.transform[0] ? i.width / 2 : 0), i.transform[5] + (i.transform[0] ? i.height / 2 : i.width / 2));
        return [{ text: i.str, at: [x / view.width, y / view.height] }];
      });
      return { canvas, words };
    },
  };
}

/** A quarter turn to the right. */
export function turn({ canvas: c, words }: Picture): Picture {
  const [canvas, x] = blank(c.height, c.width);
  x.translate(c.height, 0);
  x.rotate(Math.PI / 2);
  x.drawImage(c, 0, 0);
  return { canvas, words: words.map((w) => ({ ...w, at: [1 - w.at[1], w.at[0]] })) };
}

/** The part of the picture inside the four corners, pulled straight, as a picture to draw rooms on. */
export function pulled(c: HTMLCanvasElement, m: number[], w: number, h: number): string {
  const src = c.getContext("2d", { willReadFrequently: true })!.getImageData(0, 0, c.width, c.height), [canvas, x] = blank(w, h), out = x.createImageData(canvas.width, canvas.height), a = new Uint32Array(src.data.buffer), b = new Uint32Array(out.data.buffer);
  for (let j = 0; j < canvas.height; j++) for (let i = 0; i < canvas.width; i++) {
    const [u, v] = project(m, (i + 0.5) / canvas.width, (j + 0.5) / canvas.height);
    b[j * canvas.width + i] = a[Math.min(c.height - 1, Math.max(0, Math.floor(v * c.height))) * c.width + Math.min(c.width - 1, Math.max(0, Math.floor(u * c.width)))];
  }
  x.putImageData(out, 0, 0);
  return canvas.toDataURL("image/jpeg", 0.85);
}

/** Where a point of the picture is in the straightened house. */
export function inside(m: number[], [x, y]: Point): Point {
  const [a, b, c, d, e, f, g, h] = m, p = a - g * x, q = b - h * x, r = d - g * y, s = e - h * y, u = x - c, v = y - f, k = p * s - q * r;
  return [(u * s - q * v) / k, (p * v - u * r) / k];
}
