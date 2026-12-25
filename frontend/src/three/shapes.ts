import { type BufferGeometry, CatmullRomCurve3, CylinderGeometry, ExtrudeGeometry, Float32BufferAttribute, LatheGeometry, PlaneGeometry, Shape, SphereGeometry, BufferGeometry as Geometry, TubeGeometry, Vector2, Vector3 } from "three";
import { RoundedBoxGeometry } from "three/addons/geometries/RoundedBoxGeometry.js";

// Small building blocks for real-looking things. Sizes are in metres. Unless it says so, a shape stands on y = 0 and is centred on x and z.

export function block(w: number, h: number, d: number, r = 0.012, smooth = 1): Geometry {
  return new RoundedBoxGeometry(w, h, d, smooth, Math.min(r, w * 0.49, h * 0.49, d * 0.49)).translate(0, h / 2, 0);
}

/** A stuffed shape: 1 is an egg, small numbers are nearly a box. */
export function soft(w: number, h: number, d: number, flat = 0.5, round = 0.35, detail = 20): Geometry {
  const g = new SphereGeometry(1, detail, Math.round(detail * 0.6)), at = g.getAttribute("position"), to = g.getAttribute("normal");
  const p = (v: number, e: number) => Math.sign(v) * Math.abs(v) ** e;
  for (let i = 0; i < at.count; i++) {
    const y = at.getY(i), ring = Math.sqrt(Math.max(0, 1 - y * y)) || 1e-6, c = at.getX(i) / ring, s = at.getZ(i) / ring;
    at.setXYZ(i, (w / 2) * ring ** flat * p(c, round), (h / 2) * p(y, flat), (d / 2) * ring ** flat * p(s, round));
    const n = new Vector3((ring ** (2 - flat) * p(c, 2 - round)) / w, p(y, 2 - flat) / h, (ring ** (2 - flat) * p(s, 2 - round)) / d).normalize();
    to.setXYZ(i, n.x, n.y, n.z);
  }
  return g.translate(0, h / 2, 0);
}

/** Turned on a lathe: pairs of radius and height. */
export const turned = (profile: [number, number][], detail = 24): Geometry => new LatheGeometry(profile.map(([r, y]) => new Vector2(r, y)), detail);

export const rod = (r: number, h: number, top = r, detail = 14): Geometry => new CylinderGeometry(top, r, h, detail).translate(0, h / 2, 0);

export function pipe(points: [number, number, number][], r: number, detail = 10): Geometry {
  return new TubeGeometry(new CatmullRomCurve3(points.map((p) => new Vector3(...p)), false, "catmullrom", 0.3), Math.max(2, (points.length - 1) * 6), r, detail);
}

/** A flat outline in x and y, given a thickness along z. */
export function plate(points: [number, number][], thick: number, bevel = 0): Geometry {
  const s = new Shape(points.map(([x, y]) => new Vector2(x, y)));
  return new ExtrudeGeometry(s, { depth: thick, bevelEnabled: bevel > 0, bevelSize: bevel, bevelThickness: bevel, bevelSegments: 2, curveSegments: 6 });
}

/** A skin over rings of points, each ring going round x at one station. Ends are closed. */
export function skin(rings: { x: number; low: number; high: number; half: number; top?: number }[], sharp: number, around = 28): Geometry {
  const at: number[] = [], index: number[] = [], p = (v: number) => Math.sign(v) * Math.abs(v) ** sharp;
  for (const { x, low, high, half, top = half } of rings) for (let i = 0; i < around; i++) {
    const a = (i / around) * Math.PI * 2, y = p(Math.sin(a));
    at.push(x, (low + high) / 2 + ((high - low) / 2) * y, p(Math.cos(a)) * (half + (top - half) * (y * 0.5 + 0.5)));
  }
  for (let r = 0; r < rings.length - 1; r++) for (let i = 0; i < around; i++) {
    const a = r * around + i, b = r * around + ((i + 1) % around);
    index.push(a, a + around, b, b, a + around, b + around);
  }
  for (const r of [0, rings.length - 1]) {
    const c = at.length / 3, { x, low, high } = rings[r];
    at.push(x, (low + high) / 2, 0);
    for (let i = 0; i < around; i++) { const a = r * around + i, b = r * around + ((i + 1) % around); index.push(...(r ? [c, b, a] : [c, a, b])); }
  }
  const g = new Geometry();
  g.setAttribute("position", new Float32BufferAttribute(at, 3)); g.setIndex(index); g.computeVertexNormals();
  return g;
}

/** Cloth hanging in folds. */
export function drape(w: number, h: number, fold = 0.026): Geometry {
  const n = Math.max(6, Math.round(w / 0.075)), g: BufferGeometry = new PlaneGeometry(w, h, n * 6, 3), at = g.getAttribute("position");
  for (let i = 0; i < at.count; i++) at.setZ(i, fold * Math.sin((at.getX(i) / w) * n * Math.PI * 2) * (0.75 - (at.getY(i) / h) * 0.5));
  g.computeVertexNormals();
  return g.translate(0, h / 2, 0);
}
