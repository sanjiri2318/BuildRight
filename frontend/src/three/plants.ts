import { BufferGeometry, CatmullRomCurve3, Color, Float32BufferAttribute, TubeGeometry, Vector3 } from "three";

function random(seed: number) { let s = seed; return () => (s = (s * 16807) % 2147483647) / 2147483647; }

class Leaves {
  at: number[] = []; to: number[] = []; colour: number[] = [];
  /** A flat leaf from base to tip, bent light comes from the normal. */
  add(base: Vector3, tip: Vector3, side: Vector3, normal: Vector3, c: Color) {
    const mid = base.clone().lerp(tip, 0.45), a = mid.clone().add(side), b = mid.clone().sub(side);
    for (const v of [base, a, tip, base, tip, b]) { this.at.push(v.x, v.y, v.z); this.to.push(normal.x, normal.y, normal.z); this.colour.push(c.r, c.g, c.b); }
  }
  done() {
    const g = new BufferGeometry();
    g.setAttribute("position", new Float32BufferAttribute(this.at, 3)); g.setAttribute("normal", new Float32BufferAttribute(this.to, 3)); g.setAttribute("color", new Float32BufferAttribute(this.colour, 3));
    return g;
  }
}

/** A ball of leaves with a few flowers. Radius is 1. */
export function bush(count: number, leaf: number, seed: number, greens: string[], flower?: string, share = 0): BufferGeometry {
  const r = random(seed), l = new Leaves(), lumps = Array.from({ length: 7 }, () => new Vector3(r() - 0.5, (r() - 0.5) * 0.8, r() - 0.5).multiplyScalar(1.05));
  for (let i = 0; i < count; i++) {
    const n = new Vector3(r() - 0.5, r() - 0.42, r() - 0.5).normalize(), p = n.clone().multiplyScalar(0.42 + 0.18 * r()).add(lumps[i % lumps.length]);
    const dir = new Vector3(r() - 0.5, r() - 0.35, r() - 0.5).normalize().multiplyScalar(leaf), side = dir.clone().cross(n).normalize().multiplyScalar(leaf * 0.42);
    const bloom = flower && r() < share, c = new Color(bloom ? flower : greens[Math.floor(r() * greens.length)]).multiplyScalar(bloom ? 1 : 0.65 + 0.5 * Math.max(0, p.y * 0.6 + 0.5));
    l.add(p, p.clone().add(dir), side, n.lerp(p.clone().normalize(), 0.6).normalize(), c);
  }
  return l.done();
}

/** Coconut palm: trunk and crown, height in metres. */
export function palm(height: number, seed: number): { trunk: BufferGeometry; crown: BufferGeometry; top: Vector3 } {
  const r = random(seed), lean = 0.12 * height, a = r() * 6.28, top = new Vector3(Math.cos(a) * lean, height, Math.sin(a) * lean);
  const trunk = new TubeGeometry(new CatmullRomCurve3([new Vector3(0, 0, 0), new Vector3(top.x * 0.1, height * 0.35, top.z * 0.1), new Vector3(top.x * 0.5, height * 0.72, top.z * 0.5), top]), 24, 0.105, 9);
  const l = new Leaves(), up = new Vector3(0, 1, 0);
  for (let f = 0; f < 19; f++) {
    const turn = f * 2.4 + r() * 0.3, out = new Vector3(Math.cos(turn), 0, Math.sin(turn)), rise = 0.95 - (f / 19) * 1.25, long = 1.75 + r() * 0.5, across = out.clone().cross(up);
    const spot = (k: number) => top.clone().add(out.clone().multiplyScalar(long * (k - 0.12 * k * k))).add(up.clone().multiplyScalar(long * (rise * k - (0.95 + 0.1 * rise) * k * k)));
    for (let i = 1; i < 30; i++) {
      const k = i / 30, p = spot(k), next = spot(k + 0.02), run = next.clone().sub(p).normalize(), len = 0.52 * Math.sin(Math.PI * Math.min(1, k * 0.86 + 0.13)) + 0.05;
      const c = new Color(["#4d7f33", "#5f9440", "#73a348"][i % 3]).multiplyScalar(0.8 + 0.3 * r());
      for (const s of [-1, 1]) {
        const dir = across.clone().multiplyScalar(s * 0.8).add(run.clone().multiplyScalar(0.55)).add(up.clone().multiplyScalar(-0.38 - 0.3 * k)).normalize().multiplyScalar(len);
        l.add(p, p.clone().add(dir), run.clone().multiplyScalar(0.03), up.clone().add(across.clone().multiplyScalar(s * 0.5)).normalize(), c);
      }
      l.add(p.clone().addScaledVector(run, -0.05), next.addScaledVector(run, 0.05), across.clone().multiplyScalar(0.018), up, new Color("#8a8a45"));
    }
  }
  return { trunk, crown: l.done(), top };
}
