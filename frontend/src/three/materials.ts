import { CanvasTexture, Color, DoubleSide, EquirectangularReflectionMapping, FrontSide, type Material as Mat, MeshPhysicalMaterial, MeshStandardMaterial, SRGBColorSpace } from "three";
import type { Finish } from "../api/types";
import type { Box, Surface } from "./buildScene";

/** Patterns that walls, floors and the outside can have. Tiles are drawn in their real size. */
export type Pattern = "room" | "plaster" | "slats" | "brick" | "stone" | "grain" | "grass" | "paver" | "road" | "cloth" | "none" | "panels" | "leaves" | "stripes" | "geometry" | "ribs" | "large"
  | "vitrified" | "marble" | "granite" | "planks" | "terracotta" | "athangudi" | "checks" | "kota" | "antiskid" | "small" | "wide" | "widemarble" | "slate" | "subway" | "mosaic" | "cement" | "rug" | "art" | "roof";
/** A surface with a pattern and a colour of its own, written as a kind of box. */
export const surface = (pattern: Pattern, colour: string, rough: number): Surface => `~${pattern}|${colour}|${rough}`;

type Look = [Pattern, string, number];
export const FLOORS: Record<string, Look> = { vitrified: ["vitrified", "#ebe3d5", 0.2], marble: ["marble", "#f4f2ed", 0.12], granite: ["granite", "#5b5a5c", 0.14], wood: ["planks", "#b0804f", 0.42], terracotta: ["terracotta", "#b9674a", 0.62],
  athangudi: ["athangudi", "#ecdfc4", 0.26], checks: ["checks", "#f3f1eb", 0.18], stone: ["kota", "#7f8c80", 0.42], antiskid: ["antiskid", "#d2d9da", 0.72], paver: ["small", "#bdb4a6", 0.92] };
export const WALL_TILES: Record<string, Look> = { white: ["wide", "#f6f7f6", 0.14], marble: ["widemarble", "#f1efea", 0.12], subway: ["subway", "#f5f5f1", 0.12], mosaic: ["mosaic", "#6fa3ad", 0.16], athangudi: ["athangudi", "#ecdfc4", 0.24], slate: ["slate", "#59626a", 0.5] };
/** The colour is only the usual one: a designed wall can have its own. */
export const DESIGNS: Record<string, [Pattern, string | null, number]> = { paint: ["room", null, 0.9], panels: ["panels", "#a3713f", 0.5], brick: ["brick", "#b4603f", 0.9], stone: ["stone", "#aaa195", 0.85], leaves: ["leaves", null, 0.85], stripes: ["stripes", null, 0.85], geometry: ["geometry", null, 0.7] };
const CLAD: Record<Finish["cladding"], (f: Finish) => Look> = { wood: () => ["slats", "#9a6236", 0.6], brick: () => ["brick", "#b4603f", 0.9], stone: () => ["stone", "#8d8a83", 0.88], tiles: (f) => ["large", f.second, 0.3], ribs: (f) => ["ribs", f.second, 0.75], none: (f) => ["plaster", f.outer, 0.88] };
const TERRACE: Record<Finish["terrace"], Look> = { cool: ["terracotta", "#eceeeb", 0.55], terracotta: ["terracotta", "#b9674a", 0.7], athangudi: ["athangudi", "#ecdfc4", 0.4], stone: ["kota", "#8a958a", 0.6] };
const DRIVE: Record<Finish["drive"], Look> = { paver: ["paver", "#c9c0ae", 0.9], stone: ["kota", "#8a958a", 0.7], checks: ["checks", "#e8e4da", 0.5], concrete: ["cement", "#b9b8b2", 0.95] };

