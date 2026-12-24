// "Skeleton": the bones exported with the tree (tree_output, group "bones"), how many, and the list of them. The 3D
// view draws them while this panel is in front (App.tsx).
import { Bone } from "lucide-react";
import { useMemo } from "react";
import { t } from "../i18n";
import type { BoneRow, DocNode, Lang, NodeSpec } from "../types";
import { ParamList } from "./Inspector";

/** Bones of one branch, base to tip. */
function chains(bones: BoneRow[]): { level: number; bones: number[] }[] {
  const out: { level: number; bones: number[] }[] = [];
  const of = new Map<number, number>();
  bones.forEach((b, i) => {
    if (b.parent < 0) return; // the root holds the tree, it moves nothing by itself
    const joined = b.parent > 0 && of.has(b.parent) && b.name.replace(/_\d+$/, "") === bones[b.parent].name.replace(/_\d+$/, "");
    const at = joined ? of.get(b.parent)! : out.push({ level: b.level, bones: [] }) - 1;
    out[at].bones.push(i);
    of.set(i, at);
  });
  return out;
}

export default function BonesPanel({
  node,
  spec,
  bones,
  picked,
  lang,
  project,
  onPick,
  onParam,
}: {
  node: DocNode;
  spec: NodeSpec;
  bones: BoneRow[] | undefined;
  picked: number | null;
  lang: Lang;
  project: string | null;
  onPick: (bone: number | null) => void;
  onParam: (id: string, name: string, value: unknown) => void;
}) {
  const on = node.params.bones === true;
  const rows = useMemo(() => chains(bones ?? []), [bones]);
  const params = spec.params.filter((p) => p.group === "bones" && (on || p.name === "bones"));
  const metres = (v: number) => v.toLocaleString(lang === "pt" ? "pt-BR" : "en", { maximumFractionDigits: 2 });
  return (
    <div className="bones" data-bones-panel={on ? (bones?.length ?? 0) : "off"}>
      <div className="bones-params">
        <ParamList node={node} spec={spec} params={params} lang={lang} project={project} open onParam={onParam} />
        <p className="hint">{t(lang, "bonesHelp")}</p>
      </div>
      {on && (
        <div className="bones-list">
          {rows.map((c) => {
            const first = bones![c.bones[0]];
            const length = c.bones.reduce((sum, i) => sum + Math.hypot(...bones![i].tail.map((v, k) => v - bones![i].head[k])), 0);
            const active = picked !== null && c.bones.includes(picked);
            return (
              <div key={c.bones[0]} className={`ol-row${active ? " on" : ""}`}>
                <button type="button" className="ol-main" data-bone={c.bones[0]} onClick={() => onPick(active ? null : c.bones[0])}>
                  <Bone size={14} />
                  <span className="ol-label">{first.name.replace(/_\d+$/, "")}</span>
                  <span className="ol-fact">
                    {c.bones.length} · {metres(length)} m
                  </span>
                </button>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
