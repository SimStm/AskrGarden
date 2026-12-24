import { Handle, NodeToolbar, Position, type Node, type NodeProps } from "@xyflow/react";
import { Copy, Dices, Trash2, Unplug } from "lucide-react";
import { memo } from "react";
import { TYPE_COLORS, tr } from "../i18n";
import { NodeIcon } from "../nodeIcons";
import type { Lang, NodeSpec } from "../types";

export type NodePreview = {
  /** sRGB hex of a colour factor */
  color?: string;
  /** URL of a texture thumbnail */
  image?: string;
  /** the line that tells it from another node of its type (nodeFacts.ts) */
  fact?: string;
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
  // one port on a side needs no name (its colour and its tooltip say the type): it sits beside the title
  const named = spec.inputs.length > 1 || spec.outputs.length > 1;
  const rows = named ? Math.max(spec.inputs.length, spec.outputs.length) : 0;
  const at = (i: number) => (named ? i * ROW + ROW / 2 : 0);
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
        {preview.image ? (
          <img className="tnode-thumb" src={preview.image} alt="" loading="lazy" draggable={false} data-node-thumb />
        ) : preview.color ? (
          <span className="tnode-thumb" style={{ background: preview.color }} />
        ) : (
          <NodeIcon type={spec.type} size={17} />
        )}
        <span className="tnode-text">
          <span className="tnode-title">{tr(lang, spec.label)}</span>
          <span className="tnode-id" title={id}>
            {preview.fact || id}
          </span>
        </span>
        {preview.curve && <Sparkline pts={preview.curve} />}
      </div>
      <div className={`tnode-ports${named ? "" : " bare"}`} style={{ height: rows * ROW }}>
        {spec.inputs.map((p, i) => (
          <div key={"i" + p.name} className="tnode-port in" style={{ top: at(i) }} title={`${p.name}: ${tr(lang, p.help)}`}>
            <Handle
              type="target"
              position={Position.Left}
              id={p.name}
              className={`port port-${p.type}${p.multi ? " multi" : ""}`}
              style={{ background: TYPE_COLORS[p.type] }}
            />
            {named && (
              <span>
                {p.name.replace(/_/g, " ")}
                {p.optional ? "?" : ""}
              </span>
            )}
          </div>
        ))}
        {spec.outputs.map((p, i) => (
          <div key={"o" + p.name} className="tnode-port out" style={{ top: at(i) }} title={`${p.name}: ${tr(lang, p.help)}`}>
            {spec.outputs.length > 1 && <span>{p.name.replace(/_/g, " ")}</span>}
            <Handle type="source" position={Position.Right} id={p.name} className={`port port-${p.type}`} style={{ background: TYPE_COLORS[p.type] }} />
          </div>
        ))}
      </div>
      {error && <div className="tnode-error">{error}</div>}
      {!error && warning && <div className="tnode-warn">{warning}</div>}
    </div>
  );
}

export default memo(TreeNodeView);
