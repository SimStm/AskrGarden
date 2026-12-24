// One drawn icon per node type (original drawings, 24 x 24 stroke icons that take the text colour), used by the
// Nodes panel, the graph's "add node" menu and the node headers. A new node type gets its icon here.
import type { ReactNode } from "react";

const P: Record<string, ReactNode> = {
  // a tapering stem standing on the ground
  trunk: (
    <>
      <path d="M9 21c.6-6 1.4-12 2-18h2c.6 6 1.4 12 2 18" />
      <path d="M5 21h14" />
      <path d="M11.4 13.5l1.4 1" />
    </>
  ),
  // child stems leaving a parent stem
  branches: (
    <>
      <path d="M12 21V4" />
      <path d="M12 17l-5-4" />
      <path d="M12 13l6-5" />
      <path d="M12 9L8 5" />
    </>
  ),
  // stems growing toward scattered attraction points
  space_colonization: (
    <>
      <path d="M12 21v-6" />
      <path d="M12 15l-4-4.5" />
      <path d="M12 15l4-5" />
      <path d="M8 10.5V8" />
      <circle cx="6" cy="5" r="1" fill="currentColor" stroke="none" />
      <circle cx="11.5" cy="4" r="1" fill="currentColor" stroke="none" />
      <circle cx="17.5" cy="5.5" r="1" fill="currentColor" stroke="none" />
      <circle cx="19" cy="11" r="1" fill="currentColor" stroke="none" />
      <circle cx="4.5" cy="10" r="1" fill="currentColor" stroke="none" />
    </>
  ),
  // a closed shape (the crown's envelope) over a stem
  volume_shape: (
    <>
      <ellipse cx="12" cy="10" rx="7.5" ry="7" strokeDasharray="2.6 2.6" />
      <path d="M12 21v-6" />
    </>
  ),
  // a stem bent to one side, with the direction arrow
  bend: (
    <>
      <path d="M6 21c0-8 3-13 11-14" />
      <path d="M14 4l3.5 3-3 3.5" />
    </>
  ),
  // a branch cut off its stem
  prune: (
    <>
      <path d="M9 21V4" />
      <path d="M9 14l3-2.6" />
      <path d="M16 8l3-2.6" />
      <path d="M12.5 7.5l4 5" strokeDasharray="1.6 2.2" />
    </>
  ),
  // thin children merging into a thicker parent (pipe model)
  radius_rule: (
    <>
      <path d="M12 21v-8" strokeWidth="3.6" />
      <path d="M12 13L7 4" strokeWidth="1.3" />
      <path d="M12 13l5-9" strokeWidth="1.3" />
      <path d="M12 13V5" strokeWidth="1.3" />
    </>
  ),
  // a stem with gentle waves
  wobble: <path d="M12 21c-5-2 4-4.5 0-6.5s4-4.5 0-6.5 2-3.5 0-5" />,
  // a leaf with its midrib
  leaves: (
    <>
      <path d="M5 19C5 9.5 10.5 4 20 4c0 9.5-5.5 15-15 15z" />
      <path d="M5 19L15 9" />
    </>
  ),
  // a tube of bark with its rings
  bark_mesher: (
    <>
      <ellipse cx="12" cy="5" rx="5" ry="2" />
      <path d="M7 5v14a5 2 0 0010 0V5" />
      <path d="M7 12a5 2 0 0010 0" />
      <path d="M12 7v14" strokeWidth="1.2" />
    </>
  ),
  // a leaf card: a quad split in two triangles
  leaf_mesher: (
    <>
      <path d="M4 8.5l9.5-4.5L20 15.5 10.5 20z" />
      <path d="M4 8.5l16 7" />
      <path d="M11 9.5c2.5-.5 4 .5 4.5 2.5" strokeWidth="1.2" />
    </>
  ),
  // a mesh brought from a file
  mesh_input: (
    <>
      <path d="M12 3l8 4.5v9L12 21l-8-4.5v-9z" />
      <path d="M4 7.5l8 4.5 8-4.5" />
      <path d="M12 12v9" />
    </>
  ),
  // a shaded ball: a material
  pbr_material: (
    <>
      <circle cx="12" cy="12" r="8.5" />
      <path d="M7.5 10a5 5 0 014-3.6" />
      <path d="M3.8 13.5c5 2.6 11.400 2.6 16.400 0" strokeWidth="1.2" />
    </>
  ),
  // the finished tree leaving the graph
  tree_output: (
    <>
      <circle cx="9.5" cy="9" r="5.5" />
      <path d="M9.500 14.500V21" />
      <path d="M15 18.500h6" />
      <path d="M18.500 16l2.500 2.500-2.500 2.500" />
    </>
  ),
  // a stem splitting into two limbs
  stem_fork: (
    <>
      <path d="M12 21v-6" />
      <path d="M12 15c-1.5-4.5-4-6.5-7.5-8" />
      <path d="M12 15c1.5-4.5 4-6.5 7.5-8" />
    </>
  ),
  // a small tree beside a grown one
  age: (
    <>
      <path d="M5 21v-5" />
      <circle cx="5" cy="14" r="2" />
      <path d="M15 21v-9" />
      <circle cx="15" cy="8" r="5" />
    </>
  ),
  // a curved frond spine with paired leaflets
  fronds: (
    <>
      <path d="M4.5 20c1.5-7 5-11.5 12.5-15" />
      <path d="M6.4 14.3l2.3 1.2M6.4 14.3l-2.3-1.2" />
      <path d="M9.1 10.5l1.8 1.6M9.1 10.5l-1.8-1.6" />
      <path d="M13 7.2l1.2 1.8M13 7.2l-1.2-1.8" />
    </>
  ),
  // a recursive branching rule (twig)
  lsystem: (
    <>
      <path d="M12 21v-6" />
      <path d="M12 15l-4.5-4.5" />
      <path d="M12 15l4.5-4.5" />
      <path d="M7.5 10.5L5 7" />
      <path d="M7.5 10.5l2-3.5" />
      <path d="M16.5 10.5L14.5 7" />
      <path d="M16.5 10.5L19 7" />
      <circle cx="12" cy="15" r="1" fill="currentColor" stroke="none" />
      <circle cx="7.5" cy="10.5" r="1" fill="currentColor" stroke="none" />
      <circle cx="16.5" cy="10.5" r="1" fill="currentColor" stroke="none" />
    </>
  ),
  // a magnet pulling a stem
  force: (
    <>
      <path d="M7 4v8a5 5 0 0010 0V4" />
      <path d="M7 4h3.4v8a1.6 1.6 0 003.2 0V4H17" />
      <path d="M7 8h3.4M13.6 8H17" />
      <path d="M12 20.5v-1" />
    </>
  ),
  // cards standing along a stem
  fins: (
    <>
      <path d="M12 21V3" />
      <path d="M12 6l6-2.5v5L12 11" />
      <path d="M12 12l-6-2.5v5L12 17" />
    </>
  ),
  // a patch lying on the bark
  decals: (
    <>
      <path d="M8 21V3M16 21V3" />
      <path d="M8 9.5c3-2 5-1 8 .2v5c-3 1.6-5.4 1.4-8 0z" fill="currentColor" fillOpacity="0.35" />
    </>
  ),
  // the closed end of a cut stem
  cap: (
    <>
      <ellipse cx="12" cy="7" rx="6" ry="2.8" />
      <path d="M6 7v13M18 7v13" />
      <ellipse cx="12" cy="7" rx="2.4" ry="1" />
    </>
  ),
  // a bump on the bark
  knots: (
    <>
      <path d="M8 21V3" />
      <path d="M15 21v-4.5c0-1.5 3.5-2 3.5-4.5S15 9 15 7.5V3" />
      <circle cx="14" cy="12" r="1.6" />
    </>
  ),
};

const FALLBACK = <path d="M12 3l8 4.5v9L12 21l-8-4.5v-9z" />;

/** The icon of each category: one of its nodes stands for the group. */
export const CATEGORY_ICON: Record<string, string> = {
  generators: "trunk",
  modifiers: "bend",
  foliage: "leaves",
  meshers: "bark_mesher",
  materials: "pbr_material",
  output: "tree_output",
};

export function NodeIcon({ type, size = 14, className }: { type: string; size?: number; className?: string }) {
  return (
    <svg
      className={`node-icon${className ? " " + className : ""}`}
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={1.9}
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden
      data-node-icon={type}
    >
      {P[type] ?? FALLBACK}
    </svg>
  );
}