const NOISE = `
varying vec3 vSpot;
float h3(vec3 p){ p=fract(p*.3183099+.1); p*=17.; return fract(p.x*p.y*p.z*(p.x+p.y+p.z)); }
float ns(vec3 x){ vec3 i=floor(x), f=fract(x); f=f*f*(3.-2.*f);
  return mix(mix(mix(h3(i),h3(i+vec3(1,0,0)),f.x),mix(h3(i+vec3(0,1,0)),h3(i+vec3(1,1,0)),f.x),f.y),
             mix(mix(h3(i+vec3(0,0,1)),h3(i+vec3(1,0,1)),f.x),mix(h3(i+vec3(0,1,1)),h3(i+vec3(1,1,1)),f.x),f.y),f.z); }
float line(float v, float w){ float d=abs(fract(v-.5)-.5), a=fwidth(v); return (1.-smoothstep(w, w+a, d))*min(1., .35+w*1.6/max(a,1e-5)); }
float grid(vec2 q, vec2 size){ return max(line(q.x,.0022/size.x),line(q.y,.0022/size.y)); }
`;
// c is the colour, p the place in metres, u runs along a wall, w is the place on the wall or floor, n is the surface direction
const PATTERN: Record<Pattern, string> = {
  none: "",
  plaster: "c *= .955 + .05*ns(p*2.3) + .035*ns(p*34.);",
  // walls get a little darker in the corners by the floor and the ceiling, as they do in a real room
  room: "c *= .97+.03*ns(p*2.3)+.02*ns(p*34.); float up=mod(p.y,FLOOR); float e=min(up,FLOOR-.12-up); c *= 1.-.2*exp(-max(e,0.)*5.);",
  slats: "float s=u/.11; float id=floor(s); c *= .78+.34*h3(vec3(id,3.,7.)); c *= .88+.2*ns(vec3(u*60., p.y*2.2+id*9., 1.)); c *= 1.-.72*line(s,.045);",
  brick: "float r=floor(p.y/.085); vec2 q=vec2(u/.235+.5*mod(r,2.), p.y/.085); c *= .8+.36*h3(vec3(floor(q),2.)); c *= .93+.12*ns(p*50.); c = mix(c, vec3(.72,.66,.58), max(line(q.x,.022),line(q.y,.06))*.8);",
  stone: "float r=floor(p.y/.17); float k=.34+.2*h3(vec3(r,1.,1.)); vec2 q=vec2(u/k+h3(vec3(r,5.,2.)), p.y/.17); c *= .68+.52*h3(vec3(floor(q),r)); c *= .82+.3*ns(p*22.); c *= 1.-.55*max(line(q.x,.015),line(q.y,.035));",
  grain: "c *= .86+.16*ns(vec3(p.x*7.,p.y*7.,p.z*7.)) + .1*ns(vec3(p.x*9.,p.y*70.,p.z*9.));",
  grass: "c *= .62+.4*ns(p*1.1)+.28*ns(p*26.)+.2*ns(p*90.);",
  paver: "vec2 q=w/.42; c *= .88+.16*h3(vec3(floor(q),4.)); c *= .93+.1*ns(p*45.); c *= 1.-.35*max(line(q.x,.018),line(q.y,.018));",
  vitrified: "vec2 q=w/.6; float g=ns(vec3(w*1.4,1.)+2.*ns(vec3(w*3.1,2.))); c*=.96+.05*h3(vec3(floor(q),4.)); c*=.95+.09*g; c*=1.-.26*grid(q,vec2(.6));",
  marble: "vec2 q=w/vec2(.6,1.2); float k=h3(vec3(floor(q),9.)); float v=abs(sin((w.x+w.y*.7)*2.4+k*6.+5.*ns(vec3(w*1.8,k*40.)))); c*=mix(.74,1.,smoothstep(0.,.13,v)); c*=.95+.07*ns(vec3(w*5.,k)); c*=1.-.2*grid(q,vec2(.6,1.2));",
  granite: "vec2 q=w/.6; float far=clamp(fwidth(w.x+w.y)*70.,0.,1.); float g=.5*ns(vec3(w*85.,1.))+.5*ns(vec3(w*210.,2.)); c*=mix(.35+1.35*g,1.02,far); c*=1.-.3*grid(q,vec2(.6));",
  planks: "float r=floor(w.x/.2); vec2 q=vec2(w.x/.2,w.y/1.2+.37*r); float id=h3(vec3(floor(q),5.)); c*=.74+.4*id; c*=.86+.2*ns(vec3(w.x*70.,w.y*3.5,id*50.)); c*=1.-.4*grid(q,vec2(.2,1.2));",
  terracotta: "vec2 q=w/.3; c*=.88+.2*h3(vec3(floor(q),4.)); c*=.94+.1*ns(vec3(w*28.,1.)); c=mix(c,c*.72+.08,grid(q,vec2(.3))*.9);",
  athangudi: "vec2 q=w/.25; vec2 f=fract(q)-.5; float a=atan(f.y,f.x), d=length(f), e=fwidth(q.x)*1.2; vec3 red=vec3(.45,.09,.06), dark=vec3(.05,.12,.11), gold=vec3(.72,.42,.09);"
    + " float s=.27+.09*cos(a*8.); c=mix(c,gold,1.-smoothstep(s,s+e,d)); s=.2+.08*cos(a*4.); c=mix(c,red,1.-smoothstep(s,s+e,d)); c=mix(c,vec3(.86,.76,.55),1.-smoothstep(.07,.07+e,d));"
    + " vec2 o=.5-abs(f); float b=length(o); c=mix(c,dark,1.-smoothstep(.2,.2+e,b)); c=mix(c,gold,1.-smoothstep(.11,.11+e,b)); c*=.94+.08*ns(vec3(w*30.,1.)); c*=1.-.25*grid(q,vec2(.25));",
  checks: "vec2 q=w/.3; vec2 i=floor(q); float k=mod(i.x+i.y,2.); c=mix(c,vec3(.035,.037,.04),k); c*=.93+.1*ns(vec3(w*4.,1.)); c*=1.-.2*grid(q,vec2(.3))*(1.-k);",
  kota: "vec2 q=w/.55; float k=h3(vec3(floor(q),4.)); c*=.82+.3*k; c*=.86+.26*ns(vec3(w*vec2(3.,7.),k*30.)); c=mix(c,c*.6,grid(q,vec2(.55)));",
  antiskid: "vec2 q=w/.3; float far=clamp(fwidth(w.x+w.y)*60.,0.,1.); c*=.95+.07*h3(vec3(floor(q),4.)); c*=mix(.86+.26*ns(vec3(w*130.,1.)),1.,far); c*=1.-.32*grid(q,vec2(.3));",
  small: "float r=floor(w.y/.2); vec2 q=vec2(w.x/.2+.5*mod(r,2.),w.y/.2); c*=.82+.28*h3(vec3(floor(q),4.)); c*=.92+.12*ns(vec3(w*50.,1.)); c*=1.-.45*grid(q,vec2(.2));",
  cement: "c*=.9+.12*ns(p*1.7)+.06*ns(p*40.); c*=1.-.3*line(w.x/1.5,.004); c*=1.-.3*line(w.y/1.5,.004);",
  wide: "vec2 q=w/vec2(.6,.3); c*=.975+.03*h3(vec3(floor(q),4.)); c*=1.-.3*grid(q,vec2(.6,.3));",
  widemarble: "vec2 q=w/vec2(.6,.3); float k=h3(vec3(floor(q),9.)); float v=abs(sin((w.x+w.y*1.3)*3.4+k*6.+5.*ns(vec3(w*2.6,k*40.)))); c*=mix(.72,1.,smoothstep(0.,.14,v)); c*=1.-.24*grid(q,vec2(.6,.3));",
  slate: "vec2 q=w/vec2(.6,.3); float k=h3(vec3(floor(q),4.)); c*=.75+.45*k; c*=.8+.38*ns(vec3(w*vec2(9.,22.),k*30.)); c=mix(c,c*.5,grid(q,vec2(.6,.3)));",
  subway: "float r=floor(w.y/.1); vec2 q=vec2(w.x/.2+.5*mod(r,2.),w.y/.1); c*=.96+.05*h3(vec3(floor(q),4.)); c=mix(c,c*.68,grid(q,vec2(.2,.1)));",
  mosaic: "vec2 q=w/.025; float far=clamp(fwidth(q.x+q.y)*.8,0.,1.); float k=h3(vec3(floor(q),4.)); c*=mix(.62+.8*k,1.02,far*.7); c=mix(c,vec3(.8),grid(q,vec2(.05))*.55*(1.-far));",
  large: "vec2 q=w/vec2(1.2,.6); c*=.93+.1*h3(vec3(floor(q),4.)); c*=.94+.1*ns(p*2.4); c*=1.-.55*grid(q,vec2(1.2,.6));",
  ribs: "float s=fract(u/.09); c*=.62+.5*sin(s*3.14159);",
  panels: "float s=fract(u/.045), k=floor(u/.6); float flute=.7+.4*sin(s*3.14159); float wide=mod(k,3.); c*=wide<1.?flute:1.; c*=.84+.2*ns(vec3(u*26.,p.y*2.,k*7.))+.05*h3(vec3(k,2.,1.)); c*=1.-.75*line(u/.6,.006); c*=wide>=1.?1.-.6*line(p.y/1.2,.004):1.;",
  stripes: "float s=smoothstep(.0,.0+fwidth(u/.16)*2.,abs(fract(u/.16)-.5)-.25); c*=mix(.8,1.06,s); c*=1.-.25*line(u/.16+.25,.01); c*=.97+.04*ns(p*60.);",
  geometry: "vec2 q=w/.42; float g=max(line(q.x+q.y*.5774,.012),max(line(q.x-q.y*.5774,.012),line(q.y*1.1547,.012))); vec2 i=vec2(floor(q.x+q.y*.5774),floor(q.x-q.y*.5774)); c*=.86+.22*h3(vec3(i,floor(q.y*1.1547))); c=mix(c,vec3(.78,.6,.3),g);",
  leaves: "vec2 q=w/vec2(.2,.26); float r=floor(q.y); q.x+=.5*mod(r,2.); vec2 f=fract(q)-.5; float t=(mod(floor(q.x)+r,2.)<1.?1.:-1.)*.6; f=mat2(cos(t),-sin(t),sin(t),cos(t))*f; float half_=.2*sqrt(max(0.,1.-pow(abs(f.y)/.46,1.6))); float e=fwidth(q.x)*1.5;"
    + " float in_=1.-smoothstep(half_-e*.5,half_+e*.5,abs(f.x)); vec3 deep=c*vec3(.55,.66,.6); vec3 leaf=mix(deep,deep*1.22,step(0.,f.x)); leaf=mix(leaf,c*1.05,1.-smoothstep(.008,.008+e,abs(f.x))); c=mix(c*1.02,leaf,in_*step(abs(f.y),.46));",
  rug: "vec2 q=w/.16; vec2 f=abs(fract(q)-.5); float d=f.x+f.y; float e=fwidth(q.x)*1.5; c=mix(c,c*.62,smoothstep(.3-e,.3+e,d)*(1.-smoothstep(.42-e,.42+e,d))); c=mix(c,c*1.25,1.-smoothstep(.12-e,.12+e,d)); c*=.86+.2*ns(p*150.);",
  art: "float h=fract(p.y*.37)*9.; float a=ns(vec3(u*3.,1.,7.))*.35, y=mod(p.y,FLOOR)-1.35; vec3 sky=mix(vec3(.93,.86,.74),c,clamp(y*1.1,0.,.6)); float r1=.3+a*.5+.1*sin(u*5.), r2=.18+.12*sin(u*4.+1.7)+.08*ns(vec3(u*7.,3.,1.)); vec3 q=sky; q=mix(q,c*.85,1.-smoothstep(r1,r1+.01,y)); q=mix(q,c*.4,1.-smoothstep(r2,r2+.008,y)); float s=length(vec2(fract(u*1.6)-.5,(y-.42)*1.6)); q=mix(q,vec3(.9,.42,.13),1.-smoothstep(.055,.065,s)); c=q*(.93+.1*ns(p*60.));",
  roof: "float t=u/.21+.5*mod(floor(p.y/.1),2.)*0.; float k=fract(t); c*=.5+.62*sin(k*3.14159); float r=p.y/.1; c*=.72+.36*fract(r); c*=.84+.28*h3(vec3(floor(t),floor(r),3.)); c*=.92+.14*ns(p*30.);",
  road: "c *= .84+.14*ns(p*.8)+.22*ns(p*75.);",
  cloth: "c *= .9+.12*ns(p*140.)+.05*ns(p*9.);",
};

