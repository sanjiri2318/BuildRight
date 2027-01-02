export type Side = "N" | "S" | "E" | "W";
export type Lang = "en" | "ta";
export type RoomType = "hall" | "bedroom" | "kitchen" | "dining" | "bathroom" | "parking" | "pooja" | "stair" | "passage";
export type Rect = [number, number, number, number];

export interface Plot { width_m: number; depth_m: number; road_sides: Side[]; road_width_m: number }
export interface Room { id: string; type: RoomType; label: string | null; x: number; y: number; w: number; h: number; floor: number; attached_to: string | null; auto: boolean; foot?: Side | null; style?: Record<string, string> }
export interface Door { id: string; room: string; wall: Side; offset: number; width: number; height: number; hinge: "left" | "right"; swing: "in" | "out"; kind: "door" | "gate" | "open" | "glass"; to: string | null }
export interface Window_ { id: string; room: string; wall: Side; offset: number; width: number; height: number; sill: number }
export interface Wall { x: number; y: number; w: number; h: number; floor: number; outer: boolean; along: "x" | "y"; rail?: boolean }
export interface Column { id: string; x: number; y: number; w: number; h: number; top_floor: number }
/** Open steps to the terrace. Heights are measured from the ground floor. steps: x y w h and the top. rails: from x y z to x y z, at the feet. */
export interface OutsideStair { kind: "straight" | "double" | "spiral"; wall: Side; x: number; y: number; w: number; h: number; risers: number; riser: number; going: number; width: number; most_risers: number; arrive: [number, number];
  steps: [number, number, number, number, number][]; rails: [number, number, number, number, number, number][]; wedges: [[number, number][], number][]; pole: [number, number] | null }
export interface Terrace { stairs: "inside" | "outside" | "none"; x: number; y: number; w: number; h: number; parapet: Rect[]; parapet_height: number; outside: OutsideStair | null }
/** Paint and materials for the whole house. Colours are written as #rrggbb. */
export interface Finish { paint: string; outer: string; second: string; trim: string; inside: string; accent: string; cladding: "wood" | "brick" | "stone" | "tiles" | "ribs" | "none"; railing: "glass" | "steel" | "jali" | "wall"; terrace: "cool" | "terracotta" | "athangudi" | "stone"; drive: "paver" | "stone" | "checks" | "concrete"; look?: "modern" | "traditional" | "classic" | "minimal" | "tropical" }
export interface PaintSet { id: string; name: string; why: string; outer: string; second: string; trim: string; inside: string; accent: string; cladding: string }
/** Open roof over the floor below. Without a door it is plain roof. */
export interface Deck { floor: number; x: number; y: number; w: number; h: number; room: string | null; door: string | null }
export interface Plan { stairs: "inside" | "outside" | null; terrace: Terrace | null; decks: Deck[] | null; finish: Finish | null; plot: Plot; floors: number; rooms: Room[]; doors: Door[]; windows: Window_[]; walls: Wall[]; columns: Column[]; version: number; garden?: boolean; variant?: number }
export interface Check { rule_id: string; status: "PASS" | "WARN" | "FAIL" | "UNKNOWN"; title: string; message: string; source: string; basis: string; targets: string[] }
export interface Swing { id: string; floor: number; hinge: [number, number]; closed: [number, number]; open: [number, number] }
export interface Opening { id: string; kind: "door" | "gate" | "window" | "open" | "glass"; room: string; floor: number; rect: Rect; sill: number; height: number }
export interface Limits { front_setback_m: number; side_setback_m: number; side_one_only: boolean; rear_setback_m: number; max_fsi: number; max_built_sqm: number; max_floors: number; coverage_pct: number | null; parking_required: number }
export interface HistoryItem { version: number; undone: boolean; source: string; text: string }
/** Shapes and boxes are in metres. rect, dash and fill: x0 y0 x1 y1. line: the same. ellipse: cx cy rx ry. text: x y height words. */
export type Mark = ["rect" | "dash" | "fill" | "line" | "ellipse", number, number, number, number] | ["text", number, number, number, string];
export interface Item { id: string; kind: string; style: string; room: string; floor: number; name: string; detail: string; w: number; d: number; h: number; wall: Side | null; offset: number; rect: Rect; movable: boolean; art: Mark[]; parts: [number, number, number, number, number, number, string][] }
export interface Point { id: string; kind: string; room: string; floor: number; name: string; use: string; x: number; y: number; z: number; wall: Side | null; circuit: string; spots: [number, number][] }
export interface Board { id: string; kind: "main" | "bedside" | "panel"; room: string; at: string; floor: number; x: number; y: number; wall: Side; name: string; holds: { name: string; n: number }[]; keys: ["switch" | "big" | "regulator" | "socket", string | null][] }
export interface Choice { part: string; name: string; value: string; options: { value: string; name: string }[] }
export interface Interior {
  items: (Item & { named?: boolean })[]; points: Point[]; boards: Board[]; ceilings: { room: string; style: "plain" | "border" | "full"; name: string; clear: number }[];
  circuits: { id: string; floor: number; name: string; points: number; watts: number; wire: number; run: number; rooms: string[] }[];
  load_kw: number; tank_litres: number; tank: [number, number, number] | null; features: Record<string, Side>; finish: Finish; paints: PaintSet[]; house: { part: "cladding" | "railing" | "terrace" | "drive"; name: string; options: { value: string; name: string }[] }[]; people: number; sheets: Record<string, Record<string, Mark[]>>;
  steps: Record<string, [number, number, number, number][]>; labels: Record<string, [number, number]>; labels2: Record<string, [number, number]>;
  notes: { room: string; text: string }[]; amounts: { group: string; name: string; amount: number; unit: string }[]; groups: Record<string, string>;
  ask: { who: string; text: string }[]; choices: Record<string, Choice[]>; addable: Record<string, { kind: string; name: string }[]>;
}
/** Something in the garden, in metres on the plot. within: the thing it stands in the middle of. */
export interface Yard { id: string; kind: string; style: string; name: string; rect: Rect; tall: number; within: string | null; floor?: number; art: Mark[] }
export interface View {
  project_id: string; name: string; plan: Plan; zone: { x: number; y: number; w: number; h: number }; limits: Limits; checks: Check[];
  interior: Interior | null;
  drawing: { swings: Swing[]; openings: Opening[]; footprints: Record<string, Rect>; floor_height: number; plinth: number; terrace_label: [number, number] | null; yard: Yard[]; lift?: { rect: Rect; wall: Side } | null; /** Towers of temple-like pooja rooms: x, y, width, depth and the floor they stand on. */ towers?: [number, number, number, number, number][]; plants: { kind: "tree" | "shrub" | "flower"; x: number; y: number; r: number }[] };
  areas: { plot: number; built: number; by_floor: number[] };
  history: HistoryItem[]; can_undo: boolean; can_redo: boolean;
}
export interface Message { id?: number; role: "user" | "ai"; text: string }
export interface ProjectRow { id: string; name: string; updated_at: string; plot: Plot; floors: number; rooms: number; problems: number }
export interface Operation { op: string; params: Record<string, unknown> }
export interface PlotInput { width: number; depth: number; road_width: number; road_sides: Side[]; unit: "ft" | "m" }
export interface RuleInfo { rule_id: string; title: string; source: string | null; basis: string | null; values: Record<string, unknown> | null }
export interface Account { token: string; email: string; language: Lang }
