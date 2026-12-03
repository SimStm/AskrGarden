import { Handle, Position, type Node, type NodeProps } from "@xyflow/react";
import { memo } from "react";
import { TYPE_COLORS, tr } from "../i18n";
import type { Lang, NodeSpec } from "../types";

export type TreeNodeData = {
  spec: NodeSpec;
  lang: Lang;
  error?: string;
  warning?: string;
  summary: string;
};
export type TreeFlowNode = Node<TreeNodeData, "tree">;

const ROW = 22;

function TreeNodeView({ id, data, selected }: NodeProps<TreeFlowNode>) {
  const { spec, lang, error, warning, summary } = data;
  const rows = Math.max(spec.inputs.length, spec.outputs.length, 1);
  return (
    <div
      className={`tnode cat-${spec.category}${selected ? " selected" : ""}${error ? " has-error" : warning ? " has-warn" : ""}`}
      title={error ?? warning ?? tr(lang, spec.help)}
      data-node-id={id}
    >
      <div className="tnode-head">
        <span className="tnode-title">{tr(lang, spec.label)}</span>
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
      {summary && <div className="tnode-summary">{summary}</div>}
      {error && <div className="tnode-error">{error}</div>}
      {!error && warning && <div className="tnode-warn">{warning}</div>}
    </div>
  );
}

export default memo(TreeNodeView);