let storey = 3;
/** Tells the wall pattern how high one floor is. */
export const setStorey = (h: number) => { storey = h; };

export function patterned<T extends Mat>(m: T, pattern: Pattern): T {
  if (pattern === "none") return m;
  m.onBeforeCompile = (s) => {
    s.vertexShader = s.vertexShader.replace("#include <common>", "#include <common>\nvarying vec3 vSpot;")
      .replace("#include <project_vertex>", `#include <project_vertex>
      vec4 spot=vec4(transformed,1.);
      #ifdef USE_INSTANCING
      spot=instanceMatrix*spot;
      #endif
      vSpot=(modelMatrix*spot).xyz;`);
    s.fragmentShader = s.fragmentShader.replace("#include <common>", `#include <common>\n#define FLOOR ${storey.toFixed(3)}\n${NOISE}`)
      .replace("#include <color_fragment>", `#include <color_fragment>
      { vec3 p=vSpot; vec3 n=abs(normalize(cross(dFdx(p),dFdy(p)))); float u=n.x>n.z?p.z:p.x; vec2 w=n.y>.6?p.xz:vec2(u,p.y); vec3 c=diffuseColor.rgb; ${PATTERN[pattern]} diffuseColor.rgb=c; }`);
  };
  m.customProgramCacheKey = () => pattern + storey;
  return m;
}

