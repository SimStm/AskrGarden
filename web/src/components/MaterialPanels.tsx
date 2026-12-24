// The materials workspace: the list of the tree's materials, and every map of the chosen one at a glance.
import { ImageOff, Leaf, Plus, Upload } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { api } from "../api";
import { linearToHex } from "../color";
import { splitRef, specOf } from "../docOps";
import { optionLabel, t, tr } from "../i18n";
import { SEASONS } from "../seasons";
import type { Catalog, DocNode, Lang, ParamSpec, TreeDoc } from "../types";
import { Spinner, toast } from "../ui";
import { isImage, uploadTexture } from "../upload";
import { invalidateFiles } from "./Fields";
import type { SeasonControl } from "./ViewportBar";

export const materialsOf = (doc: TreeDoc): DocNode[] => doc.graph.nodes.filter((n) => n.type === "pbr_material");
export const materialName = (n: DocNode): string => (typeof n.params.name === "string" && n.params.name) || n.id;
const pathOf = (v: unknown): string => (v && typeof v === "object" ? ((v as { path?: string }).path ?? "") : "");

/** the files the last build used, by material name (a texture pack brings its maps through its manifest) */
type Used = Record<string, Record<string, string>> | undefined;

function Swatch({ node, project, used }: { node: DocNode; project: string | null; used: Used }) {
  const src = pathOf(node.params.base_color) || used?.[materialName(node)]?.base_color;
  const f = node.params.base_color_factor as number[] | undefined;
  const colour = Array.isArray(f) && f.length >= 3 ? linearToHex(f) : "#888888";
  return <span className="mat-swatch" style={{ background: colour }}>{src && <img src={api.fileUrl(src, project)} alt="" loading="lazy" draggable={false} />}</span>;
}

export function MaterialsPanel({
  doc,
  catalog,
  lang,
  project,
  selection,
  onSelect,
  onAdd,
  season,
  used,
}: {
  doc: TreeDoc;
  catalog: Catalog;
  lang: Lang;
  project: string | null;
  selection: string[];
  onSelect: (ids: string[]) => void;
  onAdd: () => void;
  season: SeasonControl;
  used: Used;
}) {
  const mats = materialsOf(doc);
  const users = useMemo(() => {
    const m = new Map<string, string[]>();
    for (const e of doc.graph.edges) {
      const [from] = splitRef(e.from);
      const to = doc.graph.nodes.find((n) => n.id === splitRef(e.to)[0]);
      const label = to && specOf(catalog, to.type)?.label;
      if (label) m.set(from, [...(m.get(from) ?? []), tr(lang, label)]);
    }
    return m;
  }, [doc.graph, catalog, lang]); // eslint-disable-line react-hooks/exhaustive-deps
  return (
    <div className="list-panel" data-materials-panel>
      {!mats.length && <p className="muted empty-note">{t(lang, "noMaterials")}</p>}
      {mats.map((n) => (
        <div key={n.id} className={`ol-row tall${selection.includes(n.id) ? " on" : ""}`}>
          <button type="button" className="ol-main" data-material={n.id} onClick={() => onSelect([n.id])} title={n.id}>
            <Swatch node={n} project={project} used={used} />
            <span className="ol-text">
              <span className="ol-label">{materialName(n)}</span>
              <span className="ol-fact">{[...new Set(users.get(n.id) ?? [])].join(", ") || t(lang, "notUsed")}</span>
            </span>
          </button>
        </div>
      ))}
      <button type="button" className="ol-add" onClick={onAdd} data-material-add>
        <Plus size={14} /> {t(lang, "addMaterial")}
      </button>
      {season.onEdit && (
        <section className="season-sets" data-season-sets>
          <h3>
            <Leaf size={13} /> {t(lang, "seasonSets")}
          </h3>
          <div className="vp-choices">
            {["none", ...SEASONS].map((s) => (
              <button key={s} type="button" className={season.value === s ? "on" : ""} data-value={s} disabled={!season.ready} onClick={() => season.onPick(s)}>
                {optionLabel(lang, s)}
              </button>
            ))}
          </div>
          <p className="muted vp-note">{t(lang, season.ready ? "seasonHelp" : "seasonMissing")}</p>
          <button type="button" className="chip-btn" onClick={season.onEdit}>
            {t(lang, season.ready ? "seasonEdit" : "seasonSuggest")}
          </button>
        </section>
      )}
    </div>
  );
}

