/** Reads printed room names and sizes in a photo, with the open-source Tesseract reader that is part of BuildRight's own files.
 *  Nothing is sent anywhere. Handwriting is often not readable, so the user checks and completes the result. */
import core from "tesseract.js-core/tesseract-core-simd-lstm.wasm.js?url";
import workerPath from "tesseract.js/dist/worker.min.js?url";
import type { Box } from "./read";
import { project } from "./read";
import type { Word } from "./words";

const full = (url: string) => new URL(url, location.href).href;

/** w and h: the size of the straightened house in pixels of the picture. */
export async function printed(c: HTMLCanvasElement, m: number[], rooms: Box[], w: number, h: number): Promise<Word[]> {
  const { createWorker, PSM } = await import("tesseract.js");
  const worker = await new Promise<Awaited<ReturnType<typeof createWorker>>>((done, fail) => {
    createWorker("eng", 1, { workerPath: full(workerPath), corePath: full(core), langPath: full(`${import.meta.env.BASE_URL}letters`), workerBlobURL: false, cacheMethod: "none", errorHandler: fail }).then(done, fail);
  });
  try {
    await worker.setParameters({ tessedit_pageseg_mode: PSM.SPARSE_TEXT, user_defined_dpi: "150" });
    const src = c.getContext("2d")!.getImageData(0, 0, c.width, c.height), out: Word[] = [], k = Math.min(3, Math.max(1, 2200 / Math.max(w, h)));
    for (const [a, b, d, e] of rooms) {
      // one room at a time, without its walls
      const ex = Math.min(0.02, (d - a) * 0.08), ey = Math.min(0.02, (e - b) * 0.08), W = Math.round((d - a - 2 * ex) * w * k), H = Math.round((e - b - 2 * ey) * h * k);
      if (W < 30 || H < 20) continue;
      const one = document.createElement("canvas"), x = one.getContext("2d")!, img = x.createImageData(W, H);
      one.width = W; one.height = H;
      for (let j = 0; j < H; j++) for (let i = 0; i < W; i++) {
        const [u, v] = project(m, a + ex + ((i + 0.5) / W) * (d - a - 2 * ex), b + ey + ((j + 0.5) / H) * (e - b - 2 * ey)), X = Math.min(c.width - 1.01, Math.max(0, u * c.width - 0.5)), Y = Math.min(c.height - 1.01, Math.max(0, v * c.height - 0.5)), p = X | 0, q = Y | 0, s = X - p, t = Y - q, o = 4 * (q * c.width + p), n = o + 4 * c.width;
        for (let z = 0; z < 3; z++) img.data[4 * (j * W + i) + z] = (src.data[o + z] * (1 - s) + src.data[o + 4 + z] * s) * (1 - t) + (src.data[n + z] * (1 - s) + src.data[n + 4 + z] * s) * t;
        img.data[4 * (j * W + i) + 3] = 255;
      }
      x.putImageData(img, 0, 0);
      const { data: got } = await worker.recognize(one, {}, { blocks: true });
      for (const line of got.blocks?.flatMap((q) => q.paragraphs.flatMap((r) => r.lines)) ?? []) {
        const size = /\d.*[x×]|[x×].*\d/i.test(line.text), kept = line.words.filter((q) => size || q.confidence > 45), text = kept.map((q) => q.text).join(" ");
        if (text) out.push({ text, sure: kept.every((q) => q.confidence > 45), at: [a + ex + ((line.bbox.x0 + line.bbox.x1) / 2 / W) * (d - a - 2 * ex), b + ey + ((line.bbox.y0 + line.bbox.y1) / 2 / H) * (e - b - 2 * ey)] });
      }
    }
    return out;
  } finally { await worker.terminate(); }
}