type Kind = Box["kind"];
type Plain = Exclude<Kind, Surface>;
const COLOUR: Partial<Record<Plain, string>> = { iron: "#2b3033", leaf: "#4f8436", clay: "#a9583a", soil: "#4a382b", pillar: "#a8402f", slab: "#d6cfbf", step: "#d9cfbc", frame: "#ffffff",
  wood: "#a8713f", dark: "#4b3726", cloth: "#4b7f86", pale: "#eae1cf", white: "#ffffff", stone: "#4c4d4c", steel: "#c9d0d2", screen: "#0d0f11", brass: "#d8a840", car: "#a02f35",
  linen: "#fbf8f1", accent: "#d49b45", shade2: "#8fa6a3", pale2: "#e9d3a4", chrome: "#dfe5e8", ceramic: "#fdfdfb", ceramic2: "#f3f1ea", mirror: "#eef4f6", black: "#17191b", fan: "#4a3226", tyre: "#1d1e20", tail: "#c8372f", curtain: "#eadfca", sink: "#a9b1b5", tilewet: "#8f979a", door: "#7d4a26", doorin: "#925a31" };
const PATTERNS: Partial<Record<Plain, Pattern>> = { outer: "plaster", inner: "room", slab: "plaster", step: "cement", second: "plaster", wood: "grain", dark: "grain", cloth: "cloth", linen: "cloth", accent: "cloth", shade2: "cloth", curtain: "cloth", tilewet: "antiskid", door: "grain", doorin: "grain" };
const ROUGH: Partial<Record<Plain, number>> = { screen: 0.08, stone: 0.18, steel: 0.28, white: 0.35, wood: 0.5, dark: 0.45, pale: 0.6, brass: 0.3, iron: 0.45, frame: 0.4, linen: 0.95, accent: 0.95, shade2: 0.95, pale2: 0.5, chrome: 0.14, ceramic: 0.1, ceramic2: 0.22, mirror: 0.02, black: 0.35, fan: 0.35, tyre: 0.9, tail: 0.2, curtain: 0.95, sink: 0.35, tilewet: 0.25, door: 0.42, doorin: 0.42 };
const METAL: Partial<Record<Plain, number>> = { steel: 0.55, brass: 0.75, chrome: 0.9, mirror: 1, sink: 0.8, fan: 0.3 };