function MapTile({ spec, value, packed, lang, project, onChange }: { spec: ParamSpec; value: unknown; packed?: string; lang: Lang; project: string | null; onChange: (v: unknown) => void }) {
  const own = pathOf(value);
  const src = own || packed || "";
  const [over, setOver] = useState(false);
  const [busy, setBusy] = useState(false);
  const [broken, setBroken] = useState(false);
  const input = useRef<HTMLInputElement>(null);
  useEffect(() => setBroken(false), [src]);
  const send = async (file: File | undefined) => {
    if (!file) return;
    if (!isImage(file)) return toast(t(lang, "notAnImage"), "error");
    setBusy(true);
    try {
      const path = await uploadTexture(file, file.name, project);
      const old = value && typeof value === "object" ? value : {};
      const srgb = ["base_color", "translucency", "emissive"].includes(spec.name);
      onChange({
        color_space: srgb ? "srgb" : "linear",
        channel: spec.name === "base_color" ? "rgba" : "rgb",
        ...(spec.name === "normal" ? { normal_convention: "opengl" } : {}),
        ...old,
        path,
      });
      invalidateFiles();
    } catch (e) {
      toast((e as Error).message, "error");
    } finally {
      setBusy(false);
    }
  };
  return (
    <button
      type="button"
      className={`map-tile${over ? " over" : ""}${src ? " has" : ""}`}
      data-map={spec.name}
      title={src || `${tr(lang, spec.help)} ${t(lang, "mapsDrop")}`}
      onClick={() => input.current?.click()}
      onDragOver={(e) => {
        if (!e.dataTransfer.types.includes("Files")) return;
        e.preventDefault();
        setOver(true);
      }}
      onDragLeave={() => setOver(false)}
      onDrop={(e) => {
        e.preventDefault();
        e.stopPropagation();
        setOver(false);
        void send(e.dataTransfer.files?.[0]);
      }}
    >
      <span className="map-name">{t(lang, `map_${spec.name}` as Parameters<typeof t>[1])}</span>
      <span className="map-view">
        {busy ? (
          <Spinner size={18} />
        ) : src && !broken ? (
          <img src={api.fileUrl(src, project)} alt="" loading="lazy" draggable={false} onError={() => setBroken(true)} />
        ) : src ? (
          <ImageOff size={18} />
        ) : (
          <Upload size={16} />
        )}
      </span>
      <span className="map-file">{!src ? t(lang, "mapEmpty") : own ? src.split("/").pop() : `${src.split("/").pop()} (${t(lang, "mapFromPack")})`}</span>
      <input ref={input} type="file" accept="image/*" hidden onClick={(e) => e.stopPropagation()} onChange={(e) => void send(e.target.files?.[0])} />
    </button>
  );
}

const ORDER = ["base_color", "opacity", "normal", "roughness", "occlusion", "height", "translucency", "metallic", "tint_mask", "emissive"];

export function MapsPanel({
  node,
  catalog,
  lang,
  project,
  onParam,
  used,
}: {
  used: Used;
  node: DocNode | undefined;
  catalog: Catalog;
  lang: Lang;
  project: string | null;
  onParam: (id: string, name: string, value: unknown) => void;
}) {
  const spec = node && specOf(catalog, node.type);
  if (!node || !spec) return <div className="list-panel muted empty-note">{t(lang, "pickMaterial")}</div>;
  const slots = ORDER.map((name) => spec.params.find((p) => p.name === name && p.kind === "texture")).filter((p): p is ParamSpec => !!p);
  return (
    <div className="maps" data-maps={node.id}>
      {slots.map((p) => (
        <MapTile key={p.name} spec={p} value={node.params[p.name]} packed={used?.[materialName(node)]?.[p.name]} lang={lang} project={project} onChange={(v) => onParam(node.id, p.name, v)} />
      ))}
    </div>
  );
}
