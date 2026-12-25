import { CanvasTexture, SRGBColorSpace } from "three";

export const CHANNELS = 3;
const W = 512, H = 288;

function sea(g: CanvasRenderingContext2D, t: number) {
  const s = g.createLinearGradient(0, 0, 0, 170);
  s.addColorStop(0, "#27406f"); s.addColorStop(0.6, "#e58a63"); s.addColorStop(1, "#ffd9a0"); g.fillStyle = s; g.fillRect(0, 0, W, 170);
  g.fillStyle = "#fff0c8"; g.beginPath(); g.arc(330, 140, 30, 0, 7); g.fill();
  g.fillStyle = "#1f4d63"; g.fillRect(0, 165, W, 123);
  for (let i = 0; i < 60; i++) { const y = 170 + (i * 37) % 115, k = (y - 160) / 120; g.fillStyle = i % 3 ? "#3f7f93" : "#f2b98c"; g.fillRect(((i * 97 + t * 26 * (0.4 + k)) % (W + 80)) - 80, y, 20 + 50 * k, 1.5 + 2 * k); }
  const x = (t * 14) % (W + 120) - 60, y = 184 + Math.sin(t * 1.6) * 3;
  g.fillStyle = "#2a1d1a"; g.beginPath(); g.moveTo(x - 38, y); g.lineTo(x + 38, y); g.lineTo(x + 24, y + 15); g.lineTo(x - 26, y + 15); g.fill();
  g.fillStyle = "#f7efe0"; g.beginPath(); g.moveTo(x - 2, y - 5); g.lineTo(x - 2, y - 62); g.lineTo(x + 32, y - 8); g.fill();
}

function cricket(g: CanvasRenderingContext2D, t: number) {
  g.fillStyle = "#3d8b45"; g.fillRect(0, 0, W, H); for (let i = 0; i < 8; i += 2) { g.fillStyle = "#469a4f"; g.fillRect(i * 64, 0, 64, H); }
  g.fillStyle = "#33526b"; g.fillRect(0, 0, W, 62); for (let i = 0; i < 210; i++) { g.fillStyle = ["#e8c25a", "#d65a4a", "#f1efe8", "#5a8fd0"][i % 4]; g.fillRect((i * 53) % W, 8 + ((i * 29) % 48) + Math.sin(t * 6 + i) * 1.5, 5, 5); }
  g.fillStyle = "#d3b27c"; g.beginPath(); g.moveTo(215, 90); g.lineTo(297, 90); g.lineTo(345, 262); g.lineTo(167, 262); g.fill();
  const k = (t % 3.2) / 3.2, man = (x: number, y: number, s: number, c: string) => { g.fillStyle = c; g.fillRect(x - 6 * s, y - 34 * s, 12 * s, 20 * s); g.fillStyle = "#f4f4ef"; g.fillRect(x - 6 * s, y - 14 * s, 5 * s, 14 * s); g.fillRect(x + s, y - 14 * s, 5 * s, 14 * s); g.fillStyle = "#8a5a3a"; g.beginPath(); g.arc(x, y - 40 * s, 6 * s, 0, 7); g.fill(); };
  g.fillStyle = "#f7efd8"; for (const x of [250, 256, 262]) { g.fillRect(x, 78, 2, 18); g.fillRect(x - 3, 222, 3, 34); }
  man(240 + 5 * Math.sin(k * 6), 102, 0.8, "#d9a63a"); man(278, 244, 1.35, "#2f64b0");
  g.save(); g.translate(268, 220); g.rotate(k > 0.45 && k < 0.6 ? -1.2 : 0.5); g.fillStyle = "#e6cf9a"; g.fillRect(-4, 0, 7, 40); g.restore();
  g.fillStyle = "#c23a2f"; g.beginPath(); if (k < 0.48) g.arc(248 + k * 30, 80 + k * 310, 3 + k * 5, 0, 7); else g.arc(262 + (k - 0.48) * 520, 228 - Math.sin((k - 0.48) * 6) * 190, 6 - k * 3, 0, 7); g.fill();
  g.fillStyle = "#14253ae0"; g.fillRect(14, 246, 206, 30); g.fillStyle = "#fff"; g.font = "600 17px sans-serif"; g.fillText(`BuildRight XI  ${148 + Math.floor(t / 3.2) * 4} / 3`, 24, 267);
}

function fish(g: CanvasRenderingContext2D, t: number) {
  const s = g.createLinearGradient(0, 0, 0, H);
  s.addColorStop(0, "#2aa3c4"); s.addColorStop(1, "#0d3a5c"); g.fillStyle = s; g.fillRect(0, 0, W, H); g.fillStyle = "#c9b27c"; g.fillRect(0, 262, W, 26);
  for (let i = 0; i < 9; i++) { g.strokeStyle = i % 2 ? "#3c9a5f" : "#2c7a56"; g.lineWidth = 7; g.beginPath(); g.moveTo(26 + i * 58, 268); g.quadraticCurveTo(26 + i * 58 + 18 * Math.sin(t + i), 220, 26 + i * 58 + 26 * Math.sin(t * 0.8 + i), 172 + (i % 3) * 20); g.stroke(); }
  for (let i = 0; i < 7; i++) {
    const right = i % 2 === 0, x = ((i * 131 + t * (22 + i * 6)) % (W + 100)) - 50, y = 48 + i * 27 + 8 * Math.sin(t * 1.4 + i), c = ["#ffb03b", "#f2604d", "#f4e36a", "#e88bd0"][i % 4];
    g.save(); g.translate(right ? x : W - x, y); g.scale(right ? 1 : -1, 1); g.fillStyle = c; g.beginPath(); g.ellipse(0, 0, 21, 11, 0, 0, 7); g.fill();
    g.beginPath(); g.moveTo(-17, 0); g.lineTo(-34, -11 + 4 * Math.sin(t * 9 + i)); g.lineTo(-34, 11 + 4 * Math.sin(t * 9 + i)); g.fill(); g.fillStyle = "#fff"; g.fillRect(-4, -10, 5, 20); g.fillStyle = "#10222c"; g.beginPath(); g.arc(12, -3, 2.4, 0, 7); g.fill(); g.restore();
  }
}

/** A small television: three drawn programmes, nothing from the internet. */
export function television() {
  const c = document.createElement("canvas"), g = c.getContext("2d")!;
  c.width = W; c.height = H;
  const map = new CanvasTexture(c);
  map.colorSpace = SRGBColorSpace;
  return { map, draw: (channel: number, t: number) => { [sea, cricket, fish][channel % CHANNELS](g, t); map.needsUpdate = true; } };
}