const looks = new Map<string, Look>();
/** What a surface kind stands for. */
function read(kind: Surface): Look {
  if (!looks.has(kind)) { const [pattern, colour, rough] = kind.slice(1).split("|"); looks.set(kind, [pattern as Pattern, colour, Number(rough)]); }
  return looks.get(kind)!;
}

export function material(kind: Kind, finish: Finish, evening: boolean, hidePillars: boolean): Mat {
  if (kind === "glass") return new MeshPhysicalMaterial({ color: evening ? "#ffd9a0" : "#5f8fa3", transparent: true, opacity: evening ? 0.72 : 0.42, roughness: 0.03, clearcoat: 1, clearcoatRoughness: 0.02,
    envMapIntensity: 1.6, emissive: new Color("#ffb95e"), emissiveIntensity: evening ? 0.85 : 0, side: DoubleSide });
  if (kind === "rail") return new MeshPhysicalMaterial({ color: "#a9cfd8", transparent: true, opacity: 0.28, roughness: 0.02, clearcoat: 1, envMapIntensity: 1.8, side: DoubleSide });
  if (kind === "water") return new MeshPhysicalMaterial({ color: "#3f8f9c", transparent: true, opacity: 0.74, roughness: 0.04, clearcoat: 1, clearcoatRoughness: 0.03, envMapIntensity: 1.5 });
  if (kind === "spray") return new MeshStandardMaterial({ color: "#e9f6fb", transparent: true, opacity: 0.7, roughness: 0.1 });
  if (kind === "lamp") return new MeshStandardMaterial({ color: "#fff3d6", emissive: "#ffc46b", emissiveIntensity: evening ? 3 : 0.35 });
  if (kind === "glow") return new MeshStandardMaterial({ color: "#fffaf0", emissive: "#ffe2b0", emissiveIntensity: evening ? 2.6 : 0.9 });
  if (kind === "shade") return new MeshStandardMaterial({ color: "#f6e3c0", emissive: "#ffb964", emissiveIntensity: evening ? 0.9 : 0.12, side: DoubleSide, roughness: 0.9 });
  if (kind === "paint") return new MeshPhysicalMaterial({ color: "#9c1f28", roughness: 0.3, metalness: 0.25, clearcoat: 1, clearcoatRoughness: 0.05 });
  const look: Look | null = kind.startsWith("~") ? read(kind as Surface) : kind === "clad" ? CLAD[finish.cladding](finish) : kind === "terrace" ? TERRACE[finish.terrace] : kind === "paver" ? DRIVE[finish.drive] : null;
  if (look) return patterned(new MeshStandardMaterial({ color: look[1], roughness: look[2], envMapIntensity: ["slats", "panels", "planks"].includes(look[0]) ? 0.75 : 1 }), look[0]);
  const k = kind as Plain, own: Partial<Record<Plain, string>> = { outer: finish.outer, second: finish.second, trim: finish.trim, inner: finish.inside, accent: finish.accent, ...(hidePillars && { pillar: finish.outer }) };
  const m = new MeshStandardMaterial({ color: own[k] ?? COLOUR[k]!, roughness: ROUGH[k] ?? 0.88, envMapIntensity: k === "wood" || k === "dark" ? 0.75 : 1, metalness: METAL[k] ?? 0, side: k === "ceramic" || k === "curtain" || k === "mirror" || k === "leaf" ? DoubleSide : FrontSide });
  return patterned(m, PATTERNS[k] ?? "none");
}

