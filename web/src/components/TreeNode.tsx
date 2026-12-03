import { Handle, NodeToolbar, Position, type Node, type NodeProps } from "@xyflow/react";
import { Box, Copy, Dices, Leaf, Palette, Scissors, Send, Shapes, Sprout, Trash2, TreePine, Unplug, Waves } from "lucide-react";
import { memo, type ReactNode } from "react";
import { TYPE_COLORS, tr } from "../i18n";
import type { Lang, NodeSpec } from "../types";

export type NodePreview = {
  /** sRGB hex of a colour factor */
  color?: string;
  /** URL of a texture thumbnail */
  image?: string;
  /** small facts shown as chips */
  chips?: string[];
  /** points of a curve param, drawn as a sparkline */
  curve?: [number, number][];
};

export type NodeActions = {
  duplicate: (id: string) => void;
  reroll: (id: string) => void;
  disconnect: (id: string) => void;
  remove: (id: string) => void;
  labels: { duplicate: string; reroll: string; disconnect: string; remove: string };
};

export type TreeNodeData = {
  spec: NodeSpec;
  lang: Lang;
  error?: string;
  warning?: string;
  preview: NodePreview;
  /** false = not connected to the output: drawn dimmed */
  live: boolean;
  busy: boolean;
  actions: NodeActions;
};
export type TreeFlowNode = Node<TreeNodeData, "tree">;

const ROW = 22;
const ICONS: Record<string, ReactNode> = {
  trunk: <TreePine size={13} />,
  branches: <Sprout size={13} />,
  volume_shape: <Shapes size={13} />,
  space_colonization: <Sprout size={13} />,
  leaves: <Leaf size={13} />,
  pbr_material: <Palette size={13} />,
  prune: <Scissors size={13} />,
  wobble: <Waves size={13} />,
  tree_output: <Send size={13} />,
};

function Sparkline({ pts }: { pts: [number, number][] }) {
  const ys = pts.map((p) => p[1]);
  const lo = Math.min(...ys);
  const hi = Math.max(...ys);
  const span = hi - lo || 1;
  const d = pts.map((p, i) => `${i ? "L" : "M"}${(p[0] * 58 + 1).toFixed(1)},${(15 - ((p[1] - lo) / span) * 13).toFixed(1)}`).join(" ");
  return (
    <svg className="tnode-spark" width="60" height="16" viewBox="0 0 60 16" aria-hidden>
      <path d={d} />
    </svg>
  );
}

function TreeNodeView({ id, data, selected }: NodeProps<TreeFlowNode>) {
  const { spec, lang, error, warning, preview, live, busy, actions } = data;
  const rows = Math.max(spec.inputs.length, spec.outputs.length, 1);
  return (
    <div
      className={`tnode cat-${spec.category}${selected ? " selected" : ""}${error ? " has-error" : warning ? " has-warn" : ""}${live ? "" : " idle"}${busy && live ? " busy" : ""}`}
      title={error ?? warning ?? tr(lang, spec.help)}
      data-node-id={id}
      data-node-type={spec.type}
    >
      <NodeToolbar isVisible={selected} position={Position.Top} offset={6} className="tnode-toolbar">
        <button type="button" title={actions.labels.duplicate} aria-label={actions.labels.duplicate} data-node-action="duplicate" onClick={() => actions.duplicate(id)}>
          <Copy size={13} />
        </button>
        <button type="button" title={actions.labels.reroll} aria-label={actions.labels.reroll} data-node-action="reroll" onClick={() => actions.reroll(id)}>
          <Dices size={13} />
        </button>
        <button type="button" title={actions.labels.disconnect} aria-label={actions.labels.disconnect} data-node-action="disconnect" onClick={() => actions.disconnect(id)}>
          <Unplug size={13} />
        </button>
        <button type="button" title={actions.labels.remove} aria-label={actions.labels.remove} data-node-action="remove" onClick={() => actions.remove(id)}>
          <Trash2 size={13} />
        </button>
      </NodeToolbar>
      <div className="tnode-head">
        <span className="tnode-title">
          {ICONS[spec.type] ?? <Box size={13} />}
          {tr(lang, spec.label)}
        </span>
        <span className="tnode-id">{id}</span>
      </div>
      <div className="tnode-ports" style={{ height: rows * ROW }}>
        {spec.inputs.map((p, i) => (
          <div key={"i" + p.name} className="tnode-port in" style={{ top: i * ROW }} title={tr(lang, p.help)}>
            <Handle
              type="target"
              position={Position.Left}
              id={p.name}
              className={`port port-${p.type}${p.multi ? " multi" : ""}`}
              style={{ background: TYPE_COLORS[p.type] }}
            />
            <span>
              {p.name}
              {p.optional ? "?" : ""}
            </span>
          </div>
        ))}
        {spec.outputs.map((p, i) => (
          <div key={"o" + p.name} className="tnode-port out" style={{ top: i * ROW }} title={tr(lang, p.help)}>
            <span>{p.name}</span>
            <Handle
              type="source"
              position={Position.Right}
              id={p.name}
              className={`port port-${p.type}`}
              style={{ background: TYPE_COLORS[p.type] }}
            />
          </div>
        ))}
      </div>
      {(preview.image || preview.color || preview.chips?.length || preview.curve) && (
        <div className="tnode-preview">
          {preview.image && <img src={preview.image} alt="" loading="lazy" draggable={false} data-node-thumb />}
          {!preview.image && preview.color && <span className="tnode-swatch" style={{ background: preview.color }} />}
          {preview.image && preview.color && <span className="tnode-swatch small" style={{ background: preview.color }} />}
          <span className="tnode-chips">
            {preview.chips?.map((c) => <span key={c}>{c}</span>)}
            {preview.curve && <Sparkline pts={preview.curve} />}
          </span>
        </div>
      )}
      {error && <div className="tnode-error">{error}</div>}
      {!error && warning && <div className="tnode-warn">{warning}</div>}
    </div>
  );
}

export default memo(TreeNodeView);
