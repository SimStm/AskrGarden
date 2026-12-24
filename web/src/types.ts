// Shapes shared with the Python server (treegen/nodes/base.py catalog, treegen/project.py document).

export type Lang = "pt" | "en";
export type Text = { en: string; pt: string };

export interface PortSpec {
  name: string;
  type: string; // skeleton | foliage | volume | mesh | material
  multi: boolean;
  optional: boolean;
  help: Text;
}

export interface ParamSpec {
  name: string;
  kind: "bool" | "enum" | "float" | "int" | "list" | "object" | "path" | "string" | "texture" | "vec3";
  default: unknown;
  min: number | null;
  max: number | null;
  step: number | null;
  /** "m", "°", "Hz" or "" */
  unit?: string;
  options: string[];
  varying: boolean;
  group: string;
  label: Text;
  help: Text;
  /** kind "object": one labelled control per key */
  fields?: ObjectFieldSpec[];
}

export interface ObjectFieldSpec {
  name: string;
  kind: "bool" | "int" | "float" | "enum";
  label: Text;
  help: Text;
  min?: number;
  max?: number;
  step?: number;
  options?: (string | number)[];
}

export interface NodeSpec {
  type: string;
  category: string;
  label: Text;
  help: Text;
  unique: boolean;
  inputs: PortSpec[];
  outputs: PortSpec[];
  params: ParamSpec[];
}

export interface Catalog {
  format: string;
  generator: string;
  value_types: string[];
  nodes: NodeSpec[];
}

export interface DocNode {
  id: string;
  type: string;
  params: Record<string, unknown>;
}

export interface DocEdge {
  from: string; // "node.port"
  to: string;
}

export interface TreeDoc {
  format: string;
  schema_version: number;
  generator?: string;
  name: string;
  units?: string;
  up_axis?: string;
  seed: number;
  graph: { nodes: DocNode[]; edges: DocEdge[] };
  export?: Record<string, unknown>;
  editor?: { positions: Record<string, [number, number]>; viewport?: { x: number; y: number; zoom: number } };
  /** where an imported tree came from; `spm.original` is the .spm file it was converted from */
  source?: {
    spm?: { original?: string; light?: FileLight; [k: string]: unknown };
    [k: string]: unknown;
  };
}

/** The sun and sky an imported file was saved with: degrees (0 = +Z, 90 = +X; above the horizon) and sRGB 0-1. */
export interface FileLight {
  azimuth: number;
  elevation: number;
  color: [number, number, number];
  intensity: number;
  sky: [number, number, number];
  horizon: [number, number, number];
  ground: [number, number, number];
  ambient: number;
}

export interface Issue {
  node: string | null;
  path?: string;
  message: string;
}

export interface LodStats {
  index: number;
  detail: number;
  vertices: number;
  triangles: number;
}

/** One bone of the exported skeleton (treegen/bones.py), parents first. */
export interface BoneRow {
  name: string;
  parent: number;
  head: [number, number, number];
  tail: [number, number, number];
  radius: number;
  level: number;
}

export interface BuildInfo {
  ok: boolean;
  errors?: Issue[];
  glb?: string;
  bytes?: number;
  server_ms?: number;
  /** material name -> texture slot -> file, also those a texture pack's manifest brings */
  materials?: Record<string, Record<string, string>>;
  stats?: { stems?: number; leaves?: number; build_ms?: number; lods?: LodStats[]; [k: string]: unknown };
  warnings?: Issue[];
  skeleton?: { level: number; points: [number, number, number][] }[];
  metadata?: { bones?: BoneRow[]; [k: string]: unknown };
  /** true: fast low-detail draft build shown while the full build runs */
  draft?: boolean;
  /** true: a newer build replaced this one before it finished */
  cancelled?: boolean;
}

/** A varying numeric param: a constant, a constant with variance, or a curve. With `value` and `curve` together the
 *  curve multiplies the value; `above` holds more factors, read where the parent stands on its own parent, and so on.
 *  `even`: those curves leave the variance alone. */
export type Varying =
  | number
  | { value: number; variance?: number; above?: [number, number][][]; even?: boolean }
  | { value?: number; curve: [number, number][]; domain: string; variance?: number; above?: [number, number][][]; even?: boolean };