export const HAZE = { day: "#dfe8e6", evening: "#d79c86" };

/** Sky, clouds and horizon, drawn once. The soft one has little colour: it lights the house, so that white walls stay white. */
export function sky(evening: boolean, soft = false): CanvasTexture {
  const c = document.createElement("canvas"), W = 1024, H = 512, small = soft ? 4 : 1, g = c.getContext("2d")!;
  c.width = W / small; c.height = H / small; g.scale(1 / small, 1 / small);                            // light needs no detail, and a small picture is quick to prepare
  const up = g.createLinearGradient(0, 0, 0, H / 2);
  for (const [k, v] of (evening ? [[0, "#0f1c3d"], [0.55, "#24376b"], [0.78, "#5a5688"], [0.9, "#a9718c"], [1, HAZE.evening]] : [[0, "#2f7fc6"], [0.5, "#6fb0de"], [0.88, "#bcdcec"], [1, HAZE.day]]) as [number, string][]) up.addColorStop(k, v);
  g.fillStyle = up; g.fillRect(0, 0, W, H / 2 + 1);
  let seed = 7;
  const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  if (evening) for (let i = 0; i < 160; i++) { g.fillStyle = `rgba(255,255,255,${0.2 + rnd() * 0.6})`; g.fillRect(rnd() * W, rnd() * H * 0.26, 1, 1); }
  if (!soft) for (let i = 0; i < 26; i++) {
    const x = rnd() * W, y = H * (0.2 + rnd() * 0.23), size = 20 + rnd() * 40;
    for (let j = 0; j < 16; j++) {
      const px = x + (rnd() - 0.5) * size * 4.2, py = y + (rnd() - 0.6) * size * 0.42, r = size * (0.25 + rnd() * 0.42), a = evening ? 0.1 : 0.2;
      for (const dx of [-W, 0, W]) {
        const f = g.createRadialGradient(px + dx, py, 0, px + dx, py, r);
        f.addColorStop(0, evening ? `rgba(255,176,150,${a})` : `rgba(255,255,255,${a})`); f.addColorStop(1, "rgba(255,255,255,0)");
        g.fillStyle = f; g.fillRect(px + dx - r, py - r, 2 * r, 2 * r);
      }
    }
  }
  const down = g.createLinearGradient(0, H / 2, 0, H);
  const haze = evening ? HAZE.evening : HAZE.day;
  down.addColorStop(0, haze); down.addColorStop(0.12, haze); down.addColorStop(0.4, evening ? "#4a4648" : "#b9b8a4"); down.addColorStop(1, evening ? "#3a3838" : "#aaa794");
  g.fillStyle = down; g.fillRect(0, H / 2, W, H / 2);
  if (soft) { g.fillStyle = evening ? "#8f8ba8a8" : "#f4f1eab4"; g.fillRect(0, 0, W, H); }
  const t = new CanvasTexture(c);
  t.mapping = EquirectangularReflectionMapping; t.colorSpace = SRGBColorSpace;
  return t;
}
